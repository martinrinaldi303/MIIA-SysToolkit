"""Adaptadores Linux: tails, debian_live, casper, archiso, dracut_live, generic.

Orden de evaluación: del más específico al más general. Tails va primero porque
también usa live-boot (`boot=live`) y necesita restricciones propias.

Estado de verificación (ver docs/compatibility-matrix.md):
- Los tokens de cmdline de live-boot, casper y archiso son los documentados por cada
  proyecto. Los fixtures de tests/fixtures/roots/ son SINTÉTICOS: hay que reemplazarlos
  por capturas reales (`python -m miia --capture-fixture DIR`) en la Fase 5.
- La detección de Tails todavía no se probó en una Tails real: se usan varias señales y,
  ante la duda, se elige el modo restrictivo.
"""

from __future__ import annotations

from miia.adapters.base import RAM_FS, Adapter, BootInfo, cmdline_has, cmdline_value, fstype_at, mount_options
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


class DracutLiveAdapter(Adapter):
    """dmsquash-live de dracut: Fedora live (y otros live armados con dracut).

    Según `dracut.cmdline(7)`: la imagen es live con `root=live:…` o `rd.live.image`.
    La persistencia se pide con `rd.overlay=` (antes `rd.live.overlay=`); sin eso, o si
    el archivo no aparece, la capa de escritura es temporal, en RAM. Con OverlayFS, una
    capa persistente es un directorio del dispositivo enlazado en `/run/overlayfs`; una
    temporal es una carpeta en `/run` (tmpfs). Verificado en Fedora 44 Workstation Live
    (VirtualBox, 2026-12-09): raíz `overlay` con `upperdir=/run/overlayfs`, sin enlace.
    Fedora 45 (dracut 111, vía Ventoy, 2026-12-11) crea el enlace también en RAM:
    `/run/overlayfs` -> `/run/initramfs/overlay/overlayfs`, dentro del tmpfs de `/run`. Por eso
    el enlace solo cuenta como persistencia si su destino no está en tmpfs.
    """
    name = "dracut_live"

    def matches(self, info, probe, evidence):
        root = cmdline_value(info, "root") or ""
        if root.startswith("live:"):
            evidence.append(f"cmdline: root={root}")
            return True
        if cmdline_has(info, "rd.live.image"):
            evidence.append("cmdline: rd.live.image")
            return True
        return False

    def is_live(self, info, probe, evidence):
        return True

    def persistence(self, info, probe, evidence):
        requested = cmdline_value(info, "rd.overlay") or cmdline_value(info, "rd.live.overlay")
        if requested == "none":
            evidence.append("cmdline: rd.overlay=none")
            return False
        if cmdline_has(info, "rd.overlay.readonly") or cmdline_has(info, "rd.live.overlay.readonly"):
            evidence.append("cmdline: overlay persistente en solo lectura; los cambios de la sesión no se guardan")
            return False
        link = probe.readlink("/run/overlayfs")
        if link:
            target = link if link.startswith("/") else "/run/" + link
            fstype = fstype_at(probe, target)
            if fstype is None:
                evidence.append(f"/run/overlayfs enlaza a {link}, pero no se pudo saber en qué sistema de archivos está")
                return None
            if fstype in RAM_FS:
                if requested:
                    evidence.append(f"cmdline pide rd.overlay={requested}, pero /run/overlayfs enlaza a {link}, en {fstype} (RAM)")
                else:
                    evidence.append(f"/run/overlayfs enlaza a {link}, en {fstype} (RAM): sin persistencia")
                return False
            evidence.append(f"/run/overlayfs enlaza a {link}, en {fstype}: capa de escritura persistente")
            return True
        root = mount_options(probe, "/", "overlay")
        if root is not None and root.get("upperdir") == "/run/overlayfs":
            if requested:
                evidence.append(f"cmdline pide rd.overlay={requested}, pero la capa de escritura quedó en /run (RAM)")
            else:
                evidence.append("raíz overlay con la capa de escritura en /run/overlayfs (RAM), sin rd.overlay")
            return False
        if requested:
            evidence.append(f"cmdline: rd.overlay={requested}; no se pudo confirmar si quedó activa")
        return None

    def limitations(self):
        return [
            "Sesión live: los cambios del sistema se pierden al reiniciar salvo que haya persistencia.",
            "Fedora live: sudo sin contraseña depende de la versión y de que el live haya terminado de "
            "arrancar (Fedora 44 la pedía; Fedora 45 no, salvo en el primer minuto). Si la pide, los pasos "
            "con privilegios terminan en insufficient_privilege.",
            "Fedora 44 live no incluye lshw, lm-sensors ni nmap (verificado en VM, 2026-12-09); lshw lo trae la unidad.",
        ]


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


ADAPTERS: tuple[Adapter, ...] = (TailsAdapter(), DebianLiveAdapter(), CasperAdapter(), ArchisoAdapter(),
                                 DracutLiveAdapter())
FALLBACK = GenericAdapter()


def select_adapter(info: BootInfo, probe: Probe, evidence: list[str]) -> Adapter:
    for adapter in ADAPTERS:
        if adapter.matches(info, probe, evidence):
            return adapter
    evidence.append("ningún adaptador específico coincide: generic")
    return FALLBACK
