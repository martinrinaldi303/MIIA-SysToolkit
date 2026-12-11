"""Arma el paquete de Ventoy LiveInjection que agrega el comando `miia` a cada live.

Uso:
    python deploy/build_injection.py live-injection-1.2.tar.gz --sha256 HEX --dest miia_injection.tar.gz

Toma el release OFICIAL de https://github.com/ventoy/LiveInjection (GPL-3.0), verifica su
SHA-256 y reproduce lo que hace su `pack.sh`, con una sola diferencia: se quita el
`chmod -R 777` de `internal/hook.sh`. Ese chmod deja todo lo inyectado escribible por
cualquiera y, como después se copia con `cp -a` sobre carpetas que ya existen (`/usr`,
`/usr/local`), podría cambiarles los permisos. Acá los modos se fijan al empaquetar:
755 para carpetas y ejecutables, 644 para el resto, dueño root.

Segundo cambio: `internal/distro/rhel7/hook.sh` copia su hook a `/lib/dracut/hooks/pre-pivot`,
una ruta fija. Ventoy usa el tipo `rhel7` para Fedora, y desde dracut-ng (Fedora 45, dracut 111)
los hooks están en `/var/lib/dracut/hooks`: la copia fallaba y `miia` no aparecía (VM con el USB
real, 2026-12-10). Se elige la carpeta como ya lo hace `distro/dracut/hook.sh` del mismo release.

El resultado se usa con el Injection Plugin de Ventoy (`/ventoy/ventoy.json`, clave
`injection`). Ventoy lo descomprime en la raíz del initramfs y llama a
`/live_injection_*/hook.sh`. El código de LiveInjection no se guarda en este repositorio:
se lee del release en cada armado. El paquete incluye un NOTICE con la licencia, el
origen y el cambio hecho.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Nombre fijo que busca Ventoy (pack.sh de LiveInjection v1.2).
WORKDIR = "live_injection_7ed136ec_7a61_4b54_adc3_ae494d5106ea"
CHMOD_LINE = "chmod -R 777 /$datadir/sysroot"
SYSROOT = {  # ruta dentro de sysroot -> (archivo del repo, modo)
    "usr/local/bin/miia": (HERE / "live_injection" / "miia", 0o755),
    "usr/share/applications/miia.desktop": (HERE / "live_injection" / "miia.desktop", 0o644),
}
RHEL7_HOOK = "distro/rhel7/hook.sh"
RHEL7_FIXED = "/lib/dracut/hooks/pre-pivot/"
DRACUTDIR_BLOCK = """if [ -d /var/lib/dracut/hooks ]; then
    DRACUTDIR=/var/lib/dracut/hooks
else
    DRACUTDIR=/lib/dracut/hooks
fi
"""
NOTICE = """Este paquete contiene LiveInjection de Ventoy (https://github.com/ventoy/LiveInjection),
release {release}, licencia GNU GPL v3.0. Cambios respecto del original: se quitó la línea
"{chmod}" de hook.sh (los permisos se fijan al empaquetar), y distro/rhel7/hook.sh
elige /var/lib/dracut/hooks o /lib/dracut/hooks como distro/dracut/hook.sh, en lugar de la
ruta fija /lib/dracut/hooks (Fedora 45 usa dracut-ng). El resto (hook.sh y distro/) es el
original con fin de línea LF. Agrega: /usr/local/bin/miia y
/usr/share/applications/miia.desktop (MIIA SysToolkit).
"""


class BuildError(Exception):
    pass


def _lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def read_internal(archive: Path, sha256: str) -> tuple[str, dict[str, bytes]]:
    """(carpeta raíz del release, {ruta relativa a internal/: contenido}) de hook.sh y distro/."""
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256.lower():
        raise BuildError(f"{archive.name}: el SHA-256 no coincide con el indicado")
    files: dict[str, bytes] = {}
    top = None
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar.getmembers():
            parts = m.name.split("/")
            if len(parts) < 3 or parts[1] != "internal" or ".." in parts:
                continue
            top = parts[0]
            rel = "/".join(parts[2:])
            if not (rel == "hook.sh" or rel.startswith("distro/")):
                continue  # 7za*.exe: solo para pack.bat en Windows
            if m.issym() or m.islnk():
                raise BuildError(f"{m.name}: enlace inesperado en el release")
            if m.isfile():
                files[rel] = _lf(tar.extractfile(m).read())
    if "hook.sh" not in files or not any(k.startswith("distro/") for k in files):
        raise BuildError("el archivo no tiene la estructura de LiveInjection (internal/hook.sh, internal/distro/)")
    return top, files


def patch_hook(hook: bytes) -> bytes:
    lines = hook.decode("utf-8").split("\n")
    hits = [i for i, ln in enumerate(lines) if ln.strip() == CHMOD_LINE]
    if len(hits) != 1:
        raise BuildError("hook.sh cambió respecto de v1.2: revisar el chmod antes de usarlo")
    del lines[hits[0]]
    return "\n".join(lines).encode("utf-8")


def patch_rhel7(hook: bytes) -> bytes:
    """Cambia la ruta fija de los hooks de dracut por la que exista (dracut-ng: /var/lib)."""
    text = hook.decode("utf-8")
    lines = text.split("\n")
    path_line = [i for i, ln in enumerate(lines) if ln.startswith("PATH=")]
    if len(path_line) != 1 or text.count(RHEL7_FIXED) != 3 or "DRACUTDIR" in text:
        raise BuildError(f"{RHEL7_HOOK} cambió respecto de v1.2: revisar la ruta de los hooks antes de usarlo")
    lines.insert(path_line[0] + 1, "\n" + DRACUTDIR_BLOCK.rstrip("\n"))
    return "\n".join(lines).replace(RHEL7_FIXED, "$DRACUTDIR/pre-pivot/").encode("utf-8")


def _add(tar: tarfile.TarFile, name: str, data: bytes | None, mode: int) -> None:
    info = tarfile.TarInfo(name)
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    info.mtime = 0
    info.mode = mode
    if data is None:
        info.type = tarfile.DIRTYPE
        tar.addfile(info)
    else:
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))


def _dirs(paths) -> list[str]:
    out = set()
    for p in paths:
        parts = p.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            out.add("/".join(parts[:i]))
    return sorted(out)


def _targz(build) -> bytes:
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tar:
            build(tar)
    return raw.getvalue()


def sysroot_tar() -> bytes:
    def build(tar):
        _add(tar, "sysroot", None, 0o755)
        for d in _dirs(SYSROOT):
            _add(tar, f"sysroot/{d}", None, 0o755)
        for rel, (src, mode) in sorted(SYSROOT.items()):
            _add(tar, f"sysroot/{rel}", _lf(src.read_bytes()), mode)
    return _targz(build)


def build_package(archive: Path, sha256: str) -> bytes:
    top, files = read_internal(archive, sha256)
    files["hook.sh"] = patch_hook(files["hook.sh"])
    if RHEL7_HOOK not in files:
        raise BuildError(f"falta {RHEL7_HOOK}: el release no es el v1.2 esperado")
    files[RHEL7_HOOK] = patch_rhel7(files[RHEL7_HOOK])
    release = top or "?"

    def build(tar):
        _add(tar, WORKDIR, None, 0o755)
        for d in _dirs(files):
            _add(tar, f"{WORKDIR}/{d}", None, 0o755)
        for rel, data in sorted(files.items()):
            _add(tar, f"{WORKDIR}/{rel}", data, 0o755 if rel.endswith(".sh") else 0o644)
        _add(tar, f"{WORKDIR}/sysroot.tar.gz", sysroot_tar(), 0o644)
        _add(tar, f"{WORKDIR}/NOTICE", NOTICE.format(release=release, chmod=CHMOD_LINE).encode("utf-8"), 0o644)
    return _targz(build)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("archive", type=Path, help="live-injection-X.Y.tar.gz oficial")
    ap.add_argument("--sha256", required=True, help="SHA-256 esperado del release")
    ap.add_argument("--dest", required=True, type=Path, help="archivo .tar.gz a crear")
    args = ap.parse_args(argv)
    if args.dest.exists():
        print(f"{args.dest} ya existe: no se sobrescribe", file=sys.stderr)
        return 1
    try:
        data = build_package(args.archive, args.sha256)
    except (BuildError, OSError, tarfile.TarError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    args.dest.write_bytes(data)
    print(f"{args.dest} ({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
