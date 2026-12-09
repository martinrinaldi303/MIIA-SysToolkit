"""Paquete de Ventoy LiveInjection y lanzador `miia` (deploy/build_injection.py)."""

import hashlib
import io
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from deploy import build_injection as bi

LAUNCHER = Path(bi.__file__).resolve().parent / "live_injection" / "miia"

HOOK = (b"#!/bin/sh\r\nPATH=/ventoy/busybox:$PATH\r\n"
        b"tar -xzf /$datadir/sysroot.tar.gz -C /$datadir/ && rm -f /$datadir/sysroot.tar.gz\r\n"
        b"chmod -R 777 /$datadir/sysroot\r\n\r\necho fin\r\n")


def fake_release(hook=HOOK, extra=None) -> bytes:
    """Release sintético con la estructura de LiveInjection v1.2."""
    files = {"live-injection-1.2/internal/hook.sh": hook,
             "live-injection-1.2/internal/distro/functions.sh": b"#!/bin/sh\n",
             "live-injection-1.2/internal/distro/debian/hook.sh": b"#!/bin/sh\n",
             "live-injection-1.2/internal/7za64.exe": b"MZ",
             "live-injection-1.2/pack.sh": b"#!/bin/sh\n"}
    files.update(extra or {})
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o777
            tar.addfile(info, io.BytesIO(data))
    return raw.getvalue()


class Package(unittest.TestCase):
    def build(self, data):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "li.tar.gz"
        path.write_bytes(data)
        return bi.build_package(path, hashlib.sha256(data).hexdigest())

    def members(self, pkg):
        with tarfile.open(fileobj=io.BytesIO(pkg)) as tar:
            return {m.name: (m, tar.extractfile(m).read() if m.isfile() else None) for m in tar.getmembers()}

    def test_layout_modes_and_patch(self):
        out = self.members(self.build(fake_release()))
        w = bi.WORKDIR
        hook = out[f"{w}/hook.sh"][1]
        self.assertNotIn(b"chmod", hook)
        self.assertNotIn(b"\r", hook)
        self.assertIn(b"echo fin", hook)
        self.assertIn(f"{w}/distro/debian/hook.sh", out)
        self.assertNotIn(f"{w}/7za64.exe", out)  # solo para pack.bat
        self.assertIn(b"GPL v3.0", out[f"{w}/NOTICE"][1])
        for name, (m, _) in out.items():
            self.assertEqual((m.uid, m.gid), (0, 0), name)
            self.assertFalse(m.mode & 0o022, f"{name} escribible por otros")
        with tarfile.open(fileobj=io.BytesIO(out[f"{w}/sysroot.tar.gz"][1])) as tar:
            modes = {m.name: m.mode for m in tar.getmembers()}
        self.assertEqual(modes["sysroot/usr/local/bin/miia"], 0o755)
        self.assertEqual(modes["sysroot/usr/share/applications/miia.desktop"], 0o644)
        self.assertEqual(modes["sysroot/usr"], 0o755)

    def test_reproducible(self):
        data = fake_release()
        self.assertEqual(self.build(data), self.build(data))

    def test_wrong_hash_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "li.tar.gz"
            path.write_bytes(fake_release())
            with self.assertRaises(bi.BuildError):
                bi.build_package(path, "0" * 64)

    def test_changed_hook_is_refused(self):
        with self.assertRaises(bi.BuildError):
            self.build(fake_release(hook=b"#!/bin/sh\necho otro\n"))

    def test_links_are_refused(self):
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w:gz") as tar:
            for name, data in (("li/internal/hook.sh", HOOK), ("li/internal/distro/functions.sh", b"x")):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            link = tarfile.TarInfo("li/internal/distro/evil.sh")
            link.type, link.linkname = tarfile.SYMTYPE, "/etc/shadow"
            tar.addfile(link)
        with self.assertRaises(bi.BuildError):
            self.build(raw.getvalue())


class Launcher(unittest.TestCase):
    def test_static_rules(self):
        text = LAUNCHER.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/bin/sh\n"))
        self.assertNotIn("\r", text)
        code = "\n".join(ln.split("#", 1)[0] for ln in text.splitlines()[1:])
        for word in ("eval", "dd ", "mkfs", "rm -r", "bash"):
            self.assertNotIn(word, code)
        self.assertRegex(text, r'exec sh "\$M/MIIA/miia\.sh" "\$@"')
        self.assertIn("--no-user-interaction", text)

    @unittest.skipUnless(shutil.which("sh"), "sin sh para revisar la sintaxis")
    def test_posix_syntax(self):
        subprocess.run(["sh", "-n", str(LAUNCHER)], check=True)


if __name__ == "__main__":
    unittest.main()
