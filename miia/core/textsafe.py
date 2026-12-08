"""Tratamiento de texto NO confiable (salida de herramientas, logs, archivos).

La salida de una herramienta puede contener secuencias de escape ANSI u otros
caracteres de control capaces de alterar la terminal (borrar líneas, falsear un
prompt de confirmación) o de romper el Markdown del informe. Antes de mostrarla o
guardarla en un informe legible, se neutraliza.
"""

from __future__ import annotations

import re

_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-_]")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_MAC_RE = re.compile(r"\b[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}\b")

# Claves cuyos valores identifican un equipo o disco concreto.
SENSITIVE_KEYS = frozenset({"serial", "serial_number", "wwn", "permaddr", "product_serial",
                            "board_serial", "uuid", "logical_unit_id"})
REDACTED = "[redactado]"


def sanitize_text(text: str) -> str:
    """Quita secuencias ANSI y caracteres de control; conserva saltos de línea y tabs."""
    text = text.replace("\r\n", "\n")
    return _CONTROL_RE.sub("", _ANSI_RE.sub("", text))


def redact_text(text: str) -> str:
    return _MAC_RE.sub("xx:xx:xx:xx:xx:xx", text)


def redact(value):
    """Redacta MAC y claves sensibles en estructuras JSON. Devuelve una copia."""
    if isinstance(value, dict):
        return {k: (REDACTED if k.lower() in SENSITIVE_KEYS else redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def markdown_fence(text: str) -> str:
    """Bloque de código cuya cerca no puede cerrarse desde el contenido."""
    longest = max((len(m.group(0)) for m in re.finditer(r"~+", text)), default=0)
    fence = "~" * max(3, longest + 1)
    return f"{fence}\n{text}\n{fence}"
