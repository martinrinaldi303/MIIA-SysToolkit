"""Vista legible de salidas JSON en la TUI.

Solo cambia lo que se muestra en pantalla: el informe y la memoria siguen guardando el
JSON completo (ya redactado donde corresponde). Los valores vienen de la salida de una
herramienta, así que son dato no confiable: se convierten a texto y la TUI los sanea.
"""

from __future__ import annotations

import json


def _net(parsed: dict) -> list[str]:
    for key in ("links", "addresses", "routes"):
        if not isinstance(parsed.get(key, []), list):
            raise ValueError(f"{key} no es una lista")  # forma inesperada: no se resume
    lines = []
    addrs = {a.get("ifname"): a.get("addr_info") or [] for a in parsed.get("addresses") or []
             if isinstance(a, dict)}
    for link in parsed.get("links") or []:
        if not isinstance(link, dict):
            continue
        name = str(link.get("ifname", "?"))
        state = str(link.get("operstate", "?"))
        flags = link.get("flags") or []
        if "LOOPBACK" in flags:
            kind = " (loopback)"
        elif "NO-CARRIER" in flags:
            kind = " (sin cable o sin señal)"
        else:
            kind = ""
        lines.append(f"{name}: {state}{kind}")
        for a in addrs.get(name, []):
            if isinstance(a, dict) and a.get("local"):
                fam = "IPv4" if a.get("family") == "inet" else "IPv6"
                lines.append(f"    {fam} {a['local']}/{a.get('prefixlen', '?')}")
        stats = link.get("stats64") or {}
        problems = []
        for way, label in (("rx", "recepción"), ("tx", "envío")):
            s = stats.get(way) or {}
            for key, word in (("errors", "errores"), ("dropped", "descartados")):
                if s.get(key):
                    problems.append(f"{label}: {s[key]} {word}")
        if problems:
            lines.append("    " + "; ".join(problems))
    defaults = [r for r in parsed.get("routes") or [] if isinstance(r, dict) and r.get("dst") == "default"]
    if defaults:
        for r in defaults:
            lines.append(f"ruta por defecto: vía {r.get('gateway', '?')} por {r.get('dev', '?')}")
    else:
        lines.append("sin ruta por defecto: este equipo no tiene salida a otras redes")
    return lines


def _disks(parsed: dict) -> list[str]:
    devices = parsed.get("blockdevices")
    if not isinstance(devices, list):
        raise ValueError("blockdevices no es una lista")
    lines = []

    def walk(dev: dict, depth: int) -> None:
        # Las columnas cambian con la versión de lsblk: mountpoints (lista) o mountpoint.
        mounts = dev.get("mountpoints") or [dev.get("mountpoint")]
        parts = [str(dev.get("size") or "?")]
        if depth == 0:
            parts += [str(dev[k]).strip() for k in ("tran", "model") if dev.get(k)]
        if dev.get("fstype"):
            parts.append(str(dev["fstype"]) + (f" «{dev['label']}»" if dev.get("label") else ""))
        where = ", ".join(str(m) for m in mounts if m)
        if where:
            parts.append(f"montado en {where}")
        if dev.get("ro") in (True, "1", 1):
            parts.append("solo lectura")
        lines.append("    " * depth + f"{dev.get('path') or dev.get('name') or '?'}  " + " · ".join(parts))
        for child in dev.get("children") or []:
            if depth < 6:
                walk(child, depth + 1)

    for device in devices:
        walk(device, 0)
    return lines or ["no se encontraron discos"]


PRESENTERS = {"storage.block_devices": _disks, "network.interface_diagnostic": _net}


def present(tool_id: str, parsed) -> list[str]:
    """Líneas para la pantalla; si no hay vista propia, el JSON con sangría."""
    view = PRESENTERS.get(tool_id)
    if view is not None and isinstance(parsed, dict):
        try:
            return view(parsed)
        except (AttributeError, TypeError, ValueError):
            pass  # salida inesperada: se muestra el JSON tal cual
    return json.dumps(parsed, indent=2, ensure_ascii=False).splitlines()
