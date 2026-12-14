"""Lo que cambia entre Windows y Linux: listar discos, correr Ventoy, montar y expulsar.

Los comandos son fijos y van en lista, sin shell. Lo único variable es el número de disco, la
letra de unidad o `/dev/sdX`, que salen de la lista del sistema y se validan con una expresión
regular antes de usarlos.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from installer import InstallerError, disks, ventoy
from installer.disks import DATA_LABEL, Disk
from miia.core.probe import SAFE_PATH, Probe

WAIT_S = 90.0
# Con ventanas, el instalador no tiene consola: sin esto, cada comando abre y cierra una.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def system_language() -> str:
    """El idioma del equipo, para abrir el instalador así. Si no se sabe, español."""
    if sys.platform == "win32":
        import ctypes
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF == 0x0A else "en"
    code = next((v for k in ("LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(k))), "")
    return "es" if code.split(".")[0] in ("", "C", "POSIX") or code.startswith("es") else "en"


class System:
    name = ""
    ventoy_asset = ventoy.LINUX
    admin_hint = ""

    def is_admin(self) -> bool:
        raise NotImplementedError

    def list_disks(self) -> list[Disk]:
        raise NotImplementedError

    def keep_awake(self) -> None:
        """Que el equipo no se suspenda mientras se instala. Termina solo, con el instalador."""

    def release_mounts(self, disk: Disk) -> None:
        """Antes de borrar: soltar lo que el escritorio haya montado solo."""

    def run_ventoy(self, folder: Path, disk: Disk, update: bool, progress) -> None:
        raise NotImplementedError

    def mount(self, disk: Disk) -> Path:
        raise NotImplementedError

    def _set_boot_type(self, disk: Disk) -> None:
        raise NotImplementedError

    def _drop_boot_letter(self, disk: Disk) -> None:
        """Solo en Windows."""

    def hide_boot(self, disk: Disk) -> bool:
        """Repone el tipo EF de la partición de arranque si lo perdió (solo ese byte de la tabla
        MBR) y en Windows le quita la letra, que recuerda aunque el tipo ya esté bien. Devuelve si
        quedó oculta; Ventoy puede arrancar igual, así que no es un error."""
        if not disk.boot_is_exposed:
            return True
        disk = disks.same_disk(disk, self.list_disks())
        if disk.boot_partition.type not in (0, disks.EFI_TYPE):
            self._set_boot_type(disk)
        self._drop_boot_letter(disks.same_disk(disk, self.list_disks()))
        now = disks.same_disk(disk, self.list_disks())
        layout = [(p.number, p.start, p.size) for p in now.partitions]
        if layout != [(p.number, p.start, p.size) for p in disk.partitions]:
            raise InstallerError("la tabla de particiones cambió de forma inesperada")
        return not now.boot_is_exposed

    def finish(self, root: Path) -> None:
        """Vacía la caché de escritura, y en Linux desmonta."""

    def wait_for_ventoy(self, disk: Disk, sleep=time.sleep, clock=time.monotonic, ready=None) -> Disk:
        """El mismo disco después de Ventoy, con su partición de datos. Es la prueba de que anduvo.

        `ready(partición)`: condición extra (en Windows, que ya tenga letra)."""
        limit, error = clock() + WAIT_S, ""
        while True:
            now = next((d for d in self.list_disks() if d.identity == disk.identity), None)
            if now is None:
                error = "el disco no aparece"
            elif not now.data_partition or now.data_partition.label != DATA_LABEL:
                error = f"no aparece la partición {DATA_LABEL}"
            elif now.boot_is_broken:
                error = "la partición de arranque no quedó bien"
            elif now.blocked:
                error = now.blocked
            elif ready and not ready(now.data_partition):
                error = "la partición todavía no tiene letra de unidad"
            else:
                return now
            if clock() > limit:
                raise InstallerError(f"Ventoy terminó, pero al releer el disco hay un problema: {error}. Desenchufalo, volvé a "
                                     "enchufarlo y corré de nuevo el instalador.")
            sleep(2)


class Windows(System):
    name = "Windows"
    ventoy_asset = ventoy.WINDOWS
    admin_hint = "Abrilo con Instalar-MIIA y aceptá el permiso de administrador."

    def __init__(self, installer_dir: Path, run=subprocess.run):
        self.installer_dir = installer_dir
        self._run = run

    def is_admin(self) -> bool:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())

    def keep_awake(self) -> None:
        import ctypes
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED: vale mientras viva este proceso. La pantalla se puede apagar.
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)

    def _powershell(self, script: str, what: str) -> str:
        root = os.environ.get("SystemRoot", r"C:\Windows")
        exe = os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        try:
            r = self._run([exe, "-NoProfile", "-NonInteractive", "-Command", script], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=120, check=False, creationflags=NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InstallerError(f"no se pudo {what}: {exc}") from exc
        if r.returncode != 0:
            detail = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise InstallerError(f"no se pudo {what}: {detail[0] if detail else 'PowerShell falló'}")
        return r.stdout.decode("utf-8", "replace")

    def _protected(self) -> dict[str, str]:
        out = {}
        for path, why in ((str(self.installer_dir), "el instalador está corriendo desde este disco"),
                          (tempfile.gettempdir(), "tiene la carpeta temporal de Windows"),
                          (os.environ.get("SystemDrive", "C:") + "\\", "es el disco del sistema")):
            drive = os.path.splitdrive(os.path.abspath(path))[0]
            if re.fullmatch(r"[A-Za-z]:", drive):
                out[drive[0].upper()] = why
        return out

    def list_disks(self) -> list[Disk]:
        return disks.parse_windows(self._powershell(disks.WINDOWS_QUERY, "listar los discos"), self._protected())

    def run_ventoy(self, folder, disk, update, progress):
        ventoy.run_windows(folder, disk, update, progress)

    def _set_boot_type(self, disk: Disk) -> None:
        # `set id` es la forma documentada (windows-commands/set-id): Set-Partition solo admite
        # algunos tipos. `override` desmonta la partición, que puede tener letra.
        if not re.fullmatch(r"[0-9]{1,3}", disk.id) or not disk.boot_partition:
            raise InstallerError(f"disco inesperado: {disk.id!r}")
        script = f"select disk {disk.id}\r\nselect partition 2\r\nset id=EF override\r\nexit\r\n"
        exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "diskpart.exe")
        with tempfile.TemporaryDirectory(prefix="miia-diskpart-") as tmp:
            path = Path(tmp) / "tipo.txt"
            path.write_bytes(script.encode("ascii"))
            try:
                r = self._run([exe, "/s", str(path)], stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
                              check=False, creationflags=NO_WINDOW)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise InstallerError(f"no se pudo correr diskpart: {exc}") from exc
        if r.returncode != 0:
            raise InstallerError(f"diskpart no pudo ocultar la partición de arranque (código {r.returncode})")

    def _drop_boot_letter(self, disk: Disk) -> None:
        for where in disk.boot_partition.mounts if disk.boot_partition else ():
            if not re.fullmatch(r"[0-9]{1,3}", disk.id) or not re.fullmatch(r"[A-Z]:\\", where):
                raise InstallerError(f"unidad inesperada: {where!r}")
            self._powershell(f"Remove-PartitionAccessPath -DiskNumber {disk.id} -PartitionNumber 2 "
                             f"-AccessPath '{where}' -ErrorAction Stop", "quitarle la letra a la partición de arranque")

    def mount(self, disk: Disk) -> Path:
        if disk.data_partition and not disk.data_partition.mounts:
            if not re.fullmatch(r"[0-9]{1,3}", disk.id):
                raise InstallerError(f"número de disco inesperado: {disk.id!r}")
            # Con la asignación automática apagada, Windows no le pone letra sola.
            self._powershell(f"Get-Partition -DiskNumber {disk.id} -PartitionNumber 1 | "
                             "Add-PartitionAccessPath -AssignDriveLetter", "asignarle una letra a la unidad")
        disk = self.wait_for_ventoy(disk, ready=lambda p: bool(p.mounts))
        return Path(disk.data_partition.mounts[0])

    def finish(self, root: Path) -> None:
        letter = str(root)[:1]
        if re.fullmatch(r"[A-Za-z]", letter):
            self._powershell(f"Write-VolumeCache -DriveLetter {letter}", "terminar de escribir en la unidad")


class Linux(System):
    name = "Linux"
    ventoy_asset = ventoy.LINUX
    admin_hint = "Corrélo con: sh instalar.sh"

    def __init__(self, installer_dir: Path, probe: Probe | None = None, run=subprocess.run):
        self.installer_dir = installer_dir
        self.probe = probe or Probe()
        self._run = run
        self._mounted: Path | None = None
        self._awake = None

    def keep_awake(self) -> None:
        # `cat` termina cuando se cierra esta punta, aunque el instalador se corte de golpe.
        if self._awake is None:
            try:
                self._awake = subprocess.Popen(
                    ["systemd-inhibit", "--what=sleep:idle", "--who=MIIA SysToolkit", "--why=Preparando una unidad",
                     "cat"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    env={"PATH": SAFE_PATH})
            except OSError:
                pass        # sin systemd no se puede pedir

    def is_admin(self) -> bool:
        return os.geteuid() == 0

    def _command(self, argv: list[str], what: str, check: bool = True) -> None:
        try:
            r = self._run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                          timeout=600, check=False, env={"PATH": SAFE_PATH, "LC_ALL": "C"})
        except (OSError, subprocess.TimeoutExpired) as exc:
            if check:
                raise InstallerError(f"no se pudo {what}: {exc}") from exc
            return
        if check and r.returncode != 0:
            raise InstallerError(f"no se pudo {what}: {r.stderr.strip() or r.returncode}")

    def list_disks(self) -> list[Disk]:
        self._command(["udevadm", "settle", "--timeout=15"], "esperar a udev", check=False)
        return disks.list_linux(self.probe, str(self.installer_dir))

    def release_mounts(self, disk: Disk) -> None:
        for part in disk.partitions:
            for where in part.mounts:
                self._command(["umount", "--", where], f"desmontar {where}")

    def run_ventoy(self, folder, disk, update, progress):
        self.release_mounts(disk)
        ventoy.run_linux(folder, disk, update)

    def _set_boot_type(self, disk: Disk) -> None:
        if not re.fullmatch(r"/dev/sd[a-z]{1,2}", disk.id) or not disk.boot_partition:
            raise InstallerError(f"disco inesperado: {disk.id!r}")
        self._command(["sfdisk", "--part-type", disk.id, "2", "ef"], "ocultar la partición de arranque")

    def mount(self, disk: Disk) -> Path:
        disk = self.wait_for_ventoy(disk)
        part = disk.data_partition
        if not re.fullmatch(r"/dev/sd[a-z]{1,2}1", part.path):
            raise InstallerError(f"partición inesperada: {part.path!r}")
        where = Path(tempfile.mkdtemp(prefix="miia-unidad-"))
        self._command(["mount", "-o", "rw,nosuid,nodev,noexec", part.path, str(where)], f"montar {part.path}")
        self._mounted = where
        return where

    def finish(self, root: Path) -> None:
        if self._mounted is None:
            return
        self._command(["sync"], "terminar de escribir")
        self._command(["umount", "--", str(self._mounted)], "desmontar la unidad")
        self._mounted.rmdir()
        self._mounted = None


def current(installer_dir: Path) -> System:
    if sys.platform == "win32":
        return Windows(installer_dir)
    if sys.platform.startswith("linux"):
        return Linux(installer_dir)
    raise InstallerError(f"el instalador corre en Windows o Linux, no en {sys.platform}")
