"""Instalador de la unidad MIIA (ADR 0018 y 0024).

Prepara un disco USB: instala Ventoy con su herramienta oficial, copia MIIA y declara el
comando `miia` en `ventoy.json`. Corre en Windows (Python embebible) y en Linux (python3 de
la distro), solo con la stdlib. Se distribuye en el zip que arma `deploy/make_release.py`.
"""

from __future__ import annotations


class InstallerError(Exception):
    """Algo impide seguir; el mensaje se le muestra al usuario tal cual."""


class Cancelled(Exception):
    """El usuario cortó antes de terminar."""
