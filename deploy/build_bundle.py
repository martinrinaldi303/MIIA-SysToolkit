r"""Arma el bundle portátil `MIIA/` en un directorio de destino.

    python deploy/build_bundle.py <destino> [--clave RUTA | --sin-firma]

Ejemplo para la unidad Ventoy: `python deploy/build_bundle.py D:\MIIA`.
Solo copia código (runtime, herramientas, schemas y lanzador); nunca toca `data/`,
`models/` ni `config/miia.toml` existentes. Si el destino ya tiene un runtime, se
reemplaza solo `runtime/` y `miia.sh`.

El reemplazo es atómico por renombre: se arma `runtime.new/` completo, el runtime
anterior pasa a `runtime.old/` y `runtime.new/` pasa a `runtime/`. Si la copia se corta
(USB desenchufado), el runtime anterior sigue intacto. Para volver atrás: renombrar
`runtime.old/` a `runtime/`.

Firma (ADR 0014): el runtime se firma con la clave privada de `--clave` (por defecto
`~/.miia-firma/miia-firma.key`, creada con `deploy/signing_key.py nueva`). La clave nunca
se copia al destino. `--sin-firma` arma un bundle sin firma: MIIA lo trata como modificado
y solo permite lecturas sin privilegios.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_KEY = Path.home() / ".miia-firma" / "miia-firma.key"
sys.path.insert(0, str(REPO))

from miia import __version__  # noqa: E402
from miia.core import integrity  # noqa: E402
RUNTIME_ITEMS = ("miia", "tools", "schemas", "eval", "run_miia.py")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def read_key(path: Path) -> bytes:
    secret = bytes.fromhex(path.read_text(encoding="ascii").strip())
    if len(secret) != 32:
        raise ValueError(f"{path} no es una clave Ed25519 (32 bytes en hex)")
    return secret


def build(dest: Path, secret: bytes | None = None) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    final, staging, previous = dest / "runtime", dest / "runtime.new", dest / "runtime.old"
    if staging.exists():
        shutil.rmtree(staging)  # restos de una copia cortada
    staging.mkdir()
    runtime = staging
    for item in RUNTIME_ITEMS:
        src = REPO / item
        if src.is_dir():
            shutil.copytree(src, runtime / item, ignore=IGNORE)
        else:
            shutil.copy2(src, runtime / item)
    # LF garantizado: con CRLF, sh y bash fallan en las ISO.
    launcher = (REPO / "launcher" / "miia.sh").read_bytes().replace(b"\r\n", b"\n")
    (dest / "config").mkdir(exist_ok=True)
    shutil.copy2(REPO / "config" / "miia.example.toml", dest / "config" / "miia.example.toml")
    # El catálogo de modelos es parte del código (hashes verificados): va dentro del runtime.
    (runtime / "config").mkdir()
    shutil.copy2(REPO / "config" / "models.catalog.json", runtime / "config" / "models.catalog.json")
    # Igual el de programas portables (ADR 0023): los programas van aparte, en MIIA/portable/.
    if (REPO / "config" / "portable.catalog.json").exists():
        shutil.copy2(REPO / "config" / "portable.catalog.json", runtime / "config" / "portable.catalog.json")
    if secret is not None:
        integrity.sign_runtime(runtime, secret, __version__)
    # Recién con todo copiado (y firmado) se cambia el runtime en uso.
    if final.exists():
        if previous.exists():
            shutil.rmtree(previous)
        final.rename(previous)
    staging.rename(final)
    tmp_launcher = dest / "miia.sh.new"
    tmp_launcher.write_bytes(launcher)
    tmp_launcher.replace(dest / "miia.sh")
    return sorted(str(p.relative_to(dest)) for p in dest.rglob("*")
                  if p.is_file() and p.relative_to(dest).parts[0] != "runtime.old")


def main(argv: list[str]) -> int:
    args = list(argv)
    unsigned = "--sin-firma" in args
    if unsigned:
        args.remove("--sin-firma")
    key = DEFAULT_KEY
    if "--clave" in args:
        i = args.index("--clave")
        if i + 1 >= len(args):
            print(__doc__)
            return 2
        key = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    secret = None
    if not unsigned:
        try:
            secret = read_key(key)
        except (OSError, ValueError) as exc:
            print(f"no se pudo leer la clave de firma ({exc}). Creala con: python deploy/signing_key.py nueva")
            return 2
    files = build(Path(args[0]), secret)
    print(f"bundle listo en {args[0]} ({len(files)} archivos)")
    if secret is not None:
        from miia.core import ed25519
        print(f"firmado; huella de la clave: {integrity.fingerprint(ed25519.public_key(secret))}")
    else:
        print("SIN FIRMA: MIIA lo va a tratar como modificado")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
