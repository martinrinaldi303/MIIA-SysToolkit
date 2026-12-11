"""deploy/stage_portable.py y deploy/resolve_portable.py: programas portables de la unidad (ADR 0023)."""
import hashlib
import json
import lzma
import struct
import tempfile
import unittest
from pathlib import Path

from deploy import resolve_portable as rp
from deploy import stage_portable as sp
from deploy.stage_llama import StageError
from miia.core import portable
from miia.core.schema import load_schema, validate
from tests.test_stage_compat import ar, tar_xz
from tests.test_stage_llama import fake_elf

LIB = "./usr/lib/x86_64-linux-gnu/"


def dyn_elf(needed: list[str], glibc: str = "2.34") -> bytes:
    """fake_elf con máquina x86-64 y un PT_DYNAMIC, como un ejecutable dinámico real."""
    data = bytearray(fake_elf(needed, glibc))
    struct.pack_into("<H", data, 0x12, 0x3E)
    phoff = len(data)
    struct.pack_into("<Q", data, 0x20, phoff)
    struct.pack_into("<HH", data, 0x36, 56, 1)
    return bytes(data) + struct.pack("<IIQQQQQQ", 2, 0, 0, 0, 0, 0, 0, 0)


def static_elf() -> bytes:
    data = bytearray(64)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", data, 0x12, 0x3E)
    return bytes(data) + b"GLIBC_2.99\0"   # en un estático no se mira la glibc


def deb(path: Path, package: str, files: dict[str, bytes], links: dict[str, str] | None = None,
        version: str = "1.0-1", arch: str = "amd64") -> dict:
    control = f"Package: {package}\nVersion: {version}\nArchitecture: {arch}\n".encode()
    path.write_bytes(ar({"debian-binary": b"2.0\n", "control.tar.xz": tar_xz({"./control": control}),
                         "data.tar.xz": tar_xz(files, links)}))
    return {"id": package, "kind": "deb", "version": version, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "url": f"https://deb.debian.org/debian/pool/main/x/{package}/{path.name}", "source": f"{package} {version}"}


class Stage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.files = self.base / "files"
        self.files.mkdir()
        self.sources = [
            deb(self.files / "tool_1.0-1_amd64.deb", "tool", {
                "./usr/bin/tool": dyn_elf(["libfoo.so.1", "libc.so.6", "libstdc++.so.6"]),
                "./usr/bin/report": b"#!/usr/bin/perl\nuse strict;\nprint 1;\n",
                "./usr/share/doc/tool/copyright": b"License: GPL-2+\n"}),
            deb(self.files / "libfoo1_1.0-1_amd64.deb", "libfoo1", {
                LIB + "libfoo.so.1.0.0": dyn_elf(["libbar.so.2", "libc.so.6"]),
                "./usr/share/doc/libfoo1/copyright": b"License: MIT\n"}, {LIB + "libfoo.so.1": "libfoo.so.1.0.0"}),
            deb(self.files / "libbar2_1.0-1_amd64.deb", "libbar2", {
                "./lib/x86_64-linux-gnu/libbar.so.2": dyn_elf(["libc.so.6"], glibc="2.36")},
                {"./usr/share/doc/libbar2": "libfoo1"}),
            deb(self.files / "python3-mod_1.0-1_all.deb", "python3-mod", {
                "./usr/lib/python3/dist-packages/mod/__init__.py": b"def main():\n    return 0\n",
                "./usr/lib/python3/dist-packages/mod/__pycache__/x.pyc": b"x",
                "./usr/share/doc/python3-mod/copyright": b"License: BSD\n"}, arch="all"),
            deb(self.files / "base-files_12_amd64.deb", "base-files", {
                "./usr/share/common-licenses/GPL-2": b"GNU GENERAL PUBLIC LICENSE\n",
                "./usr/share/doc/base-files/copyright": b"base-files\n"}),
        ]
        static = self.files / "static-tool-x86_64"
        static.write_bytes(static_elf())
        self.sources.append({"id": "static-tool", "kind": "file", "version": "3.3", "source": "github",
                             "url": "https://github.com/x/y/releases/download/v3.3/static-tool-x86_64",
                             "sha256": hashlib.sha256(static.read_bytes()).hexdigest(),
                             "license": {"note": "GPL-2.0"}})
        self.recipe = {"min_glibc": "2.36", "sources": self.sources, "programs": [
            {"name": "tool", "kind": "elf", "from": "tool", "path": "usr/bin/tool"},
            {"name": "report", "kind": "perl", "from": "tool", "path": "usr/bin/report"},
            {"name": "modrun", "kind": "python", "from": "python3-mod", "main": "mod:main",
             "python": [{"from": "python3-mod", "path": "usr/lib/python3/dist-packages/mod/"}]},
            {"name": "st", "kind": "elf", "from": "static-tool", "path": "static-tool-x86_64", "prefix_env": "ST_PREFIX"},
        ]}

    def stage(self):
        return sp.stage(self.recipe, self.files, self.base / "MIIA")

    def test_stages_the_library_closure_scripts_and_licenses_with_a_valid_catalog(self):
        catalog = self.stage()
        validate(catalog, load_schema("portable-catalog"))
        programs = {p["name"]: p for p in catalog["programs"]}
        self.assertEqual(programs["tool"]["needs"], ["lib/libfoo.so.1", "lib/libbar.so.2"])  # sin libc ni libstdc++
        self.assertEqual(programs["st"]["needs"], [])
        self.assertEqual(programs["st"]["prefix_env"], "ST_PREFIX")
        self.assertEqual(programs["modrun"]["entry"], "python/miia-run-modrun")
        self.assertEqual(programs["modrun"]["needs"], ["python/mod/"])
        root = self.base / "MIIA" / "portable" / "linux-x86_64"
        paths = {f["path"] for f in catalog["files"]}
        self.assertIn("python/mod/__init__.py", paths)
        self.assertFalse(any("__pycache__" in p for p in paths))
        self.assertIn("licenses/common-licenses/GPL-2", paths)
        self.assertEqual((root / "licenses" / "libbar2.copyright").read_bytes(), b"License: MIT\n")  # enlace al hermano
        self.assertIn(b"tool 1.0-1", (root / "licenses" / "FUENTES.txt").read_bytes())
        for f in catalog["files"]:
            self.assertEqual(hashlib.sha256((root / f["path"]).read_bytes()).hexdigest(), f["sha256"])
        self.assertEqual(catalog["min_glibc"], "2.36")
        # Lo que sale lo carga MIIA tal cual.
        cat_file = self.base / "portable.catalog.json"
        cat_file.write_text(json.dumps(catalog), encoding="utf-8")
        loaded = portable.load_catalog(cat_file)
        self.assertEqual(loaded.files_of("modrun"), ["python/miia-run-modrun", "python/mod/__init__.py"])
        self.assertEqual(portable.available(loaded, root, ["tool", "st", "report"], lambda n: "/usr/bin/" + n),
                         ["report", "st", "tool"])

    def test_refuses_a_tampered_source_a_missing_library_and_a_newer_glibc(self):
        self.sources[0]["sha256"] = "0" * 64
        with self.assertRaises(StageError):
            self.stage()
        self.setUp()
        self.recipe["sources"] = [s for s in self.sources if s["id"] != "libbar2"]
        with self.assertRaisesRegex(StageError, "libbar.so.2"):
            self.stage()
        self.setUp()
        self.recipe["min_glibc"] = "2.35"
        with self.assertRaisesRegex(StageError, "glibc 2.36"):
            self.stage()

    def test_refuses_a_non_empty_destination_and_bad_names(self):
        (self.base / "MIIA" / "portable" / "linux-x86_64").mkdir(parents=True)
        (self.base / "MIIA" / "portable" / "linux-x86_64" / "x").write_text("x")
        with self.assertRaises(StageError):
            self.stage()
        self.setUp()
        self.recipe["programs"][3]["prefix_env"] = "LD_PRELOAD"
        with self.assertRaises(StageError):
            self.stage()
        self.setUp()
        self.recipe["programs"][2]["main"] = "mod:main; import os"
        with self.assertRaises(StageError):
            self.stage()


class Resolve(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.index = Path(tmp.name)

    def suite(self, name: str, packages: str, tamper: bool = False) -> None:
        d = self.index / name
        d.mkdir()
        data = lzma.compress(packages.encode())
        (d / "Packages.xz").write_bytes(data)
        sha = hashlib.sha256(data if not tamper else b"otro").hexdigest()
        (d / "InRelease").write_text(f"SHA256:\n {sha} {len(data)} main/binary-amd64/Packages.xz\n", encoding="utf-8")

    @staticmethod
    def stanza(name: str, depends: str = "", version: str = "1.0") -> str:
        dep = f"Depends: {depends}\n" if depends else ""
        return (f"Package: {name}\nVersion: {version}\nArchitecture: amd64\n{dep}"
                f"Filename: pool/main/x/{name}/{name}_{version}_amd64.deb\nSize: 10\nSHA256: {'a' * 64}\n\n")

    def test_follows_dependencies_skips_the_system_and_prefers_security(self):
        self.suite("bookworm", self.stanza("tool", "libc6 (>= 2.34), libfoo1 | libfoo-alt, perl:any")
                   + self.stanza("libfoo1", "libssl3") + self.stanza("libssl3", version="3.0.1")
                   + self.stanza("base-files", "awk"))
        self.suite("bookworm-security", self.stanza("libssl3", version="3.0.22"))
        out = {p["id"]: p for p in rp.resolve(self.index, ["bookworm:tool", "bookworm:base-files!"])}
        self.assertEqual(sorted(out), ["base-files", "libfoo1", "libssl3", "tool"])
        self.assertEqual(out["libssl3"]["version"], "3.0.22")
        self.assertTrue(out["libssl3"]["url"].startswith("https://deb.debian.org/debian-security/"))

    def test_refuses_an_index_that_does_not_match_inrelease_or_a_missing_package(self):
        self.suite("bookworm", self.stanza("tool"), tamper=True)
        with self.assertRaises(rp.ResolveError):
            rp.resolve(self.index, ["bookworm:tool"])
        self.setUp()
        self.suite("bookworm", self.stanza("tool", "libnada"))
        with self.assertRaisesRegex(rp.ResolveError, "libnada"):
            rp.resolve(self.index, ["bookworm:tool"])


if __name__ == "__main__":
    unittest.main()
