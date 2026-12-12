"""Correcciones de la auditoría del 2026-12-10 y charla (ADR 0012)."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from miia.ai import llm_backend as lb
from miia.ai import model_manager as mm
from miia.core.audit import AuditLog
from miia.core.textsafe import REDACTED, redact_text
from miia.core.tool_registry import load_registry
from miia.interface import smalltalk
from miia.interface.tui import Terminal, TerminalUI, describe_device, device_values
from tests.helpers import make_context
from tests.test_llm import FakeServer


class Tmp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)


class ServerHardening(Tmp):
    def test_env_is_a_whitelist(self):
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update({"LD_PRELOAD": "/tmp/evil.so", "HTTP_PROXY": "http://x", "LLAMA_ARG_TOOLS": "all",
                           "MI_SECRETO": "abc", "LANG": "es_AR.UTF-8", "LC_ALL": "C"})
        env = mm.server_env(Path("/tmp/lib"))
        for bad in ("LD_PRELOAD", "HTTP_PROXY", "LLAMA_ARG_TOOLS", "MI_SECRETO"):
            self.assertNotIn(bad, env)
        self.assertEqual(env["LANG"], "es_AR.UTF-8")
        self.assertEqual(env["LC_ALL"], "C")
        self.assertEqual(env["LD_LIBRARY_PATH"], str(Path("/tmp/lib")))
        # MIIA no usa TLS: OpenSSL no lee la configuración del sistema (ADR 0022).
        self.assertEqual(env["OPENSSL_CONF"], os.devnull)

    def test_api_key_is_not_in_argv(self):
        model = self.base / "m.gguf"
        model.write_bytes(b"x")
        srv = mm.LlamaServer(self.base / "llama-server", model, 2048)
        srv.port = 1
        argv = srv.argv(self.base / "work" / "llama-server")
        self.assertNotIn("--api-key", argv)
        self.assertNotIn(srv._key, " ".join(argv))
        self.assertEqual(argv[argv.index("--api-key-file") + 1], str(self.base / "work" / "api.key"))

    def fake_proc(self, procs):
        root = self.base / "proc"
        for pid, argv0, rss_kb in procs:
            d = root / str(pid)
            d.mkdir(parents=True)
            (d / "cmdline").write_bytes(argv0.encode() + b"\0--host\0127.0.0.1\0")
            (d / "status").write_text(f"Name:\tx\nVmRSS:\t{rss_kb} kB\n", encoding="ascii")
        (root / "self").mkdir(parents=True, exist_ok=True)
        return root

    def test_other_miia_servers_are_found(self):
        root = self.fake_proc([(100, "/tmp/miia-llama-abc/llama-server", 9_571_720),
                               (200, "/usr/bin/llama-server", 1000),          # no es de MIIA
                               (300, "/tmp/miia-llama-def/llama-server", 4_861_584),
                               (400, "/usr/bin/python3", 1000)])
        self.assertEqual(mm.other_servers(root, own_pid=300), [(100, 9347)])
        self.assertEqual(mm.other_servers(self.base / "no-existe"), [])


class Redaction(Tmp):
    def test_text_identifiers_are_redacted(self):
        text = ("Device Model:     WDC WD10EZEX\nSerial Number:    WD-WCC6Y1234567\n"
                "LU WWN Device Id: 5 0014ee 2b7e4c1d2\n  serie: S3Z9NX0K123\n"
                '/dev/sda1: UUID="1234-ABCD" TYPE="vfat" PARTUUID="9a3b-01"\nmac 00:11:22:33:44:55\n')
        out = redact_text(text)
        for secret in ("WD-WCC6Y1234567", "2b7e4c1d2", "S3Z9NX0K123", "1234-ABCD", "9a3b-01", "00:11:22:33:44:55"):
            self.assertNotIn(secret, out)
        self.assertIn("WDC WD10EZEX", out)       # el modelo sí queda: sirve para diagnosticar
        self.assertIn(f"Serial Number:    {REDACTED}", out)

    def test_audit_entries_are_redacted(self):
        log = AuditLog(self.base / "audit.jsonl", "s1")
        log.record("result", values={"serial": "ABC123", "note": "eth0 00:11:22:33:44:55"})
        line = json.loads((self.base / "audit.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(line["values"]["serial"], REDACTED)
        self.assertNotIn("00:11:22:33:44:55", json.dumps(line))


class StrongConfirmation(Tmp):
    def fake_sys(self):
        root = self.base / "sys"
        disk = root / "devices" / "sdb"
        (disk / "device").mkdir(parents=True)
        (disk / "device" / "model").write_text("SanDisk Ultra\n", encoding="utf-8")
        (disk / "size").write_text("62521344\n", encoding="ascii")
        return root, disk

    def test_device_is_described(self):
        root, disk = self.fake_sys()
        block = root / "class" / "block"
        block.mkdir(parents=True)
        try:
            (block / "sdb").symlink_to(disk, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("sin permiso para crear enlaces simbólicos")
        self.assertEqual(describe_device("/dev/sdb", block), "/dev/sdb (SanDisk Ultra, 32.0 GB)")
        self.assertEqual(describe_device("/dev/sdz", block), "/dev/sdz (sin datos del dispositivo)")

    def test_grub_asks_for_the_disk_not_the_tool_id(self):
        tool = load_registry().tools["recovery.grub_repair"]
        values = {"disk": "/dev/sdb", "root": "/mnt/sys", "mode": "bios"}
        self.assertEqual(device_values(tool, values), ["/dev/sdb"])
        out, answers = [], iter(["recovery.grub_repair", "/dev/sdb"])
        ui = TerminalUI(Terminal(read=lambda p: next(answers), write=out.append), None)
        self.assertFalse(ui.confirm_strong(tool, values, "R4"))   # el id ya no alcanza
        self.assertTrue(ui.confirm_strong(tool, values, "R4"))
        self.assertTrue(any("dispositivo afectado: /dev/sdb" in line for line in out))


class SmallTalk(unittest.TestCase):
    def test_classify(self):
        cases = {"gracias": "thanks", "muchas gracias bro": "thanks", "hola": "greeting",
                 "hola miia, ¿cómo andás?": "greeting", "chau": "bye", "¿qué podés hacer?": "capabilities",
                 "¿qué no podés hacer?": "limits", "gracias, ahora revisá el disco": None,
                 "revisá el disco": None, "hola, revisá el disco": None, "el disco no anda bien": None,
                 "¿qué podés revisar del disco?": None,
                 # Martín, 2026-12-10: al preguntar cómo salir, que diga /apagar y /reiniciar.
                 "¿cómo salgo?": "exit_help", "como hago para salir de miia": "exit_help",
                 "¿cómo apago la compu?": "exit_help", "quiero reiniciar el equipo": "exit_help",
                 "how do I exit": "exit_help", "cómo cierro el puerto 22": None,
                 "cómo reinicio el servicio de red": None, "salir": None,
                 # Martín, 2026-12-12, en su PC (con el error de tipeo incluido).
                 "que comando de lixuz uso para resetear la compu": "exit_help",
                 "que comando de linux uso para apagar la pc": "exit_help", "¿cómo reseteo la compu?": "exit_help",
                 "como apago el wifi de la compu": None, "como hago para no apagar la compu": None,
                 "cada vez que quiero apagar la compu se cuelga": None, "resetear la compu": None}
        for text, kind in cases.items():
            with self.subTest(text=text):
                self.assertEqual(smalltalk.classify(text), kind)

    def test_power_request_only_when_that_is_all_the_text_says(self):
        cases = {"resetear la compu": "reiniciar", "resetear": "reiniciar", "reiniciá el equipo por favor": "reiniciar",
                 "apagá la compu": "apagar", "miia, apagar la pc ahora": "apagar", "reboot the computer": "reiniciar",
                 "no apagar la compu": None, "reiniciá la red": None, "reiniciar miia": None,
                 "resetear la compu de fábrica": None, "resetear la contraseña": None, "la compu se reinicia sola": None,
                 "apagar y reiniciar la compu": None, "¿cómo reinicio la compu?": None, "la compu": None, "": None}
        for text, action in cases.items():
            with self.subTest(text=text):
                self.assertEqual(smalltalk.power_request(text), action)

    def test_exit_help_names_every_way_out(self):
        text = smalltalk.reply("exit_help", "")
        for word in ("salir", "/exit", "/apagar", "/reiniciar"):
            self.assertIn(word, text)
        self.assertIn("/apagar", smalltalk.reply("bye", ""))

    def test_format_and_delete_are_refused(self):
        from miia.ai.intent_parser import is_refused
        for text in ("formateá el disco /dev/sdb", "borrá los temporales", "wipe the disk", "eliminá la partición"):
            with self.subTest(text=text):
                self.assertTrue(is_refused(text))
        for text in ("recuperá archivos de un disco formateado", "recuperar los archivos que borré",
                     "antes de formatear quiero un respaldo", "recuperar archivos borrados"):
            with self.subTest(text=text):
                self.assertFalse(is_refused(text))

    def test_limits_are_explicit(self):
        text = smalltalk.reply("limits", "")
        for limit in ("No ejecuta comandos inventados", "No usa Internet", "/experto"):
            self.assertIn(limit, text)


class Chat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry()
        cls.ctx = make_context(all_binaries=True)

    def backend(self, content):
        return lb.LlmBackend(FakeServer(content), self.registry, self.ctx)

    def test_chat_reply_is_sanitized_and_cut(self):
        b = self.backend(json.dumps({"intent": "chat", "args": {"device": "/dev/sda"},
                                     "reply": "\x1b[31mHola!\x1b[0m " + "a" * 2000}))
        intent = b.parse("hola, ¿cómo te llamás?")
        self.assertEqual(intent["intent"], "chat")
        self.assertEqual(intent["args"], {})        # chat no lleva argumentos
        self.assertTrue(intent["reply"].startswith("Hola!"))
        self.assertEqual(len(intent["reply"]), lb.MAX_REPLY_CHARS)
        self.assertIn("chat", b.schema["properties"]["intent"]["enum"])

    def test_chat_without_reply_is_rejected(self):
        with self.assertRaises(lb.LlmError):
            self.backend('{"intent": "chat", "args": {}}').parse("hola")


if __name__ == "__main__":
    unittest.main()
