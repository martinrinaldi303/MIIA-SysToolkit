"""Flujo completo (sesión + TUI) con herramientas falsas en Python y una UI guionada."""

import tempfile
import unittest
from pathlib import Path

from miia.adapters.linux import FALLBACK
from miia.core.audit import AuditLog
from miia.core.context_detector import Detection
from miia.core.probe import Probe
from miia.core.schema import load_schema, validate
from miia.core.session import Session
from miia.core.tool_registry import Registry
from miia.interface.tui import App, Terminal, TerminalUI
from tests.helpers import ROOTS, default_config, make_context, python_tool

RESULT_SCHEMA = load_schema("execution-result")


class ScriptedUI:
    def __init__(self, params=(), confirms=(), sudo=True):
        self.params, self.confirms, self.sudo = list(params), list(confirms), sudo
        self.notes, self.results, self.confirm_calls, self.options = [], [], [], []

    def show_plan(self, plan, announce): pass
    def ask_param(self, tool, param, error, options):
        self.options.append(options)
        return self.params.pop(0) if self.params else None
    def confirm(self, tool, values, reason):
        self.confirm_calls.append((tool.id, dict(values)))
        return self.confirms.pop(0) if self.confirms else False
    def confirm_strong(self, tool, values, reason): return False
    def preauthorize_sudo(self): return self.sudo
    def show_result(self, tool, result): self.results.append(result)
    def notify(self, message): self.notes.append(message)


def build_session(base: Path, ui, **ctx_kw) -> Session:
    reader = python_tool(base / "reader", "demo.read", "print('hola')")
    disk = python_tool(base / "disk", "demo.disk", "import sys; print(sys.argv[1:])", risk="R1", privilege="root",
                       parameters=[{"name": "device", "type": "block_device", "required": True}],
                       argv=["--device", "{device}"])
    reg = Registry(tools={reader.id: reader, disk.id: disk},
                   intents={"demo.check": {"id": "demo.check", "summary": {"es": "demo", "en": "demo"},
                                           "tools": ["demo.read", "demo.disk"], "keywords": ["demo"]}})
    for tool in reg.tools.values():
        tool.manifest["intents"] = ["demo.check"]
    ctx = make_context({"sudo": "/usr/bin/sudo"}, **ctx_kw)
    # Fixture kali_live: /sys/class/block/sda existe; /dev/sdb no.
    probe = Probe(ROOTS / "kali_live", path="", allow_commands=False)
    return Session(registry=reg, detection=Detection(ctx, FALLBACK), config=default_config(), probe=probe,
                   audit=AuditLog(base / "audit.jsonl", "abcdef012345"), ui=ui)


class SessionFlow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_r0_runs_and_r1_is_cancelled_without_confirmation(self):
        ui = ScriptedUI(params=["/dev/sda"], confirms=[False])
        s = build_session(self.base, ui)
        entry = s.handle_intent({"intent": "demo.check", "args": {}, "source": "rules"}, "demo")
        statuses = [r["status"] for r in entry["results"]]
        self.assertEqual(statuses, ["ok", "cancelled"])
        for r in entry["results"]:
            validate(r, RESULT_SCHEMA)

    def test_invalid_device_is_asked_again(self):
        ui = ScriptedUI(params=["/dev/sdb", "/dev/sda"], confirms=[False])
        s = build_session(self.base, ui)
        s.handle_tool("demo.disk", {})
        self.assertEqual(ui.confirm_calls, [("demo.disk", {"device": "/dev/sda"})])

    def test_injected_device_from_intent_never_reaches_confirmation(self):
        ui = ScriptedUI(params=[], confirms=[True])
        s = build_session(self.base, ui)
        entry = s.handle_intent({"intent": "demo.check", "args": {"device": "/dev/sda; reboot"}, "source": "llm"}, None)
        self.assertEqual(ui.confirm_calls, [])
        self.assertEqual(entry["results"][1]["status"], "cancelled")

    def test_sudo_refused_means_no_execution(self):
        ui = ScriptedUI(params=["/dev/sda"], confirms=[True], sudo=False)
        s = build_session(self.base, ui, privileges__sudo_noninteractive=False)
        entry = s.handle_tool("demo.disk", {})
        self.assertEqual(entry["results"][0]["status"], "insufficient_privilege")
        self.assertEqual(entry["results"][0]["argv"], [])

    def sudo_session(self, rc, detected):
        """Sesión con un sondeo que responde `sudo -n true` con `rc` (None: no se puede probar)."""
        calls = []

        class RunProbe(Probe):
            def run(self, argv, timeout=3.0):
                calls.append(list(argv))
                return rc

        class CountingUI(ScriptedUI):
            asked = 0
            def preauthorize_sudo(self):
                CountingUI.asked += 1
                return self.sudo
        ui = CountingUI(params=["/dev/sda"], confirms=[True], sudo=True)
        s = build_session(self.base, ui, privileges__sudo_noninteractive=detected)
        s.probe = RunProbe(ROOTS / "kali_live", path="", allow_commands=True)
        entry = s.handle_tool("demo.disk", {})
        return entry["results"][0], CountingUI.asked, calls

    def test_sudo_is_rechecked_before_each_root_step(self):
        # La detección dijo que sí, pero la autorización (por terminal) ya venció: se pide sudo -v.
        _, asked, calls = self.sudo_session(rc=1, detected=True)
        self.assertEqual(asked, 1)
        self.assertEqual(calls, [["/usr/bin/sudo", "-n", "true"]])
        # Al revés: la detección dijo que no, pero ahora hay autorización vigente: no se pregunta.
        _, asked, _ = self.sudo_session(rc=0, detected=False)
        self.assertEqual(asked, 0)

    def test_without_probing_the_detection_still_counts(self):
        _, asked, _ = self.sudo_session(rc=None, detected=True)
        self.assertEqual(asked, 0)
        _, asked, _ = self.sudo_session(rc=None, detected=False)
        self.assertEqual(asked, 1)

    def test_audit_log_has_every_stage(self):
        ui = ScriptedUI()
        s = build_session(self.base, ui)
        s.handle_tool("demo.read")
        events = [line.split('"event": "')[1].split('"')[0]
                  for line in (self.base / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(events, ["intent", "plan", "approved", "result"])


class TuiFlow(unittest.TestCase):
    def test_scripted_session_writes_report(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            inputs = iter(["/ayuda", "/herramientas", "contame un chiste", "demo", "/historial", "/informe", "/salir"])
            out: list[str] = []
            term = Terminal(read=lambda prompt: next(inputs), write=out.append)
            session = build_session(base, TerminalUI(term, None))
            session.ui.term.read = lambda prompt: next(inputs) if "Usuario" in prompt else ""  # niega confirmaciones
            code = App(session, term, base / "data").run()
            self.assertEqual(code, 0)
            text = "\n".join(out)
            self.assertIn("MIIA SysToolkit v", text)
            self.assertIn("no encontré una tarea", text)
            self.assertIn("demo.read: ok", text)
            reports = list((base / "data" / "reports").rglob("*.json"))
            self.assertEqual(len(reports), 1)



class IntentList(unittest.TestCase):
    def test_grouped_by_area_without_ids_or_globs(self):
        from types import SimpleNamespace
        from miia.core.tool_registry import load_registry
        out: list[str] = []
        fake = SimpleNamespace(s=SimpleNamespace(registry=load_registry(), context=make_context()),
                               t=Terminal(write=out.append))
        App.list_intents(fake)
        text = "\n".join(out)
        areas = [line for line in out if line and not line.startswith(" ")][1:-1]
        self.assertEqual(areas[:3], ["Sistema y rendimiento", "Hardware", "Discos y almacenamiento"])
        self.assertIn("Red", areas)
        self.assertNotIn("network.dns_check", text)   # sin identificadores técnicos
        self.assertNotIn("*", text)                    # sin comodines de palabras clave
        self.assertIn("«lento»", text)
        self.assertIn("[pide autorización", text)      # el firewall es R1
        self.assertTrue(all(len(line) <= 99 for line in text.splitlines()))


class SummaryTests(unittest.TestCase):
    def test_smart_summary_from_real_vm_output(self):
        from miia.core.tool_registry import load_registry
        from miia.interface.tui import summarize
        tool = load_registry().tools["storage.smart_health"]
        # Forma real de la salida de smartctl 7.5 sobre el disco virtual de VirtualBox (2026-12-07).
        parsed = {"model_name": "VBOX HARDDISK", "smart_support": {"available": False},
                  "smartctl": {"exit_status": 4, "version": [7, 5]}}
        self.assertEqual(summarize(tool, {"parsed": parsed}),
                         [("model_name", "VBOX HARDDISK"), ("smart_support.available", False),
                          ("smartctl.exit_status", 4)])
        self.assertEqual(summarize(tool, {}), [])


if __name__ == "__main__":
    unittest.main()
