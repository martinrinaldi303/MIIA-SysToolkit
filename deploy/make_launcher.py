"""Compila `installer/lanzador/Instalar-MIIA.exe`, el instalador con el ícono de MIIA (ADR 0030).

Usa el compilador de C# que ya viene con Windows (.NET Framework 4). El .exe se versiona, así el
paquete se puede armar en cualquier sistema; adentro lleva el hash de su código, y un test revisa
que coincida con el que está en el repo.

Uso, en Windows: python deploy/make_launcher.py
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FOLDER = REPO / "installer" / "lanzador"
EXE = FOLDER / "Instalar-MIIA.exe"
SOURCE, MANIFEST, ICON = FOLDER / "lanzador.cs", FOLDER / "lanzador.manifest", REPO / "installer" / "miia.ico"


def source_hash() -> str:
    h = hashlib.sha256()
    for path in (SOURCE, MANIFEST):
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    h.update(ICON.read_bytes())
    return h.hexdigest()


def main() -> int:
    csc = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.is_file():
        print(f"error: no está el compilador de C# de Windows ({csc})", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="miia-lanzador-") as tmp:
        code, out = Path(tmp) / "lanzador.cs", Path(tmp) / EXE.name
        code.write_text(SOURCE.read_text(encoding="utf-8").replace("@FUENTE@", source_hash()), encoding="utf-8-sig")
        done = subprocess.run([str(csc), "/nologo", "/target:winexe", "/platform:anycpu", "/optimize+", "/warnaserror+",
                               f"/win32icon:{ICON}", f"/win32manifest:{MANIFEST}", f"/out:{out}",
                               "/r:System.Windows.Forms.dll", str(code)], capture_output=True)
        if done.returncode:
            print(done.stdout.decode(errors="replace"), file=sys.stderr)
            return 1
        EXE.write_bytes(out.read_bytes())
    print(f"{EXE.relative_to(REPO)}: {EXE.stat().st_size} bytes, fuente {source_hash()[:16]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
