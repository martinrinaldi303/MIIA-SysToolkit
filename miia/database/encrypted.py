"""Memoria cifrada en un contenedor LUKS en la unidad (ADR 0015).

`MIIA/data.luks` es un archivo de 1 GB con LUKS2 y ext4 adentro. Lo abre `cryptsetup`, no
MIIA: la contraseña la escribe el usuario directamente en el pedido de `cryptsetup`, en su
terminal, y MIIA nunca la ve. Abierto, se monta en `/run/miia-data` (nodev, nosuid, noexec) y
la memoria vive en `/run/miia-data/data`.

- Sin la contraseña, sin `cryptsetup` o sin root, MIIA sigue con memoria temporal: nunca usa
  la carpeta `data/` sin cifrar si existe el contenedor.
- Al salir se desmonta y se cierra. Si otra MIIA lo está usando, el desmontaje falla y queda
  abierto para ella.
- Crear el contenedor migra `data/` adentro y deja la copia original como `data.sin-cifrar/`,
  que el usuario borra cuando quiera: MIIA no borra datos.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from miia.core.probe import SAFE_PATH

CONTAINER_NAME = "data.luks"
MAPPER_NAME = "miia-data"
DECLINED_MARKER = ".sin-cifrado"
SIZE_MB = 1024
_CHUNK = 4 * 1024 * 1024


class EncryptedError(Exception):
    pass


def default_runner(argv: list[str], interactive: bool = False) -> int:
    """Corre un comando. `interactive`: hereda la terminal (para el pedido de cryptsetup)."""
    env = {"PATH": SAFE_PATH, "LANG": "C.UTF-8"}
    if interactive:
        return subprocess.run(argv, env=env, check=False).returncode
    return subprocess.run(argv, env=env, check=False, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


@dataclass
class EncryptedMemory:
    install_root: Path                         # MIIA/ en la unidad
    sudo: str | None                           # None si ya somos root
    runner: callable = default_runner
    mount_point: Path = Path("/run/miia-data")
    mapper_dir: Path = Path("/dev/mapper")
    which: callable = field(default=lambda name: shutil.which(name, path=SAFE_PATH))
    opened_here: bool = False

    @property
    def container(self) -> Path:
        return self.install_root / CONTAINER_NAME

    @property
    def data_dir(self) -> Path:
        return self.mount_point / "data"

    @property
    def mapper(self) -> Path:
        return self.mapper_dir / MAPPER_NAME

    def _as_root(self, argv: list[str]) -> list[str]:
        return ([self.sudo, "-n", "--"] if self.sudo else []) + argv

    def _run(self, argv: list[str], interactive: bool = False) -> bool:
        return self.runner(self._as_root(argv), interactive) == 0

    def missing_tools(self) -> list[str]:
        needed = ["cryptsetup", "mount", "umount", "mkfs.ext4", "chown"]
        return [n for n in needed if not self.which(n)]

    def _mounted(self) -> bool:
        try:
            with open("/proc/mounts", encoding="utf-8", errors="replace") as f:
                return any(line.split()[1:2] == [str(self.mount_point)] for line in f)
        except OSError:
            return False

    def _mount_and_own(self) -> None:
        if not self._mounted():
            if not self._run(["mkdir", "-p", str(self.mount_point)]):
                raise EncryptedError(f"no se pudo crear {self.mount_point}")
            if not self._run(["mount", "-o", "nodev,nosuid,noexec", str(self.mapper), str(self.mount_point)]):
                raise EncryptedError("no se pudo montar la memoria cifrada")
        if not self._run(["mkdir", "-p", str(self.data_dir)]):
            raise EncryptedError(f"no se pudo crear {self.data_dir}")
        # Cada distro tiene otro usuario (kali, mint, liveuser, root): la carpeta pasa a ser suya.
        if not self._run(["chown", "-R", f"{getattr(os, 'getuid', lambda: 0)()}:{getattr(os, 'getgid', lambda: 0)()}", str(self.data_dir)]):
            raise EncryptedError("no se pudo dar permiso sobre la memoria cifrada")

    def open(self) -> Path:
        """Abre y monta el contenedor (cryptsetup pide la contraseña en la terminal)."""
        missing = self.missing_tools()
        if missing:
            raise EncryptedError("faltan herramientas para abrir la memoria cifrada: " + ", ".join(missing))
        if not self.mapper.exists():
            ok = self._run(["cryptsetup", "open", "--type", "luks2", str(self.container), MAPPER_NAME],
                           interactive=True)
            if not ok:
                raise EncryptedError("cryptsetup no abrió la memoria cifrada (contraseña incorrecta o sin permisos)")
            self.opened_here = True
        self._mount_and_own()
        return self.data_dir

    def close(self) -> bool:
        """Desmonta y cierra. Devuelve False si quedó abierta (p. ej. otra MIIA la usa)."""
        if self._mounted() and not self._run(["umount", str(self.mount_point)]):
            return False
        if self.mapper.exists() and not self._run(["cryptsetup", "close", MAPPER_NAME]):
            return False
        return True

    def can_offer(self, plain_data: Path) -> bool:
        return (not self.container.exists() and not (plain_data / DECLINED_MARKER).exists()
                and not self.missing_tools())

    def decline(self, plain_data: Path) -> None:
        plain_data.mkdir(parents=True, exist_ok=True)
        (plain_data / DECLINED_MARKER).write_text("El usuario no quiso cifrar la memoria. "
                                                  "Borrá este archivo para que MIIA vuelva a ofrecerlo.\n",
                                                  encoding="utf-8")

    def create(self, plain_data: Path, size_mb: int = SIZE_MB, progress=None) -> Path:
        """Crea el contenedor, lo abre, migra `plain_data` y lo deja como `data.sin-cifrar`."""
        if self.container.exists():
            raise EncryptedError(f"{self.container} ya existe")
        free = shutil.disk_usage(self.install_root).free // (1024 * 1024)
        if free < size_mb + 64:
            raise EncryptedError(f"no hay {size_mb} MB libres en la unidad (hay {free} MB)")
        partial = self.container.with_name(CONTAINER_NAME + ".partial")
        try:
            # exFAT no tiene archivos dispersos: se escribe el archivo entero.
            zeros = bytes(_CHUNK)
            with open(partial, "xb") as f:
                for done in range(0, size_mb * 1024 * 1024, _CHUNK):
                    f.write(zeros)
                    if progress:
                        progress(done + _CHUNK, size_mb * 1024 * 1024)
                f.flush()
                os.fsync(f.fileno())
            if not self._run(["cryptsetup", "luksFormat", "--type", "luks2", "--batch-mode",
                              "--verify-passphrase", str(partial)], interactive=True):
                raise EncryptedError("cryptsetup no creó el contenedor")
            if not self._run(["cryptsetup", "open", "--type", "luks2", str(partial), MAPPER_NAME], interactive=True):
                raise EncryptedError("cryptsetup no abrió el contenedor recién creado")
            self.opened_here = True
            if not self._run(["mkfs.ext4", "-q", "-m", "0", "-L", MAPPER_NAME, str(self.mapper)]):
                raise EncryptedError("no se pudo crear el sistema de archivos del contenedor")
            self._mount_and_own()
            if plain_data.is_dir():
                for item in plain_data.iterdir():
                    if item.name == DECLINED_MARKER:
                        continue
                    dest = self.data_dir / item.name
                    if item.is_dir():
                        shutil.copytree(item, dest, ignore=shutil.ignore_patterns("locks"), dirs_exist_ok=True)
                    else:
                        shutil.copy2(item, dest)
        except BaseException:
            self.close()
            if partial.exists():
                partial.unlink()   # solo el contenedor a medio crear; data/ queda intacta
            raise
        os.replace(partial, self.container)
        if plain_data.is_dir():
            plain_data.rename(plain_data.with_name("data.sin-cifrar"))
        return self.data_dir


def others_using(plain_data: Path) -> bool:
    """True si otra MIIA tiene abierta la memoria sin cifrar (no se migra con la base en uso)."""
    from miia.database.session_lock import SessionLocks
    locks_dir = plain_data / "db" / "locks"
    if not locks_dir.is_dir():
        return False
    locks = SessionLocks(locks_dir)
    return any(locks.is_alive(p.stem) for p in locks_dir.glob("*.lock"))


def prepare(enc: EncryptedMemory, plain_data: Path, ask, say, temp_dir: Path) -> tuple[Path, str | None]:
    """Elige dónde vive la memoria. Devuelve (carpeta de datos, motivo de memoria temporal o None).

    - Con contenedor: se abre (cryptsetup pide la contraseña). Si no se abre, memoria temporal
      en `temp_dir`: nunca se usa `data/` sin cifrar.
    - Sin contenedor: se ofrece crearlo una vez. Si el usuario dice que no, no se vuelve a ofrecer.
    """
    if enc.container.exists():
        say("La memoria de MIIA está cifrada: escribí la contraseña cuando la pida cryptsetup.")
        try:
            return enc.open(), None
        except EncryptedError as exc:
            return temp_dir, f"memoria cifrada no disponible ({exc})"
    if not enc.can_offer(plain_data) or others_using(plain_data):
        return plain_data, None
    answer = ask("¿Cifro la memoria de MIIA con una contraseña? Crea un archivo de 1 GB en el USB "
                 "y tarda unos minutos. [s/N]: ")
    if (answer or "").strip().lower() not in ("s", "si", "sí", "y", "yes"):
        enc.decline(plain_data)
        say("Listo, la memoria sigue sin cifrar. (Para que vuelva a preguntar, borrá data/.sin-cifrado)")
        return plain_data, None
    say("Creando el contenedor cifrado. cryptsetup te va a pedir la contraseña dos veces y "
        "después una vez más para abrirlo. Si la olvidás, la memoria no se puede recuperar.")
    last = [-1]

    def progress(done: int, total: int) -> None:
        pct = done * 100 // total
        if pct // 10 != last[0]:
            last[0] = pct // 10
            say(f"  escribiendo el contenedor: {pct}%")

    try:
        data = enc.create(plain_data, progress=progress)
    except (EncryptedError, OSError) as exc:
        say(f"No se pudo cifrar la memoria ({exc}); sigue sin cifrar, sin cambios.")
        return plain_data, None
    say(f"Memoria cifrada lista. La copia sin cifrar quedó en {plain_data.with_name('data.sin-cifrar')}: "
        "borrala vos cuando compruebes que todo anda.")
    return data, None
