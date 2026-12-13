"""Adaptadores Linux: tails, debian_live, casper, archiso, dracut_live, puppy, generic.

Orden de evaluación: del más específico al más general. Tails va primero porque
también usa live-boot (`boot=live`) y necesita restricciones propias.

Estado de verificación (ver docs/compatibility-matrix.md):
- Los tokens de cmdline de live-boot, casper y archiso son los documentados por cada
  proyecto. En tests/fixtures/roots/ hay capturas reales (`*_real`, hechas con
  `--capture-fixture`) y algunas sintéticas; el README dice cuál es cuál.
- Tails se probó en la 7.11 (VM, vía Ventoy, 2026-12-11): se usan varias señales y, ante
  la duda, se elige el modo restrictivo.
"""

from __future__ import annotations

from miia.adapters.base import RAM_FS, Adapter, BootInfo, cmdline_has, cmdline_value, fstype_at, mount_options, persistent_root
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
        if persistent_root(probe, evidence):
            return True
        if cmdline_has(info, "persistence"):
            evidence.append("cmdline: persistence")
            return True
        evidence.append("cmdline sin 'persistence'")
        return False

    def limitations(self):
        return ["Sesión live: los cambios del sistema se pierden al reiniciar salvo que haya persistencia."]


class CasperAdapter(Adapter):
    """casper: Ubuntu y Linux Mint live.

    Mint 22.3 pasa `boot=casper`; Ubuntu 26.10 no (cmdline `BOOT_IMAGE=/casper/vmlinuz ---
    quiet splash`, VM vía Ventoy 1.1.19, 2026-12-11), porque su initramfs ya es el de casper.
    En los dos, casper monta la squashfs en `/rofs` y arma la raíz overlay encima.
    """
    name = "casper"

    def matches(self, info, probe, evidence):
        if cmdline_value(info, "boot") == "casper":
            evidence.append("cmdline: boot=casper")
            return True
        if mount_options(probe, "/rofs", "squashfs") is not None:
            evidence.append("squashfs montada en /rofs (casper)")
            return True
        image = cmdline_value(info, "BOOT_IMAGE") or ""
        if image.startswith("/casper/"):
            evidence.append(f"cmdline: BOOT_IMAGE={image}")
            return True
        return False

    def is_live(self, info, probe, evidence):
        return True

    def persistence(self, info, probe, evidence):
        if persistent_root(probe, evidence):
            return True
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
        if persistent_root(probe, evidence):
            return True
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


def pupstate(probe: Probe) -> dict[str, str]:
    """Variables de /etc/rc.d/PUPSTATE, que escribe el init del initrd de Puppy (woof-CE)."""
    values = {}
    for line in (probe.read_text("/etc/rc.d/PUPSTATE") or "").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key.isidentifier():
            values[key] = value.strip().strip("'\"")
    return values


class PuppyAdapter(Adapter):
    """Puppy Linux armado con woof-CE (TrixiePup y otros).

    El modo de arranque está en PUPMODE (`/etc/rc.d/PUPSTATE`). Según el init y
    `rc.shutdown` de woof-CE: 2 es una instalación completa en disco (sin /initrd); 5 es
    el primer arranque, todo en RAM y sin archivo de guardado (al apagar, Puppy ofrece
    crearlo); 12 usa el archivo de guardado como capa de escritura; 13 deja tmpfs arriba y
    guarda en el archivo al apagar; 66 guarda en un archivo comprimido y 77 en carpetas de
    un CD/DVD multisesión. Verificado PUPMODE=5 en TrixiePup64 2606 vía Ventoy (2026-12-11).
    """
    name = "puppy"
    SAVED = {"12": "el archivo de guardado es la capa de escritura",
             "13": "capa de escritura en RAM; se guarda en el archivo al apagar",
             "66": "se guarda en un archivo comprimido al apagar",
             "77": "se guarda en carpetas del CD/DVD multisesión"}

    def matches(self, info, probe, evidence):
        mode = pupstate(probe).get("PUPMODE")
        if mode:
            evidence.append(f"/etc/rc.d/PUPSTATE: PUPMODE={mode}")
            return True
        if info.os_release.get("NAME", "").lower().startswith("puppy"):
            evidence.append("os-release: NAME=Puppy")
            return True
        return False

    def is_live(self, info, probe, evidence):
        mode = pupstate(probe).get("PUPMODE")
        if mode == "2":
            evidence.append("PUPMODE=2: instalación completa en disco")
            return False
        if mode == "5" or mode in self.SAVED:
            return True
        return None

    def persistence(self, info, probe, evidence):
        mode = pupstate(probe).get("PUPMODE")
        if mode == "5":
            evidence.append("PUPMODE=5: sin archivo de guardado, todo en RAM")
            return False
        if mode in self.SAVED:
            evidence.append(f"PUPMODE={mode}: {self.SAVED[mode]}")
            return True
        return None

    def limitations(self):
        return [
            "Puppy corre como root: MIIA pide confirmación igual antes de cada operación sensible.",
            "Puppy: `ip` es el de BusyBox, y no trae ss, smartctl, nmap, tcpdump ni la configuración "
            "regional C.UTF-8 (TrixiePup64 2606); los programas portables de la unidad cubren parte.",
            "Puppy: no se ofrece instalar entornos gráficos (trae el suyo y su propio gestor de paquetes).",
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
                                 DracutLiveAdapter(), PuppyAdapter())
FALLBACK = GenericAdapter()


def select_adapter(info: BootInfo, probe: Probe, evidence: list[str]) -> Adapter:
    for adapter in ADAPTERS:
        if adapter.matches(info, probe, evidence):
            return adapter
    evidence.append("ningún adaptador específico coincide: generic")
    return FALLBACK
