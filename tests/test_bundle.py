import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import build_bundle  # noqa: E402


class BundleTests(unittest.TestCase):
    def test_bundle_runs_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "MIIA"
            files = build_bundle.build(dest)
            self.assertIn("miia.sh", files)
            self.assertNotIn(b"\r\n", (dest / "miia.sh").read_bytes())
            self.assertFalse(any("__pycache__" in f for f in files))
            # -I: el bundle tiene que arrancar sin depender del repo ni de PYTHONPATH.
            proc = subprocess.run([sys.executable, "-I", str(dest / "runtime" / "run_miia.py"), "--list-tools"],
                                  capture_output=True, text=True, timeout=60, cwd=d)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("storage.smart_health", proc.stdout)

    def test_example_config_is_valid(self):
        from miia.core.config import load_config
        cfg = load_config(Path(__file__).resolve().parents[1] / "config" / "miia.example.toml")
        self.assertFalse(cfg.allow_destructive)


if __name__ == "__main__":
    unittest.main()
