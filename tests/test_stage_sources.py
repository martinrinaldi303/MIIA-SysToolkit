"""Paquete de fuentes de los programas portables (deploy/stage_sources.py), sin red."""

import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from deploy import stage_notices
from deploy import stage_sources as src

TAR = b"codigo"
DSC = f"Format: 3.0\nChecksums-Sha1:\n aa 6 x_1.orig.tar.gz\nChecksums-Sha256:\n {hashlib.sha256(TAR).hexdigest()} 6 x_1.orig.tar.gz\nFiles:\n bb 6 x_1.orig.tar.gz\n"


def server(tar=TAR, dsc=DSC.encode(), tar_name="x_1.orig.tar.gz"):
    sha = {hashlib.sha1(d).hexdigest(): (n, d) for n, d in ((tar_name, tar), ("x_1-1.dsc", dsc))}
    listing = json.dumps({"fileinfo": {h: [{"name": n, "size": len(d)}] for h, (n, d) in sha.items()}})

    def get(url):
        return listing.encode() if "/mr/package/" in url else sha[url.rsplit("/", 1)[1]][1]
    return get


class Sources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)

    def test_every_portable_program_has_a_known_source(self):
        debian, github = src.wanted(json.loads(src.CATALOG.read_text(encoding="utf-8")))
        self.assertIn(("gddrescue", "1.27-1"), debian)
        self.assertIn(("libewf", "20140813-1"), debian)      # sin el +b1 de la recompilación
        self.assertEqual([n for n, _ in github], ["nvme-cli-v3.3.tar.gz", "rizin-src-v0.9.1.tar.xz",
                                                  "volatility3-v2.28.2.tar.gz"])

    def test_verified_files_are_saved(self):
        self.assertEqual(src.download_debian("x", "1-1", self.dest, server()), ["x_1-1.dsc", "x_1.orig.tar.gz"])
        self.assertEqual((self.dest / "x_1.orig.tar.gz").read_bytes(), TAR)

    def test_a_file_that_does_not_match_the_dsc_is_rejected(self):
        with self.assertRaises(src.SourceError):
            src.download_debian("x", "1-1", self.dest, server(tar=b"otra cosa"))

    def test_names_with_paths_are_rejected(self):
        with self.assertRaises(src.SourceError):
            src.download_debian("x", "1-1", self.dest, server(tar_name="../x"))

    def test_what_is_already_there_is_not_downloaded_again(self):
        (self.dest / "a.tar.gz").write_bytes(TAR)
        (self.dest / "b.tar.gz").write_bytes(b"cortado")
        good = hashlib.sha256(TAR).hexdigest()
        (self.dest / "SHA256SUMS").write_text(f"{good}  a.tar.gz\n{good}  b.tar.gz\n", encoding="utf-8")
        self.assertEqual(src.known(self.dest), {"a.tar.gz": TAR})


class Notices(unittest.TestCase):
    def test_licenses_are_collected_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "x.tar.gz"
            files = {"x-1/LICENSE": b"MIT de X\n", "x-1/lib/COPYING": b"MIT de X", "x-1/tests/LICENSE": b"de las pruebas",
                     "x-1/LICENSES/BSD.txt": b"BSD", "x-1/main.c": b"int main;"}
            with tarfile.open(archive, "w:gz") as tar:
                for name, data in files.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            text = stage_notices.notices("X", [archive])
        self.assertEqual(text.count("MIT de X"), 1)
        self.assertIn("x-1/LICENSE, x-1/lib/COPYING", text)
        self.assertIn("BSD", text)
        self.assertNotIn("de las pruebas", text)
        self.assertNotIn("int main", text)


if __name__ == "__main__":
    unittest.main()
