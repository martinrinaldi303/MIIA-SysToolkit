r"""Clave de firma del runtime (ADR 0014).

    python deploy/signing_key.py nueva [RUTA]    crea una clave Ed25519 nueva
    python deploy/signing_key.py huella [RUTA]   muestra la huella de la clave

Por defecto la clave va en `~/.miia-firma/miia-firma.key` (en Windows,
`C:\Users\<usuario>\.miia-firma\`). Es la clave PRIVADA: nunca va a la unidad ni al repo.
Anotá la huella fuera del USB (papel, celular) para compararla con la que muestra MIIA
al arrancar. Si la perdés, creá otra: la huella cambia y hay que volver a anotarla.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from miia.core import ed25519  # noqa: E402
from miia.core.integrity import fingerprint  # noqa: E402

DEFAULT_KEY = Path.home() / ".miia-firma" / "miia-firma.key"


def new_key(path: Path) -> str:
    resolved = path.resolve()
    if REPO in resolved.parents:
        raise ValueError("la clave privada no puede quedar dentro del repo")
    if path.exists():
        raise FileExistsError(f"{path} ya existe: no se pisa una clave")
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = os.urandom(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(secret.hex() + "\n")
    return fingerprint(ed25519.public_key(secret))


def key_fingerprint(path: Path) -> str:
    secret = bytes.fromhex(path.read_text(encoding="ascii").strip())
    return fingerprint(ed25519.public_key(secret))


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("nueva", "huella") or len(argv) > 2:
        print(__doc__)
        return 2
    path = Path(argv[1]) if len(argv) == 2 else DEFAULT_KEY
    try:
        if argv[0] == "nueva":
            print(f"clave creada en {path}")
            print(f"huella: {new_key(path)}")
            print("Anotala fuera del USB: MIIA la muestra al arrancar para que la compares.")
        else:
            print(f"huella: {key_fingerprint(path)}")
    except (OSError, ValueError) as exc:
        print(f"error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
