"""deploy/stage_compat.py: OpenSSL 3 de un paquete de Debian para las distros que no lo traen."""
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from deploy import stage_compat as sc
from miia.core.schema import load_schema, validate
from tests.test_stage_llama import fake_elf

URL = "https://deb.debian.org/debian-security/pool/updates/main/o/openssl/libssl3_3.0.22-1~deb12u2_amd64.deb"
APACHE = b"\n                                 Apache License\n                           Version 2.0, January 2004\n"


def tar_xz(files: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:xz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return buf.getvalue()


def ar(members: dict[str, bytes]) -> bytes:
    out = b"!<arch>\n"
    for name, data in members.items():
        out += f"{name:<16}{0:<12}{0:<6}{0:<6}{100644:<8}{len(data):<10}".encode() + b"`\n" + data
        if len(data) % 2:
            out += b"\n"
    return out


def make_deb(path: Path, *, package="libssl3", ssl_needed=("libcrypto.so.3", "libc.so.6"), glibc="2.33",
             data_name="data.tar.xz", ssl_as_link=False) -> str:
    control = f"Package: {package}\nVersion: 3.0.22-1~deb12u2\nArchitecture: amd64\n".encode()
    lib = "./usr/lib/x86_64-linux-gnu/"
    files = {lib + "libcrypto.so.3": fake_elf(["libc.so.6"], glibc="2.34"),
             "./usr/share/doc/libssl3/copyright": b"License: Apache-2.0\n"}
    links = {}
    if ssl_as_link:
        links[lib + "libssl.so.3"] = "libcrypto.so.3"
    else:
        files[lib + "libssl.so.3"] = fake_elf(list(ssl_needed), glibc=glibc)
    path.write_bytes(ar({"debian-binary": b"2.0\n", "control.tar.xz": tar_xz({"./control": control}),
                         data_name: tar_xz(files, links)}))
    return hashlib.sha256(path.read_bytes()).hexdigest()


class StageCompat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.deb = self.base / "libssl3.deb"
        self.apache = self.base / "Apache-2.0.txt"
        self.apache.write_bytes(APACHE)
        self.dest = self.base / "bin"

    def stage(self, sha=None, **kw):
        return sc.stage(self.deb, sha or self.sha, kw.pop("url", URL), self.dest, apache=self.apache, **kw)

    def test_extracts_the_two_libraries_and_both_license_texts(self):
        self.sha = make_deb(self.deb)
        entry = self.stage()
        out = self.dest / "compat"
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["Apache-2.0.txt", "libcrypto.so.3", "libssl.so.3", "openssl-copyright.txt"])
        self.assertEqual(entry["version"], "3.0.22-1~deb12u2")
        self.assertEqual(entry["sha256"], self.sha)
        for f in entry["files"]:
            self.assertEqual(hashlib.sha256((out / f["name"]).read_bytes()).hexdigest(), f["sha256"])
        schema = load_schema("model-catalog")["properties"]["llama_server"]["properties"]["compat_libs"]
        validate(json.loads(json.dumps(entry)), schema)

    def test_refuses_a_package_whose_hash_does_not_match(self):
        self.sha = make_deb(self.deb)
        with self.assertRaises(sc.StageError):
            self.stage(sha="0" * 64)
        self.assertFalse((self.dest / "compat").exists())

    def test_refuses_other_packages_and_unofficial_urls(self):
        self.sha = make_deb(self.deb, package="libssl-dev")
        with self.assertRaises(sc.StageError):
            self.stage()
        self.sha = make_deb(self.deb)
        with self.assertRaises(sc.StageError):
            self.stage(url="https://evil.example/libssl3.deb")

    def test_refuses_libraries_that_need_more_than_glibc(self):
        self.sha = make_deb(self.deb, ssl_needed=("libcrypto.so.3", "libz.so.1", "libc.so.6"))
        with self.assertRaises(sc.StageError) as cm:
            self.stage()
        self.assertIn("libz.so.1", str(cm.exception))

    def test_refuses_a_glibc_newer_than_the_release(self):
        self.sha = make_deb(self.deb, glibc="2.39")
        with self.assertRaises(sc.StageError):
            self.stage()
        self.sha = make_deb(self.deb, glibc="2.39")
        self.assertTrue(self.stage(max_glibc="2.39"))

    def test_refuses_zstd_links_a_busy_destination_and_a_wrong_license_text(self):
        self.sha = make_deb(self.deb, data_name="data.tar.zst")
        with self.assertRaises(sc.StageError):
            self.stage()
        self.sha = make_deb(self.deb, ssl_as_link=True)
        with self.assertRaises(sc.StageError):
            self.stage()
        self.sha = make_deb(self.deb)
        (self.dest / "compat").mkdir(parents=True)
        (self.dest / "compat" / "otro").write_bytes(b"x")
        with self.assertRaises(sc.StageError):
            self.stage()
        (self.dest / "compat" / "otro").unlink()
        self.apache.write_bytes(b"MIT License")
        with self.assertRaises(sc.StageError):
            self.stage()

    def test_the_repository_ships_the_full_apache_license_text(self):
        text = sc.read_apache(sc.APACHE_TEXT)
        self.assertEqual(hashlib.sha256(text).hexdigest(),
                         "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")


if __name__ == "__main__":
    unittest.main()
