"""Arma el instalador en un solo archivo, para Windows y para Linux (ADR 0032).

    python deploy/make_single.py dist/publicar/MIIA-SysToolkit-0.1.0.zip --dest dist/publicar

Los dos llevan adentro el zip del release, sin cambios: lo que se verifica es lo mismo. El .exe se
compila con el compilador de C# que ya viene con Windows, así que este paso se hace en Windows. Deja
también los `.sha256`.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = REPO / "installer" / "lanzador"
MANIFEST, ICON = FOLDER / "lanzador.manifest", REPO / "installer" / "miia.ico"
NAME = re.compile(r"^MIIA-SysToolkit-(\d+\.\d+\.\d+)\.zip$")


def linux(package: bytes) -> bytes:
    """El lanzador de shell y, pegado atrás, el zip. `zipfile` lo abre igual: busca desde el final."""
    return (FOLDER / "unico.sh").read_bytes().replace(b"\r\n", b"\n") + package


def windows(package: Path, version: str, out: Path) -> None:
    csc = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.is_file():
        raise SystemExit(f"error: no está el compilador de C# de Windows ({csc})")
    with tempfile.TemporaryDirectory(prefix="miia-unico-") as tmp:
        code = Path(tmp) / "unico.cs"
        code.write_text((FOLDER / "unico.cs").read_text(encoding="utf-8").replace("@VERSION@", version), encoding="utf-8-sig")
        done = subprocess.run([str(csc), "/nologo", "/target:winexe", "/platform:anycpu", "/optimize+", "/warnaserror+",
                               f"/win32icon:{ICON}", f"/win32manifest:{MANIFEST}", f"/resource:{package.resolve()},paquete.zip",
                               "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.IO.Compression.dll",
                               f"/out:{out.resolve()}", str(code)], capture_output=True)
    if done.returncode:
        raise SystemExit(done.stdout.decode(errors="replace"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("zip", type=Path)
    ap.add_argument("--dest", type=Path, required=True)
    args = ap.parse_args(argv)
    match = NAME.match(args.zip.name)
    if not match:
        raise SystemExit("error: se espera el zip del release, MIIA-SysToolkit-X.Y.Z.zip")
    version = match[1]
    args.dest.mkdir(parents=True, exist_ok=True)
    exe, sh = args.dest / f"Instalar-MIIA-{version}.exe", args.dest / f"instalar-miia-{version}.sh"
    for path in (exe, sh):
        if path.exists():
            raise SystemExit(f"error: {path} ya existe: no se sobrescribe")
    windows(args.zip, version, exe)
    sh.write_bytes(linux(args.zip.read_bytes()))
    for path in (exe, sh):
        with open(path, "rb") as fh:
            digest = hashlib.file_digest(fh, "sha256").hexdigest()
        path.with_name(path.name + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii", newline="\n")
        print(f"{path} ({path.stat().st_size / 1e6:.1f} MB)\nsha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
