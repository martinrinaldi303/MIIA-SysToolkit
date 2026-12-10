"""Memoria cifrada con LUKS (ADR 0015), con comandos falsos: se prueba la orquestación.

cryptsetup, mount y mkfs se simulan; el cifrado real lo hace cryptsetup en Linux.
"""

import tempfile
import unittest
from pathlib import Path

from miia.database import encrypted
from miia.database.encrypted import DECLINED_MARKER, EncryptedError, EncryptedMemory


class FakeSystem:
    """Registra los comandos y simula /dev/mapper."""

    def __init__(self, mapper_dir: Path, fail: str | None = None):
        self.calls, self.mapper_dir, self.fail = [], mapper_dir, fail

    def __call__(self, argv, interactive=False):
        cmd = argv[3:] if argv[:3] == ["/usr/bin/sudo", "-n", "--"] else argv
        self.calls.append((cmd, interactive))
        if self.fail and cmd[0] == self.fail or (self.fail and " ".join(cmd[:2]) == self.fail):
            return 1
        if cmd[:2] == ["cryptsetup", "open"]:
            (self.mapper_dir / cmd[-1]).write_text("", encoding="utf-8")
        if cmd[:2] == ["cryptsetup", "close"]:
            (self.mapper_dir / cmd[-1]).unlink()
        if cmd[0] == "mkdir":
            Path(cmd[-1]).mkdir(parents=True, exist_ok=True)
        return 0


class Encrypted(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base / "MIIA"
        self.root.mkdir()
        self.mapper = base / "mapper"
        self.mapper.mkdir()
        self.plain = self.root / "data"
        (self.plain / "db" / "locks").mkdir(parents=True)
        (self.plain / "db" / "miia.sqlite3").write_bytes(b"base")
        (self.plain / "logs").mkdir()
        (self.plain / "logs" / "s1.jsonl").write_text("{}\n", encoding="utf-8")
        self.mount = base / "run-miia-data"
        self.temp = base / "tmp-data"
        self.out = []

    def enc(self, fail=None, tools=True):
        self.fake = FakeSystem(self.mapper, fail)
        return EncryptedMemory(self.root, "/usr/bin/sudo", runner=self.fake, mount_point=self.mount,
                               mapper_dir=self.mapper, which=lambda n: f"/usr/sbin/{n}" if tools else None)

    def prepare(self, enc, answer="s"):
        return encrypted.prepare(enc, self.plain, lambda prompt: answer, self.out.append, self.temp)

    def commands(self):
        return [" ".join(c[:2]) for c, _ in self.fake.calls]

    def test_create_migrates_and_keeps_the_plain_copy(self):
        enc = self.enc()
        data, temporary = self.prepare(enc)
        self.assertIsNone(temporary)
        self.assertEqual(data, self.mount / "data")
        self.assertEqual((data / "db" / "miia.sqlite3").read_bytes(), b"base")
        self.assertTrue((data / "logs" / "s1.jsonl").exists())
        self.assertFalse((data / "db" / "locks").exists())        # los candados no se copian
        self.assertTrue((self.root / "data.luks").is_file())
        self.assertEqual((self.root / "data.luks").stat().st_size, encrypted.SIZE_MB * 1024 * 1024)
        self.assertFalse(self.plain.exists())
        self.assertTrue((self.root / "data.sin-cifrar" / "db" / "miia.sqlite3").exists())   # MIIA no borra
        self.assertEqual(self.commands()[:3], ["cryptsetup luksFormat", "cryptsetup open", "mkfs.ext4 -q"])
        interactive = {" ".join(c[:2]): i for c, i in self.fake.calls}
        self.assertTrue(interactive["cryptsetup luksFormat"])   # la contraseña la pide cryptsetup
        self.assertIn("--verify-passphrase", self.fake.calls[0][0])
        mount = next(c for c, _ in self.fake.calls if c[0] == "mount")
        self.assertIn("nodev,nosuid,noexec", mount)
        self.assertTrue(enc.close())
        self.assertFalse((self.mapper / "miia-data").exists())

    def test_existing_container_is_opened(self):
        (self.root / "data.luks").write_bytes(b"luks")
        enc = self.enc()
        data, temporary = self.prepare(enc)
        self.assertEqual(data, self.mount / "data")
        self.assertIsNone(temporary)
        self.assertEqual(self.fake.calls[0], (["cryptsetup", "open", "--type", "luks2",
                                               str(self.root / "data.luks"), "miia-data"], True))
        self.assertTrue(enc.opened_here)

    def test_wrong_password_uses_temporary_memory_not_the_plain_folder(self):
        (self.root / "data.luks").write_bytes(b"luks")
        data, temporary = self.prepare(self.enc(fail="cryptsetup open"))
        self.assertEqual(data, self.temp)
        self.assertIn("contraseña incorrecta", temporary)

    def test_declining_is_remembered(self):
        enc = self.enc()
        data, _ = self.prepare(enc, answer="")
        self.assertEqual(data, self.plain)
        self.assertTrue((self.plain / DECLINED_MARKER).exists())
        self.assertEqual(self.fake.calls, [])
        asked = []
        encrypted.prepare(enc, self.plain, lambda p: asked.append(p) or "s", self.out.append, self.temp)
        self.assertEqual(asked, [])          # no vuelve a preguntar

    def test_failure_leaves_plain_data_intact(self):
        data, temporary = self.prepare(self.enc(fail="mkfs.ext4"))
        self.assertEqual(data, self.plain)
        self.assertIsNone(temporary)
        self.assertEqual((self.plain / "db" / "miia.sqlite3").read_bytes(), b"base")
        self.assertFalse((self.root / "data.luks").exists())
        self.assertFalse((self.root / "data.luks.partial").exists())
        self.assertFalse((self.mapper / "miia-data").exists())   # se cerró lo que se abrió

    def test_not_offered_without_tools(self):
        enc = self.enc(tools=False)
        asked = []
        data, _ = encrypted.prepare(enc, self.plain, lambda p: asked.append(p) or "s", self.out.append, self.temp)
        self.assertEqual((data, asked), (self.plain, []))
        (self.root / "data.luks").write_bytes(b"luks")
        with self.assertRaises(EncryptedError):
            enc.open()


if __name__ == "__main__":
    unittest.main()
