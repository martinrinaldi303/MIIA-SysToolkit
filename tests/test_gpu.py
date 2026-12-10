"""GPU con el backend Vulkan de llama.cpp (ADR 0016), con el servidor falso."""

import sys
import tempfile
import unittest
from pathlib import Path

from miia.ai import model_manager as mm

FAKE = Path(__file__).resolve().parent / "fixtures" / "fake_llama_server.py"

LIST = """ggml_vulkan: Found 2 Vulkan devices:
Available devices:
  Vulkan0: AMD Radeon Graphics (RADV RENOIR) (7983 MiB, 7612 MiB free)
  Vulkan1: llvmpipe (LLVM 19.1.7, 256 bits) (15848 MiB, 15000 MiB free)
"""


class Devices(unittest.TestCase):
    def test_parse_and_choose(self):
        devs = mm.parse_devices(LIST)
        self.assertEqual([d.id for d in devs], ["Vulkan0", "Vulkan1"])
        self.assertEqual(devs[0].free_mb, 7612)
        self.assertEqual(mm.choose_device(devs).id, "Vulkan0")       # llvmpipe es Vulkan por software
        self.assertIsNone(mm.choose_device(devs[1:]))
        small = mm.Device("Vulkan0", "GPU chica", 1024, 512)
        self.assertIsNone(mm.choose_device([small]))
        self.assertEqual(mm.parse_devices("Available devices:\n\x1b[31m  nada\n"), [])


class GpuServer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.model = self.base / "m.gguf"
        self.model.write_bytes(b"gguf")

    def server(self, *files, gpu=True):
        libs = []
        for name, content in files:
            (self.base / name).write_text(content, encoding="utf-8")
            libs.append(self.base / name)
        srv = mm.LlamaServer(FAKE, self.model, 2048, libs=libs, interpreter=[sys.executable],
                             load_timeout_s=15, gpu=gpu)
        self.addCleanup(srv.stop)
        return srv

    def test_uses_the_gpu(self):
        srv = self.server(("fake_gpu.txt", LIST))
        srv.start()
        self.assertTrue(srv.running)
        self.assertEqual(srv.device.id, "Vulkan0")
        argv = srv.argv(Path("/tmp/x/llama-server"))
        self.assertEqual(argv[argv.index("--device") + 1], "Vulkan0")
        self.assertEqual(argv[argv.index("-ngl") + 1], "auto")

    def test_falls_back_to_cpu_when_the_gpu_fails(self):
        srv = self.server(("fake_gpu.txt", LIST), ("fake_gpu_fails", ""))
        srv.start()
        self.assertTrue(srv.running)
        self.assertIsNone(srv.device)
        self.assertIn("falló al cargar el modelo; se usa la CPU", srv.gpu_note)
        argv = srv.argv(Path("/tmp/x/llama-server"))
        self.assertEqual(argv[argv.index("--device") + 1], "none")

    def test_no_usable_gpu(self):
        srv = self.server()
        srv.start()
        self.assertIsNone(srv.device)
        self.assertIn("no hay una GPU utilizable", srv.gpu_note)

    def test_gpu_disabled(self):
        srv = self.server(("fake_gpu.txt", LIST), gpu=False)
        srv.start()
        self.assertIsNone(srv.device)
        self.assertIsNone(srv.gpu_note)


if __name__ == "__main__":
    unittest.main()
