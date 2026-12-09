r"""Arma el bundle portátil `MIIA/` en un directorio de destino.

    python deploy/build_bundle.py <destino>

Ejemplo para la unidad Ventoy: `python deploy/build_bundle.py D:\MIIA`.
Solo copia código (runtime, herramientas, schemas y lanzador); nunca toca `data/`,
`models/` ni `config/miia.toml` existentes. Si el destino ya tiene un runtime, se
reemplaza solo `runtime/` y `miia.sh`.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUNTIME_ITEMS = ("miia", "tools", "schemas", "eval", "run_miia.py")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def build(dest: Path) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    runtime = dest / "runtime"
    if runtime.exists():
        shutil.rmtree(runtime)
    runtime.mkdir()
    for item in RUNTIME_ITEMS:
        src = REPO / item
        if src.is_dir():
            shutil.copytree(src, runtime / item, ignore=IGNORE)
        else:
            shutil.copy2(src, runtime / item)
    # LF garantizado: con CRLF, sh y bash fallan en las ISO.
    launcher = (REPO / "launcher" / "miia.sh").read_bytes().replace(b"\r\n", b"\n")
    (dest / "miia.sh").write_bytes(launcher)
    (dest / "config").mkdir(exist_ok=True)
    shutil.copy2(REPO / "config" / "miia.example.toml", dest / "config" / "miia.example.toml")
    # El catálogo de modelos es parte del código (hashes verificados): va dentro del runtime.
    (runtime / "config").mkdir()
    shutil.copy2(REPO / "config" / "models.catalog.json", runtime / "config" / "models.catalog.json")
    return sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    files = build(Path(argv[0]))
    print(f"bundle listo en {argv[0]} ({len(files)} archivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
