"""Arma los avisos de copyright de lo que traen adentro los binarios estáticos (docs/licencias.md).

    python deploy/stage_notices.py <carpeta de fuentes>

La carpeta es la de `deploy/stage_sources.py --bajar`. Escribe `deploy/licenses/nvme-cli.txt` y
`deploy/licenses/rizin.txt`, que `make_release.py` copia al paquete. Solo lee los comprimidos: no
extrae ni ejecuta nada. Si falta una fuente, no escribe ese aviso.
"""

from __future__ import annotations

import re
import sys
import tarfile
from pathlib import Path

OUT = Path(__file__).resolve().parent / "licenses"
LICENSE = re.compile(r"(?i)^(licen[sc]es?|copying|copyright|notice)([._-].*)?$")
# Carpetas que no terminan en el binario: pruebas, ejemplos, enlaces a otros lenguajes.
SKIP = re.compile(r"/(tests?|examples|contrib|bindings|crates|dist|cmake|build|build-aux|programs|b3sum|doc|"
                  r"\.reuse)/|license-check|template")
# Sin archivo de licencia: el aviso está en el comentario inicial del código.
HEADERS = re.compile(r"/subprojects/zydis/amalgamated-dist/Zydis\.h$")
PROGRAMS = {
    "nvme-cli.txt": ("nvme-cli 3.3, binario estático oficial (github.com/linux-nvme/nvme-cli)", [
        "nvme-cli-v3.3.tar.gz", "json-c-0.18.tar.gz", "libarchive-3.8.9.tar.xz", "zlib-1.3.2.tar.xz",
        "glibc_2.41.orig.tar.xz"]),
    "rizin.txt": ("Rizin 0.9.1, binario estático oficial (github.com/rizinorg/rizin)", [
        "rizin-src-v0.9.1.tar.xz", "musl_1.2.5.orig.tar.gz"]),
}


def license_texts(archive: Path) -> list[tuple[str, str]]:
    out = []
    with tarfile.open(archive) as tar:
        for member in tar:
            name = "/" + member.name
            if member.isfile() and HEADERS.search(name):
                head = tar.extractfile(member).read(20_000).decode("utf-8", "replace")
                comments = re.findall(r"/\*.*?\*/", head, re.S)
                notice = next((c for c in comments if "Permission is hereby granted" in c), None)
                if notice is None:
                    raise ValueError(f"{member.name}: sin aviso de licencia")
                out.append((member.name, notice))
                continue
            if not member.isfile() or member.size > 200_000 or SKIP.search(name):
                continue
            if LICENSE.match(name.rsplit("/", 1)[1]) or "/LICENSES/" in name:
                out.append((member.name, tar.extractfile(member).read().decode("utf-8", "replace")))
    if not out:
        raise ValueError(f"{archive.name}: no se encontró ninguna licencia")
    return sorted(out)


def notices(title: str, archives: list[Path]) -> str:
    """Un texto repetido (la GPL aparece varias veces) va una sola vez, con todas sus rutas."""
    texts: dict[str, list[str]] = {}
    for archive in archives:
        for path, text in license_texts(archive):
            texts.setdefault("\n".join(ln.rstrip() for ln in text.strip().splitlines()), []).append(path)
    parts = [f"Avisos de {title}\n\nEl binario no tiene cambios. Estas son las licencias de su código y de lo que trae "
             "adentro, copiadas de:\n" + "\n".join(f"  {a.name}" for a in archives)
             + "\nEl código fuente se publica junto con el paquete de MIIA SysToolkit."]
    parts += [f"===== {', '.join(paths)} =====\n\n{text}" for text, paths in texts.items()]
    return "\n\n".join(parts) + "\n"


def main(argv: list[str], out: Path = OUT) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    status = 0
    for name, (title, files) in PROGRAMS.items():
        archives = [Path(argv[0]) / f for f in files]
        if missing := [a.name for a in archives if not a.is_file()]:
            print(f"{name}: faltan {', '.join(missing)}")
            status = 1
            continue
        text = notices(title, archives)
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {text.count('===== ') } textos, {len(text) // 1000} kB")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
