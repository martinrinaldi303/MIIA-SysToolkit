import tempfile
import unittest
from pathlib import Path

from miia.core.config import ConfigError, load_config
from miia.core.paths import is_excluded


class ConfigTests(unittest.TestCase):
    def _write(self, text: str) -> Path:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False, encoding="utf-8")
        tmp.write(text)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return Path(tmp.name)

    def test_defaults_are_safe(self):
        cfg = load_config(None)
        self.assertFalse(cfg.allow_destructive)
        self.assertTrue(cfg.redact)

    def test_missing_file_uses_defaults(self):
        self.assertFalse(load_config(Path("/no/existe/miia.toml")).allow_destructive)

    def test_override(self):
        cfg = load_config(self._write("[policy]\nauto_allow_r0 = false\n"))
        self.assertFalse(cfg.auto_allow_r0)

    def test_typo_in_security_key_fails(self):
        with self.assertRaises(ConfigError):
            load_config(self._write("[policy]\nallow_destrutive = true\n"))

    def test_wrong_type_fails(self):
        with self.assertRaises(ConfigError):
            load_config(self._write('[policy]\nallow_destructive = "yes"\n'))

    def test_int_is_not_bool(self):
        with self.assertRaises(ConfigError):
            load_config(self._write("[policy]\nallow_destructive = 1\n"))

    def test_invalid_toml(self):
        with self.assertRaises(ConfigError):
            load_config(self._write("[policy\n"))


class ExclusionTests(unittest.TestCase):
    patterns = load_config(None).excluded

    def test_ssh_key_folder_excluded_any_case(self):
        for p in ("/media/user/Ventoy/secreto/id_ed25519",
                  "/media/user/Ventoy/secreto",
                  "D:\\secreto\\LEEME.txt"):
            with self.subTest(p=p):
                self.assertTrue(is_excluded(p, self.patterns))

    def test_private_keys_excluded(self):
        for p in ("/home/u/.ssh/config", "/tmp/id_ed25519", "/srv/cert.pem"):
            with self.subTest(p=p):
                self.assertTrue(is_excluded(p, self.patterns))

    def test_normal_paths_allowed(self):
        for p in ("/media/user/Ventoy/MIIA/data/reports", "/var/log/syslog"):
            with self.subTest(p=p):
                self.assertFalse(is_excluded(p, self.patterns))


if __name__ == "__main__":
    unittest.main()
