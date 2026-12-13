"""Validación tipada de argumentos de herramientas y armado del argv.

Todo valor que llega desde una intención (LLM, reglas o usuario) se valida aquí
contra el tipo declarado en el manifiesto antes de tocar un argv. Reglas comunes:
- Ningún valor puede contener NUL, saltos de línea ni caracteres de control.
- Ningún valor de tipo texto puede empezar con "-" (evita inyección de opciones
  en el script o en la utilidad que envuelve).
"""

from __future__ import annotations

import ipaddress
import os
import re
from collections.abc import Callable
from pathlib import Path

from miia.core.paths import is_excluded, is_within


class ArgumentError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


# Nombres de dispositivo de bloque aceptados (disco o partición). Lista cerrada a propósito.
_BLOCK_DEVICE_RE = re.compile(
    r"^/dev/("
    r"sd[a-z]{1,2}[0-9]{0,3}"
    r"|vd[a-z]{1,2}[0-9]{0,3}"
    r"|xvd[a-z]{1,2}[0-9]{0,3}"
    r"|hd[a-z][0-9]{0,3}"
    r"|nvme[0-9]{1,2}n[0-9]{1,2}(p[0-9]{1,3})?"
    r"|mmcblk[0-9]{1,2}(p[0-9]{1,3})?"
    r")$"
)
_HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")

# Prefijo mínimo para rangos a escanear: evita barridos masivos por error.
MIN_IPV4_PREFIX = 22
_RFC1918 = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def is_block_device(path: str) -> bool:
    """Nombre de disco o partición aceptado (lista cerrada; no mira si existe)."""
    return bool(_BLOCK_DEVICE_RE.match(path))


def scannable_network(net: ipaddress.IPv4Network) -> str | None:
    """None si la red se puede escanear; si no, el motivo."""
    # Lista blanca explícita: `is_private` de Python también incluye 0.0.0.0/8,
    # rangos reservados y de documentación.
    if not any(net.subnet_of(r) for r in _RFC1918):
        return "solo se permiten redes privadas (RFC1918)"
    if net.prefixlen < MIN_IPV4_PREFIX:
        return f"la red es demasiado grande (mínimo /{MIN_IPV4_PREFIX})"
    return None


def _check_text(name: str, value: str, errors: list[str]) -> bool:
    if _CONTROL_RE.search(value):
        errors.append(f"{name}: contiene caracteres de control")
        return False
    if value.startswith("-"):
        errors.append(f"{name}: no puede empezar con '-'")
        return False
    if len(value) > 4096:
        errors.append(f"{name}: demasiado largo")
        return False
    return True


def validate_value(param: dict, raw: object, *, block_device_exists: Callable[[str], bool],
                   excluded: tuple[str, ...], errors: list[str],
                   dir_exists: Callable[[str], bool] | None = None,
                   file_exists: Callable[[str], bool] | None = None) -> str | None:
    """Devuelve el valor normalizado como string (listo para argv) o None si es inválido."""
    name, ptype = param["name"], param["type"]

    if ptype == "boolean":
        if isinstance(raw, bool):
            return "true" if raw else "false"
        if isinstance(raw, str) and raw.lower() in ("true", "false"):
            return raw.lower()
        errors.append(f"{name}: se esperaba booleano")
        return None

    if ptype == "integer":
        if isinstance(raw, bool):
            errors.append(f"{name}: se esperaba entero")
            return None
        if isinstance(raw, str) and re.fullmatch(r"-?[0-9]{1,18}", raw):
            raw = int(raw)
        if not isinstance(raw, int):
            errors.append(f"{name}: se esperaba entero")
            return None
        if "minimum" in param and raw < param["minimum"]:
            errors.append(f"{name}: menor que {param['minimum']}")
            return None
        if "maximum" in param and raw > param["maximum"]:
            errors.append(f"{name}: mayor que {param['maximum']}")
            return None
        return str(raw)

    if not isinstance(raw, str):
        errors.append(f"{name}: se esperaba texto")
        return None
    if not _check_text(name, raw, errors):
        return None

    if ptype == "enum":
        if raw not in param.get("choices", []):
            errors.append(f"{name}: '{raw}' no es una opción válida {param.get('choices', [])}")
            return None
        return raw

    if ptype == "block_device":
        if not _BLOCK_DEVICE_RE.match(raw):
            errors.append(f"{name}: '{raw}' no es un dispositivo de bloque válido")
            return None
        if not block_device_exists(raw):
            errors.append(f"{name}: '{raw}' no existe en este sistema")
            return None
        return raw

    if ptype == "path":
        if not raw.startswith("/"):
            errors.append(f"{name}: la ruta debe ser absoluta")
            return None
        norm = os.path.normpath(raw).replace("\\", "/")
        if is_excluded(norm, excluded):
            errors.append(f"{name}: ruta excluida por la configuración de privacidad")
            return None
        roots = param.get("allowed_roots", [])
        if not roots:
            errors.append(f"{name}: el manifiesto no declara allowed_roots")
            return None
        # realpath resuelve symlinks: un enlace dentro de una raíz permitida que apunte
        # afuera se rechaza.
        real = Path(os.path.realpath(norm))
        if not any(is_within(real, Path(os.path.realpath(r))) for r in roots):
            errors.append(f"{name}: la ruta está fuera de las raíces permitidas {roots}")
            return None
        result = str(real).replace("\\", "/") if os.name == "nt" else str(real)
        # La sesión la verifica antes de ejecutar: una carpeta que no existe se vuelve a
        # preguntar con la lista, en vez de que la herramienta falle (2026-12-10).
        if param.get("path_kind") == "file":
            # Un archivo (ADR 0023: reglas, binarios, volcados): la lista ofrece las carpetas
            # montadas, y elegir una sola no alcanza.
            if file_exists is not None and not file_exists(result):
                if dir_exists is not None and dir_exists(result):
                    errors.append(f"{name}: {result} es una carpeta: escribí la ruta completa del archivo")
                else:
                    errors.append(f"{name}: no existe el archivo {result} (¿falta montar el disco?)")
                return None
            return result
        if dir_exists is not None and not dir_exists(result):
            errors.append(f"{name}: no existe la carpeta {result} (¿falta montar el disco?)")
            return None
        return result

    if ptype == "ipv4_cidr":
        try:
            net = ipaddress.ip_network(raw, strict=False)
        except ValueError:
            errors.append(f"{name}: '{raw}' no es una dirección o red IPv4 válida")
            return None
        if net.version != 4:
            errors.append(f"{name}: solo IPv4")
            return None
        problem = scannable_network(net)
        if problem:
            errors.append(f"{name}: {problem}")
            return None
        return str(net)

    if ptype == "ipv4_interface":
        # Una dirección de ESTE equipo con su máscara (p. ej. 192.168.1.50/24). A diferencia
        # de ipv4_cidr no se normaliza a la red: la IP del equipo importa.
        try:
            iface = ipaddress.ip_interface(raw)
        except ValueError:
            errors.append(f"{name}: '{raw}' no es una dirección IPv4 válida")
            return None
        if iface.version != 4:
            errors.append(f"{name}: solo IPv4")
            return None
        if not any(iface.ip in r for r in _RFC1918):
            errors.append(f"{name}: solo se permiten direcciones privadas (RFC1918)")
            return None
        if iface.network.prefixlen < 8:
            errors.append(f"{name}: máscara inválida")
            return None
        return str(iface)

    if ptype == "hostname":
        if not _HOSTNAME_RE.match(raw):
            errors.append(f"{name}: '{raw}' no es un nombre de host válido")
            return None
        if re.fullmatch(r"[0-9.]+", raw):
            # «1» pasaba por nombre y mtr lo tomaba como 0.0.0.1 (2026-12-13).
            try:
                ipaddress.IPv4Address(raw)
            except ValueError:
                errors.append(f"{name}: '{raw}' no es una dirección IP completa, p. ej. 8.8.8.8")
                return None
        return raw.lower()

    if ptype == "string":
        pattern = param.get("pattern")
        if not pattern:
            errors.append(f"{name}: el manifiesto no declara pattern para un parámetro string")
            return None
        if not re.fullmatch(pattern, raw):
            errors.append(f"{name}: no cumple el formato esperado")
            return None
        return raw

    errors.append(f"{name}: tipo desconocido {ptype}")
    return None


def condition_met(cond: dict[str, list[str]], values: dict[str, str]) -> bool:
    """Condición de `required_if` / `ask_if`: cada parámetro nombrado tiene uno de esos valores."""
    return all(values.get(k) in allowed for k, allowed in cond.items())


def validate_args(parameters: list[dict], raw_args: dict, *,
                  block_device_exists: Callable[[str], bool],
                  excluded: tuple[str, ...],
                  dir_exists: Callable[[str], bool] | None = None,
                  file_exists: Callable[[str], bool] | None = None) -> tuple[dict[str, str], list[str]]:
    """Valida un conjunto de argumentos contra los parámetros de una herramienta.

    Devuelve (valores_normalizados, parámetros_requeridos_faltantes).
    Lanza ArgumentError si hay argumentos inválidos o desconocidos.
    """
    errors: list[str] = []
    by_name = {p["name"]: p for p in parameters}
    for key in raw_args:
        if key not in by_name:
            errors.append(f"argumento desconocido: {key}")
    values: dict[str, str] = {}
    missing: list[str] = []
    for p in parameters:
        if p["name"] in raw_args:
            v = validate_value(p, raw_args[p["name"]], block_device_exists=block_device_exists,
                               excluded=excluded, errors=errors, dir_exists=dir_exists,
                               file_exists=file_exists)
            if v is not None:
                values[p["name"]] = v
        elif "default" in p:
            v = validate_value(p, p["default"], block_device_exists=block_device_exists,
                               excluded=excluded, errors=errors)
            if v is not None:
                values[p["name"]] = v
        elif p["required"]:
            missing.append(p["name"])
    # Obligatorios según otra elección (p. ej. la IP cuando mode=agregar). Se agregan al
    # final: primero se pregunta lo que decide si hacen falta.
    for p in parameters:
        cond = p.get("required_if")
        if cond and p["name"] not in values and p["name"] not in missing and condition_met(cond, values):
            missing.append(p["name"])
    if errors:
        raise ArgumentError(errors)
    return values, missing


def render_argv(template: list[str], values: dict[str, str]) -> list[str]:
    """Sustituye tokens `{param}` completos. Si un parámetro opcional no tiene valor,
    se elimina su token y también la bandera literal que lo precede (p. ej. `--device`)."""
    out: list[str] = []
    for token in template:
        if token.startswith("{") and token.endswith("}"):
            name = token[1:-1]
            if name in values:
                out.append(values[name])
            elif out and out[-1].startswith("-"):
                out.pop()
            continue
        out.append(token)
    return out
