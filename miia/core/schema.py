"""Validador mínimo de JSON Schema (subconjunto de draft 2020-12), solo stdlib.

Motivo (ADR 0001): las ISO live no tienen pip, así que no se puede usar `jsonschema`.
Se implementa solo el subconjunto que usan los contratos de `schemas/`. Cualquier
palabra clave de validación desconocida es un error, para que un schema nunca
parezca más estricto de lo que realmente se aplica.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Palabras clave que solo anotan o documentan y no validan.
_ANNOTATIONS = frozenset({"$schema", "$id", "title", "description", "default", "examples"})
_SUPPORTED = frozenset({
    "type", "const", "enum", "pattern", "minLength", "maxLength", "minimum", "maximum",
    "required", "properties", "additionalProperties", "items", "minItems", "maxItems",
})

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"


class SchemaError(Exception):
    """El schema usa algo que este validador no implementa."""


class ValidationError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def _type_ok(value: Any, expected: str) -> bool:
    # bool es subclase de int en Python: se excluye explícitamente.
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return {
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "null": lambda v: v is None,
    }[expected](value)


def _validate(value: Any, schema: dict, path: str, errors: list[str]) -> None:
    unknown = set(schema) - _SUPPORTED - _ANNOTATIONS
    if unknown:
        raise SchemaError(f"{path or '/'}: palabras clave no soportadas {sorted(unknown)}")

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, t) for t in types):
            errors.append(f"{path or '/'}: se esperaba {types}, llegó {type(value).__name__}")
            return  # el resto de las reglas asume el tipo correcto
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path or '/'}: debe ser {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path or '/'}: {value!r} no está en {schema['enum']}")

    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path or '/'}: no cumple el patrón {schema['pattern']}")
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path or '/'}: longitud menor a {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path or '/'}: longitud mayor a {schema['maxLength']}")

    if _type_ok(value, "number"):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path or '/'}: menor que {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path or '/'}: mayor que {schema['maximum']}")

    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path or '/'}: menos de {schema['minItems']} elementos")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path or '/'}: más de {schema['maxItems']} elementos")
        if "items" in schema:
            for i, item in enumerate(value):
                _validate(item, schema["items"], f"{path}/{i}", errors)

    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path or '/'}: falta la clave requerida '{key}'")
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, sub in value.items():
            if key in props:
                _validate(sub, props[key], f"{path}/{key}", errors)
            elif extra is False:
                errors.append(f"{path or '/'}: clave no permitida '{key}'")
            elif isinstance(extra, dict):
                _validate(sub, extra, f"{path}/{key}", errors)


def validate(value: Any, schema: dict) -> None:
    """Lanza ValidationError con todos los errores encontrados, o SchemaError."""
    errors: list[str] = []
    _validate(value, schema, "", errors)
    if errors:
        raise ValidationError(errors)


def load_schema(name: str) -> dict:
    """Carga `schemas/<name>.schema.json`. `name` se restringe a [a-z-] (sin rutas)."""
    if not re.fullmatch(r"[a-z][a-z-]*", name):
        raise ValueError(f"nombre de schema inválido: {name!r}")
    with open(SCHEMA_DIR / f"{name}.schema.json", encoding="utf-8") as fh:
        return json.load(fh)
