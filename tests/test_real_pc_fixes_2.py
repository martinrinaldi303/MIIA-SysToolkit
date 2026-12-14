"""Fallas vistas en el equipo real el 2026-12-13 a la noche (docs/bitacora.md)."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from miia.core import executor, inventory
from miia.core.executor import Interpreters, execute
from miia.core.paths import TOOLS_DIR
from miia.interface import smalltalk
from miia.interface.tui import Terminal, TerminalUI, is_command
from tests.helpers import python_tool
from tests.test_inventory import ROOT, FixtureProbe, probe, values
from tests.test_real_pc_fixes import RealPcCase
from tests.test_session_questions import RecordingUI

IP_PARAMS = [
    {"name": "interface", "type": "string", "required": True, "pattern": "^[A-Za-z0-9_.:@-]{1,15}$", "suggest": "interface"},
    {"name": "address", "type": "ipv4_interface", "required": True},
    {"name": "gateway", "type": "ipv4_interface", "required": False, "ask_if": {}, "suggest": "gateway"}]


class Network(RealPcCase):
    def test_wrong_values_are_rejected_when_typed(self):
        tool = python_tool(self.base / "ip", "demo.ip", "print(1)", risk="R3", parameters=IP_PARAMS)
        ui = RecordingUI(["8.8.8.8", "eth0", "192.168.0.15", "192.168.0.15/24", "192.168.1.1", "192.168.0.1"],
                         confirms=[False])
        self.session(ui, tool).handle_tool("demo.ip")
        self.assertIn("no tiene una placa «8.8.8.8»", ui.errors[1])
        self.assertIn("falta la máscara. Lo más común es 192.168.0.15/24", ui.errors[3])
        self.assertIn("192.168.1.1 no está en la red de 192.168.0.15/24", ui.errors[5])
        self.assertEqual(ui.confirm_calls[0][1], {"interface": "eth0", "address": "192.168.0.15/24",
                                                  "gateway": "192.168.0.1/32"})

    def test_a_route_to_one_host_is_not_a_network(self):
        net = [("eth0", inventory.ipaddress.IPv4Network(n), None) for n in ("192.168.0.0/24", "192.168.0.1/32")]
        with mock.patch.object(inventory, "routes", return_value=net):
            self.assertEqual(values(inventory.network_options(probe())), ["192.168.0.0/24"])
            self.assertNotIn("/32", "".join(o.label for o in inventory.interface_options(probe())))


class Commands(unittest.TestCase):
    def test_commands_and_paths(self):
        for text in ("/experto", "/experto 27", "/IA iniciar", "/salir", "/exit"):
            self.assertTrue(is_command(text), text)
        for text in ("/mnt/ventoy", "/", "salir", "27", "/media/kali"):
            self.assertFalse(is_command(text), text)

    def test_a_command_in_a_question_leaves_it(self):
        out = []
        term = Terminal(read=lambda prompt: "/experto", write=out.append)
        ui = TerminalUI(term, None)
        tool = type("T", (), {"id": "demo.x"})()
        param = {"name": "donde", "type": "path", "allowed_roots": ["/mnt"]}
        self.assertIsNone(ui.ask_param(tool, param, None, [inventory.Option("/mnt/a")]))
        self.assertEqual(term.pending, "/experto")
        self.assertIn("dejo demo.x", out[-1])
        self.assertIsNone(ui.ask_param(tool, param, None, None))      # la pregunta de afuera también se deja

    def test_asking_for_the_tools(self):
        for text in ("mostrame todas las herramientas", "mustrame todas las herramientas", "qué herramientas tenés",
                     "herramientas"):
            self.assertEqual(smalltalk.classify(text), "tools", text)
        for text in ("instalá las herramientas de red", "qué herramientas usa este virus"):
            self.assertNotEqual(smalltalk.classify(text), "tools", text)


class Mounted(unittest.TestCase):
    def test_where_a_partition_is_mounted(self):
        p = FixtureProbe(ROOT, path="", allow_commands=False)
        for disk in inventory.block_devices(p):
            for part in disk.partitions:
                self.assertEqual(inventory.device_mountpoint(p, f"/dev/{part.name}"),
                                 part.mountpoints[0] if part.mountpoints else None)
        self.assertIsNone(inventory.device_mountpoint(p, "/dev/sdz9"))


class CtrlC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def run_tool(self, risk, interrupts, **kw):
        """Corre una herramienta que dura 1 s y corta la espera `interrupts` veces."""
        tool = python_tool(self.base / risk, "demo.slow", "import time; print('una', flush=True); time.sleep(1); print('dos')",
                           risk=risk)
        tool.manifest["output"]["live"] = kw.pop("live", False)
        real, left, notes = subprocess.Popen.wait, [interrupts], []

        def wait(proc, timeout=None):
            if left[0]:
                left[0] -= 1
                raise KeyboardInterrupt
            return real(proc, timeout)
        with mock.patch.object(subprocess.Popen, "wait", wait):
            result = execute(tool, {}, plan_id="a", step=1, elevate=False, interpreters=Interpreters(bash=None),
                             default_max_bytes=4096, notify=notes.append, **kw)
        return result, notes

    def test_it_stops_the_tool_and_not_miia(self):
        result, notes = self.run_tool("R2", 1)
        self.assertEqual((result["status"], result["exit_code"], notes), ("cancelled", None, []))
        self.assertIn("la cortaste con Ctrl+C", result["stderr"])
        self.assertLess(result["duration_ms"], 5000)

    def test_a_tool_that_changes_something_warns_first(self):
        result, notes = self.run_tool("R3", 1)
        self.assertEqual(result["status"], "ok")            # una sola vez: avisa y la deja terminar
        self.assertIn("Ctrl+C otra vez", notes[0])
        self.assertEqual(self.run_tool("R4", 2)[0]["status"], "cancelled")

    def test_live_output(self):
        lines = []
        result, _ = self.run_tool("R0", 0, live=True, on_line=lines.append)
        self.assertEqual(lines, ["una", "dos"])
        self.assertEqual(result["stdout"].split(), ["una", "dos"])
        lines.clear()
        self.run_tool("R0", 0, on_line=lines.append)        # sin `live` en el manifiesto no se adelanta nada
        self.assertEqual(lines, [])

    def test_root_tools_are_stopped_with_the_same_sudo(self):
        proc = mock.Mock(pid=4321)
        with mock.patch.object(executor.os, "name", "posix"), \
                mock.patch.object(executor.os, "killpg", create=True) as killpg, \
                mock.patch.object(executor.signal, "SIGKILL", 9, create=True), \
                mock.patch.object(executor.subprocess, "run") as run:
            run.return_value.returncode = 0
            executor._signal_tree(proc, "SIGKILL", "/usr/bin/sudo")
            self.assertEqual(run.call_args.args[0], ["/usr/bin/sudo", "-n", "--", "kill", "-KILL", "--", "-4321"])
            killpg.assert_not_called()                      # señalar solo a sudo dejaba viva la herramienta
            run.return_value.returncode = 1
            executor._signal_tree(proc, "SIGKILL", "/usr/bin/sudo")
            killpg.assert_called_once_with(4321, 9)
            run.reset_mock()
            executor._signal_tree(proc, "SIGKILL", None)
            run.assert_not_called()

    def test_shown_once(self):
        out = []
        ui = TerminalUI(Terminal(write=out.append), None)
        tool = python_tool(self.base / "x", "demo.live", "")
        ui.live_line("esperando en 192.168.0.13\x1b[2J")
        result = {"status": "error", "duration_ms": 1, "stdout": "esperando en 192.168.0.13\n", "stderr": "nadie llamó",
                  "truncated": False}
        ui.show_result(tool, result)
        text = "\n".join(out)
        self.assertEqual(text.count("esperando en"), 1)
        self.assertNotIn("\x1b", text)
        self.assertIn("nadie llamó", text)
        ui.show_result(tool, result)                        # la siguiente vuelve a mostrar su salida
        self.assertEqual("\n".join(out).count("esperando en"), 2)


class Scripts(unittest.TestCase):
    def test_a_lost_destination_is_an_error(self):
        text = (TOOLS_DIR / "recovery/deleted_files/run.sh").read_text(encoding="utf-8")
        self.assertLess(text.index("miia_still_writable"), text.index("archivos recuperados"))
        self.assertIn("sync", (TOOLS_DIR / "_lib/common.sh").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
