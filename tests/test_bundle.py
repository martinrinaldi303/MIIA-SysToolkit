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

    def test_update_is_atomic_and_keeps_the_previous_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "MIIA"
            build_bundle.build(dest)
            (dest / "runtime" / "marca-vieja").write_text("v1", encoding="utf-8")
            (dest / "data").mkdir()
            (dest / "data" / "algo").write_text("del usuario", encoding="utf-8")
            (dest / "runtime.new").mkdir()           # restos de una copia cortada
            (dest / "runtime.new" / "basura").write_text("x", encoding="utf-8")
            files = build_bundle.build(dest)
            self.assertFalse((dest / "runtime.new").exists())
            self.assertFalse((dest / "runtime" / "marca-vieja").exists())
            self.assertEqual((dest / "runtime.old" / "marca-vieja").read_text(encoding="utf-8"), "v1")
            self.assertEqual((dest / "data" / "algo").read_text(encoding="utf-8"), "del usuario")
            self.assertFalse(any(f.startswith("runtime.old") for f in files))
            self.assertFalse((dest / "miia.sh.new").exists())

    def test_example_config_is_valid(self):
        from miia.core.config import load_config
        cfg = load_config(Path(__file__).resolve().parents[1] / "config" / "miia.example.toml")
        self.assertFalse(cfg.allow_destructive)


if __name__ == "__main__":
    unittest.main()
