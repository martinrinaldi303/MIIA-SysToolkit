r"""Arma el paquete de release del instalador (ADR 0024).

    python deploy/make_release.py --python python-3.14.11-embed-amd64.zip \
        --liveinjection live-injection-1.2.tar.gz --bin DIR --portable DIR --dest dist

- `--python`: el Python embebible oficial de python.org, para Windows. `--liveinjection`: el
  release oficial de Ventoy LiveInjection. Los dos tienen el SHA-256 fijo acá abajo.
- `--bin`: `bin/linux-x86_64` armada con `stage_llama.py` y `stage_compat.py`. Se copian solo
  los archivos del catálogo de modelos, verificados.
- `--portable`: `portable/linux-x86_64` armada con `stage_portable.py`, contra su catálogo.

Deja en `--dest` el zip y su `.sha256`, que se publica en la página del release. El runtime y
el paquete se firman con la clave de `deploy/signing_key.py`, que no se copia. Con los mismos
insumos sale el mismo zip, byte a byte. No incluye Ventoy ni modelos: los baja el instalador.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from deploy import build_bundle, build_injection, ventoy_config  # noqa: E402
from installer import package, ventoy  # noqa: E402
from installer.download import Asset, is_valid  # noqa: E402
from miia import __version__  # noqa: E402
from miia.core import ed25519, integrity  # noqa: E402

PYTHON = Asset("python-3.14.11-embed-amd64.zip",
               "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip",
               "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964", 12663205)
LIVEINJECTION = Asset("live-injection-1.2.tar.gz",
                      "https://github.com/ventoy/LiveInjection/releases/download/v1.2/live-injection-1.2.tar.gz",
                      "60127db8c122989341f5b3a2ef9047c119206ad5abb576ca9c12fd750f6a4b54", 945460)
PLATFORM = "linux-x86_64"
COMPAT_TEXTS = ("Apache-2.0.txt", "openssl-copyright.txt")   # los escribe stage_compat
STATIC_NOTICES = ("nvme-cli", "rizin")
EPOCH = (2026, 1, 1, 0, 0, 0)
EXECUTABLE = (".sh",)


class ReleaseError(Exception):
    pass


def _require(path: Path, asset: Asset) -> None:
    if not is_valid(path, asset):
        raise ReleaseError(f"{path} no es el {asset.name} oficial ({asset.url})")


def _copy_verified(src: Path, dest: Path, sha256: str) -> None:
    try:
        data = src.read_bytes()
    except OSError as exc:
        raise ReleaseError(f"falta {src}") from exc
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ReleaseError(f"{src} no coincide con el catálogo")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def copy_bin(src: Path, dest: Path, catalog: dict) -> None:
    server = catalog["llama_server"]
    for f in server["files"]:
        _copy_verified(src / f["name"], dest / f["name"], f["sha256"])
    for f in server["compat_libs"]["files"]:
        _copy_verified(src / "compat" / f["name"], dest / "compat" / f["name"], f["sha256"])
    for name in COMPAT_TEXTS:      # sin hash en el catálogo: son los textos de las licencias
        shutil.copyfile(src / "compat" / name, dest / "compat" / name)
    shutil.copyfile(REPO / "deploy" / "licenses" / "llama.cpp.txt", dest / "LICENCIAS.txt")


def copy_portable(src: Path, dest: Path, catalog: dict) -> None:
    for f in catalog["files"]:
        _copy_verified(src / f["path"], dest / f["path"], f["sha256"])
    for name in STATIC_NOTICES:    # lo que traen adentro los binarios estáticos (docs/licencias.md)
        (dest / "licenses").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / "deploy" / "licenses" / f"{name}.txt", dest / "licenses" / f"{name}.incluye.txt")


def readme(template: str, fingerprint: str, models: list[dict]) -> str:
    assets = [(a.name, a.url) for a in (ventoy.WINDOWS, ventoy.LINUX)]
    assets += [(m["file"], m["source_url"]) for m in models]
    downloads = "\n".join(f"    {url}" for _, url in assets)
    tested = ", ".join(name.rsplit(".", 1)[0] for name in ventoy_config.TESTED)
    return template.format(version=__version__, fingerprint=fingerprint, ventoy=ventoy.VERSION,
                           downloads=downloads, tested=tested)


def assemble(root: Path, secret: bytes, python_zip: Path, injection: bytes, bin_dir: Path,
             portable_dir: Path) -> str:
    """Arma la carpeta del paquete en `root` (vacía) y la firma. Devuelve la huella."""
    root.mkdir(parents=True)
    miia = root / "MIIA"
    build_bundle.build(miia, secret)
    models = json.loads((REPO / "config" / "models.catalog.json").read_text(encoding="utf-8"))
    portable = json.loads((REPO / "config" / "portable.catalog.json").read_text(encoding="utf-8"))
    copy_bin(bin_dir, miia / "bin" / PLATFORM, models)
    copy_portable(portable_dir, miia / "portable" / PLATFORM, portable)
    (root / "ventoy").mkdir()
    (root / package.INJECTION).write_bytes(injection)
    with zipfile.ZipFile(python_zip) as z:
        z.extractall(root / "python")
    (root / "installer").mkdir()
    for src in sorted([*(REPO / "installer").glob("*.py"), REPO / "installer" / "ventanas.ps1"]):
        (root / "installer" / src.name).write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
    for name in ("miia.ico", "miia.png"):       # binarios: tal cual
        (root / "installer" / name).write_bytes((REPO / "installer" / name).read_bytes())
    (root / "deploy").mkdir()
    (root / "deploy" / "ventoy_config.py").write_bytes(
        (REPO / "deploy" / "ventoy_config.py").read_bytes().replace(b"\r\n", b"\n"))
    launch = REPO / "installer" / "launch"
    for name in ("instalar.py", "instalar.sh"):
        (root / name).write_bytes((launch / name).read_bytes().replace(b"\r\n", b"\n"))
    (root / "ejemplos").mkdir()
    for src in sorted((launch / "ejemplos").iterdir()):
        (root / "ejemplos" / src.name).write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
    (root / "Instalar-MIIA.exe").write_bytes((REPO / "installer" / "lanzador" / "Instalar-MIIA.exe").read_bytes())
    cmd = (launch / "Instalar-alternativo.cmd").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (root / "Instalar-alternativo.cmd").write_bytes(cmd)
    (root / "LICENSE").write_bytes((REPO / "LICENSE").read_bytes().replace(b"\r\n", b"\n"))
    text = readme((launch / "LEEME.txt").read_text(encoding="utf-8"),
                  integrity.fingerprint(ed25519.public_key(secret)), models["models"])
    # Con BOM y CRLF, el Bloc de notas de cualquier Windows lo muestra bien.
    (root / "LEEME.txt").write_bytes(text.replace("\n", "\r\n").encode("utf-8-sig"))
    return package.sign(root, secret, __version__)


def write_zip(root: Path, dest: Path) -> str:
    """Zip reproducible: orden fijo, fechas fijas y permisos según la extensión."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f"{root.name}/{path.relative_to(root).as_posix()}", EPOCH)
            info.create_system = 3
            info.external_attr = (0o100755 if path.suffix in EXECUTABLE else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes(), compresslevel=9)
    h = hashlib.sha256()
    with open(dest, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--python", type=Path, required=True)
    ap.add_argument("--liveinjection", type=Path, required=True)
    ap.add_argument("--bin", type=Path, required=True)
    ap.add_argument("--portable", type=Path, required=True)
    ap.add_argument("--dest", type=Path, default=REPO / "dist")
    ap.add_argument("--clave", type=Path, default=build_bundle.DEFAULT_KEY)
    args = ap.parse_args(argv)
    name = f"MIIA-SysToolkit-{__version__}"
    out = args.dest / f"{name}.zip"
    try:
        if out.exists():
            raise ReleaseError(f"{out} ya existe: no se sobrescribe")
        secret = build_bundle.read_key(args.clave)
        if ed25519.public_key(secret).hex() != package.RELEASE_KEY:
            raise ReleaseError("la clave no es la que espera el instalador (installer/package.py, RELEASE_KEY)")
        _require(args.python, PYTHON)
        _require(args.liveinjection, LIVEINJECTION)
        injection = build_injection.build_package(args.liveinjection, LIVEINJECTION.sha256)
        args.dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="miia-release-") as tmp:
            root = Path(tmp) / name
            fingerprint = assemble(root, secret, args.python, injection, args.bin, args.portable)
            package.load(root)      # lo mismo que va a hacer el instalador
            digest = write_zip(root, out)
    except (ReleaseError, build_injection.BuildError, OSError, ValueError, zipfile.BadZipFile,
            package.InstallerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    (args.dest / f"{name}.zip.sha256").write_text(f"{digest}  {name}.zip\n", encoding="ascii", newline="\n")
    print(f"{out} ({out.stat().st_size / 1e6:.1f} MB)\nsha256 {digest}\nhuella de la firma: {fingerprint}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
