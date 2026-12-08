"""Adaptadores Linux del MVP: tails, debian_live, casper, archiso, generic.

Orden de evaluación: del más específico al más general. Tails va primero porque
también usa live-boot (`boot=live`) y necesita restricciones propias.

Estado de verificación (ver docs/compatibility-matrix.md):
- Los tokens de cmdline de live-boot, casper y archiso son los documentados por cada
  proyecto. Los fixtures de tests/fixtures/roots/ son SINTÉTICOS: hay que reemplazarlos
  por capturas reales (`python -m miia --capture-fixture DIR`) en la Fase 4.
- La detección de Tails todavía no se probó en una Tails real: se usan varias señales y,
  ante la duda, se elige el modo restrictivo.
"""

from __future__ import annotations

from miia.adapters.base import Adapter, BootInfo, cmdline_has, cmdline_value
from miia.core.probe import Probe


class TailsAdapter(Adapter):
    name = "tails"
    restrictive = True

    def matches(self, info, probe, evidence):
        fields = " ".join(info.os_release.get(k, "") for k in ("ID", "NAME", "TAILS_PRODUCT_NAME")).lower()
        if "tails" in fields:
            evidence.append("os-release menciona Tails")
            return True
        if probe.exists("/etc/amnesia"):
            evidence.append("existe /etc/amnesia")
            return True
        return False

    def is_live(self, info, probe, evidence):
        evidence.append("Tails siempre arranca como sistema live")
        return True

    def persistence(self, info, probe, evidence):
        # La persistencia de Tails es propia (Persistent Storage), no la de Ventoy.
        if probe.exists("/live/persistence/TailsData_unlocked"):
            evidence.append("Persistent Storage de Tails desbloqueado")
            return True
        return None

    def limitations(self):
        return [
            "Tails: no se escribe en la unidad Ventoy sin confirmación; los informes quedan en RAM.",
            "Tails: el tráfico sale por Tor; las herramientas de red activas (R2) están denegadas.",
            "Tails: sin privilegios de administrador salvo que se haya definido la contraseña al iniciar.",
        ]


class DebianLiveAdapter(Adapter):
    """live-boot de Debian: Kali, Clonezilla, GParted Live y Debian Live."""
    name = "debian_live"

    def matches(self, info, probe, evidence):
        if cmdline_value(info, "boot") == "live":
            evidence.append("cmdline: boot=live")
            return True
        return False

    def is_live(self, info, probe, evidence):
        return True

    def persistence(self, info, probe, evidence):
        if cmdline_has(info, "persistence"):
            evidence.append("cmdline: persistence")
            return True
        evidence.append("cmdline sin 'persistence'")
        return False

    def limitations(self):
        return ["Sesión live: los cambios del sistema se pierden al reiniciar salvo que haya persistencia."]


class CasperAdapter(Adapter):
    """casper: Ubuntu y Linux Mint live."""
    name = "casper"

    def matches(self, info, probe, evidence):
        if cmdline_value(info, "boot") == "casper":
            evidence.append("cmdline: boot=casper")
            return True
        return False

    def is_live(self, info, probe, evidence):
        return True

    def persistence(self, info, probe, evidence):
        if cmdline_has(info, "persistent"):
            evidence.append("cmdline: persistent")
            return True
        evidence.append("cmdline sin 'persistent'")
        return False

    def limitations(self):
        return [
            "Sesión live: los cambios del sistema se pierden al reiniciar salvo que haya persistencia.",
            "Ubuntu/Mint live no incluyen smartmontools ni nmap (verificado en los manifiestos).",
        ]


class ArchisoAdapter(Adapter):
    name = "archiso"

    def matches(self, info, probe, evidence):
        for key in ("archisobasedir", "archisolabel", "archisosearchuuid"):
            if cmdline_has(info, key):
                evidence.append(f"cmdline: {key}")
                return True
        return False

    def is_live(self, info, probe, evidence):
        return True

    def persistence(self, info, probe, evidence):
        for key in ("cow_label", "cow_device"):
            if cmdline_has(info, key):
                evidence.append(f"cmdline: {key}")
                return True
        evidence.append("cmdline sin cow_label/cow_device")
        return False

    def limitations(self):
        return ["Arch live corre como root: MIIA pide confirmación igual antes de cada operación sensible."]


class GenericAdapter(Adapter):
    name = "generic"

    def is_live(self, info, probe, evidence):
        for token in ("rd.live.image", "boot=live", "boot=casper"):
            if token in info.cmdline:
                evidence.append(f"cmdline: {token}")
                return True
        return None  # no se sabe: no se adivina

    def limitations(self):
        return ["Entorno sin adaptador específico: solo se usan capacidades detectadas por sondeo."]


ADAPTERS: tuple[Adapter, ...] = (TailsAdapter(), DebianLiveAdapter(), CasperAdapter(), ArchisoAdapter())
FALLBACK = GenericAdapter()


def select_adapter(info: BootInfo, probe: Probe, evidence: list[str]) -> Adapter:
    for adapter in ADAPTERS:
        if adapter.matches(info, probe, evidence):
            return adapter
    evidence.append("ningún adaptador específico coincide: generic")
    return FALLBACK
