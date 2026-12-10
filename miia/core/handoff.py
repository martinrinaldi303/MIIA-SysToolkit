"""Comandos que corren después de cerrar MIIA: abrir el escritorio recién instalado
(ADR 0019) y /apagar o /reiniciar el equipo.

Después de instalar un escritorio en el live (`system.desktop_install`), no aparece solo:
- Sin pantalla de inicio (Arch live: root en la consola) hay que correr `startx`.
- Con pantalla de inicio (Kali: lightdm) hay que reiniciarla para que entre al escritorio
  nuevo, que la herramienta dejó como sesión por defecto.

Las dos cosas se quedan con la terminal donde corre MIIA (o la cierran), así que no pueden
ser una herramienta: MIIA termina como siempre (informe, IA, base de datos) y recién ahí
reemplaza su proceso por uno de estos comandos FIJOS, con `os.execve`. Nada sale de la
salida de la herramienta ni del modelo: el escritorio es el valor del enum que MIIA ya
validó (y que puso en el argv), y el resto se lee del sistema con `Probe`.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from miia.core.probe import SAFE_PATH, Probe

TOOL_ID = "system.desktop_install"
NAMES = {"xfce": "XFCE", "kde": "KDE Plasma", "gnome": "GNOME", "mate": "MATE", "lxqt": "LXQt"}
# Lo que arranca cada escritorio con startx (los que la herramienta instala en Arch sin
# pantalla de inicio; KDE y GNOME no corren como root).
SESSION_BINARIES = {"xfce": "startxfce4", "mate": "mate-session", "lxqt": "startlxqt"}
# Archivo con el que la herramienta deja el escritorio nuevo como sesión por defecto. Si no
# está (gdm u otra pantalla de inicio), reiniciarla volvería al escritorio de antes.
DM_DEFAULT_SESSION = {
    "lightdm": "/etc/lightdm/lightdm.conf.d/90-miia-escritorio.conf",
    "sddm": "/etc/sddm.conf.d/90-miia-escritorio.conf",
}
DM_LINK = "/etc/systemd/system/display-manager.service"


@dataclass(frozen=True)
class Handoff:
    argv: list[str]
    description: str
    warning: str | None = None


def _argv_value(argv: list[str], flag: str) -> str | None:
    for i, token in enumerate(argv[:-1]):
        if token == flag:
            return argv[i + 1]
    return None


def installed_desktop(entry: dict | None) -> str | None:
    """El escritorio que la última operación instaló en el live, o None."""
    for res in (entry or {}).get("results", []):
        if res["tool_id"] != TOOL_ID or res["status"] != "ok":
            continue
        argv = res["argv"]
        if _argv_value(argv, "--target") == "live" and _argv_value(argv, "--action") == "instalar":
            desktop = _argv_value(argv, "--desktop")
            if desktop in NAMES:
                return desktop
    return None


def plan_desktop(desktop: str, probe: Probe, env: Mapping[str, str], *, uid: int,
                 sudo: str | None) -> Handoff | None:
    """El comando para que aparezca el escritorio, o None si hay que hacerlo a mano."""
    name = NAMES[desktop]
    graphical = bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
    systemctl = probe.which("systemctl")
    link = probe.readlink(DM_LINK)
    if link:
        dm = link.rsplit("/", 1)[-1].removesuffix(".service")
        conf = DM_DEFAULT_SESSION.get(dm)
        if not (systemctl and conf and probe.exists(conf)):
            return None
        argv = [systemctl, "restart", "display-manager.service"]
        if uid != 0:
            if not sudo:
                return None
            argv = [sudo, *argv]  # si sudo pide contraseña, la pide en esta terminal
        warning = ("Se cierra la sesión gráfica actual con todas sus ventanas, también esta terminal: "
                   "guardá lo que tengas abierto.") if graphical else None
        return Handoff(argv, f"reiniciar la pantalla de inicio ({dm}) para entrar a {name}", warning)
    if graphical:
        return None  # ya hay un escritorio sin pantalla de inicio conocida: a mano
    startx = probe.which("startx")
    binary = SESSION_BINARIES.get(desktop)
    session = probe.which(binary) if binary else None
    if startx and session:
        return Handoff([startx, session], f"abrir {name} en esta pantalla (startx)")
    return None


POWER = {"apagar": ("poweroff", "apagar el equipo"), "reiniciar": ("reboot", "reiniciar el equipo")}


def plan_power(action: str, probe: Probe, env: Mapping[str, str], *, uid: int,
               sudo: str | None) -> Handoff | None:
    """/apagar y /reiniciar: `systemctl poweroff|reboot` (o el comando suelto), con sudo
    si MIIA no corre como root."""
    verb, description = POWER[action]
    systemctl = probe.which("systemctl")
    plain = probe.which(verb)
    argv = [systemctl, verb] if systemctl else ([plain] if plain else None)
    if argv is None:
        return None
    if uid != 0:
        if not sudo:
            return None
        argv = [sudo, *argv]
    graphical = bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
    warning = "Se cierran todas las ventanas y programas abiertos." if graphical else None
    return Handoff(argv, description, warning)


def launch(handoff: Handoff, warn: Callable[[str], None],
           execve: Callable[[str, list[str], dict], None] = os.execve) -> int:
    """Reemplaza el proceso de MIIA por el comando. Solo vuelve si falla."""
    env = {k: v for k, v in os.environ.items() if k != "MIIA_BUNDLE"}
    env["PATH"] = SAFE_PATH
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        execve(handoff.argv[0], handoff.argv, env)
    except OSError as exc:
        warn(f"no se pudo ejecutar {' '.join(handoff.argv)}: {exc}")
        return 1
    return 0
