r"""Arma `bin/linux-x86_64/compat/` con OpenSSL 3 de un paquete oficial de Debian (ADR 0022).

    python deploy/stage_compat.py libssl3_VERSION_amd64.deb --sha256 HEX --url URL --dest DIR

`llama-server` (release oficial, compilado en Ubuntu 22.04) pide `libssl.so.3` y
`libcrypto.so.3`. Las distros que pasaron a OpenSSL 4 (Ubuntu 26.10) ya no las traen y MIIA
quedaba sin IA. La unidad lleva una copia que MIIA usa solo si a la distro le faltan.

Antes de correrlo hay que comprobar el paquete contra el repositorio de Debian:
la firma de `InRelease` (clave publicada en ftp-master.debian.org), el hash de `Packages.xz`
que figura ahí y el hash del `.deb` que figura en `Packages.xz`. Ese hash es `--sha256`.

- Verifica el SHA-256 del paquete antes de abrirlo.
- Lee el `.deb` (formato ar) y su `data.tar.xz` en memoria; no extrae nada más que
  `libssl.so.3`, `libcrypto.so.3` y el archivo de copyright (licencia Apache 2.0).
- Comprueba que sea `libssl3` para amd64, que las dos bibliotecas dependan solo de glibc y
  entre sí, y que no pidan una glibc más nueva que `--max-glibc` (la del release).
- Escribe en `DIR/compat/` (tiene que no existir o estar vacía) las dos bibliotecas, el
  copyright de Debian y el texto completo de la licencia Apache 2.0, que la licencia exige
  entregar junto con las bibliotecas (`deploy/licenses/Apache-2.0.txt`). Imprime la entrada
  `compat_libs` del catálogo.

No escribe en la unidad por su cuenta: el destino lo elige quien lo corre (y en `D:` solo
con aprobación).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

try:
    from deploy.stage_llama import GLIBC_PARTS, StageError, elf_needed, glibc_required
except ImportError:  # corrido como script (también con -I): python -I deploy/stage_compat.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from stage_llama import GLIBC_PARTS, StageError, elf_needed, glibc_required

PACKAGE = "libssl3"
LIBDIR = "usr/lib/x86_64-linux-gnu/"
LIBS = ("libcrypto.so.3", "libssl.so.3")
COPYRIGHT = "usr/share/doc/libssl3/copyright"
LICENSE_NAME = "openssl-copyright.txt"
APACHE_TEXT = Path(__file__).resolve().parent / "licenses" / "Apache-2.0.txt"
URL = re.compile(r"^https://deb\.debian\.org/[A-Za-z0-9._~/+-]{1,200}\.deb$")


def read_ar(data: bytes) -> dict[str, bytes]:
    """Miembros de un archivo ar (el contenedor de un .deb)."""
    if not data.startswith(b"!<arch>\n"):
        raise StageError("no es un paquete .deb (falta la firma ar)")
    members, pos = {}, 8
    while pos + 60 <= len(data):
        header = data[pos:pos + 60]
        if header[58:60] != b"`\n":
            raise StageError("encabezado ar inválido")
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58].decode("ascii").strip())
        members[name] = data[pos + 60:pos + 60 + size]
        pos += 60 + size + (size % 2)
    return members


def _tar_xz(members: dict[str, bytes], prefix: str) -> tarfile.TarFile:
    name = next((n for n in members if n.startswith(prefix + ".tar")), None)
    if name is None:
        raise StageError(f"el paquete no trae {prefix}.tar")
    if name != prefix + ".tar.xz":
        raise StageError(f"{name}: solo se aceptan paquetes con xz (los de Debian); Python 3.12 no lee zstd")
    return tarfile.open(fileobj=io.BytesIO(members[name]), mode="r:xz")


def read_control(members: dict[str, bytes]) -> dict[str, str]:
    with _tar_xz(members, "control") as tar:
        for member in tar.getmembers():
            if member.isfile() and member.name.lstrip("./") == "control":
                text = tar.extractfile(member).read().decode("utf-8")
                return dict(re.findall(r"^([A-Za-z-]+): (.*)$", text, re.M))
    raise StageError("el paquete no trae el archivo control")


def read_payload(members: dict[str, bytes]) -> dict[str, bytes]:
    """{nombre: contenido} de las dos bibliotecas y el copyright, como archivos comunes."""
    wanted = {LIBDIR + lib: lib for lib in LIBS} | {COPYRIGHT: LICENSE_NAME}
    found = {}
    with _tar_xz(members, "data") as tar:
        for member in tar.getmembers():
            path = member.name[2:] if member.name.startswith("./") else member.name
            if path in wanted:
                if not member.isfile():
                    raise StageError(f"{path} no es un archivo común en el paquete")
                found[wanted[path]] = tar.extractfile(member).read()
    absent = sorted(set(wanted.values()) - set(found))
    if absent:
        raise StageError(f"el paquete no trae: {', '.join(absent)}")
    return found


def check_libs(files: dict[str, bytes], max_glibc: tuple[int, ...]) -> None:
    for lib in LIBS:
        extra = [n for n in elf_needed(files[lib]) if n not in GLIBC_PARTS and n not in LIBS]
        if extra:
            raise StageError(f"{lib} pide bibliotecas que la unidad no lleva: {', '.join(extra)}")
        need = glibc_required(files[lib])
        if need > max_glibc:
            raise StageError(f"{lib} pide glibc {'.'.join(map(str, need))}, más nueva que la del release")


def read_apache(path: Path) -> bytes:
    text = path.read_bytes()
    head = text[:200].decode("utf-8", "replace").split()
    if head[:5] != ["Apache", "License", "Version", "2.0,", "January"]:
        raise StageError(f"{path} no es el texto de la licencia Apache 2.0")
    return text


def stage(deb: Path, sha256: str, url: str, dest: Path, max_glibc: str = "2.34",
          apache: Path = APACHE_TEXT) -> dict:
    apache_text = read_apache(apache)
    data = deb.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256.lower():
        raise StageError(f"el SHA-256 del paquete no coincide: {digest}")
    if not URL.match(url):
        raise StageError("la URL tiene que ser del repositorio oficial (https://deb.debian.org/…/.deb)")
    out = dest / "compat"
    if out.exists() and any(out.iterdir()):
        raise StageError(f"{out} no está vacío")
    members = read_ar(data)
    control = read_control(members)
    if control.get("Package") != PACKAGE or control.get("Architecture") != "amd64":
        raise StageError(f"se esperaba {PACKAGE} para amd64 y el paquete es "
                         f"{control.get('Package')} para {control.get('Architecture')}")
    files = read_payload(members)
    check_libs(files, tuple(int(x) for x in max_glibc.split(".")))
    out.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (out / name).write_bytes(content)
    (out / "Apache-2.0.txt").write_bytes(apache_text)
    return {
        "package": PACKAGE,
        "version": control["Version"],
        "url": url,
        "sha256": digest,
        "files": [{"name": lib, "sha256": hashlib.sha256(files[lib]).hexdigest()} for lib in LIBS],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("deb", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--dest", type=Path, required=True, help="la carpeta bin/linux-x86_64")
    parser.add_argument("--max-glibc", default="2.34")
    args = parser.parse_args(argv)
    try:
        entry = stage(args.deb, args.sha256, args.url, args.dest, args.max_glibc)
    except (StageError, OSError, tarfile.TarError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{PACKAGE} {entry['version']}: {len(entry['files'])} bibliotecas en {args.dest / 'compat'}",
          file=sys.stderr)
    print(json.dumps(entry, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
