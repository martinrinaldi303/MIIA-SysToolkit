r"""Arma `MIIA/portable/linux-x86_64/` y su catálogo a partir de la receta (ADR 0023).

    python deploy/stage_portable.py --files DIR --dest DIR [--catalog config/portable.catalog.json]

- `--files`: los archivos que nombra `deploy/portable.recipe.json`, ya bajados (el nombre es
  el último tramo de la URL). Se verifica el SHA-256 de cada uno antes de abrirlo. Los `.deb`
  salen de `deploy/resolve_portable.py`, que comprueba la cadena de Debian.
- `--dest`: la carpeta `MIIA` donde va `portable/linux-x86_64/`, que tiene que no existir o
  estar vacía. No escribe en la unidad por su cuenta (en `D:` solo con aprobación).

De cada fuente toma solo lo que cada programa usa:

- **ELF:** el ejecutable va a `bin/`. Sus bibliotecas (DT_NEEDED, de forma transitiva) van a
  `lib/`, salvo glibc, `libstdc++` y `libgcc_s` (`SYSTEM_LIBS`). Si una biblioteca no está en
  ningún paquete de la receta, se niega. También se niega si algo pide una glibc más nueva
  que `min_glibc`.
- **Python:** los módulos van a `python/`, y un lanzador `python/miia-run-<programa>` llama a la
  función de entrada.
- **Perl:** el script va a `perl/`.
- **Datos** (`data`): carpetas que el programa busca junto a su ejecutable, como
  `share/rizin`.
- **Licencias:** de cada paquete que aportó algo, su copyright en `licenses/`; los textos
  completos de `base-files` en `licenses/common-licenses/`; y `licenses/FUENTES.txt`, con
  dónde está el código fuente de cada versión.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import posixpath
import re
import struct
import sys
import tarfile
import zipfile
from pathlib import Path

try:
    from deploy.stage_compat import _tar_xz, read_ar, read_control
    from deploy.stage_llama import GLIBC_PARTS, StageError, elf_needed, glibc_required
except ImportError:  # corrido como script (también con -I)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from stage_compat import _tar_xz, read_ar, read_control
    from stage_llama import GLIBC_PARTS, StageError, elf_needed, glibc_required

REPO = Path(__file__).resolve().parents[1]
RECIPE = Path(__file__).resolve().parent / "portable.recipe.json"
PLATFORM = "linux-x86_64"
LIB_DIRS = ("usr/lib/x86_64-linux-gnu/", "lib/x86_64-linux-gnu/")
SYSTEM_LIBS = GLIBC_PARTS | {"libstdc++.so.6", "libgcc_s.so.1", "libresolv.so.2", "libutil.so.1",
                             "libanl.so.1"}
BAD_ENV = {"PATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "PYTHONPATH", "PERL5LIB", "IFS", "ENV",
           "BASH_ENV", "HOME", "OPENSSL_CONF"}
SONAME = re.compile(r"^lib[A-Za-z0-9_.+-]{1,60}\.so(\.[0-9]{1,4}){0,4}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,40}$")
MAIN = re.compile(r"^[a-z_][a-z0-9_.]{0,80}:[a-z_][a-z0-9_]{0,40}$")
SEGMENT = re.compile(r"^[A-Za-z0-9._+-]{1,120}$")
ENTRY_SCRIPT = """# Generado por deploy/stage_portable.py (ADR 0023). Se corre con python3 -I -S: solo la
# biblioteca estándar y, al final de sys.path, los módulos que la unidad trae junto a este archivo.
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from {module} import {function}

sys.exit({function}())
"""


def _clean(path: str) -> str:
    return path[2:] if path.startswith("./") else path.lstrip("/")


def _check_rel(path: str) -> str:
    parts = path.split("/")
    if not parts or any(not SEGMENT.match(p) or p in (".", "..") for p in parts):
        raise StageError(f"ruta inesperada: {path!r}")
    return path


class Source:
    """El contenido de una fuente verificada: {ruta: bytes} con los enlaces resueltos."""

    def __init__(self, spec: dict, data: bytes):
        self.spec = spec
        self.id = spec["id"]
        self.files: dict[str, bytes] = {}
        self.links: dict[str, str] = {}
        self.control: dict[str, str] = {}
        kind = spec["kind"]
        if kind == "deb":
            members = read_ar(data)
            self.control = read_control(members)
            if self.control.get("Package") != spec["id"] or self.control.get("Version") != spec["version"]:
                raise StageError(f"{spec['id']}: el paquete dice ser {self.control.get('Package')} "
                                 f"{self.control.get('Version')}")
            if self.control.get("Architecture") not in ("amd64", "all"):
                raise StageError(f"{spec['id']}: arquitectura {self.control.get('Architecture')}")
            with _tar_xz(members, "data") as tar:
                self._read_tar(tar)
        elif kind == "tar.xz":
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as tar:
                self._read_tar(tar)
        elif kind == "wheel":
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for info in zf.infolist():
                    if not info.is_dir():
                        self.files[_clean(info.filename)] = zf.read(info)
        elif kind == "file":
            self.files[spec["url"].rsplit("/", 1)[1]] = data
        else:
            raise StageError(f"{spec['id']}: tipo de fuente desconocido {kind!r}")

    def _read_tar(self, tar: tarfile.TarFile) -> None:
        for member in tar.getmembers():
            name = _clean(member.name)
            if member.isfile():
                self.files[name] = tar.extractfile(member).read()
            elif member.issym():
                self.links[name] = posixpath.normpath(posixpath.join(posixpath.dirname(name), member.linkname)) \
                    if not member.linkname.startswith("/") else _clean(member.linkname)

    def get(self, path: str) -> bytes | None:
        seen = set()
        while path in self.links:
            if path in seen:
                raise StageError(f"{self.id}: enlace circular en {path}")
            seen.add(path)
            path = self.links[path]
        return self.files.get(path)

    def libraries(self) -> dict[str, bytes]:
        out = {}
        for path in list(self.files) + list(self.links):
            if path.startswith(LIB_DIRS) and path.count("/") == path.startswith("usr/") + 2:
                name = posixpath.basename(path)
                if SONAME.match(name):
                    data = self.get(path)
                    if data is not None:
                        out[name] = data
        return out


def is_static(data: bytes) -> bool:
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1 or struct.unpack_from("<H", data, 0x12)[0] != 0x3E:
        raise StageError("no es un ELF64 x86-64")
    phoff, = struct.unpack_from("<Q", data, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", data, 0x36)
    types = {struct.unpack_from("<I", data, phoff + i * phentsize)[0] for i in range(phnum)}
    return 2 not in types and 3 not in types  # ni PT_DYNAMIC ni PT_INTERP


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split("."))


class Pack:
    def __init__(self, recipe: dict, sources: dict[str, Source]):
        self.recipe = recipe
        self.sources = sources
        self.max_glibc = _version(recipe["min_glibc"])
        self.out: dict[str, bytes] = {}
        self.used: set[str] = set()
        self.lib_index: dict[str, tuple[str, bytes]] = {}
        for sid, src in sources.items():
            for name, data in src.libraries().items():
                if name in self.lib_index and self.lib_index[name][1] != data:
                    raise StageError(f"{name} viene distinta en {self.lib_index[name][0]} y {sid}")
                self.lib_index.setdefault(name, (sid, data))
        self.glibc_seen: tuple[int, ...] = (2, 0)

    def put(self, rel: str, data: bytes, sid: str) -> None:
        _check_rel(rel)
        if rel in self.out and self.out[rel] != data:
            raise StageError(f"{rel} viene distinto de dos fuentes")
        self.out[rel] = data
        self.used.add(sid)

    def source(self, sid: str) -> Source:
        if sid not in self.sources:
            raise StageError(f"la receta no tiene la fuente {sid}")
        return self.sources[sid]

    def take(self, sid: str, path: str) -> bytes:
        data = self.source(sid).get(path)
        if data is None:
            raise StageError(f"{sid} no trae {path}")
        return data

    def check_elf(self, label: str, data: bytes) -> None:
        if is_static(data):
            return
        need = glibc_required(data)
        if need > self.max_glibc:
            raise StageError(f"{label} pide glibc {'.'.join(map(str, need))}, más nueva que {self.recipe['min_glibc']}")
        self.glibc_seen = max(self.glibc_seen, need)

    def elf(self, prog: dict) -> list[str]:
        data = self.take(prog["from"], prog["path"])
        self.check_elf(prog["name"], data)
        self.put(f"bin/{prog['name']}", data, prog["from"])
        needs, pending = [], list(elf_needed(data))
        while pending:
            name = pending.pop(0)
            if name in SYSTEM_LIBS or f"lib/{name}" in needs:
                continue
            if name not in self.lib_index:
                raise StageError(f"{prog['name']} pide {name} y ningún paquete de la receta la trae")
            sid, lib = self.lib_index[name]
            self.check_elf(name, lib)
            self.put(f"lib/{name}", lib, sid)
            needs.append(f"lib/{name}")
            pending.extend(elf_needed(lib))
        return needs

    def tree(self, sid: str, prefix: str, dest: str, exclude=()) -> list[str]:
        """Copia los archivos de `sid` bajo `prefix` (archivo o carpeta) a `dest`."""
        src = self.source(sid)
        if not prefix.endswith("/"):
            self.put(dest + posixpath.basename(prefix), self.take(sid, prefix), sid)
            return [dest + posixpath.basename(prefix)]
        found = []
        for path in sorted(src.files):
            if path.startswith(prefix) and not path.startswith(tuple(exclude)) and "__pycache__" not in path:
                rel = dest + posixpath.basename(prefix.rstrip("/")) + "/" + path[len(prefix):]
                self.put(rel, src.files[path], sid)
                found.append(rel)
        if not found:
            raise StageError(f"{sid} no trae nada en {prefix}")
        return [dest + posixpath.basename(prefix.rstrip("/")) + "/"]

    def program(self, prog: dict) -> dict:
        if not NAME.match(prog["name"]):
            raise StageError(f"nombre de programa inválido: {prog['name']!r}")
        kind = prog["kind"]
        needs: list[str] = []
        if kind == "elf":
            entry = f"bin/{prog['name']}"
            needs = self.elf(prog)
        elif kind == "perl":
            entry = f"perl/{prog['name']}"
            data = self.take(prog["from"], prog["path"])
            if not data.startswith(b"#!") or b"perl" not in data.split(b"\n", 1)[0]:
                raise StageError(f"{prog['name']} no es un script de Perl")
            self.put(entry, data, prog["from"])
        elif kind == "python":
            if not MAIN.match(prog["main"]):
                raise StageError(f"{prog['name']}: entrada inválida {prog['main']!r}")
            module, function = prog["main"].split(":")
            entry = f"python/miia-run-{prog['name']}"
            self.put(entry, ENTRY_SCRIPT.format(module=module, function=function).encode(), prog["from"])
        else:
            raise StageError(f"{prog['name']}: tipo {kind!r}")
        for item in prog.get("python", []):
            needs += self.tree(item["from"], item["path"], "python/")
        for item in prog.get("data", []):
            needs += self.tree(item["from"], item["path"], posixpath.dirname(item["path"].rstrip("/")) + "/",
                               item.get("exclude", ()))
        out = {"name": prog["name"], "kind": kind, "entry": entry, "needs": needs, "package": prog["from"]}
        if "prefix_env" in prog:
            if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,30}", prog["prefix_env"]) or prog["prefix_env"] in BAD_ENV:
                raise StageError(f"{prog['name']}: variable inválida {prog['prefix_env']!r}")
            out["prefix_env"] = prog["prefix_env"]
        return out

    def licenses(self) -> list[dict]:
        packages = []
        common = self.source("base-files")
        for path in sorted(common.files):
            if path.startswith("usr/share/common-licenses/"):
                self.put("licenses/common-licenses/" + path.rsplit("/", 1)[1], common.files[path], "base-files")
        lines = ["Programas portables de MIIA (ADR 0023): de dónde sale cada uno y dónde está su código",
                 "fuente. Los paquetes de Debian guardan las fuentes de cada versión en",
                 "https://snapshot.debian.org/ y en https://deb.debian.org/debian/pool/.", ""]
        for sid in sorted(self.used):
            spec = self.sources[sid].spec
            text = self._license(self.sources[sid])
            self.put(f"licenses/{sid}.copyright", text, sid)
            packages.append({"id": sid, "version": spec["version"], "url": spec["url"], "sha256": spec["sha256"],
                             "source": spec["source"], "license": f"licenses/{sid}.copyright"})
            lines += [f"{sid} {spec['version']}", f"  binario: {spec['url']}", f"  sha256:  {spec['sha256']}",
                      f"  fuente:  {spec['source']}", ""]
        self.put("licenses/FUENTES.txt", "\n".join(lines).encode(), "base-files")
        return packages

    def _license(self, src: Source) -> bytes:
        lic = src.spec.get("license", {})
        if "file" in lic:
            return self.take(src.id, lic["file"])
        if "note" in lic:
            return (lic["note"] + "\n").encode()
        doc = f"usr/share/doc/{src.id}"
        data = src.get(doc + "/copyright")
        if data is None and doc in src.links:
            # Debian permite que la carpeta sea un enlace a la de un paquete hermano (misma
            # fuente, del que depende): p. ej. libncurses6 -> libtinfo6.
            target = src.links[doc] + "/copyright"
            data = next((o.get(target) for o in self.sources.values() if o.get(target) is not None), None)
        if data is None:
            raise StageError(f"{src.id} no trae {doc}/copyright")
        return data


def load_sources(recipe: dict, files: Path) -> dict[str, Source]:
    out = {}
    for spec in recipe["sources"]:
        path = files / spec["url"].rsplit("/", 1)[1]
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise StageError(f"{path.name}: el SHA-256 no es el de la receta")
        if spec["id"] in out:
            raise StageError(f"fuente repetida: {spec['id']}")
        out[spec["id"]] = Source(spec, data)
    return out


def stage(recipe: dict, files: Path, dest: Path) -> dict:
    root = dest / "portable" / PLATFORM
    if root.exists() and any(root.iterdir()):
        raise StageError(f"{root} no está vacía")
    pack = Pack(recipe, load_sources(recipe, files))
    programs = [pack.program(p) for p in recipe["programs"]]
    packages = pack.licenses()
    catalog = {
        "schema_version": 1, "platform": PLATFORM,
        "min_glibc": ".".join(map(str, pack.glibc_seen)),
        "packages": packages, "programs": programs,
        "files": [{"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
                  for rel, data in sorted(pack.out.items())],
    }
    for rel, data in sorted(pack.out.items()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return catalog


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--files", type=Path, required=True)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--recipe", type=Path, default=RECIPE)
    ap.add_argument("--catalog", type=Path, default=REPO / "config" / "portable.catalog.json")
    args = ap.parse_args(argv)
    sys.path.insert(0, str(REPO))
    from miia.core.schema import load_schema, validate
    try:
        recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
        catalog = stage(recipe, args.files, args.dest)
        validate(catalog, load_schema("portable-catalog"))
    except (OSError, ValueError, StageError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print(f"[stage_portable] {exc}", file=sys.stderr)
        return 1
    args.catalog.write_bytes((json.dumps(catalog, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    size = sum(f["size"] for f in catalog["files"])
    print(f"{len(catalog['programs'])} programas, {len(catalog['files'])} archivos, {size / 1e6:.1f} MB; "
          f"glibc mínima {catalog['min_glibc']}; catálogo en {args.catalog}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
