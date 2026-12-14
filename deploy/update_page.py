"""Pone en la página la versión, los tamaños y los SHA-256 de los instaladores (ADR 0032).

    python deploy/update_page.py dist/publicar-0.1.0

Lee los dos instaladores de esa carpeta y cambia `web/index.html` y `web/en/index.html`. Tienen que
ser los mismos archivos que se suben al release.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

PAGES = [Path(__file__).resolve().parents[1] / "web" / p for p in ("index.html", "en/index.html")]
VERSION = r"\d+\.\d+\.\d+"


def update(page: str, version: str, files: dict[str, tuple[int, str]]) -> str:
    page = re.sub(rf"/releases/(download|tag)/v{VERSION}", rf"/releases/\g<1>/v{version}", page)
    page = re.sub(rf"(Instalar-MIIA-|instalar-miia-){VERSION}(\.exe|\.sh)", rf"\g<1>{version}\g<2>", page)
    page = re.sub(rf"(beta \(){VERSION}", rf"\g<1>{version}", page)
    for kind, (size, digest) in files.items():
        page, a = re.subn(rf'(data-sha="{kind}">)[0-9a-f]{{64}}', rf"\g<1>{digest}", page)
        page, b = re.subn(rf'(data-mb="{kind}">)\d+', rf"\g<1>{round(size / 1e6)}", page)
        if (a, b) != (1, 1):
            raise ValueError(f"la página no tiene los lugares de {kind}")
    return page


def main(argv: list[str]) -> int:
    folder = Path(argv[0])
    files, versions = {}, set()
    for kind, pattern in (("exe", "Instalar-MIIA-*.exe"), ("sh", "instalar-miia-*.sh")):
        found = list(folder.glob(pattern))
        if len(found) != 1:
            raise SystemExit(f"error: en {folder} tiene que haber un solo {pattern}")
        data = found[0].read_bytes()
        files[kind] = (len(data), hashlib.sha256(data).hexdigest())
        versions.add(re.search(VERSION, found[0].name)[0])
    if len(versions) != 1:
        raise SystemExit("error: los instaladores son de versiones distintas")
    for page in PAGES:
        page.write_text(update(page.read_text(encoding="utf-8"), next(iter(versions)), files), encoding="utf-8", newline="\n")
        print(page)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
