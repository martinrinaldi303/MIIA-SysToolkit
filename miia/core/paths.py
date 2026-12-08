"""Rutas del runtime y protección de rutas sensibles.

El repo y el bundle comparten disposición: `<runtime>/miia`, `<runtime>/tools`,
`<runtime>/schemas`. En la unidad, `<runtime>` es `MIIA/runtime` y los datos van
a `MIIA/data`; en desarrollo, los datos van a `<repo>/data` (ignorado por git).
"""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path, PurePosixPath

RUNTIME_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = RUNTIME_ROOT / "tools"
SCHEMAS_DIR = RUNTIME_ROOT / "schemas"


def default_data_dir() -> Path:
    if RUNTIME_ROOT.name == "runtime":
        return RUNTIME_ROOT.parent / "data"
    return RUNTIME_ROOT / "data"


def _as_posix(path: str | os.PathLike[str]) -> str:
    # Normalizamos a "/" para que los patrones funcionen también en el host Windows.
    return str(path).replace("\\", "/")


def is_excluded(path: str | os.PathLike[str], patterns: list[str] | tuple[str, ...]) -> bool:
    """True si la ruta (o alguno de sus ancestros) coincide con un patrón excluido.

    Se compara sin distinguir mayúsculas: exFAT y NTFS no las distinguen, así que
    `secreto` es la misma carpeta que `secreto`.
    """
    p = PurePosixPath(_as_posix(path).lower())
    candidates = [str(p)] + [str(a) for a in p.parents]
    for pat in patterns:
        pat_l = pat.lower()
        if any(fnmatch.fnmatchcase(c, pat_l) for c in candidates):
            return True
    return False


def is_within(path: Path, root: Path) -> bool:
    """True si `path` (ya resuelta) queda dentro de `root` (ya resuelta)."""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False
