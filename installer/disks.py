"""Discos del equipo y cuáles se pueden ofrecer (ADR 0024).

Es la parte más peligrosa del instalador: Ventoy borra el disco elegido. Reglas:

- Solo se ofrecen discos conectados por USB. Uno interno no aparece nunca, ni forzándolo.
- Nunca el disco del sistema (aunque el sistema corra desde un USB), ni el que tiene al
  instalador, ni uno en uso (LVM, LUKS, swap, la sesión live que arrancó desde él).
- Ante la duda (un dato que falta), el disco no se ofrece.

`Disk.blocked` dice por qué no se ofrece. La lectura no necesita permisos de administrador.
Los nombres y etiquetas vienen del disco: son datos no confiables y se sanitizan.
"""

from __future__ import annotations

import json
import posixpath
import re
from dataclasses import dataclass

from installer import InstallerError
from miia.core import inventory
from miia.core.probe import Probe
from miia.core.textsafe import sanitize_text

DATA_LABEL = "Ventoy"
EFI_LABEL = "VTOYEFI"
EFI_SIZE = 32 * 1024 * 1024           # la segunda partición de Ventoy
DATA_START = 1024 * 1024              # dónde empieza la primera
FAT = ("fat", "fat16", "fat32", "vfat", "msdos")
EFI_TYPE = 0xEF                       # tipo MBR de la segunda: con este, Windows no le pone letra
MIN_SIZE = 4 * 10**9
GPT_FROM = 2 * 1024**4                # MBR no direcciona más de 2 TiB
# Donde los escritorios montan solos un pendrive: se puede desmontar. Cualquier otro
# montaje significa que alguien lo está usando.
REMOVABLE_MOUNTS = ("/media/", "/run/media/", "/mnt/")


def clean(text: object) -> str:
    return " ".join(sanitize_text(str(text or "")).replace("\0", "").split())[:80]


@dataclass(frozen=True)
class Partition:
    number: int
    size: int
    label: str = ""
    fstype: str = ""
    mounts: tuple[str, ...] = ()   # "D:\\" en Windows, puntos de montaje en Linux
    path: str = ""                 # /dev/sdb1 (solo Linux)
    start: int = -1                # en bytes
    type: int = 0                  # tipo MBR; 0 = GPT o no se sabe


@dataclass(frozen=True)
class Disk:
    id: str                        # número en Windows ("1"), dispositivo en Linux ("/dev/sdb")
    model: str
    size: int
    serial: str
    bus: str
    partitions: tuple[Partition, ...] = ()
    blocked: str = ""

    @property
    def identity(self) -> tuple:
        """Lo que tiene que seguir igual entre que se elige y se borra."""
        return (self.id, self.model, self.size, self.serial)

    @property
    def data_partition(self) -> Partition | None:
        """La partición de datos, si el disco tiene Ventoy.

        Se reconoce como lo hace Ventoy (`IsVentoyPhyDrive`): la primera empieza en 1 MiB y la
        sigue una de 32 MiB. **No por la etiqueta**: si alguien formateó la segunda, el disco
        sigue siendo de Ventoy y tiene los archivos del usuario; tratarlo como un disco sin
        Ventoy llevaría a borrarlos.
        """
        by_number = {p.number: p for p in self.partitions}
        first, second = by_number.get(1), by_number.get(2)
        if first and second and first.start == DATA_START and second.size == EFI_SIZE \
                and second.start == first.start + first.size:
            return first
        return None

    @property
    def boot_partition(self) -> Partition | None:
        """La segunda, desde la que arranca Ventoy. No es para guardar nada."""
        return next((p for p in self.partitions if p.number == 2), None) if self.data_partition else None

    @property
    def boot_is_broken(self) -> bool:
        """Windows le puede poner una letra y ofrecer formatearla: ahí Ventoy deja de arrancar."""
        boot = self.boot_partition
        return bool(boot and boot.fstype and (boot.fstype.lower() not in FAT or boot.label != EFI_LABEL))

    @property
    def boot_is_exposed(self) -> bool:
        """Perdió el tipo EF (pasa al formatearla, y actualizar Ventoy no lo repone) o tiene letra
        en Windows: parece otro pendrive y se puede volver a formatear por error."""
        boot = self.boot_partition
        return bool(boot and (boot.type not in (0, EFI_TYPE) or any(m.endswith(":\\") for m in boot.mounts)))

    @property
    def needs_gpt(self) -> bool:
        return self.size > GPT_FROM

    @property
    def confirm_text(self) -> str:
        """Lo que hay que escribir para borrar: el modelo, o el disco si no informa modelo."""
        return self.model or f"DISCO {self.id}"

    def describe(self) -> str:
        return f"{self.model or 'sin modelo'} · {inventory.human_size(self.size)} · {self.bus}"


def _common_block(size: int, sector: int, readonly: bool) -> str:
    if readonly:
        return "es de solo lectura"
    if sector != 512:
        return f"usa sectores de {sector or '?'} bytes y Ventoy solo admite 512"
    if size < MIN_SIZE:
        return "tiene menos de 4 GB"
    return ""


# --- Windows -------------------------------------------------------------------------------
# Texto fijo, sin datos interpolados y solo con comillas simples (va como un argumento).
WINDOWS_QUERY = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$disks = @(Get-Disk | ForEach-Object {
  $d = $_
  $parts = @(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue | ForEach-Object {
    $v = $_ | Get-Volume -ErrorAction SilentlyContinue
    [pscustomobject]@{ number = [int]$_.PartitionNumber; size = [uint64]$_.Size; start = [uint64]$_.Offset
      type = [int]$_.MbrType
      letter = [string]$_.DriveLetter; label = [string]$v.FileSystemLabel; fs = [string]$v.FileSystem }
  })
  [pscustomobject]@{ number = [int]$d.Number; model = [string]$d.FriendlyName
    serial = [string]$d.SerialNumber; size = [uint64]$d.Size; bus = [string]$d.BusType
    system = [bool]$d.IsSystem; boot = [bool]$d.IsBoot; offline = [bool]$d.IsOffline
    readonly = [bool]$d.IsReadOnly; sector = [int]$d.LogicalSectorSize; parts = $parts }
})
ConvertTo-Json -InputObject $disks -Depth 5 -Compress
""".strip()


def parse_windows(text: str, protected_letters: dict[str, str]) -> list[Disk]:
    """`protected_letters`: letra de unidad -> por qué no se toca (sistema, instalador…)."""
    try:
        data = json.loads(text.lstrip("\ufeff"))
        rows = data if isinstance(data, list) else [data]
        return [_windows_disk(r, protected_letters) for r in rows]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise InstallerError(f"no se entendió la lista de discos de Windows: {exc}") from exc


def _windows_disk(row: dict, protected: dict[str, str]) -> Disk:
    parts, blocked = [], ""
    for p in row["parts"] or []:
        letter = (p["letter"] or "").strip("\0 ").upper()
        if letter in protected:
            blocked = blocked or protected[letter]
        parts.append(Partition(int(p["number"]), int(p["size"]), clean(p["label"]), clean(p["fs"]),
                               (f"{letter}:\\",) if letter else (), start=int(p["start"]), type=int(p["type"])))
    size = int(row["size"])
    if row["system"] is not False or row["boot"] is not False:
        blocked = "es el disco del sistema"
    elif row["bus"] != "USB":
        blocked = blocked or "es un disco interno (no está conectado por USB)"
    elif size == 0:
        blocked = blocked or "no responde: el equipo no ve su memoria. Probá en otro puerto; si sigue igual, está fallado"
    elif row["offline"]:
        blocked = blocked or "Windows lo tiene sin conexión"
    blocked = blocked or _common_block(size, int(row["sector"]), bool(row["readonly"]))
    return Disk(str(int(row["number"])), clean(row["model"]), size, clean(row["serial"]),
                clean(row["bus"]), tuple(sorted(parts, key=lambda p: p.number)), blocked)


# --- Linux ---------------------------------------------------------------------------------
def _part_number(name: str) -> int:
    m = re.search(r"(\d+)$", name)
    return int(m.group(1)) if m else 0


def _mbr_type(probe: Probe, sysdir: str) -> int:
    """`ID_PART_ENTRY_TYPE` de udev: "0xef" en MBR; en GPT es un GUID (0 acá)."""
    m = re.fullmatch(r"0x([0-9a-f]{1,2})", inventory._udev(probe, sysdir).get("ID_PART_ENTRY_TYPE", "").lower())
    return int(m.group(1), 16) if m else 0


def _mounted_devnos(probe: Probe) -> dict[str, list[str]]:
    """"mayor:menor" -> puntos de montaje. Cubre orígenes como /dev/root, que no dicen qué disco es."""
    out: dict[str, list[str]] = {}
    for line in (probe.read_text("/proc/self/mountinfo") or "").splitlines():
        fields = line.split()
        if len(fields) > 4:
            out.setdefault(fields[2], []).append(inventory._unescape(fields[4]))
    return out


def list_linux(probe: Probe, installer_dir: str = "") -> list[Disk]:
    devnos = _mounted_devnos(probe)
    swaps = {posixpath.basename(line.split()[0])
             for line in (probe.read_text("/proc/swaps") or "").splitlines()[1:] if line.split()}
    out = []
    for dev in inventory.block_devices(probe):
        base = f"/sys/block/{dev.name}"
        udev = inventory._udev(probe, base)
        sector = inventory._int(probe.read_text(f"{base}/queue/logical_block_size", limit=32)) or 0
        readonly = (probe.read_text(f"{base}/ro", limit=8) or "").strip() != "0"
        parts, mounts, holders, swap = [], [], bool(probe.listdir(f"{base}/holders")), dev.name in swaps

        def mounts_of(sysdir: str, known: list[str]) -> list[str]:
            devno = (probe.read_text(f"{sysdir}/dev", limit=64) or "").strip()
            return sorted({*known, *devnos.get(devno, [])})

        mounts += mounts_of(base, dev.mountpoints)
        # Todas las particiones de /sys, no solo las que `inventory` muestra: una que no se
        # entiende también puede estar en uso.
        shown = {p.name: p for p in dev.partitions}
        for entry in probe.listdir(base):
            if not probe.exists(f"{base}/{entry}/partition"):
                continue
            sysdir = f"{base}/{entry}"
            holders = holders or bool(probe.listdir(f"{sysdir}/holders"))
            swap = swap or entry in swaps
            p = shown.get(entry)
            here = mounts_of(sysdir, p.mountpoints if p else [])
            mounts += here
            size = (inventory._int(probe.read_text(f"{sysdir}/size", limit=32)) or 0) * 512
            start = inventory._int(probe.read_text(f"{sysdir}/start", limit=32))
            parts.append(Partition(_part_number(entry), size, clean(p.label if p else ""),
                                   clean(p.fstype if p else ""), tuple(here), f"/dev/{entry}",
                                   -1 if start is None else start * 512, _mbr_type(probe, sysdir)))
        size = dev.size
        busy = [m for m in mounts if not m.startswith(REMOVABLE_MOUNTS)]
        inside = [m for m in mounts if installer_dir and (installer_dir + "/").startswith(m.rstrip("/") + "/")]
        if any(m in ("/", "/boot", "/boot/efi", "/usr", "/home", "/var") for m in mounts):
            blocked = "es el disco del sistema"
        elif dev.transport != "USB":
            blocked = "es un disco interno (no está conectado por USB)"
        elif inside:
            blocked = "el instalador está corriendo desde este disco"
        elif holders:
            blocked = "está en uso (arrancaste desde él, o tiene LVM, LUKS o RAID abierto)"
        elif swap:
            blocked = "se está usando como memoria de intercambio (swap)"
        elif busy:
            blocked = f"está en uso, montado en {clean(busy[0])}"
        else:
            blocked = _common_block(size, sector, readonly)
        out.append(Disk(f"/dev/{dev.name}", clean(dev.model), size, clean(udev.get("ID_SERIAL_SHORT", "")),
                        dev.transport, tuple(sorted(parts, key=lambda p: p.number)), blocked))
    return out


def same_disk(chosen: Disk, now: list[Disk]) -> Disk:
    """El disco elegido, releído. Falla si cambió algo: los números y letras se reasignan."""
    for disk in now:
        if disk.identity == chosen.identity:
            if disk.blocked:
                raise InstallerError(f"el disco elegido ya no se puede usar: {disk.blocked}")
            return disk
    raise InstallerError("el disco elegido cambió o se desconectó. No se tocó nada: empezá de nuevo.")
