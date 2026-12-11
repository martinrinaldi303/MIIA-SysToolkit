"""Contrato de adaptador (ADR 0007).

Un adaptador NO decide qué herramientas hay (eso se sondea): solo aporta heurísticas
que no se pueden generalizar, como cómo se reconoce la familia de arranque, cómo se
detectan el modo live y la persistencia, y las limitaciones documentadas.

Cada método recibe `evidence` y le agrega el motivo de cada conclusión, para que el
informe explique por qué se detectó lo que se detectó.
"""

from __future__ import annotations

import posixpath

from dataclasses import dataclass

from miia.core.probe import Probe


@dataclass(frozen=True)
class BootInfo:
    os_release: dict[str, str]
    cmdline: list[str]


class Adapter:
    name = "generic"
    # Si True, el núcleo no escribe en la unidad sin confirmación y deniega R2 (Tails).
    restrictive = False

    def matches(self, info: BootInfo, probe: Probe, evidence: list[str]) -> bool:
        return True

    def is_live(self, info: BootInfo, probe: Probe, evidence: list[str]) -> bool | None:
        return None

    def persistence(self, info: BootInfo, probe: Probe, evidence: list[str]) -> bool | None:
        return None

    def limitations(self) -> list[str]:
        return []


def cmdline_has(info: BootInfo, token: str) -> bool:
    """Coincidencia exacta de token o de clave en `clave=valor`."""
    return any(t == token or t.startswith(token + "=") for t in info.cmdline)


def mount_options(probe: Probe, mount_point: str, fstype: str | None = None) -> dict[str, str] | None:
    """Opciones del último montaje en `mount_point` según /proc/mounts (el que está encima)."""
    found = None
    for line in (probe.read_text("/proc/mounts") or "").splitlines():
        fields = line.split()
        if len(fields) < 4 or fields[1] != mount_point or (fstype and fields[2] != fstype):
            continue
        found = {}
        for opt in fields[3].split(","):
            key, _, value = opt.partition("=")
            found[key] = value
    return found


RAM_FS = frozenset({"tmpfs", "ramfs"})


def fstype_at(probe: Probe, path: str) -> str | None:
    """Tipo del sistema de archivos que contiene `path`, según /proc/mounts.

    Gana el punto de montaje más largo que cubre la ruta; entre montajes apilados en el
    mismo punto, el último (el que está encima). No sigue enlaces: `path` se toma como texto.
    """
    path = posixpath.normpath(path)
    best, fstype = -1, None
    for line in (probe.read_text("/proc/mounts") or "").splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        mp = fields[1].replace("\\040", " ")
        if path == mp or path.startswith(mp.rstrip("/") + "/"):
            if len(mp) >= best:
                best, fstype = len(mp), fields[2]
    return fstype


def cmdline_value(info: BootInfo, key: str) -> str | None:
    for t in info.cmdline:
        if t.startswith(key + "="):
            return t.split("=", 1)[1]
    return None
