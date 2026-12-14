"""Lo que hay en el equipo, para elegir con un número en vez de escribir rutas.

Pedido del usuario (2026-12-10): "que escanee el entorno y solo tengas que elegir". Los
discos y particiones, las carpetas montadas, las placas de red y las redes locales se leen
de /sys, /proc y /run/udev con `Probe`: solo lectura, sin ejecutar nada y sin root.

Son sugerencias. El valor elegido pasa igual por `validate_args`, como si se hubiera
escrito a mano. Las etiquetas (modelo del disco, nombre de una partición, sistema que hay
en un disco montado) vienen del equipo y de los discos: son datos no confiables y la
interfaz las sanitiza antes de mostrarlas.
"""

from __future__ import annotations

import ipaddress
import re
import sys
from dataclasses import dataclass, field

from miia.core.arguments import is_block_device, scannable_network
from miia.core.paths import is_excluded
from miia.core.probe import Probe

# Discos enteros con los nombres que acepta `arguments` (sin loop, sr, zram, dm ni md).
_DISK_RE = re.compile(r"^(sd[a-z]{1,2}|vd[a-z]{1,2}|xvd[a-z]{1,2}|hd[a-z]"
                      r"|nvme[0-9]{1,2}n[0-9]{1,2}|mmcblk[0-9]{1,2})$")
# La partición extendida de MBR mide 1 KB y no tiene nada para elegir.
MIN_PARTITION_BYTES = 1 << 20
_OCTAL = re.compile(r"\\([0-7]{3})")
OWN_DRIVE = "unidad Ventoy de MIIA"
VENTOY_LABELS = {"Ventoy", "VTOYEFI"}
# Para qué es cada partición, según su tipo en la tabla (ID_PART_ENTRY_TYPE de udev): GUID en
# GPT, número en MBR. Es lo que dice la tabla, no lo que hay adentro. Martín eligió la EFI de
# 105 MB para revisar Windows porque la lista no lo decía (2026-12-10).
PART_ROLES = {
    "c12a7328-f81f-11d2-ba4b-00a0c93ec93b": "arranque EFI",
    "e3c9e316-0b5c-4db8-817d-f92df00215ae": "reservada de Windows (MSR)",
    "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7": "datos de Windows (C: u otra unidad)",
    "de94bba4-06d1-4d40-a16a-bfd50179d6ac": "recuperación de Windows",
    "0fc63daf-8483-4772-8e79-3d69d8477de4": "Linux",
    "4f68bce3-e8cd-4db1-96e7-fbcaf984b709": "Linux (raíz)",
    "933ac7e1-2eb4-4f13-b844-0e14e2aef915": "Linux (/home)",
    "0657fd6d-a4ab-43c4-84e5-0933c84b4f4f": "swap de Linux",
    "21686148-6449-6e6f-744e-656564454649": "arranque BIOS de GRUB",
    "e6d6d379-f507-44c2-a23c-238f2a3df928": "LVM",
    "a19d880f-05fc-4d3b-a006-743f0f84911e": "RAID de Linux",
    "0xef": "arranque EFI",
    "0x27": "recuperación (oculta)",
    "0x82": "swap de Linux",
    "0x83": "Linux",
    "0x8e": "LVM",
}


@dataclass(frozen=True)
class Option:
    value: str
    label: str = ""
    # Una acción (p. ej. "montar una partición ahora") en vez de un valor: la sesión la
    # reconoce por el valor, que empieza con NUL y nadie puede escribir.
    action: bool = False
    show: str = ""  # lo que se muestra en la lista, si no es el valor (el nombre de un archivo)


MOUNT_ACTION = "\0montar"
UP_ACTION = "\0subir"
MORE_ACTION = "\0mas"
BROWSE_PAGE = 20  # entradas por pantalla al recorrer una carpeta


@dataclass
class BlockDevice:
    name: str
    size: int
    fstype: str = ""
    label: str = ""
    mountpoints: list[str] = field(default_factory=list)
    role: str = ""  # solo particiones: PART_ROLES
    # Solo discos:
    transport: str = ""
    model: str = ""
    partitions: list[BlockDevice] = field(default_factory=list)

    @property
    def ventoy(self) -> bool:
        return self.label in VENTOY_LABELS or any(p.label in VENTOY_LABELS for p in self.partitions)


# --- utilidades de lectura -------------------------------------------------------------
def _int(text: str | None) -> int | None:
    try:
        return int((text or "").strip())
    except ValueError:
        return None


def human_size(nbytes: int) -> str:
    if nbytes >= 10**9:
        return f"{nbytes / 1e9:.1f} GB"
    return f"{max(1, round(nbytes / 1e6))} MB"


def _udev(probe: Probe, sysdir: str) -> dict[str, str]:
    """Propiedades de udev del dispositivo (/run/udev/data/b<mayor>:<menor>), si las hay."""
    dev = (probe.read_text(f"{sysdir}/dev", limit=64) or "").strip()
    if not re.fullmatch(r"[0-9]{1,4}:[0-9]{1,7}", dev):
        return {}
    out = {}
    for line in (probe.read_text(f"/run/udev/data/b{dev}", limit=65536) or "").splitlines():
        if line.startswith("E:") and "=" in line:
            key, _, value = line[2:].partition("=")
            out[key] = value.strip()
    return out


def _unescape(text: str) -> str:
    return _OCTAL.sub(lambda m: chr(int(m.group(1), 8)), text)


def mount_table(probe: Probe) -> list[tuple[str, str, str]]:
    """(origen, punto de montaje, tipo) de /proc/mounts."""
    out = []
    for line in (probe.read_text("/proc/mounts") or "").splitlines():
        fields = line.split()
        if len(fields) >= 3:
            out.append((_unescape(fields[0]), _unescape(fields[1]), fields[2]))
    return out


def mounted_read_only(probe: Probe, path: str) -> bool:
    """¿La ruta está en un sistema de archivos montado en solo lectura? (el montaje más largo)"""
    best = None
    for line in (probe.read_text("/proc/mounts") or "").splitlines():
        fields = line.split()
        if len(fields) >= 4:
            mp = _unescape(fields[1])
            if _within(path, mp) and (best is None or len(mp) >= len(best[0])):
                best = (mp, fields[3].split(","))
    return best is not None and "ro" in best[1]


def _mountpoints(probe: Probe, sysdir: str, name: str, table) -> list[str]:
    # Con Ventoy la partición puede estar tomada por device-mapper (/dev/dm-1 o
    # /dev/mapper/sdb1): lo montado es el dm, no /dev/sdb1.
    sources = {f"/dev/{name}"}
    for holder in probe.listdir(f"{sysdir}/holders"):
        sources.add(f"/dev/{holder}")
        dm_name = (probe.read_text(f"/sys/block/{holder}/dm/name", limit=256) or "").strip()
        if dm_name:
            sources.add(f"/dev/mapper/{dm_name}")
    return [mp for src, mp, _ in table if src in sources]


def _transport(probe: Probe, name: str, udev: dict[str, str]) -> str:
    if name.startswith("nvme"):
        return "NVMe"
    if name.startswith("mmcblk"):
        return "tarjeta SD/eMMC"
    if name.startswith(("vd", "xvd")):
        return "disco virtual"
    link = probe.readlink(f"/sys/block/{name}") or ""
    bus = udev.get("ID_BUS", "")
    if "/usb" in link or bus == "usb":
        return "USB"
    if "/ata" in link or bus == "ata":
        rotational = (probe.read_text(f"/sys/block/{name}/queue/rotational", limit=8) or "").strip()
        return {"0": "SATA SSD", "1": "SATA disco rígido"}.get(rotational, "SATA")
    return "disco"


# --- discos ------------------------------------------------------------------------------
def block_devices(probe: Probe) -> list[BlockDevice]:
    """Discos con sus particiones. Se omiten los vacíos (lector de tarjetas sin tarjeta)."""
    table = mount_table(probe)
    disks = []
    for name in probe.listdir("/sys/block"):
        if not _DISK_RE.match(name):
            continue
        base = f"/sys/block/{name}"
        size = (_int(probe.read_text(f"{base}/size", limit=32)) or 0) * 512
        if not size:
            continue
        udev = _udev(probe, base)
        model = (probe.read_text(f"{base}/device/model", limit=256)
                 or probe.read_text(f"{base}/device/name", limit=256) or "").strip()
        disk = BlockDevice(name=name, size=size, fstype=udev.get("ID_FS_TYPE", ""),
                           label=udev.get("ID_FS_LABEL", ""),
                           mountpoints=_mountpoints(probe, base, name, table),
                           transport=_transport(probe, name, udev), model=model)
        for entry in probe.listdir(base):
            pbase = f"{base}/{entry}"
            if not (entry.startswith(name) and is_block_device(f"/dev/{entry}")
                    and probe.exists(f"{pbase}/partition")):
                continue
            psize = (_int(probe.read_text(f"{pbase}/size", limit=32)) or 0) * 512
            if psize < MIN_PARTITION_BYTES:
                continue
            pudev = _udev(probe, pbase)
            disk.partitions.append(BlockDevice(
                name=entry, size=psize, fstype=pudev.get("ID_FS_TYPE", ""),
                label=pudev.get("ID_FS_LABEL", ""), mountpoints=_mountpoints(probe, pbase, entry, table),
                role=PART_ROLES.get(pudev.get("ID_PART_ENTRY_TYPE", "").lower(), "")))
        disk.partitions.sort(key=lambda p: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)])
        disks.append(disk)
    return disks


def _fs_text(dev: BlockDevice) -> str:
    if not dev.fstype:
        return "sin sistema de archivos reconocido"
    return dev.fstype + (f" «{dev.label}»" if dev.label else "")


def _disk_label(disk: BlockDevice) -> str:
    parts = [disk.transport]
    if disk.model:
        parts.append(disk.model[:40])
    parts.append(human_size(disk.size))
    if disk.partitions:
        n = len(disk.partitions)
        parts.append(f"{n} partición" if n == 1 else f"{n} particiones")
    elif disk.fstype:
        parts.append("sin particiones, " + _fs_text(disk))
    if disk.mountpoints:
        parts.append("montado en " + ", ".join(disk.mountpoints[:2]))
    if disk.ventoy:
        parts.append("ES LA UNIDAD VENTOY DE MIIA")
    return " · ".join(parts)


def _partition_label(part: BlockDevice, disk: BlockDevice) -> str:
    parts = [f"partición de {disk.name} ({disk.transport})", _fs_text(part), human_size(part.size)]
    if part.role and part.label not in VENTOY_LABELS:
        parts.insert(1, part.role)
    if part.mountpoints:
        parts.append("montada en " + ", ".join(part.mountpoints[:2]))
    if part.label in VENTOY_LABELS:
        parts.append("ES LA UNIDAD VENTOY DE MIIA")
    return " · ".join(parts)


def block_device_options(probe: Probe, kind: str | None = None) -> list[Option]:
    """kind: "disk" (discos enteros), "nvme" (solo los NVMe), "partition" (particiones) o None
    (discos y particiones)."""
    out = []
    for disk in block_devices(probe):
        if kind == "nvme" and not disk.name.startswith("nvme"):
            continue
        if kind != "partition":
            out.append(Option(f"/dev/{disk.name}", _disk_label(disk)))
        elif not disk.partitions and disk.fstype:
            # Disco formateado sin tabla de particiones (pasa con pendrives).
            out.append(Option(f"/dev/{disk.name}", _disk_label(disk)))
        if kind not in ("disk", "nvme"):
            out.extend(Option(f"/dev/{p.name}", _partition_label(p, disk)) for p in disk.partitions)
    return out


# --- carpetas montadas ---------------------------------------------------------------------
def _within(path: str, root: str) -> bool:
    root = root.rstrip("/")
    if not root:
        return path.startswith("/")
    return path == root or path.startswith(root + "/")


def _os_name(probe: Probe, mountpoint: str) -> str | None:
    """Qué hay en un disco montado, por los archivos que tiene (no se ejecuta nada)."""
    if probe.exists(f"{mountpoint}/MIIA/miia.sh"):
        return OWN_DRIVE
    if probe.exists(f"{mountpoint}/Windows/System32"):
        return "Windows"
    osr = f"{mountpoint}/etc/os-release"
    link = probe.readlink(osr)
    if link and link.startswith("/"):
        osr = f"{mountpoint}{link}"  # un enlace absoluto apunta adentro del disco, no al live
    text = probe.read_text(osr, limit=8192)
    if text is not None:
        for line in text.splitlines():
            if line.startswith("PRETTY_NAME="):
                name = line.partition("=")[2].strip().strip("\"'")
                return f"Linux: {name[:40]}" if name else "Linux"
        return "Linux"
    if probe.exists(f"{mountpoint}/EFI"):
        return "partición EFI"
    return None


def mount_options(probe: Probe, roots: list[str], avoid: set[str] | None = None,
                  avoid_what: str = "", writable: bool = False) -> list[Option]:
    """avoid: discos físicos donde NO tiene que estar el destino (los del origen).
    writable: se va a escribir ahí, así que se marca lo montado en solo lectura."""
    out, seen = [], set()
    for src, mp, fstype in mount_table(probe):
        if mp in seen or not src.startswith("/dev/") or not any(_within(mp, r) for r in roots):
            continue
        seen.add(mp)
        name = src.rsplit("/", 1)[-1]
        udev = _udev(probe, f"/sys/class/block/{name}") if is_block_device(src) else {}
        what = f"{fstype} «{udev['ID_FS_LABEL']}»" if udev.get("ID_FS_LABEL") else fstype
        parts = [f"{what} en {src}"]
        found = _os_name(probe, mp)
        if found:
            parts.append(found)
        if avoid and source_disks(probe, src) & avoid:
            parts.append(f"MISMO DISCO QUE {avoid_what}: elegí otro")
        elif writable and mounted_read_only(probe, mp):
            parts.append("SOLO LECTURA: no sirve para guardar")
        elif writable and avoid_what and found == OWN_DRIVE:
            # Guardar mucho acá la desconectó del USB en medio de PhotoRec (2026-12-13, equipo real).
            parts.append("para guardar mucho, mejor otro disco")
        out.append(Option(mp, " · ".join(parts)))
    return out


# --- en qué disco físico está algo ---------------------------------------------------------------
def base_disks(probe: Probe, name: str, depth: int = 0) -> set[str]:
    """Discos físicos debajo de un dispositivo (atraviesa device-mapper y particiones)."""
    if depth > 8 or not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", name):
        return set()
    if name.startswith("dm-"):
        out: set[str] = set()
        for slave in probe.listdir(f"/sys/block/{name}/slaves"):
            out |= base_disks(probe, slave, depth + 1)
        return out
    if _DISK_RE.match(name) and probe.exists(f"/sys/block/{name}"):
        return {name}
    for disk in probe.listdir("/sys/block"):
        if probe.exists(f"/sys/block/{disk}/{name}/partition"):
            return {disk}
    return set()


def source_disks(probe: Probe, source: str) -> set[str]:
    """Discos de un origen de /proc/mounts o de un /dev/... (incluye /dev/mapper/<nombre>)."""
    if source.startswith("/dev/mapper/"):
        wanted = source.rsplit("/", 1)[-1]
        for dm in probe.listdir("/sys/block"):
            if dm.startswith("dm-") and (probe.read_text(f"/sys/block/{dm}/dm/name", limit=256) or "").strip() == wanted:
                return base_disks(probe, dm)
        return set()
    if source.startswith("/dev/"):
        return base_disks(probe, source.rsplit("/", 1)[-1])
    return set()


def path_disks(probe: Probe, path: str) -> set[str]:
    """Discos donde está una ruta (por el montaje más largo que la contiene)."""
    best = None
    for src, mp, _ in mount_table(probe):
        if _within(path, mp) and (best is None or len(mp) >= len(best[1])):
            best = (src, mp)
    return source_disks(probe, best[0]) if best else set()


def value_problem(param: dict, raw: object, values: dict[str, str], parameters: list[dict], probe: Probe) -> str | None:
    """Lo que el tipo solo no detecta y se puede comprobar en este equipo. Se dice al elegirlo, no
    después de pedir todo lo demás y la autorización (2026-12-13, equipo real)."""
    value = values.get(param["name"])
    if value is None:
        return None
    if param.get("suggest") == "interface":
        cards = probe.listdir("/sys/class/net")
        if cards and value not in cards:
            return f"este equipo no tiene una placa «{value}»: elegí una de la lista"
    if param["type"] == "ipv4_interface":
        if param.get("suggest") != "gateway":
            if isinstance(raw, str) and "/" not in raw:
                return f"falta la máscara. Lo más común es {raw}/24"
        else:
            gateway = ipaddress.ip_interface(value).ip
            for p in parameters:
                if p["type"] == "ipv4_interface" and p.get("suggest") != "gateway" and p["name"] in values:
                    own = ipaddress.ip_interface(values[p["name"]])
                    if gateway not in own.network:
                        return f"{gateway} no está en la red de {own} ({own.network}): no va a servir como salida"
    return destination_problem(param, values, parameters, probe)


def device_mountpoint(probe: Probe, device: str) -> str | None:
    """Dónde está montado un disco o partición, o None."""
    for disk in block_devices(probe):
        for dev in (disk, *disk.partitions):
            if f"/dev/{dev.name}" == device and dev.mountpoints:
                return dev.mountpoints[0]
    return None


def destination_problem(param: dict, values: dict[str, str], parameters: list[dict], probe: Probe) -> str | None:
    """Por qué una carpeta elegida no sirve como destino, o None. Se dice al elegirla y no después
    de pedir el resto de los datos y la autorización (2026-12-13, equipo real)."""
    path = values.get(param["name"])
    if param["type"] != "path" or path is None:
        return None
    ref = param.get("other_disk_than")
    if ref and ref in values:
        ref_type = next((p["type"] for p in parameters if p["name"] == ref), "path")
        source = source_disks(probe, values[ref]) if ref_type == "block_device" else path_disks(probe, values[ref])
        if source & path_disks(probe, path):
            return f"{path} está en el mismo disco que {values[ref]}: elegí una carpeta de otro disco"
    if param.get("mount_mode") == "escritura" and mounted_read_only(probe, path):
        return f"{path} está montado en solo lectura: elegí otro, o montalo con escritura desde esta lista"
    return None


# --- recorrer carpetas hasta un archivo ------------------------------------------------------------
def browse_options(probe: Probe, folder: str, page: int = 0, excluded: tuple[str, ...] = ()) -> list[Option]:
    """Subcarpetas y archivos de `folder`, de a BROWSE_PAGE, y las acciones para moverse.
    Solo nombres y tamaños: no se abre ningún archivo."""
    found = []
    for name, is_dir, size in probe.entries(folder):
        path = f"{folder.rstrip('/')}/{name}"
        # Un nombre con caracteres de control no pasaría la validación: no se ofrece.
        if any(ord(c) < 32 or ord(c) == 127 for c in name) or is_excluded(path, excluded):
            continue
        found.append((not is_dir, name.casefold(), name,
                      Option(path, "carpeta" if is_dir else human_size(size) if size >= 10**6 else f"{size} bytes",
                             show=name + ("/" if is_dir else ""))))
    found.sort(key=lambda f: f[:3])
    start = page * BROWSE_PAGE
    out = [opt for *_, opt in found[start:start + BROWSE_PAGE]]
    left = len(found) - start - BROWSE_PAGE
    if left > 0:
        out.append(Option(MORE_ACTION, f"ver más ({left} sin mostrar)", action=True))
    here = f"estás en {folder}" + ("" if found else ", que está vacía o no se puede leer")
    out.append(Option(UP_ACTION, f"volver a la carpeta de arriba ({here})", action=True))
    return out


# --- red ---------------------------------------------------------------------------------------
def _hex_ip(text: str) -> ipaddress.IPv4Address:
    # /proc/net/route muestra la dirección (en orden de red) leída como entero del equipo.
    return ipaddress.IPv4Address(int(text, 16).to_bytes(4, sys.byteorder))


def routes(probe: Probe) -> list[tuple[str, ipaddress.IPv4Network, ipaddress.IPv4Address | None]]:
    """(interfaz, red, puerta de enlace o None si la red está conectada directamente)."""
    out = []
    for line in (probe.read_text("/proc/net/route") or "").splitlines()[1:]:
        f = line.split()
        if len(f) < 8:
            continue
        try:
            if not int(f[3], 16) & 0x1:  # RTF_UP
                continue
            gateway = _hex_ip(f[2])
            net = ipaddress.IPv4Network(f"{_hex_ip(f[1])}/{_hex_ip(f[7])}", strict=False)
        except ValueError:
            continue
        out.append((f[0], net, None if int(gateway) == 0 else gateway))
    return out


def interface_options(probe: Probe) -> list[Option]:
    table = routes(probe)
    found = []
    for name in probe.listdir("/sys/class/net"):
        if name == "lo":
            continue
        base = f"/sys/class/net/{name}"
        if probe.exists(f"{base}/wireless") or probe.exists(f"{base}/phy80211"):
            kind = "Wi-Fi"
        elif probe.exists(f"{base}/device"):
            kind = "cableada"
        else:
            kind = "virtual"
        state = (probe.read_text(f"{base}/operstate", limit=32) or "").strip()
        parts = [kind, {"up": "conectada", "down": "desconectada", "dormant": "sin conectar"}.get(state, "estado ?")]
        nets = [str(n) for i, n, g in table if i == name and g is None and 0 < n.prefixlen < 32]
        gateways = [str(g) for i, n, g in table if i == name and g is not None and n.prefixlen == 0]
        if nets:
            parts.append("red " + ", ".join(nets))
        if gateways:
            parts.append("salida por " + gateways[0])
        found.append(((kind == "virtual", state != "up", name), Option(name, " · ".join(parts))))
    return [opt for _, opt in sorted(found, key=lambda x: x[0])]


def network_options(probe: Probe) -> list[Option]:
    out, seen = [], set()
    for iface, net, gateway in routes(probe):
        # Una /31 o /32 es la ruta a un equipo, no una red para revisar (mostraba «-1 direcciones»).
        if gateway is not None or net.prefixlen > 30 or str(net) in seen or scannable_network(net) is not None:
            continue
        seen.add(str(net))
        out.append(Option(str(net), f"red de {iface} ({net.num_addresses - 2} direcciones)"))
    return out


# --- elección por parámetro --------------------------------------------------------------------
def _enum_options(probe: Probe, choices: list[str]) -> list[Option]:
    hints = {}
    if "uefi" in choices:
        uefi = probe.exists("/sys/firmware/efi")
        hints["uefi" if uefi else "bios"] = "este equipo arrancó el live en este modo"
    return [Option(c, hints.get(c, "")) for c in choices]


def gateway_options(probe: Probe) -> list[Option]:
    out, seen = [], set()
    for iface, net, gateway in routes(probe):
        if gateway is not None and net.prefixlen == 0 and str(gateway) not in seen:
            seen.add(str(gateway))
            out.append(Option(str(gateway), f"la puerta de enlace actual de {iface}"))
    return out


def options_for(param: dict, probe: Probe, values: dict[str, str] | None = None,
                parameters: list[dict] | None = None) -> list[Option] | None:
    """Lo que se puede elegir para un parámetro. None: no hay lista (número, texto libre);
    []: se buscó en el equipo y no se encontró nada. `values` son los parámetros ya
    elegidos (para marcar un destino en el mismo disco que el origen)."""
    ptype = param["type"]
    if ptype == "enum":
        return _enum_options(probe, param.get("choices", []))
    if ptype == "block_device":
        return block_device_options(probe, param.get("suggest"))
    if ptype == "path":
        avoid, what = set(), ""
        ref = param.get("other_disk_than")
        if ref and values and ref in values:
            ref_type = next((p["type"] for p in parameters or [] if p["name"] == ref), "path")
            avoid = (source_disks(probe, values[ref]) if ref_type == "block_device"
                     else path_disks(probe, values[ref]))
            what = values[ref]
        return mount_options(probe, param.get("allowed_roots", []), avoid, what,
                             writable=param.get("mount_mode") == "escritura")
    if ptype == "ipv4_cidr":
        return network_options(probe)
    if ptype == "string" and param.get("suggest") == "interface":
        return interface_options(probe)
    if ptype == "ipv4_interface" and param.get("suggest") == "gateway":
        return gateway_options(probe)
    return None
