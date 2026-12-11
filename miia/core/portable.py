"""Programas portables que la unidad lleva para las distros que no los traen (ADR 0023).

Los archivos están en `MIIA/portable/linux-x86_64/` (exFAT, sin bit de ejecución) y su lista
con hashes en `config/portable.catalog.json`, dentro del runtime firmado. Una herramienta los
usa así: `RuntimeGuard` copia a su carpeta privada en RAM, verificados, solo los programas que
esa herramienta declara y la distro no tiene, y escribe un lanzador por programa en
`portable/path/`. `common.sh` agrega esa carpeta al final del PATH: el de la distro gana.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from miia.core.paths import RUNTIME_ROOT
from miia.core.schema import ValidationError, load_schema, validate

CATALOG_FILE = RUNTIME_ROOT / "config" / "portable.catalog.json"
PLATFORM = "linux-x86_64"
KINDS = ("elf", "python", "perl")


class PortableError(Exception):
    pass


@dataclass(frozen=True)
class Program:
    name: str
    kind: str
    entry: str
    needs: tuple[str, ...]
    package: str
    prefix_env: str | None = None   # variable que apunta a la copia (p. ej. RZ_PREFIX de Rizin)


@dataclass(frozen=True)
class Catalog:
    programs: dict[str, Program]
    files: dict[str, tuple[str, int]]          # ruta relativa -> (sha256, tamaño)
    min_glibc: tuple[int, ...] = (2, 0)

    def files_of(self, name: str) -> list[str]:
        """El ejecutable y todo lo que necesita; una entrada que termina en `/` es una carpeta."""
        program = self.programs[name]
        out = [program.entry]
        for need in program.needs:
            if need.endswith("/"):
                out.extend(sorted(p for p in self.files if p.startswith(need)))
            else:
                out.append(need)
        return out


def pack_root(install_root: Path) -> Path:
    return install_root / "portable" / PLATFORM


def load_catalog(path: Path = CATALOG_FILE) -> Catalog:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        validate(data, load_schema("portable-catalog"))
    except (OSError, ValueError, ValidationError) as exc:
        raise PortableError(f"catálogo de programas portables inválido ({path.name}): {exc}") from exc
    files = {f["path"]: (f["sha256"], f["size"]) for f in data["files"]}
    if len(files) != len(data["files"]):
        raise PortableError("catálogo de programas portables: hay archivos repetidos")
    packages = {p["id"] for p in data["packages"]}
    programs = {}
    for p in data["programs"]:
        prog = Program(p["name"], p["kind"], p["entry"], tuple(p.get("needs", [])), p["package"],
                       p.get("prefix_env"))
        if prog.name in programs or prog.package not in packages:
            raise PortableError(f"catálogo de programas portables: {prog.name} repetido o sin paquete")
        programs[prog.name] = prog
    catalog = Catalog(programs, files, tuple(int(x) for x in data["min_glibc"].split(".")))
    for name in programs:
        listed = catalog.files_of(name)
        if any(f not in files for f in listed) or not listed:
            raise PortableError(f"catálogo de programas portables: a {name} le faltan archivos en la lista")
    return catalog


def glibc_version(confstr=None) -> tuple[int, ...] | None:
    """La glibc de la distro ("glibc 2.39" -> (2, 39)); None si no es glibc (musl) o no se sabe."""
    try:
        text = (confstr or os.confstr)("CS_GNU_LIBC_VERSION") or ""
    except (AttributeError, ValueError, OSError):
        return None
    name, _, version = text.partition(" ")
    if name != "glibc":
        return None
    try:
        return tuple(int(x) for x in version.split(".")[:2])
    except ValueError:
        return None


def interpreter_for(kind: str, which) -> str | None:
    if kind == "elf":
        return "elf"
    import sys
    return sys.executable if kind == "python" else which("perl")


def available(catalog: Catalog, root: Path, missing, which) -> list[str]:
    """De los programas que la distro no tiene, los que la unidad trae completos.

    Solo mira existencia y tamaño (barato); el hash se comprueba al copiarlos.
    """
    out = []
    for name in sorted(set(missing)):
        if name not in catalog.programs or not interpreter_for(catalog.programs[name].kind, which):
            continue
        ok = True
        for rel in catalog.files_of(name):
            try:
                ok = (root / rel).stat().st_size == catalog.files[rel][1]
            except OSError:
                ok = False
            if not ok:
                break
        if ok:
            out.append(name)
    return out


def _quote(path: Path | str) -> str:
    text = str(path)
    if "'" in text or "\n" in text or "\0" in text:
        raise PortableError(f"ruta inesperada para un lanzador: {text!r}")
    return f"'{text}'"


def launcher(program: Program, dest: Path, interpreter: str) -> str:
    entry = dest / program.entry
    if program.kind == "elf":
        # OPENSSL_CONF: la libcrypto de la unidad (OpenSSL 3) no entiende la configuración de
        # una distro con OpenSSL 4 (ADR 0022).
        prefix = f"{program.prefix_env}={_quote(dest)} " if program.prefix_env else ""
        return (f"#!/bin/sh\nLD_LIBRARY_PATH={_quote(dest / 'lib')} OPENSSL_CONF=/dev/null {prefix}"
                f"exec {_quote(entry)} \"$@\"\n")
    if program.kind == "python":
        # -S: sin los módulos de la distro, que podrían ser versiones viejas de los mismos.
        return f"#!/bin/sh\nexec {_quote(interpreter)} -I -S {_quote(entry)} \"$@\"\n"
    return f"#!/bin/sh\nexec {_quote(interpreter)} {_quote(entry)} \"$@\"\n"


@dataclass
class Pack:
    """Lo que la sesión puede usar: el catálogo, la carpeta de la unidad y los programas
    que la distro no tiene y la unidad sí (`capabilities.portable`)."""
    catalog: Catalog
    root: Path
    usable: frozenset[str]
    which: object = field(default=None, repr=False)

    def needed(self, binaries) -> list[str]:
        return sorted({b for b in binaries if b in self.usable})

    def stage(self, names, dest: Path) -> None:
        """Copia verificados los archivos de `names` a `dest` y escribe `dest/path/<nombre>`."""
        (dest / "path").mkdir(parents=True, exist_ok=True)
        copied: set[str] = set()
        for name in names:
            program = self.catalog.programs[name]
            interpreter = interpreter_for(program.kind, self.which or (lambda _n: None))
            if not interpreter:
                raise PortableError(f"{name}: falta el intérprete {program.kind}")
            for rel in self.catalog.files_of(name):
                if rel in copied:
                    continue
                data = (self.root / rel).read_bytes()
                if hashlib.sha256(data).hexdigest() != self.catalog.files[rel][0]:
                    raise PortableError(f"portable/{PLATFORM}/{rel} no coincide con el catálogo")
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                os.chmod(target, 0o755 if rel == program.entry else 0o644)
                copied.add(rel)
            wrapper = dest / "path" / name
            wrapper.write_text(launcher(program, dest, interpreter), encoding="utf-8")
            os.chmod(wrapper, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
