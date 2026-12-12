"""Qué dice docs/compatibility-matrix.md de cada ISO de la unidad (ADR 0018, punto 4).

Solo afirma lo que se probó. Una versión distinta de una familia probada recibe el comando
`miia`, pero se dice que esa versión no se probó.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from deploy import ventoy_config
from installer import InstallerError
from installer.download import CHUNK

# (patrón, qué se sabe). Las familias con el comando `miia` salen de ventoy_config.
OTHERS = (
    (re.compile(r"^gparted-live-.*\.iso$", re.I),
     "MIIA se abre a mano (sh MIIA/miia.sh), sin el comando miia; se probó la 1.8.1-3"),
    (re.compile(r"^TrixiePup64-.*\.iso$", re.I),
     "MIIA se abre a mano (sh MIIA/miia.sh), sin el comando miia; se probó la Wayland 2606"),
    (re.compile(r"^tails-.*\.(iso|img)$", re.I), "arranca, pero sin contraseña de administrador Tails no deja llegar a MIIA"),
    (re.compile(r"^Rocky-10.*\.iso$", re.I), "necesita un procesador x86-64-v3; sin probar con MIIA"),
    (re.compile(r"^(HBCD|Win).*\.iso$", re.I), "se puede arrancar desde la unidad, pero MIIA no corre en Windows"),
)


def status(rel: str) -> str:
    """`rel`: nombre en la raíz, o `MIIA-ISO/nombre`."""
    folder, _, name = rel.rpartition("/")
    if name in ventoy_config.TESTED:
        return "probada con MIIA: vas a tener el comando miia"
    if ventoy_config.family(name):
        return "recibe el comando miia; esta versión no se probó"
    for pattern, text in OTHERS:
        if pattern.match(name):
            return text
    if folder:
        return "recibe el comando miia por estar en MIIA-ISO; sin probar"
    return "sin probar con MIIA"


def on_drive(root: Path) -> list[str]:
    return sorted(ventoy_config.list_isos(root) + [p.name for p in root.glob("*.img")])


def copy_to_drive(source: Path, root: Path, progress=None) -> Path:
    """Copia una ISO del usuario a la raíz de la unidad, sin pisar nada."""
    if source.suffix.lower() not in (".iso", ".img") or not source.is_file():
        raise InstallerError(f"{source} no es un archivo .iso o .img")
    dest = root / source.name
    if dest.exists():
        raise InstallerError(f"{source.name} ya está en la unidad")
    size = source.stat().st_size
    if size + 16 * CHUNK > shutil.disk_usage(root).free:
        raise InstallerError(f"no hay lugar en la unidad para {source.name} ({size / 1e9:.1f} GB)")
    part = dest.with_name(dest.name + ".parcial")
    done = 0
    try:
        with open(source, "rb") as src, open(part, "wb") as out:
            while chunk := src.read(CHUNK):
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, size)
            out.flush()
            os.fsync(out.fileno())
        if done != size:
            raise InstallerError(f"{source.name} cambió mientras se copiaba")
        os.rename(part, dest)
    except OSError as exc:
        raise InstallerError(f"no se pudo copiar {source.name}: {exc}") from exc
    finally:
        part.unlink(missing_ok=True)
    return dest
