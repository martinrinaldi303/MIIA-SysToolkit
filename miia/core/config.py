"""Configuración: valores por defecto + `miia.toml` opcional del usuario (tomllib, stdlib).

Solo se aceptan claves conocidas y con el tipo correcto: un error tipográfico en una
clave de seguridad (p. ej. `allow_destrutive`) debe fallar, no ignorarse en silencio.
"""

from __future__ import annotations

import copy
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, dict[str, Any]] = {
    "policy": {
        # R4 (destructivo) está deshabilitado salvo que el usuario lo active a mano.
        "allow_destructive": False,
        # R0 (lectura sin privilegios) se ejecuta sin preguntar; con False se confirma todo.
        "auto_allow_r0": True,
    },
    "paths": {
        "data_dir": "",  # vacío = paths.default_data_dir() (o RAM en Tails)
        "excluded": [
            "*/.ssh",
            "*/.ssh/*",
            "*/id_rsa*",
            "*/id_ed25519*",
            "*/id_ecdsa*",
            "*.pem",
            "*.key",
        ],
    },
    "executor": {
        "default_max_bytes": 262144,
    },
    "report": {
        "redact": True,
    },
    "ui": {
        "color": "auto",  # auto | always | never
    },
}


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    allow_destructive: bool
    auto_allow_r0: bool
    data_dir: str
    excluded: tuple[str, ...]
    default_max_bytes: int
    redact: bool
    color: str
    # False si el runtime de la unidad no pasó la verificación de firma (ADR 0014).
    runtime_trusted: bool = True


def _merge(base: dict, override: dict, where: str) -> None:
    for key, value in override.items():
        if key not in base:
            raise ConfigError(f"clave desconocida en la configuración: {where}{key}")
        current = base[key]
        if isinstance(current, dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{where}{key} debe ser una tabla")
            _merge(current, value, f"{where}{key}.")
            continue
        # bool es subclase de int: se compara el tipo exacto.
        if type(value) is not type(current):
            raise ConfigError(f"{where}{key}: se esperaba {type(current).__name__}")
        base[key] = value


def load_config(path: Path | None = None) -> Config:
    data = copy.deepcopy(DEFAULTS)
    if path is not None and path.is_file():
        with open(path, "rb") as fh:
            try:
                user = tomllib.load(fh)
            except tomllib.TOMLDecodeError as exc:
                raise ConfigError(f"{path}: TOML inválido: {exc}") from exc
        _merge(data, user, "")
    if data["ui"]["color"] not in ("auto", "always", "never"):
        raise ConfigError("ui.color debe ser auto, always o never")
    if data["executor"]["default_max_bytes"] < 1024:
        raise ConfigError("executor.default_max_bytes debe ser >= 1024")
    return Config(
        allow_destructive=data["policy"]["allow_destructive"],
        auto_allow_r0=data["policy"]["auto_allow_r0"],
        data_dir=data["paths"]["data_dir"],
        excluded=tuple(data["paths"]["excluded"]),
        default_max_bytes=data["executor"]["default_max_bytes"],
        redact=data["report"]["redact"],
        color=data["ui"]["color"],
    )
