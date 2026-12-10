"""Arma `bin/linux-x86_64/` a partir del release oficial de llama.cpp (ADR 0010).

    python deploy/stage_llama.py ARCHIVO.tar.gz --sha256 HEX --release bNNNNN --dest DIR

- Verifica el SHA-256 del archivo antes de abrirlo (el publicado por GitHub).
- Lee el `.tar.gz` en memoria: no extrae nada salvo los archivos elegidos.
- Elige `llama-server`, las bibliotecas que pide (DT_NEEDED, de forma transitiva) y los
  backends de CPU `libggml-cpu-*.so`, que ggml carga al arrancar según el procesador.
- Los enlaces simbólicos del release se resuelven: cada biblioteca se escribe con el
  nombre que se pide (`libllama.so.1`), porque exFAT no guarda enlaces.
- Lo que el release no trae y no es glibc queda en `system_libs` (libgomp, OpenSSL…).
- Imprime la entrada `llama_server` del catálogo, con el hash de cada archivo.

`DIR` tiene que no existir o estar vacío. No escribe en la unidad por su cuenta: el destino
lo elige quien lo corre (y en `D:` solo con aprobación).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import struct
import sys
import tarfile
from pathlib import Path

ENTRY = "llama-server"
CPU_BACKEND = re.compile(r"^libggml-cpu-[a-z0-9_]+\.so$")
# Backend de GPU: se carga con dlopen solo si la distro tiene sus bibliotecas (libvulkan).
GPU_BACKEND = re.compile(r"^libggml-vulkan\.so$")
# Partes de glibc: se controlan con min_glibc, no como bibliotecas sueltas.
GLIBC_PARTS = {"libc.so.6", "libm.so.6", "ld-linux-x86-64.so.2", "libpthread.so.0", "libdl.so.2", "librt.so.1"}
SONAME = re.compile(r"^(llama-server|lib[A-Za-z0-9_+-]{1,40}\.so(\.[0-9]{1,3}){0,3})$")


class StageError(Exception):
    pass


def elf_needed(data: bytes) -> list[str]:
    """DT_NEEDED de un ELF64 little-endian, leyendo la tabla de secciones."""
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise StageError("no es un ELF64 little-endian")
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", data, 0x3A)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
    needed = []
    for _name, typ, _flags, _addr, off, size, link, _info, _align, _entsize in sections:
        if typ != 6:  # SHT_DYNAMIC
            continue
        stroff = sections[link][4]
        for pos in range(off, off + size, 16):
            tag, val = struct.unpack_from("<qQ", data, pos)
            if tag == 0:
                break
            if tag == 1:  # DT_NEEDED
                end = data.index(b"\0", stroff + val)
                needed.append(data[stroff + val:end].decode("ascii"))
    return needed


def glibc_required(data: bytes) -> tuple[int, ...]:
    versions = re.findall(rb"GLIBC_(2\.[0-9]+(?:\.[0-9]+)?)\0", data)
    return max((tuple(int(x) for x in v.decode().split(".")) for v in versions), default=(2, 0))


def read_release(archive: Path) -> dict[str, bytes]:
    """{nombre base: contenido} con los enlaces simbólicos ya resueltos dentro del release."""
    files, links = {}, {}
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            name = posixpath.basename(member.name)
            if member.isfile():
                files[name] = tar.extractfile(member).read()
            elif member.issym():
                links[name] = posixpath.basename(member.linkname)
    for name in links:
        target, seen = name, set()
        while target in links:
            if target in seen:
                raise StageError(f"enlace circular en el release: {name}")
            seen.add(target)
            target = links[target]
        if target in files:
            files[name] = files[target]
    return files


def _closure(files: dict[str, bytes], roots: list[str], chosen: dict[str, bytes], system: list[str]) -> None:
    pending = list(roots)
    while pending:
        name = pending.pop(0)
        if name in chosen or name in system or name in GLIBC_PARTS:
            continue
        if not SONAME.match(name):
            raise StageError(f"nombre de biblioteca inesperado: {name!r}")
        if name not in files:
            system.append(name)
            continue
        chosen[name] = files[name]
        pending.extend(elf_needed(files[name]))


def select(files: dict[str, bytes]) -> tuple[dict[str, bytes], list[str], list[str], tuple[int, ...]]:
    """Devuelve (archivos, bibliotecas obligatorias de la distro, bibliotecas solo para GPU, glibc)."""
    if ENTRY not in files:
        raise StageError("el release no trae llama-server")
    chosen, system = {}, []
    _closure(files, [ENTRY] + sorted(n for n in files if CPU_BACKEND.match(n)), chosen, system)
    gpu_system: list[str] = []
    _closure(files, sorted(n for n in files if GPU_BACKEND.match(n)), chosen, gpu_system)
    gpu_only = sorted(n for n in gpu_system if n not in system)
    glibc = max(glibc_required(data) for data in chosen.values())
    return chosen, sorted(system), gpu_only, glibc


def stage(archive: Path, sha256: str, release: str, dest: Path) -> dict:
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != sha256.lower():
        raise StageError(f"el SHA-256 del archivo no coincide: {digest}")
    if dest.exists() and any(dest.iterdir()):
        raise StageError(f"{dest} no está vacío")
    chosen, system, gpu_libs, glibc = select(read_release(archive))
    dest.mkdir(parents=True, exist_ok=True)
    entries = []
    for name in sorted(chosen):
        (dest / name).write_bytes(chosen[name])
        entries.append({"name": name, "sha256": hashlib.sha256(chosen[name]).hexdigest()})
    return {
        "release": release,
        "archive": archive.name,
        "archive_sha256": digest,
        "source_url": f"https://github.com/ggml-org/llama.cpp/releases/tag/{release}",
        "min_glibc": ".".join(str(x) for x in glibc[:2]),
        "system_libs": system,
        **({"gpu_libs": gpu_libs} if any(GPU_BACKEND.match(n) for n in chosen) else {}),
        "files": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--release", required=True)
    parser.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        entry = stage(args.archive, args.sha256, args.release, args.dest)
    except (StageError, OSError, tarfile.TarError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    total = sum((args.dest / f["name"]).stat().st_size for f in entry["files"])
    print(f"{len(entry['files'])} archivos, {total / 1e6:.1f} MB en {args.dest}", file=sys.stderr)
    print(json.dumps(entry, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
