"""Candados de sesión: saber si una sesión abierta en la base todavía tiene dueño.

Antes, al abrir MIIA se marcaban como `interrupted` todas las sesiones abiertas. Con dos
MIIA a la vez (dos terminales, auditoría 2026-12-10) la primera, que seguía viva, quedaba
como interrumpida. Ahora cada sesión mantiene un candado exclusivo sobre
`db/locks/<id>.lock` mientras está abierta. Si el proceso muere (corte, apagado, kill -9),
el sistema libera el candado solo; quien lo encuentre libre sabe que la sesión no tiene
dueño.

Candados de aviso del sistema (`flock` en Linux, `msvcrt.locking` en Windows, para los
tests). La unidad se usa en un solo equipo a la vez, así que no hace falta coordinar
entre máquinas. Si el sistema no permite candados, se informa "desconocido" y se vuelve
al comportamiento anterior.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

_SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def _try_lock(fd: int) -> bool:
    try:
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return True
    except OSError:
        return False


def _unlock(fd: int) -> None:
    try:
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_UN)
        else:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    except OSError:
        pass


class SessionLocks:
    def __init__(self, directory: Path):
        self.directory = directory
        self._held: dict[str, int] = {}

    def _path(self, session_id: str) -> Path | None:
        return self.directory / f"{session_id}.lock" if _SAFE_ID.match(session_id) else None

    def acquire(self, session_id: str) -> bool:
        path = self._path(session_id)
        if path is None:
            return False
        try:
            self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        except OSError:
            return False
        if not _try_lock(fd):
            os.close(fd)
            return False
        self._held[session_id] = fd
        return True

    def is_alive(self, session_id: str) -> bool | None:
        """True si otra MIIA tiene la sesión abierta; False si no tiene dueño; None si no se sabe."""
        if session_id in self._held:
            return True
        path = self._path(session_id)
        if path is None:
            return None
        try:
            fd = os.open(path, os.O_RDWR)
        except FileNotFoundError:
            return False  # sesión de una versión sin candados, o de un corte: sin dueño
        except OSError:
            return None
        try:
            if _try_lock(fd):
                _unlock(fd)
                return False
            return True
        finally:
            os.close(fd)

    def release(self, session_id: str) -> None:
        fd = self._held.pop(session_id, None)
        if fd is None:
            return
        _unlock(fd)
        os.close(fd)
        self.forget(session_id)

    def forget(self, session_id: str) -> None:
        """Borra el archivo de una sesión sin dueño (no toca la base)."""
        path = self._path(session_id)
        if path is not None and session_id not in self._held:
            try:
                path.unlink()
            except OSError:
                pass

    def release_all(self) -> None:
        for session_id in list(self._held):
            self.release(session_id)
