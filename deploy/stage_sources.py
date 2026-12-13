"""Junta el código fuente exacto de los programas portables que lleva la unidad.

    python deploy/stage_sources.py                    lista qué haría falta y cuánto pesa
    python deploy/stage_sources.py --bajar <carpeta>  lo baja y lo verifica

La GPL pide ofrecer las fuentes junto con los binarios: este paquete se publica en el mismo
release que el instalador (docs/licencias.md). La lista sale de `config/portable.catalog.json`,
así que siempre corresponde a los binarios incluidos. `STATIC` agrega lo que nvme-cli y Rizin, que
son estáticos, traen adentro y no está en su propia fuente (docs/licencias.md).

Se puede volver a correr sobre la misma carpeta: lo que ya está y coincide con `SHA256SUMS` no se
baja de nuevo.

Las de Debian se piden a snapshot.debian.org, que guarda todas las versiones. Cada archivo se
verifica con el hash de snapshot (SHA-1, es el que publica) y con el SHA-256 del `.dsc`. Las de
GitHub se bajan del tag o del release que dice el catálogo: no publican un hash para todas, así
que el SHA-256 obtenido queda anotado en `SHA256SUMS`.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "config" / "portable.catalog.json"
SNAPSHOT = "https://snapshot.debian.org"
DEBIAN = re.compile(r"^(\S+) (\S+) \(Debian [a-z-]+\)$")
GITHUB = re.compile(r"^(https://github\.com/([\w.-]+)/([\w.-]+)/\S+)")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+~_-]*$")


# Lo que nvme-cli 3.3 enlaza según sus `subprojects/*.wrap` (de ahí salen los hashes). Los binarios
# no dicen la revisión exacta de su biblioteca C: se toma la última de la versión de la distro en
# que se compilaron (GCC de Debian 13 en nvme-cli, de Alpine en Rizin).
WRAPDB = "https://github.com/mesonbuild/wrapdb/releases/download"
STATIC = [
    ("json-c-0.18.tar.gz", f"{WRAPDB}/json-c_0.18-1/json-c-0.18.tar.gz",
     "876ab046479166b869afc6896d288183bbc0e5843f141200c677b3e8dfb11724"),
    ("libarchive-3.8.9.tar.xz", "https://github.com/libarchive/libarchive/releases/download/v3.8.9/"
     "libarchive-3.8.9.tar.xz", "888c934f9d95648ecb9163dc8e23ab80a476ecb81a8f1154704a227b5b676dde"),
    ("zlib-1.3.2.tar.xz", "https://github.com/madler/zlib/releases/download/v1.3.2/zlib-1.3.2.tar.xz",
     "d7a0654783a4da529d1bb793b7ad9c3318020af77667bcae35f95d0e42a792f3"),
]
STATIC_DEBIAN = [("glibc", "2.41-12+deb13u6"), ("musl", "1.2.5-1")]


class SourceError(Exception):
    pass


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(request, timeout=120) as response:
        if not response.url.startswith("https://"):
            raise SourceError(f"{url}: redirección a un protocolo distinto")
        return response.read()


def wanted(catalog: dict) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(paquete, versión) de Debian y (archivo, URL) de GitHub, sin repetir."""
    debian, github = set(), set()
    for pkg in catalog["packages"]:
        if m := DEBIAN.match(pkg["source"]):
            # +b1 es una recompilación del binario: la fuente es la misma, sin ese sufijo.
            debian.add((m[1], re.sub(r"\+b\d+$", "", m[2])))
        elif m := GITHUB.match(pkg["source"]):
            base = m[1].rsplit("/", 1)[1]
            github.add((base if base.startswith(m[3]) else f"{m[3]}-{base}", m[1]))
        else:
            raise SourceError(f"{pkg['id']}: fuente sin reconocer: {pkg['source']}")
    return sorted(debian), sorted(github)


def debian_files(name: str, version: str, get=fetch) -> list[dict]:
    url = f"{SNAPSHOT}/mr/package/{name}/{urllib.parse.quote(version, safe='')}/srcfiles?fileinfo=1"
    files = [{"name": info[0]["name"], "size": info[0]["size"], "sha1": sha1}
             for sha1, info in json.loads(get(url))["fileinfo"].items()]
    if sum(f["name"].endswith(".dsc") for f in files) != 1 or not all(NAME.match(f["name"]) for f in files):
        raise SourceError(f"{name} {version}: lista de archivos inesperada")
    return sorted(files, key=lambda f: (not f["name"].endswith(".dsc"), f["name"]))


def dsc_hashes(text: str) -> dict[str, str]:
    """nombre → SHA-256, de la sección Checksums-Sha256 del `.dsc`."""
    out, inside = {}, False
    for line in text.splitlines():
        if not line.startswith(" "):
            inside = line.startswith("Checksums-Sha256:")
        elif inside and len(fields := line.split()) == 3:
            out[fields[2]] = fields[0]
    return out


def known(dest: Path) -> dict[str, bytes]:
    """Lo que ya está en la carpeta y coincide con SHA256SUMS de la corrida anterior."""
    out, sums = {}, dest / "SHA256SUMS"
    for line in sums.read_text(encoding="utf-8").splitlines() if sums.exists() else []:
        sha256, name = line.split("  ", 1)
        path = dest / name
        if NAME.match(name) and path.is_file() and hashlib.sha256(data := path.read_bytes()).hexdigest() == sha256:
            out[name] = data
    return out


def download_debian(name: str, version: str, dest: Path, get=fetch, have=None) -> list[str]:
    expected, saved = {}, []
    for info in debian_files(name, version, get):
        data = (have or {}).get(info["name"]) or get(f"{SNAPSHOT}/file/{info['sha1']}")
        sha256 = hashlib.sha256(data).hexdigest()
        if hashlib.sha1(data).hexdigest() != info["sha1"]:
            raise SourceError(f"{info['name']}: no coincide con snapshot.debian.org")
        if info["name"].endswith(".dsc"):
            expected = dsc_hashes(data.decode("utf-8", "replace"))
        elif expected.get(info["name"]) != sha256:
            raise SourceError(f"{info['name']}: no coincide con el .dsc")
        (dest / info["name"]).write_bytes(data)
        saved.append(info["name"])
    if missing := set(expected) - set(saved):
        raise SourceError(f"{name} {version}: faltan {', '.join(sorted(missing))}")
    return saved


def main(argv: list[str], get=fetch) -> int:
    if argv and (argv[0] != "--bajar" or len(argv) != 2):
        print(__doc__)
        return 2
    debian, github = wanted(json.loads(CATALOG.read_text(encoding="utf-8")))
    debian = sorted([*debian, *STATIC_DEBIAN])
    if not argv:
        total = 0
        for name, version in debian:
            size = sum(f["size"] for f in debian_files(name, version, get))
            total += size
            print(f"  {name} {version}: {size / 1e6:.1f} MB")
        for name, url in github:
            print(f"  {name}: {url}")
        for name, url, _ in STATIC:
            print(f"  {name}: {url}")
        print(f"{len(debian)} fuentes de Debian, {total / 1e6:.0f} MB, y {len(github) + len(STATIC)} de otros sitios")
        return 0
    dest = Path(argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    have = known(dest)
    if any(dest.iterdir()) and not have:
        print(f"{dest} no está vacía y no la armó este script")
        return 2
    for name, version in debian:
        print(f"  {name} {version}")
        download_debian(name, version, dest, get, have)
    for name, url in github:
        print(f"  {name}")
        (dest / name).write_bytes(have.get(name) or get(url))
    for name, url, sha256 in STATIC:
        print(f"  {name}")
        data = have.get(name) or get(url)
        if hashlib.sha256(data).hexdigest() != sha256:
            raise SourceError(f"{name}: no coincide con el hash que declara nvme-cli")
        (dest / name).write_bytes(data)
    (dest / "SHA256SUMS").unlink(missing_ok=True)
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in sorted(dest.iterdir())]
    (dest / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    print(f"listo: {len(sums)} archivos en {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
