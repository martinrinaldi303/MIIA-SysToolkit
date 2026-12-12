"""Detección del entorno → EnvironmentContext (`schemas/environment.schema.json`).

Regla: lo que no se puede determinar queda en null; nunca se adivina. Cada
conclusión sobre el arranque deja evidencia en `boot.evidence`.
"""

from __future__ import annotations

import hashlib
import os
import platform
import shlex
from dataclasses import dataclass
from pathlib import PurePosixPath

from miia.adapters.base import Adapter, BootInfo
from miia.adapters.linux import select_adapter
from miia.core.probe import Probe

# Binarios que se sondean siempre, además de las dependencias de las herramientas.
BASE_BINARIES = ("sudo", "bash", "lsblk", "ip", "systemctl", "journalctl")

_PACKAGE_MANAGERS = (("apt-get", "apt"), ("dnf", "dnf"), ("pacman", "pacman"),
                     ("zypper", "zypper"), ("apk", "apk"), ("xbps-install", "xbps"),
                     ("petget", "ppm"))

_GPU_VENDORS = {"0x10de": "nvidia", "0x1002": "amd", "0x8086": "intel",
                # Adaptadores virtuales (VirtualBox usa VMware SVGA: 0x15ad, verificado en VM)
                "0x15ad": "vmware-svga", "0x80ee": "virtualbox", "0x1af4": "virtio", "0x1234": "qemu-stdvga"}


@dataclass(frozen=True)
class Detection:
    context: dict
    adapter: Adapter


def parse_os_release(text: str | None) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        try:
            parts = shlex.split(value)
            value = parts[0] if parts else ""
        except ValueError:
            value = value.strip("\"'")
        result[key.strip()] = value
    return result


def _cpu(probe: Probe) -> tuple[str | None, int | None, list[str]]:
    text = probe.read_text("/proc/cpuinfo")
    if text is None:
        return None, None, []
    model, flags, count = None, [], 0
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key = key.strip()
        if key == "processor":
            count += 1
        elif key == "model name" and model is None:
            model = value.strip()
        elif key == "flags" and not flags:
            flags = value.split()
    return model, (count or None), sorted(set(flags))


def _memory(probe: Probe) -> tuple[int | None, int | None]:
    values: dict[str, int] = {}
    for line in (probe.read_text("/proc/meminfo") or "").splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            values[key] = int(parts[0]) // 1024  # kB → MB
    return values.get("MemTotal"), values.get("MemAvailable")


def _gpus(probe: Probe) -> list[dict]:
    gpus = []
    base = "/sys/bus/pci/devices"
    for dev in probe.listdir(base):
        cls = (probe.read_text(f"{base}/{dev}/class") or "").strip()
        if not cls.startswith("0x03"):  # 0x03xxxx = controlador de pantalla
            continue
        vendor_id = (probe.read_text(f"{base}/{dev}/vendor") or "").strip()
        gpus.append({"vendor": _GPU_VENDORS.get(vendor_id, vendor_id or "unknown"),
                     "description": f"PCI {dev} class {cls}"})
    return gpus


def _unescape_mount(field: str) -> str:
    # /proc/mounts codifica espacios y otros caracteres como \040 (octal).
    out, i = [], 0
    while i < len(field):
        if field[i] == "\\" and i + 3 < len(field) and field[i + 1:i + 4].isdigit():
            out.append(chr(int(field[i + 1:i + 4], 8)))
            i += 4
        else:
            out.append(field[i])
            i += 1
    return "".join(out)


def find_mount(probe: Probe, path: str) -> tuple[str, str] | None:
    """(punto de montaje, dispositivo origen) más largo de /proc/mounts que contiene `path`."""
    target = PurePosixPath(path)
    best: tuple[str, str] | None = None
    for line in (probe.read_text("/proc/mounts") or "").splitlines():
        fields = line.split()
        if len(fields) < 2:
            continue
        source, mp = _unescape_mount(fields[0]), _unescape_mount(fields[1])
        try:
            target.relative_to(mp)
        except ValueError:
            continue
        if best is None or len(mp) > len(best[0]):
            best = (mp, source)
    return best


def find_mount_point(probe: Probe, path: str) -> str | None:
    found = find_mount(probe, path)
    return found[0] if found else None


def _dm_names(probe: Probe) -> dict[str, str]:
    """Dispositivos device-mapper: nombre → nombre de kernel (`dm-N`), leídos de /sys.

    No depende de /dev/mapper: en Kali vía Ventoy 1.1.17 los mapeos existen pero udev
    no crea los enlaces (verificado en VM el 2026-12-08)."""
    names = {}
    for kname in probe.listdir("/sys/class/block"):
        if kname.startswith("dm-"):
            name = (probe.read_text(f"/sys/class/block/{kname}/dm/name") or "").strip()
            if name:
                names[name] = kname
    return names


def _kernel_name(probe: Probe, source: str) -> str:
    """`/dev/mapper/sda1` → `dm-1`; `/dev/dm-1` y `/dev/sda1` quedan como su nombre."""
    base = PurePosixPath(source).name
    if source.startswith("/dev/mapper/"):
        return _dm_names(probe).get(base, base)
    return base


def _sectors(probe: Probe, kname: str) -> int | None:
    text = (probe.read_text(f"/sys/class/block/{kname}/size") or "").strip()
    return int(text) if text.isdigit() else None


def _is_ventoy_device(probe: Probe, source: str) -> bool:
    """El origen del montaje es la partición de datos de Ventoy.

    Ventoy documenta /dev/mapper/VentoyPart cuando la partición está tomada por
    device-mapper. En la práctica (VM, 2026-12-08) Ventoy 1.1.17 la mapea entera con
    el nombre de la partición: `/dev/mapper/sda1` en Arch y `/dev/dm-1` sin enlace en
    Kali. Se acepta la partición con LABEL=Ventoy, o un dm que la cubra completa (el
    mapeo `ventoy` de la ISO es más chico y no cuenta).
    """
    if source == "/dev/mapper/VentoyPart":
        return True
    link = probe.readlink("/dev/disk/by-label/Ventoy")
    if not link or not source.startswith("/dev/"):
        return False
    part = PurePosixPath(link).name
    kname = _kernel_name(probe, source)
    if kname == part:
        return True
    if not kname.startswith("dm-") or part not in probe.listdir(f"/sys/class/block/{kname}/slaves"):
        return False
    size = _sectors(probe, kname)
    return size is not None and size == _sectors(probe, part)


def _ventoy(probe: Probe, bundle: str | None, evidence: list[str]) -> tuple[bool | None, str | None]:
    present: bool | None
    dm = _dm_names(probe)
    if probe.exists("/dev/mapper/ventoy"):
        evidence.append("existe /dev/mapper/ventoy")
        present = True
    elif "ventoy" in dm:
        evidence.append(f"device-mapper 'ventoy' ({dm['ventoy']}) sin enlace en /dev/mapper")
        present = True
    elif probe.exists("/dev/mapper"):
        evidence.append("/dev/mapper sin entrada 'ventoy'")
        present = False
    else:
        present = None
    found = find_mount(probe, bundle) if bundle else None
    if not found:
        return present, None
    mount, source = found
    if _is_ventoy_device(probe, source):
        evidence.append(f"MIIA se ejecuta desde la partición Ventoy montada en {mount} ({source})")
        return present, mount
    # Verificado en VM (2026-12-07): correr desde /tmp no debe reportarse como Ventoy.
    evidence.append(f"MIIA se ejecuta desde {mount} ({source}), que no es la partición Ventoy")
    return present, None


def _package_manager(probe: Probe) -> str | None:
    for binary, name in _PACKAGE_MANAGERS:
        if probe.which(binary):
            return name
    return None


def detect(probe: Probe, required_binaries: set[str] | frozenset[str] = frozenset(),
           bundle: str | None = None) -> Detection:
    evidence: list[str] = []
    os_release = parse_os_release(probe.read_text("/etc/os-release") or probe.read_text("/usr/lib/os-release"))
    cmdline = (probe.read_text("/proc/cmdline") or "").split()
    info = BootInfo(os_release=os_release, cmdline=cmdline)

    adapter = select_adapter(info, probe, evidence)
    live = adapter.is_live(info, probe, evidence)
    persistence = adapter.persistence(info, probe, evidence)
    ventoy, ventoy_mount = _ventoy(probe, bundle, evidence)

    uid = probe.uid
    is_root = uid == 0
    sudo_ni: bool | None = None
    if not is_root and probe.which("sudo"):
        # `sudo -n true` no pide contraseña: solo informa si la elevación es posible sin ella en este
        # momento. sudo autoriza por terminal y la autorización vence: antes de cada paso con root la
        # sesión vuelve a probar (session._ensure_sudo).
        rc = probe.run([probe.which("sudo"), "-n", "true"])
        sudo_ni = None if rc is None else rc == 0

    model, threads, flags = _cpu(probe)
    mem_total, mem_avail = _memory(probe)
    names = sorted(set(BASE_BINARIES) | set(required_binaries))

    context = {
        "schema_version": 1,
        "adapter": adapter.name,
        "os": {
            "id": os_release.get("ID"),
            "name": os_release.get("PRETTY_NAME") or os_release.get("NAME"),
            "version_id": os_release.get("VERSION_ID"),
            "id_like": os_release.get("ID_LIKE", "").split(),
        },
        "kernel": {
            "release": (probe.read_text("/proc/sys/kernel/osrelease") or platform.release()).strip(),
            "machine": platform.machine(),
        },
        "boot": {"live": live, "persistence": persistence, "ventoy": ventoy,
                 "ventoy_mount": ventoy_mount, "evidence": evidence},
        "privileges": {"uid": uid, "is_root": is_root, "sudo_noninteractive": sudo_ni},
        "hardware": {"cpu_model": model, "cpu_threads": threads, "cpu_flags": flags,
                     "mem_total_mb": mem_total, "mem_available_mb": mem_avail, "gpus": _gpus(probe)},
        "capabilities": {
            "binaries": {n: probe.which(n) for n in names},
            "package_manager": _package_manager(probe),
            "python_version": platform.python_version(),
            "network_online": None,  # el MVP no genera tráfico para averiguarlo
            "portable": [],  # lo completa __main__ con lo que trae la unidad (ADR 0023)
        },
        "limitations": adapter.limitations(),
    }
    return Detection(context=context, adapter=adapter)


def host_fingerprint(probe: Probe) -> str:
    """Id estable y anónimo del equipo para agrupar informes, sin guardar seriales.

    No se usa /etc/machine-id porque en sesiones live cambia en cada arranque.
    Combina fabricante y modelo (legibles sin root) con las MAC físicas, y solo
    guarda un hash truncado.
    """
    parts = [(probe.read_text(f"/sys/class/dmi/id/{f}") or "").strip()
             for f in ("sys_vendor", "product_name", "board_name")]
    for iface in probe.listdir("/sys/class/net"):
        if iface == "lo" or probe.exists(f"/sys/devices/virtual/net/{iface}"):
            continue
        parts.append((probe.read_text(f"/sys/class/net/{iface}/address") or "").strip())
    material = "|".join(parts)
    if not material.strip("|"):
        return "unknown-host"
    return hashlib.sha256(material.encode()).hexdigest()[:12]


def capture_fixture(probe: Probe, dest: str) -> list[str]:
    """Copia a `dest` los archivos que usa la detección, para crear fixtures reales.

    Copia os-release, cmdline, cpuinfo, meminfo, osrelease del kernel, mounts y, en Puppy,
    PUPSTATE (dispositivos y modo de arranque, sin datos del usuario). Pensado
    para correr en una ISO live: /proc/cmdline puede incluir el nombre de la ISO y
    /proc/mounts los puntos de montaje (con el nombre del usuario live), que no son
    datos personales en ese contexto. No capturar en una máquina de uso diario.
    """
    copied = []
    for rel in ("/etc/os-release", "/usr/lib/os-release", "/proc/cmdline", "/proc/cpuinfo",
                "/proc/meminfo", "/proc/sys/kernel/osrelease", "/proc/mounts", "/etc/rc.d/PUPSTATE"):
        text = probe.read_text(rel)
        if text is None:
            continue
        out = os.path.join(dest, rel.lstrip("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
        copied.append(rel)
    return copied
