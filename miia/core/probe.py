"""Acceso de solo lectura al sistema, con raíz configurable para tests.

Toda lectura de /etc, /proc, /sys y /dev de la detección pasa por aquí, así los
adaptadores se prueban con fixtures (`tests/fixtures/roots/<caso>/`) desde cualquier SO.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# PATH fijo y conocido para sondear binarios: no se confía en el PATH heredado.
SAFE_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


class Probe:
    def __init__(self, root: str | os.PathLike[str] = "/", *, path: str | None = None,
                 uid: int | None = None, allow_commands: bool = True):
        self.root = Path(root)
        self.path = path if path is not None else SAFE_PATH
        self._uid = uid
        self.allow_commands = allow_commands

    def _p(self, rel: str) -> Path:
        return self.root / rel.lstrip("/")

    def read_text(self, rel: str, limit: int = 1_048_576) -> str | None:
        try:
            with open(self._p(rel), encoding="utf-8", errors="replace") as fh:
                return fh.read(limit)
        except OSError:
            return None

    def exists(self, rel: str) -> bool:
        return self._p(rel).exists()

    def is_dir(self, rel: str) -> bool:
        return self._p(rel).is_dir()

    def is_file(self, rel: str) -> bool:
        return self._p(rel).is_file()

    def listdir(self, rel: str) -> list[str]:
        try:
            return sorted(os.listdir(self._p(rel)))
        except OSError:
            return []

    def entries(self, rel: str) -> list[tuple[str, bool, int]]:
        """(nombre, es carpeta, tamaño) de lo que hay en una carpeta; lo que no se puede leer se omite."""
        out = []
        try:
            with os.scandir(self._p(rel)) as it:
                for entry in it:
                    try:
                        is_dir = entry.is_dir()
                        if is_dir or entry.is_file():
                            out.append((entry.name, is_dir, 0 if is_dir else entry.stat().st_size))
                    except OSError:
                        continue
        except OSError:
            return out
        return out

    def readlink(self, rel: str) -> str | None:
        try:
            return os.readlink(self._p(rel))
        except OSError:
            return None

    def which(self, name: str) -> str | None:
        return shutil.which(name, path=self.path)

    @property
    def uid(self) -> int:
        if self._uid is not None:
            return self._uid
        return os.getuid() if hasattr(os, "getuid") else -1

    def run(self, argv: list[str], timeout: float = 3.0) -> int | None:
        """Ejecuta un comando de sondeo FIJO (nunca con datos externos). Devuelve el exit code."""
        if not self.allow_commands:
            return None
        try:
            return subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=timeout, check=False,
                                  env={"PATH": self.path, "LC_ALL": "C"}).returncode
        except (OSError, subprocess.TimeoutExpired):
            return None
