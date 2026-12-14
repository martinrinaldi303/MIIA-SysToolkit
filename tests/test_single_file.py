"""Instalador en un solo archivo (ADR 0032)."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from deploy import make_single
from installer import package

SOURCE = (make_single.FOLDER / "unico.cs").read_text(encoding="utf-8")


def sample(script: str = "echo hola") -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("MIIA-SysToolkit-9.9.9/instalar.sh", script + "\n")
    return data.getvalue()


class SingleFile(unittest.TestCase):
    def test_the_linux_one_is_also_a_zip(self):
        data = make_single.linux(sample())
        self.assertTrue(data.startswith(b"#!/bin/sh\n"))
        self.assertNotIn(b"\r", data[:1000])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(), ["MIIA-SysToolkit-9.9.9/instalar.sh"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "necesita Linux")
    def test_the_linux_one_runs_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            for script, code in (('echo "opciones: $*"', 0), ("exit 7", 7)):
                path = Path(tmp) / "instalar.run"
                path.write_bytes(make_single.linux(sample(script)))
                work = Path(tmp) / "tmp"
                work.mkdir(exist_ok=True)
                r = subprocess.run(["sh", str(path), "--idioma", "en"], capture_output=True, text=True,
                                   env={**os.environ, "TMPDIR": str(work)}, timeout=60)
                self.assertEqual(r.returncode, code, r.stderr)
                if code == 0:
                    self.assertIn("opciones: --idioma en", r.stdout)
                self.assertEqual(list(work.iterdir()), [])

    @unittest.skipUnless(sys.platform.startswith("linux"), "necesita Linux")
    def test_a_cut_download_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instalar.run"
            path.write_bytes(make_single.linux(sample())[:-40])
            r = subprocess.run(["sh", str(path)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2)
            self.assertIn("incompleto", r.stderr)

    def test_the_windows_one_extracts_to_a_private_folder(self):
        self.assertIn("SetAccessRuleProtection(true, false)", SOURCE)
        self.assertIn("destino.StartsWith(limite", SOURCE)
        self.assertLess(SOURCE.index("IsInRole(WindowsBuiltInRole.Administrator)"), SOURCE.index("carpeta = CarpetaPrivada()"))

    def test_downloads_next_to_the_installer(self):
        pkg = package.Package(Path("x"), "1", "", {})
        self.assertEqual(pkg.downloads, Path("x/descargas"))
        self.addCleanup(setattr, package, "downloads_dir", None)
        package.downloads_dir = Path("y")
        self.assertEqual(pkg.downloads, Path("y"))


if __name__ == "__main__":
    unittest.main()
