"""Lo que el usuario puede escribir en inglés (ADR 0031): comandos, pedidos y opciones.

Se entiende siempre, con cualquier idioma elegido: el idioma solo cambia lo que MIIA muestra. Acá no
hay traducciones de mensajes; esas están en `en/*.txt`.
"""

from __future__ import annotations

# Comando en inglés → el de MIIA.
COMMANDS = {
    "/help": "/ayuda", "/tools": "/herramientas", "/tasks": "/intenciones", "/expert": "/experto",
    "/environment": "/entorno", "/env": "/entorno", "/history": "/historial", "/persistence": "/persistencia",
    "/memory": "/memoria", "/ai": "/ia", "/explain": "/explicar", "/report": "/informe",
    "/language": "/idioma", "/lang": "/idioma", "/shutdown": "/apagar", "/poweroff": "/apagar",
    "/restart": "/reiniciar", "/reboot": "/reiniciar",
}
SUBCOMMANDS = {
    "/ia": {"start": "iniciar", "stop": "detener", "status": "estado", "help": "ayuda"},
    "/memoria": {"show": "ver", "search": "buscar", "confirm": "confirmar", "reject": "rechazar",
                 "correct": "corregir", "solution": "solucion", "worked": "funciono", "failed": "nofunciono",
                 "knowledge": "conocimiento", "read": "leer", "note": "nota", "import": "importar",
                 "delete": "olvidar", "forget": "olvidar", "recent": "lista", "delete-session": "borrar-sesion", "help": "ayuda"},
}


def canonical(line: str) -> str:
    """«/ai start» → «/ia iniciar». Lo que no es un comando queda igual."""
    if not line.startswith("/"):
        return line
    name, _, rest = line.partition(" ")
    name = COMMANDS.get(name.lower(), name)
    sub, space, more = rest.strip().partition(" ")
    sub = SUBCOMMANDS.get(name.lower(), {}).get(sub.lower(), sub)
    return f"{name} {sub}{space}{more}".rstrip()


# Opción de una herramienta → su nombre en inglés. La herramienta recibe siempre la de la izquierda.
CHOICES = {
    "rapida": "quick", "completa": "full", "lectura": "read", "escritura": "write", "agregar": "add",
    "quitar": "remove", "descubrir": "discover", "puertos": "ports", "cliente": "client", "servidor": "server",
    "todo": "all", "libre": "free", "instalar": "install", "descargar": "download", "disco": "disk",
}


def choice(answer: str, choices: list[str]) -> str:
    """«quick» → «rapida», si esa es una de las opciones."""
    word = answer.strip().lower()
    return next((c for c in choices if CHOICES.get(c) == word), answer)


# Palabras clave en inglés de cada tarea, además de las de tools/intents.json.
KEYWORDS = {
    "system.hardware_report": ["system information", "computer info*", "machine info*", "specs", "specifications",
                               "what computer", "system report"],
    "system.performance": ["running slow", "memory usage", "computer slow", "slowly", "ram usage", "cpu usage",
                           "processes", "system load"],
    "hardware.temperature": ["cpu temperature", "computer hot", "hot", "overheating", "heat", "fan", "sensors"],
    "hardware.devices": ["connected devices", "pci devices", "usb devices", "peripherals", "graphics card", "list devices"],
    "storage.overview": ["list disks", "show disks", "disk", "drives", "storage overview", "partition"],
    "storage.health_check": ["check disk", "disk failing", "drive failing", "drive health", "check drive", "disk status",
                             "disk dying", "hard drive"],
    "storage.disk_usage": ["how much disk space", "disk space", "check disk space", "space left", "free disk space", "how much space"],
    "network.interface_diagnostic": ["no internet", "internet not working", "no connection", "network problem*",
                                     "network not working", "network interface*", "ip address", "no network"],
    "network.dns_check": ["dns servers", "dns configuration", "name resolution", "check dns"],
    "security.firewall_status": ["firewall status", "firewall rules", "check firewall"],
    "security.exposed_services": ["listening ports", "exposed services", "which ports", "list ports"],
    "administration.failed_services": ["service* fail*", "system errors", "system log*", "errors"],
    "network.switch_port": ["switch port", "connected switch", "patch panel"],
    "network.switch_console": ["console cable", "configure switch", "configure router", "serial port"],
    "network.latency": ["packets lost", "connection drops", "keeps dropping", "intermittent", "ping router"],
    "network.wifi_survey": ["scan wifi", "wireless networks", "visible networks", "wifi signal", "wifi channel",
                            "wifi coverage"],
    "network.lan_scan": ["scan lan", "connected machines", "who connected network", "computers network",
                         "devices network", "network scan"],
    "forensics.evidence_hash": ["chain custody", "disk hash", "hash disk", "fingerprint disk"],
    "forensics.evidence_image": ["forensic copy", "image disk", "copy disk image", "acquire disk", "clone evidence"],
    "forensics.linux_triage": ["forensic linux", "analyze linux", "hacked", "compromised", "installed linux",
                               "linux forensics"],
    "forensics.windows_triage": ["forensic windows", "analyze windows", "windows hacked", "windows compromised",
                                 "windows virus", "windows forensics"],
    "forensics.timeline": ["file activity", "when modified", "filesystem timeline"],
    "recovery.deleted_files": ["recover deleted", "deleted files", "deleted photos", "recover photos", "recover", "restore deleted"],
    "recovery.backup": ["make backup", "copy documents", "save data", "save files", "back up files", "back up data"],
    "recovery.boot_repair": ["does not boot", "doesn t boot", "won t boot", "repair boot", "fix boot", "repair grub",
                             "fix grub", "not booting"],
    "hardware.battery": ["battery health", "battery status", "battery life", "charger", "how battery"],
    "storage.fs_check": ["check file system", "verify filesystem", "verify file system"],
    "storage.fs_repair": ["repair disk", "fix disk", "repair partition", "fix partition", "repair file system",
                          "fix filesystem", "fix file system", "won t mount", "does not mount", "corrupted"],
    "storage.space_report": ["what using space", "taking space", "taking up space", "large files", "big files", "largest files",
                             "disk full", "out space", "free up disk space"],
    "network.ip_config": ["change ip", "configure ip", "assign ip", "fixed ip", "request dhcp", "renew dhcp"],
    "system.desktop_install": ["install xfce", "install gnome", "install plasma", "graphical desktop", "graphical environment",
                               "graphical interface", "download desktop", "install desktop environment"],
    "storage.mount": ["mount drive", "mount usb", "mount windows", "open partition"],
    "storage.unmount": ["unmount drive", "eject disk", "eject drive", "eject usb"],
    "storage.surface_scan": ["surface scan disk", "damaged sectors", "unreadable sectors", "scan disk sectors"],
    "network.wifi_problem": ["wifi problem*", "wifi broken", "wifi doesn t work", "wifi does not work", "no wireless",
                             "wifi card", "fix wifi", "wifi blocked", "wifi disabled"],
    "system.health_check": ["check everything", "check computer", "check pc", "check machine", "computer check", "check my computer",
                            "general checkup", "health check", "diagnose computer", "what s wrong computer"],
    "recovery.rescue_image": ["damaged disk", "dying disk", "rescue drive", "failing drive image", "clone damaged disk",
                              "clone failing disk"],
    "forensics.ewf_image": ["encase image", "create e01"],
    "forensics.ewf_verify": ["verify forensic image", "verify evidence image"],
    "storage.nvme_health": ["nvme status", "ssd health", "ssd life", "nvme wear", "check nvme"],
    "hardware.inventory": ["hardware list", "memory slots", "installed memory", "installed ram", "full inventory", "inventory"],
    "network.route_trace": ["network path", "network route", "trace path"],
    "network.throughput": ["measure speed", "speed between", "network bandwidth"],
    "network.link_settings": ["cable speed", "wired link", "ethernet link", "negotiated speed", "network cable"],
    "network.packet_capture": ["capture packets", "network capture", "record traffic"],
    "security.yara_scan": ["scan malware", "find malware", "search malware", "scan virus*", "check virus*"],
    "forensics.binary_info": ["analyze executable", "suspicious executable", "suspicious program", "inspect binary"],
    "forensics.firmware_scan": ["analyze firmware", "inspect firmware"],
    "forensics.memory_info": ["analyze memory dump", "memory analysis", "analyze ram dump"],
    "forensics.core_backtrace": ["program crashed", "why program crash*", "stack trace"],
}
