r"""Instala o actualiza Ventoy con su herramienta oficial (ADR 0024).

- Windows: `Ventoy2Disk.exe VTOYCLI { /I | /U } /PhyDrive:N` (doc_windows_cli.html). Deja
  `cli_done.txt` con 0 (bien) o 1 (mal) y `cli_percent.txt`, junto al ejecutable.
  **Nunca** se pasa `/NOUSBCheck`: sin eso, Ventoy se niega por su cuenta si el disco no es USB.
- Linux: `Ventoy2Disk.sh { -i | -I | -u } /dev/sdX` (doc_start.html). Pregunta por la entrada
  estándar: dos veces al instalar, una al actualizar.

Ventoy no documenta sus códigos de salida como contrato. El que llama confirma el resultado
leyendo el disco de nuevo (`Disk.data_partition`).

Para pasar a otra versión: cambiar VERSION y los dos hashes (los publica el release de GitHub)
y volver a probar.
"""

from __future__ import annotations

import re
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

from installer import InstallerError
from installer.disks import Disk
from installer.download import Asset

VERSION = "1.1.19"
_BASE = f"https://github.com/ventoy/Ventoy/releases/download/v{VERSION}"
WINDOWS = Asset(f"ventoy-{VERSION}-windows.zip", f"{_BASE}/ventoy-{VERSION}-windows.zip",
                "08c5b2ffabcb81da89eb24fc3607842cb58ada3ee67579f16682208aef685b00", 16644654)
LINUX = Asset(f"ventoy-{VERSION}-linux.tar.gz", f"{_BASE}/ventoy-{VERSION}-linux.tar.gz",
              "7eaa775fc5ecaef75ee81b5f0e98c976560db8e1d4032190ea8d70144da1e4a9", 20287824)
TIMEOUT_S = 30 * 60.0      # un pendrive lento puede tardar varios minutos


def extract(archive: Path, dest: Path) -> Path:
    """Descomprime el release (ya verificado) y devuelve su carpeta `ventoy-X.Y.Z`."""
    try:
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as z:
                z.extractall(dest)   # zipfile descarta rutas absolutas y `..`
        else:
            with tarfile.open(archive, "r:gz") as t:
                t.extractall(dest, filter="data")
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        raise InstallerError(f"no se pudo descomprimir {archive.name}: {exc}") from exc
    folder = dest / f"ventoy-{VERSION}"
    if not folder.is_dir():
        raise InstallerError(f"{archive.name} no trae la carpeta ventoy-{VERSION}")
    return folder


def _guard(disk: Disk) -> None:
    """Última barrera: acá no llega un disco que no se ofreció, pero borrar no tiene vuelta."""
    if disk.blocked or disk.bus != "USB":
        raise InstallerError(f"este disco no se puede usar: {disk.blocked or 'no es USB'}")


# --- Windows -------------------------------------------------------------------------------
def windows_argv(folder: Path, disk: Disk, update: bool) -> list[str]:
    _guard(disk)
    if not re.fullmatch(r"[0-9]{1,3}", disk.id):
        raise InstallerError(f"número de disco inesperado: {disk.id!r}")
    argv = [str(folder / "Ventoy2Disk.exe"), "VTOYCLI", "/U" if update else "/I", f"/PhyDrive:{disk.id}"]
    if not update:
        argv.append("/FS:EXFAT")
        if disk.needs_gpt:
            argv.append("/GPT")
    return argv


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip("\0 \r\n")
    except OSError:
        return ""


def run_windows(folder: Path, disk: Disk, update: bool, progress=None, popen=subprocess.Popen,
                clock=time.monotonic, sleep=time.sleep) -> None:
    done, percent, log = folder / "cli_done.txt", folder / "cli_percent.txt", folder / "cli_log.txt"
    for f in (done, percent, log):
        f.unlink(missing_ok=True)
    argv = windows_argv(folder, disk, update)
    try:
        proc = popen(argv, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise InstallerError(f"no se pudo abrir Ventoy2Disk.exe: {exc}") from exc
    limit, exited = clock() + TIMEOUT_S, None
    while not _read(done):
        # No se mata Ventoy a mitad de camino: dejaría el disco a medio particionar.
        if clock() > limit:
            raise InstallerError(f"Ventoy no terminó en {TIMEOUT_S / 60:.0f} minutos. No desenchufes el disco "
                                 f"mientras siga trabajando; el detalle está en {log}")
        if proc.poll() is not None:
            exited = exited or clock()
            if clock() - exited > 10:
                break
        if progress and _read(percent).isdigit():
            progress(int(_read(percent)))
        sleep(0.5)
    result = _read(done)
    if result != "0":
        raise InstallerError("Ventoy informó un error" + (" (no dejó resultado)" if not result else "")
                             + ". Últimas líneas de su registro:\n" + "\n".join(_read(log).splitlines()[-8:]))


# --- Linux ---------------------------------------------------------------------------------
def linux_argv(disk: Disk, update: bool) -> list[str]:
    _guard(disk)
    if not re.fullmatch(r"/dev/sd[a-z]{1,2}", disk.id):
        raise InstallerError(f"dispositivo inesperado: {disk.id!r}")
    if update:
        return ["sh", "./Ventoy2Disk.sh", "-u", disk.id]
    # -i se niega si el disco ya tiene Ventoy; -I solo cuando el usuario eligió empezar de cero.
    argv = ["sh", "./Ventoy2Disk.sh", "-I" if disk.data_partition else "-i"]
    if disk.needs_gpt:
        argv.append("-g")
    return argv + [disk.id]


def run_linux(folder: Path, disk: Disk, update: bool, run=subprocess.run) -> None:
    argv = linux_argv(disk, update)
    try:
        r = run(argv, cwd=folder, input="y\ny\n", capture_output=True, text=True, errors="replace",
                timeout=TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired as exc:
        raise InstallerError(f"Ventoy no terminó en {TIMEOUT_S / 60:.0f} minutos") from exc
    except OSError as exc:
        raise InstallerError(f"no se pudo correr Ventoy2Disk.sh: {exc}") from exc
    if r.returncode != 0 or "successfully finished" not in r.stdout:
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-10:])
        raise InstallerError(f"Ventoy informó un error (código {r.returncode}):\n{tail}")
