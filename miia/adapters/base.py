"""Contrato de adaptador (ADR 0007).

Un adaptador NO decide qué herramientas hay (eso se sondea): solo aporta heurísticas
que no se pueden generalizar, como cómo se reconoce la familia de arranque, cómo se
detectan el modo live y la persistencia, y las limitaciones documentadas.

Cada método recibe `evidence` y le agrega el motivo de cada conclusión, para que el
informe explique por qué se detectó lo que se detectó.
"""

from __future__ import annotations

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


def cmdline_value(info: BootInfo, key: str) -> str | None:
    for t in info.cmdline:
        if t.startswith(key + "="):
            return t.split("=", 1)[1]
    return None
