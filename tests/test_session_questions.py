"""Cómo pregunta la sesión los parámetros (2026-12-10).

- Los opcionales con `ask_if` se preguntan igual, en el orden del manifiesto, y Enter deja
  el valor por defecto (instalar escritorio: acción, destino, origen).
- En una carpeta (`path`) se ofrece "montar una partición ahora": la sesión corre
  storage.mount en el medio, con el modo que sugiere el manifiesto, y vuelve a preguntar.
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from miia.adapters.linux import FALLBACK
from miia.core.arguments import render_argv
from miia.core.audit import AuditLog
from miia.core.context_detector import Detection
from miia.core.inventory import MOUNT_ACTION
from miia.core.probe import Probe
from miia.core.session import Session, _not_run
from miia.core.tool_registry import Registry
from tests.helpers import ROOTS, default_config, make_context, python_tool
from tests.test_session_tui import ScriptedUI

ECHO = "import sys; print(sys.argv[1:])"
DESKTOP_PARAMS = [
    {"name": "desktop", "type": "enum", "required": True, "choices": ["xfce", "kde"]},
    {"name": "action", "type": "enum", "required": False, "choices": ["instalar", "descargar"],
     "default": "instalar", "ask_if": {}},
    {"name": "target", "type": "enum", "required": False, "choices": ["live", "disco"],
     "required_if": {"action": ["instalar"]}},
    {"name": "source", "type": "enum", "required": False, "choices": ["auto", "usb"], "default": "auto",
     "ask_if": {"action": ["instalar"]}},
]


class RecordingUI(ScriptedUI):
    def __init__(self, answers=(), confirms=()):
        super().__init__(params=answers, confirms=confirms)
        self.asked = []

    def ask_param(self, tool, param, error, options):
        self.asked.append((tool.id, param["name"]))
        self.errors = getattr(self, "errors", []) + [error]
        return super().ask_param(tool, param, error, options)


class Questions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def session(self, ui, *tools) -> Session:
        reg = Registry(tools={t.id: t for t in tools}, intents={})
        probe = Probe(ROOTS / "kali_live", path="", allow_commands=False)   # tiene /sys/class/block/sda
        return Session(registry=reg, detection=Detection(make_context({"sudo": "/usr/bin/sudo"}), FALLBACK),
                       config=default_config(), probe=probe, audit=AuditLog(self.base / "audit.jsonl", "x"), ui=ui)

    def desktop(self):
        return python_tool(self.base / "desk", "demo.desktop", ECHO, risk="R1", parameters=DESKTOP_PARAMS,
                           argv=["--desktop", "{desktop}", "--action", "{action}", "--target", "{target}",
                                 "--source", "{source}"])

    def test_optional_questions_in_order_with_enter_for_the_default(self):
        ui = RecordingUI(["xfce", "", "live", ""], confirms=[True])
        self.session(ui, self.desktop()).handle_tool("demo.desktop")
        self.assertEqual([name for _, name in ui.asked], ["desktop", "action", "target", "source"])
        self.assertEqual(ui.confirm_calls, [("demo.desktop", {"desktop": "xfce", "action": "instalar",
                                                              "target": "live", "source": "auto"})])

    def test_the_answer_decides_what_else_is_asked(self):
        ui = RecordingUI(["kde", "descargar"], confirms=[True])
        self.session(ui, self.desktop()).handle_tool("demo.desktop")
        self.assertEqual([name for _, name in ui.asked], ["desktop", "action"])   # sin destino ni origen
        self.assertEqual(ui.confirm_calls[0][1], {"desktop": "kde", "action": "descargar", "source": "auto"})

    def test_values_from_the_request_are_not_asked_again(self):
        ui = RecordingUI(["live"], confirms=[True])
        self.session(ui, self.desktop()).handle_tool("demo.desktop", {"desktop": "xfce", "action": "instalar",
                                                                      "source": "usb"})
        self.assertEqual([name for _, name in ui.asked], ["target"])

    def test_enter_on_a_required_question_cancels(self):
        ui = RecordingUI([""])
        entry = self.session(ui, self.desktop()).handle_tool("demo.desktop")
        self.assertEqual(entry["results"][0]["status"], "cancelled")
        self.assertEqual(ui.confirm_calls, [])

    def test_invalid_answers_are_limited(self):
        ui = RecordingUI(["vim", "emacs", "nano", "ed"])
        entry = self.session(ui, self.desktop()).handle_tool("demo.desktop")
        self.assertEqual(entry["results"][0]["status"], "cancelled")
        self.assertIn("demasiados intentos", ui.notes[-1])


class MountInTheMiddle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def tools(self, with_mount=True):
        triage = python_tool(self.base / "triage", "demo.triage", ECHO, risk="R1",
                             parameters=[{"name": "root", "type": "path", "required": True,
                                          "allowed_roots": ["/mnt"], "mount_mode": "lectura"}],
                             argv=["--root", "{root}"])
        tools = [triage]
        if with_mount:
            tools.append(python_tool(self.base / "mount", "storage.mount", ECHO, risk="R3", privilege="root",
                                     parameters=[{"name": "device", "type": "block_device", "required": True,
                                                  "suggest": "partition"},
                                                 {"name": "mode", "type": "enum", "required": False,
                                                  "choices": ["lectura", "escritura"], "default": "lectura",
                                                  "ask_if": {}}],
                                     argv=["--device", "{device}", "--mode", "{mode}"]))
        return tools

    def session(self, ui, tools):
        return Questions.session(self, ui, *tools)

    def test_a_folder_that_does_not_exist_is_asked_again(self):
        # 2026-12-10: la IA pasó /mnt/windows, que no existía, y la herramienta falló.
        ui = RecordingUI(["/mnt/windows", ""])
        entry = self.session(ui, self.tools()).handle_tool("demo.triage")
        self.assertEqual(ui.asked, [("demo.triage", "root"), ("demo.triage", "root")])
        self.assertIn("no existe la carpeta", ui.errors[1])
        self.assertEqual(entry["results"][0]["status"], "cancelled")
        self.assertEqual(ui.confirm_calls, [])

    def test_the_partition_just_mounted_is_used(self):
        # 2026-12-13, equipo real: se volvía a mostrar la lista y se montaba la misma una y otra vez.
        ui = RecordingUI([MOUNT_ACTION, "/dev/sda"], confirms=[True, True])
        tools = self.tools()

        def fake(tool, values, *, plan_id, step, **_):
            return {**_not_run(plan_id, step, tool.id, "ok", ""), "argv": render_argv(tool.manifest["argv"], values)}
        with mock.patch("miia.core.session.device_mountpoint", return_value="/mnt") as where, \
                mock.patch("miia.core.session.execute", side_effect=fake), \
                mock.patch.object(Session, "_dir_exists", lambda self, path: True):
            entry = self.session(ui, tools).handle_tool("demo.triage")
        self.assertEqual(where.call_args.args[1], "/dev/sda")
        self.assertEqual(ui.asked, [("demo.triage", "root"), ("storage.mount", "device")])
        self.assertEqual(entry["results"][0]["status"], "ok")

    def test_mount_now_runs_the_mount_tool_and_asks_again(self):
        ui = RecordingUI([MOUNT_ACTION, "/dev/sda"], confirms=[True])
        s = self.session(ui, self.tools())
        entry = s.handle_tool("demo.triage")
        self.assertEqual(ui.asked, [("demo.triage", "root"), ("storage.mount", "device"), ("demo.triage", "root")])
        # El modo sale del manifiesto de la herramienta que necesitaba la carpeta.
        self.assertEqual(ui.confirm_calls, [("storage.mount", {"device": "/dev/sda", "mode": "lectura"})])
        self.assertTrue(ui.options[0][-1].action)                       # ofrecido en la lista
        self.assertEqual([e["plan"]["intent"] for e in s.entries], ["storage.mount", "demo.triage"])
        self.assertEqual(entry["results"][0]["status"], "cancelled")    # después no eligió carpeta

    def test_not_offered_without_the_mount_tool(self):
        ui = RecordingUI([])
        self.session(ui, self.tools(with_mount=False)).handle_tool("demo.triage")
        self.assertFalse(any(o.action for o in ui.options[0]))

    def test_mount_action_never_reaches_a_tool(self):
        # Sin la herramienta de montar, el valor de la acción se valida como cualquier texto.
        ui = RecordingUI([MOUNT_ACTION])
        entry = self.session(ui, self.tools(with_mount=False)).handle_tool("demo.triage")
        self.assertEqual(entry["results"][0]["status"], "cancelled")
        self.assertEqual(ui.confirm_calls, [])


if __name__ == "__main__":
    unittest.main()
