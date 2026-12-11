"""Programas portables de la unidad (ADR 0023): catálogo, disponibilidad, copia y lanzadores."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from miia.core import integrity, portable
from miia.core.tool_registry import load_registry
from tests.helpers import make_context

BIN = b"\x7fELF fake ddrescue"
LIB = b"\x7fELF fake libfoo"
FLS = b"\x7fELF fake fls"
MACTIME = b"#!/usr/bin/perl\nprint 1;\n"


def which_all(name):
    return f"/usr/bin/{name}"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "MIIA" / "portable" / "linux-x86_64"
        contents = {"bin/ddrescue": BIN, "lib/libfoo.so.1": LIB, "bin/fls": FLS, "perl/mactime": MACTIME,
                    "licenses/gddrescue.copyright": b"GPL"}
        for rel, data in contents.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(data)
        self.data = {
            "schema_version": 1, "platform": "linux-x86_64", "min_glibc": "2.36",
            "packages": [{"id": "gddrescue", "version": "1.27-1", "sha256": "a" * 64, "license": "licenses/gddrescue.copyright",
                          "url": "https://deb.debian.org/debian/pool/main/d/ddrescue/gddrescue_1.27-1_amd64.deb"},
                         {"id": "sleuthkit", "version": "4.11.1", "sha256": "b" * 64, "license": "licenses/gddrescue.copyright",
                          "url": "https://deb.debian.org/debian/pool/main/s/sleuthkit/sleuthkit_4.11.1_amd64.deb"}],
            "programs": [{"name": "ddrescue", "kind": "elf", "entry": "bin/ddrescue", "needs": ["lib/libfoo.so.1"],
                          "package": "gddrescue"},
                         {"name": "fls", "kind": "elf", "entry": "bin/fls", "needs": ["lib/"], "package": "sleuthkit"},
                         {"name": "mactime", "kind": "perl", "entry": "perl/mactime", "package": "sleuthkit"}],
            "files": [{"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
                      for rel, data in contents.items()],
        }
        self.catalog_path = self.base / "portable.catalog.json"
        self.write()

    def write(self):
        self.catalog_path.write_text(json.dumps(self.data), encoding="utf-8")

    def catalog(self):
        return portable.load_catalog(self.catalog_path)


class CatalogTests(Base):
    def test_directory_needs_expand_to_every_listed_file_below(self):
        cat = self.catalog()
        self.assertEqual(cat.files_of("fls"), ["bin/fls", "lib/libfoo.so.1"])
        self.assertEqual(cat.files_of("ddrescue"), ["bin/ddrescue", "lib/libfoo.so.1"])

    def test_rejects_programs_with_unlisted_files_or_unknown_packages(self):
        self.data["programs"][0]["needs"] = ["lib/libbar.so.2"]
        self.write()
        with self.assertRaises(portable.PortableError):
            self.catalog()
        self.setUp()
        self.data["programs"][0]["package"] = "otro"
        self.write()
        with self.assertRaises(portable.PortableError):
            self.catalog()

    def test_the_shipped_catalog_is_valid(self):
        if portable.CATALOG_FILE.exists():
            portable.load_catalog()


class AvailabilityTests(Base):
    def test_only_what_the_distro_lacks_and_the_drive_has_complete(self):
        cat = self.catalog()
        self.assertEqual(portable.available(cat, self.root, ["ddrescue", "fls", "nmap"], which_all), ["ddrescue", "fls"])
        (self.root / "lib" / "libfoo.so.1").write_bytes(LIB + b"!")   # tamaño distinto
        self.assertEqual(portable.available(cat, self.root, ["ddrescue", "fls"], which_all), [])

    def test_perl_programs_need_perl(self):
        cat = self.catalog()
        self.assertEqual(portable.available(cat, self.root, ["mactime"], which_all), ["mactime"])
        self.assertEqual(portable.available(cat, self.root, ["mactime"], lambda _n: None), [])

    def test_registry_counts_portable_programs_as_available(self):
        registry = load_registry()
        tool = registry.tools["forensics.timeline"]
        ctx = make_context()
        ctx["capabilities"]["binaries"].update({"bash": "/bin/bash", "fls": None, "mactime": None})
        self.assertEqual(registry.availability(tool, ctx).status, "missing_deps")
        ctx["capabilities"]["portable"] = ["fls", "mactime"]
        self.assertEqual(registry.availability(tool, ctx).status, "available")


class StageTests(Base):
    def pack(self, usable=("ddrescue", "fls", "mactime")):
        return portable.Pack(self.catalog(), self.root, frozenset(usable), which_all)

    def test_copies_verified_files_and_writes_launchers(self):
        dest = self.base / "ram" / "portable"
        self.pack().stage(["ddrescue", "mactime"], dest)
        self.assertEqual((dest / "bin" / "ddrescue").read_bytes(), BIN)
        self.assertEqual((dest / "lib" / "libfoo.so.1").read_bytes(), LIB)
        elf = (dest / "path" / "ddrescue").read_text(encoding="utf-8")
        self.assertTrue(elf.startswith("#!/bin/sh\nLD_LIBRARY_PATH='"))
        self.assertIn(f"'{dest / 'bin' / 'ddrescue'}' \"$@\"", elf)
        self.assertIn("OPENSSL_CONF=/dev/null", elf)
        perl = (dest / "path" / "mactime").read_text(encoding="utf-8")
        self.assertIn("exec '/usr/bin/perl'", perl)
        self.assertFalse((dest / "bin" / "fls").exists())   # solo lo pedido

    def test_a_tampered_file_is_never_copied(self):
        (self.root / "bin" / "ddrescue").write_bytes(b"\x7fELF otro ddres")  # mismo tamaño
        with self.assertRaises(portable.PortableError):
            self.pack().stage(["ddrescue"], self.base / "ram")

    def test_prefix_env_points_at_the_staged_copy(self):
        prog = portable.Program("rizin", "elf", "bin/rizin", (), "rizin", "RZ_PREFIX")
        text = portable.launcher(prog, Path("/tmp/x/portable"), "elf")
        self.assertIn("RZ_PREFIX='/tmp/x/portable' exec '/tmp/x/portable/bin/rizin'", text.replace("\\", "/"))

    def test_python_programs_run_without_the_distro_site_packages(self):
        prog = portable.Program("vol", "python", "python/miia-run-vol", (), "volatility3")
        text = portable.launcher(prog, Path("/tmp/x/portable"), "/usr/bin/python3")
        self.assertIn("exec '/usr/bin/python3' -I -S '", text)

    def test_glibc_version_is_read_and_musl_is_not_glibc(self):
        self.assertEqual(portable.glibc_version(lambda _n: "glibc 2.39"), (2, 39))
        self.assertIsNone(portable.glibc_version(lambda _n: None))
        self.assertIsNone(portable.glibc_version(lambda _n: "musl 1.2"))
        self.assertEqual(self.catalog().min_glibc, (2, 36))

    def test_launcher_paths_cannot_break_the_quoting(self):
        prog = self.catalog().programs["ddrescue"]
        with self.assertRaises(portable.PortableError):
            portable.launcher(prog, Path("/tmp/it's"), "elf")

    def test_runtime_guard_stages_only_what_the_tool_declares(self):
        runtime = self.base / "runtime"
        tool = runtime / "tools" / "storage" / "x"
        lib = runtime / "tools" / "_lib"
        tool.mkdir(parents=True)
        lib.mkdir(parents=True)
        (tool / "run.sh").write_bytes(b"#!/usr/bin/env bash\n")
        (lib / "common.sh").write_bytes(b"# lib\n")
        files = {p: hashlib.sha256((runtime / p).read_bytes()).hexdigest()
                 for p in ("tools/storage/x/run.sh", "tools/_lib/common.sh")}
        guard = integrity.RuntimeGuard(runtime, files, None, self.pack(usable=("ddrescue",)))
        base, script, _ = guard.stage(tool, tool / "run.sh", ["ddrescue", "fls", "lsblk"])
        self.addCleanup(guard.cleanup, base)
        staged = base / "MIIA" / "portable"
        self.assertEqual(sorted(p.name for p in (staged / "path").iterdir()), ["ddrescue"])
        # common.sh busca portable/path a cuatro niveles del script copiado
        self.assertEqual((script.parent / ".." / ".." / ".." / ".." / "portable" / "path").resolve(),
                         (staged / "path").resolve())


if __name__ == "__main__":
    unittest.main()
