import hashlib
import io
import json
import struct
import tarfile
import tempfile
import unittest
from pathlib import Path

from deploy import stage_llama as sl
from miia.core.schema import load_schema, validate


def fake_elf(needed: list[str], glibc: str = "2.34") -> bytes:
    """ELF64 mínimo: .dynstr + .dynamic con DT_NEEDED; lo justo para el lector."""
    dynstr = b"\0"
    offsets = []
    for name in needed + [f"GLIBC_{glibc}"]:
        offsets.append(len(dynstr))
        dynstr += name.encode() + b"\0"
    dynamic = b"".join(struct.pack("<qQ", 1, off) for off in offsets[:len(needed)]) + struct.pack("<qQ", 0, 0)
    header_size, shentsize = 64, 64
    dynstr_off = header_size
    dynamic_off = dynstr_off + len(dynstr)
    shoff = dynamic_off + len(dynamic)
    header = bytearray(header_size)
    header[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<Q", header, 0x28, shoff)
    struct.pack_into("<HHH", header, 0x3A, shentsize, 3, 0)
    sections = [
        struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        struct.pack("<IIQQQQIIQQ", 0, 3, 0, 0, dynstr_off, len(dynstr), 0, 0, 1, 0),
        struct.pack("<IIQQQQIIQQ", 0, 6, 0, 0, dynamic_off, len(dynamic), 1, 0, 8, 16),
    ]
    return bytes(header) + dynstr + dynamic + b"".join(sections)


def make_release(path: Path, extra: dict[str, bytes] | None = None) -> str:
    files = {
        "llama-server": fake_elf(["libllama-server-impl.so", "libstdc++.so.6", "libc.so.6"]),
        "libllama-server-impl.so": fake_elf(["libllama.so.1", "libssl.so.3", "libm.so.6"], glibc="2.35"),
        "libllama.so.1.1.1": fake_elf(["libggml-base.so.1", "libc.so.6"]),
        "libggml-base.so.1.2.0": fake_elf(["libgomp.so.1"]),
        "libggml-cpu-haswell.so": fake_elf(["libggml-base.so.1"]),
        "llama-cli": fake_elf(["libllama.so.1"]),  # otra herramienta: no se copia
        "LICENSE": b"MIT",
    }
    files.update(extra or {})
    links = {"libllama.so.1": "libllama.so.1.1.1", "libllama.so": "libllama.so.1",
             "libggml-base.so.1": "libggml-base.so.1.2.0"}
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(f"llama-b1234/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for name, target in links.items():
            info = tarfile.TarInfo(f"llama-b1234/{name}")
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class StageLlama(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.archive = self.base / "llama-b1234-bin-ubuntu-x64.tar.gz"
        self.sha = make_release(self.archive)

    def test_reads_needed_libraries_from_elf(self):
        self.assertEqual(sl.elf_needed(fake_elf(["liba.so.1", "libb.so"])), ["liba.so.1", "libb.so"])
        with self.assertRaises(sl.StageError):
            sl.elf_needed(b"MZ not an elf")

    def test_stages_the_closure_with_soname_names_and_a_valid_catalog_entry(self):
        dest = self.base / "bin"
        entry = sl.stage(self.archive, self.sha, "b1234", dest)
        names = sorted(f["name"] for f in entry["files"])
        self.assertEqual(names, ["libggml-base.so.1", "libggml-cpu-haswell.so", "libllama-server-impl.so",
                                 "libllama.so.1", "llama-server"])
        self.assertEqual(sorted(p.name for p in dest.iterdir()), names)  # sin enlaces ni extras
        self.assertEqual(entry["system_libs"], ["libgomp.so.1", "libssl.so.3", "libstdc++.so.6"])
        self.assertEqual(entry["min_glibc"], "2.35")
        for f in entry["files"]:
            self.assertEqual(hashlib.sha256((dest / f["name"]).read_bytes()).hexdigest(), f["sha256"])
        catalog = json.loads(Path("config/models.catalog.json").read_text(encoding="utf-8"))
        catalog["llama_server"] = entry
        validate(catalog, load_schema("model-catalog"))

    def test_refuses_wrong_hash_and_non_empty_destination(self):
        with self.assertRaises(sl.StageError):
            sl.stage(self.archive, "0" * 64, "b1234", self.base / "a")
        busy = self.base / "busy"
        busy.mkdir()
        (busy / "x").write_text("x")
        with self.assertRaises(sl.StageError):
            sl.stage(self.archive, self.sha, "b1234", busy)

    def test_unexpected_file_name_in_the_closure_is_rejected(self):
        archive = self.base / "odd.tar.gz"
        sha = make_release(archive, {"llama-server": fake_elf(["../evil.so"])})
        with self.assertRaises(sl.StageError):
            sl.stage(archive, sha, "b1234", self.base / "odd")


if __name__ == "__main__":
    unittest.main()
