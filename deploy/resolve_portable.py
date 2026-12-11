r"""Resuelve qué paquetes de Debian hacen falta para los programas portables (ADR 0023).

    python deploy/resolve_portable.py --index DIR bookworm:gddrescue trixie:python3-binwalk ...

`DIR/<suite>/` tiene que tener `InRelease` y `Packages.xz` de esa suite, bajados de
deb.debian.org. **La firma de `InRelease` se comprueba antes, con gpg** y las claves publicadas
en ftp-master.debian.org (Python sin bibliotecas externas no verifica OpenPGP). Este script:

- comprueba que el hash de cada `Packages.xz` sea el que figura en su `InRelease`;
- junta `bookworm` con `bookworm-security` (si está), donde gana la versión de security;
- recorre las dependencias (`Depends` y `Pre-Depends`, primera alternativa), salvo los paquetes
  que toda distro ya tiene (`SYSTEM`);
- imprime una lista JSON con paquete, versión, URL, SHA-256 y tamaño, para la receta
  `deploy/portable.recipe.json`.

`deploy/stage_portable.py` toma después, de cada paquete, solo lo que cada programa necesita.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import re
import sys
from pathlib import Path

MIRROR = "https://deb.debian.org/"
ARCHIVE = {"bookworm": "debian", "bookworm-security": "debian-security", "trixie": "debian"}
OVERLAY = {"bookworm": "bookworm-security"}
# Lo que no se lleva: glibc y el runtime de C++ (ver ADR 0023), los intérpretes (MIIA usa los
# de la distro), y paquetes de configuración o de scripts auxiliares que los programas no usan.
SYSTEM = {
    "libc6", "libgcc-s1", "libstdc++6", "perl", "perl-base", "python3", "debconf", "debconf-2.0",
    "adduser", "lsb-base", "debianutils", "sysvinit-utils", "uuid-runtime", "file", "ntfs-3g",
    "libdate-manip-perl", "python3-future", "init-system-helpers", "libpam-runtime",
}
_DEP = re.compile(r"^([a-z0-9][a-z0-9.+-]*)(?::[a-z0-9]+)?")


class ResolveError(Exception):
    pass


def stanzas(text: str):
    for block in text.split("\n\n"):
        fields, last = {}, None
        for line in block.splitlines():
            if line[:1] in (" ", "\t") and last:
                fields[last] += "\n" + line
            elif ":" in line:
                key, value = line.split(":", 1)
                fields[key], last = value.strip(), key
        if fields:
            yield fields


def load_suite(index: Path, suite: str) -> dict[str, dict]:
    release = (index / suite / "InRelease").read_text(encoding="utf-8")
    data = (index / suite / "Packages.xz").read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if not re.search(rf"^ {sha}\s+{len(data)}\s+main/binary-amd64/Packages\.xz$", release, re.M):
        raise ResolveError(f"{suite}: el hash de Packages.xz no es el de InRelease")
    packages = {}
    for fields in stanzas(lzma.decompress(data).decode("utf-8")):
        fields["_suite"] = suite
        packages[fields["Package"]] = fields
    return packages


def dependencies(fields: dict) -> list[str]:
    out = []
    for key in ("Pre-Depends", "Depends"):
        for alternatives in filter(None, (d.strip() for d in fields.get(key, "").split(","))):
            match = _DEP.match(alternatives.split("|")[0].strip())
            if not match:
                raise ResolveError(f"{fields['Package']}: dependencia ilegible {alternatives!r}")
            out.append(match.group(1))
    return out


def resolve(index: Path, wanted: list[str]) -> list[dict]:
    suites: dict[str, dict[str, dict]] = {}

    def suite_packages(suite: str) -> dict[str, dict]:
        if suite not in suites:
            if suite not in ARCHIVE:
                raise ResolveError(f"suite desconocida: {suite}")
            packages = load_suite(index, suite)
            overlay = OVERLAY.get(suite)
            if overlay and (index / overlay / "InRelease").exists():
                packages.update(load_suite(index, overlay))
            suites[suite] = packages
        return suites[suite]

    chosen: dict[str, dict] = {}
    pending = []
    alone = set()
    for item in wanted:
        suite, _, name = item.partition(":")
        if name.endswith("!"):  # solo el paquete, sin dependencias (p. ej. base-files)
            name = name[:-1]
            alone.add(name)
        pending.append((suite, name))
    while pending:
        suite, name = pending.pop(0)
        if name in SYSTEM or name in chosen:
            continue
        fields = suite_packages(suite).get(name)
        if fields is None:
            raise ResolveError(f"{name} no está en {suite}")
        if fields.get("Architecture") not in ("amd64", "all"):
            raise ResolveError(f"{name}: arquitectura {fields.get('Architecture')}")
        chosen[name] = fields
        if name not in alone:
            pending.extend((suite, dep) for dep in dependencies(fields))
    out = []
    for name, f in sorted(chosen.items()):
        if not re.fullmatch(r"[a-f0-9]{64}", f.get("SHA256", "")):
            raise ResolveError(f"{name}: sin SHA256 en el índice")
        out.append({"id": name, "kind": "deb", "version": f["Version"],
                    "url": MIRROR + ARCHIVE[f["_suite"]] + "/" + f["Filename"],
                    "sha256": f["SHA256"], "size": int(f["Size"]),
                    "source": f"{f.get('Source', name).split()[0]} {f['Version']} (Debian {f['_suite']})"})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--index", type=Path, required=True)
    ap.add_argument("wanted", nargs="+", help="suite:paquete, p. ej. bookworm:gddrescue; con ! al final, sin dependencias")
    args = ap.parse_args(argv)
    try:
        result = resolve(args.index, args.wanted)
    except (OSError, ResolveError, lzma.LZMAError) as exc:
        print(f"[resolve_portable] {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"{len(result)} paquetes, {sum(p['size'] for p in result) / 1e6:.1f} MB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
