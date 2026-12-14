"""Fallas vistas en el equipo real el 2026-12-12 y el 2026-12-13 (docs/bitacora.md)."""

import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from miia.adapters.linux import FALLBACK
from miia.ai import explainer
from miia.ai.llm_backend import grounded
from miia.core import inventory
from miia.core.arguments import ArgumentError, validate_args
from miia.core.audit import AuditLog
from miia.core.context_detector import Detection
from miia.core.paths import TOOLS_DIR
from miia.core.session import Session
from miia.core.tool_registry import Registry, load_registry
from miia.interface import smalltalk
from miia.interface.presenters import present
from miia.interface.tui import App, Terminal, TerminalUI, preview
from tests.helpers import default_config, make_context, python_tool
from tests.test_inventory import ROOT, FixtureProbe, label, probe, values
from tests.test_session_questions import RecordingUI

ECHO = "import sys; print(sys.argv[1:])"
DEST = {"name": "destination", "type": "path", "required": True, "allowed_roots": ["/mnt", "/media"],
        "other_disk_than": "device", "mount_mode": "escritura"}


def posix_paths():
    """En Windows realpath convierte /mnt en C:\\mnt: los tests usan las rutas tal cual."""
    return mock.patch("miia.core.arguments.os.path.realpath", side_effect=lambda p: os.fspath(p))


class RealPcCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        patcher = posix_paths()
        patcher.start()
        self.addCleanup(patcher.stop)

    def session(self, ui, *tools, root=ROOT) -> Session:
        return Session(registry=Registry(tools={t.id: t for t in tools}, intents={}),
                       detection=Detection(make_context({"sudo": "/usr/bin/sudo"}), FALLBACK), config=default_config(),
                       probe=FixtureProbe(root, path="", allow_commands=False),
                       audit=AuditLog(self.base / "audit.jsonl", "x"), ui=ui)

    def root_copy(self) -> Path:
        root = self.base / "root"
        shutil.copytree(ROOT, root, symlinks=True)
        return root


class BrowseToAFile(RealPcCase):
    """Pedir un archivo ofrecía solo carpetas, y elegir cualquiera daba error."""

    def setUp(self):
        super().setUp()
        self.root = self.root_copy()
        docs = self.root / "mnt/windows/Users/Ana"
        docs.mkdir(parents=True)
        (docs / "factura.exe").write_bytes(b"MZ")
        (docs / ".ssh").mkdir()
        for i in range(inventory.BROWSE_PAGE + 5):
            (docs / f"foto{i:02}.jpg").write_bytes(b"x")
        self.tool = python_tool(self.base / "bin", "demo.binary", ECHO, risk="R1", argv=["{file}"],
                                parameters=[{"name": "file", "type": "path", "required": True, "path_kind": "file",
                                             "allowed_roots": ["/mnt", "/media"]}])

    def run_with(self, *answers):
        ui = RecordingUI(answers, confirms=[False])
        self.session(ui, self.tool, root=self.root).handle_tool("demo.binary")
        return ui

    def test_choosing_a_folder_opens_it(self):
        target = "/mnt/windows/Users/Ana/factura.exe"
        ui = self.run_with("/mnt/windows", "/mnt/windows/Users", "/mnt/windows/Users/Ana", target)
        self.assertEqual(ui.confirm_calls, [("demo.binary", {"file": target})])
        self.assertEqual(ui.errors, [None] * 4)              # abrir una carpeta no es un error
        inside = ui.options[3]
        self.assertIn("factura.exe", [o.show for o in inside])
        self.assertFalse(any(".ssh" in o.value for o in inside))   # excluido por privacidad

    def test_pages_and_going_up(self):
        ana = "/mnt/windows/Users/Ana"
        ui = self.run_with(ana, inventory.MORE_ACTION, inventory.UP_ACTION, "/mnt/windows", inventory.UP_ACTION, "")
        first, second, users = ui.options[1], ui.options[2], ui.options[3]
        self.assertIn(inventory.MORE_ACTION, values(first))
        self.assertNotIn(inventory.MORE_ACTION, values(second))
        self.assertFalse({o.value for o in first if not o.action} & {o.value for o in second if not o.action})
        self.assertIn(ana, values(users))
        self.assertEqual(values(ui.options[5]), values(ui.options[0]))   # arriba del disco: la lista de discos

    def test_the_rules_for_paths_still_apply(self):
        ui = self.run_with("/etc", "/mnt/windows/Users/Ana/.ssh", "/mnt/no-existe", "")
        self.assertEqual(ui.confirm_calls, [])
        self.assertIn("fuera de las raíces", ui.errors[1])
        self.assertIn("privacidad", ui.errors[2])

    def test_the_screen_shows_names_not_full_paths(self):
        out = []
        options = inventory.browse_options(FixtureProbe(self.root, path="", allow_commands=False),
                                           "/mnt/windows/Users/Ana")
        ui = TerminalUI(Terminal(read=lambda prompt: "1", write=out.append), None)
        tool = type("T", (), {"id": "demo.binary"})()
        picked = ui.ask_param(tool, {"name": "file", "type": "path", "path_kind": "file"}, None, options)
        self.assertEqual(picked, options[0].value)
        self.assertNotIn("/mnt/windows/Users/Ana/fac", "\n".join(out))
        self.assertNotIn("no hay ningún disco", "\n".join(out))

    def test_an_empty_folder_can_be_left(self):
        (self.root / "mnt/windows/vacia").mkdir()
        opts = inventory.browse_options(FixtureProbe(self.root, path="", allow_commands=False), "/mnt/windows/vacia")
        self.assertEqual(values(opts), [inventory.UP_ACTION])
        self.assertIn("vacía", opts[0].label)


class Destinations(RealPcCase):
    def tool(self):
        return python_tool(self.base / "image", "demo.image", ECHO, risk="R3", argv=["{device}", "{destination}"],
                           parameters=[{"name": "device", "type": "block_device", "required": True}, DEST,
                                       {"name": "name", "type": "string", "required": True, "pattern": "^[a-z]+$"}])

    def test_the_same_disk_is_rejected_when_chosen(self):
        ui = RecordingUI(["/dev/sda1", "/mnt/sistema", "/media/kali/Datos USB", "caso"], confirms=[False])
        self.session(ui, self.tool()).handle_tool("demo.image")
        self.assertEqual([n for _, n in ui.asked], ["device", "destination", "destination", "name"])
        self.assertIn("mismo disco que /dev/sda1", ui.errors[2])
        self.assertEqual(ui.confirm_calls[0][1]["destination"], "/media/kali/Datos USB")

    def test_read_only_is_rejected_when_chosen(self):
        root = self.root_copy()
        mounts = root / "proc/mounts"
        mounts.write_text(mounts.read_text(encoding="utf-8").replace("/mnt/ventoy exfat rw", "/mnt/ventoy exfat ro"),
                          encoding="utf-8", newline="\n")
        ui = RecordingUI(["/dev/sda1", "/mnt/ventoy", "/media/kali/Datos USB", "caso"], confirms=[False])
        self.session(ui, self.tool(), root=root).handle_tool("demo.image")
        self.assertIn("solo lectura", ui.errors[2])
        self.assertIn("SOLO LECTURA", label(ui.options[1], "/mnt/ventoy"))
        self.assertNotIn("SOLO LECTURA", label(ui.options[1], "/media/kali/Datos USB"))


class Parameters(unittest.TestCase):
    def check(self, target):
        return validate_args([{"name": "target", "type": "hostname", "required": True}], {"target": target},
                             block_device_exists=lambda d: True, excluded=())[0]["target"]

    def test_a_number_is_not_a_host(self):
        for bad in ("1", "192.168", "300.1.1.1"):
            with self.assertRaises(ArgumentError, msg=bad):
                self.check(bad)
        for good in ("8.8.8.8", "google.com", "3com.com"):
            self.assertEqual(self.check(good), good)

    def test_nvme_health_only_offers_nvme(self):
        param = load_registry().tools["storage.nvme_health"].parameters[0]
        self.assertEqual(values(inventory.options_for(param, probe())), ["/dev/nvme0n1"])

    def test_the_word_disco_is_not_a_device(self):
        param = {"name": "device", "type": "block_device"}
        self.assertFalse(grounded("disco", param, ["revisa", "el", "disco"]))
        self.assertTrue(grounded("/dev/sda", param, ["revisa", "sda"]))


class Talk(unittest.TestCase):
    def test_asking_for_something_is_not_small_talk(self):
        self.assertIsNone(smalltalk.classify("que podes hacer para ver si tengo virus"))
        for text in ("qué podés hacer", "hola miia, que podes hacer?", "que podes hacer con esta compu",
                     "en que me podes ayudar"):
            self.assertEqual(smalltalk.classify(text), "capabilities", text)

    def test_ai_and_commands(self):
        for text in ("como activo la ia", "como prendo la inteligencia artificial"):
            self.assertEqual(smalltalk.classify(text), "ai_help", text)
        for text in ("me das los comandos", "que comandos hay"):
            self.assertEqual(smalltalk.classify(text), "commands", text)
        self.assertIsNone(smalltalk.classify("la ia dice que el disco esta roto"))


class Screen(unittest.TestCase):
    def test_the_conclusion_is_always_visible(self):
        lines = [f"dato {i}" for i in range(40)] + ["", "== Interpretación ==", "Sin problemas."]
        shown = preview(lines)
        self.assertEqual(shown[-1], "Sin problemas.")
        self.assertTrue(any("líneas más en el informe" in ln for ln in shown))
        self.assertLess(len(shown), 45)
        self.assertEqual(preview(lines[:10]), lines[:10])
        plain = preview([f"dato {i}" for i in range(40)])
        self.assertEqual(plain[-1], "... (15 líneas más en el informe)")

    def test_disks_are_not_shown_as_json(self):
        data = {"blockdevices": [{"path": "/dev/sda", "size": "116.2G", "tran": "usb", "model": "Disk 2.0",
                                  "mountpoints": [], "ro": False, "children": [
                                      {"path": "/dev/sda1", "size": "116.2G", "fstype": "exfat", "label": "Ventoy",
                                       "mountpoints": [None], "children": [
                                           {"path": "/dev/mapper/VentoyPart", "size": "116.2G",
                                            "mountpoints": ["/mnt/ventoy"]}]}]}]}
        self.assertEqual(present("storage.block_devices", data), [
            "/dev/sda  116.2G · usb · Disk 2.0",
            "    /dev/sda1  116.2G · exfat «Ventoy»",
            "        /dev/mapper/VentoyPart  116.2G · montado en /mnt/ventoy"])

    def test_expert_always_lists_unless_given_a_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            from tests.test_session_tui import build_session
            inputs = iter(["/experto", "2", "/experto", "/ia", "/experto 2", "mustrame todas las herramientas",
                           "99", "2", "/explicar", "/salir", "n"])
            out = []
            term = Terminal(read=lambda prompt: (out.append(prompt), next(inputs))[1], write=out.append)
            session = build_session(Path(tmp), TerminalUI(term, None))
            App(session, term, Path(tmp) / "data").run()
        text = "\n".join(out)
        self.assertEqual(text.count("  1. demo.disk "), 3)      # «/experto 2» no la muestra
        self.assertEqual(text.count("demo.read: ok"), 3)
        self.assertIn("elegí un número entre 1 y 2", text)
        self.assertIn("IA local", text)                         # /ia se atendió en vez de dar error
        self.assertNotIn("[disponible]", text)

    def test_commands_ignore_capital_letters(self):
        """«/IA INICIAR» daba «comando desconocido» (notebook, 2026-12-14)."""
        with tempfile.TemporaryDirectory() as tmp:
            from tests.test_session_tui import build_session
            inputs = iter(["/IA ESTADO", "/AYUDA", "/salir", "n"])
            out = []
            term = Terminal(read=lambda prompt: (out.append(prompt), next(inputs))[1], write=out.append)
            session = build_session(Path(tmp), TerminalUI(term, None))
            App(session, term, Path(tmp) / "data").run()
        self.assertNotIn("desconocido", "\n".join(out).replace("desconocido (adaptador", ""))

    def test_explain_on_a_slow_machine(self):
        from miia.ai.llm_backend import LlmError
        from miia.interface import ai_view
        out = []
        view = ai_view.AiView.__new__(ai_view.AiView)
        view.t, view.s, view.server = Terminal(write=out.append), mock.MagicMock(), mock.MagicMock()
        view.backend, view.selection = mock.MagicMock(), mock.MagicMock()
        with mock.patch.object(ai_view.AiView, "active", True), \
                mock.patch.object(ai_view.explainer, "explain",
                                  side_effect=LlmError("sin respuesta de llama-server: timed out")):
            view.explain({"results": [{"status": "ok"}]})
        self.assertIn("muy lento", out[-1])

    def test_explain_says_why_there_is_nothing(self):
        from miia.interface.ai_view import AiView
        out = []
        view = AiView.__new__(AiView)
        view.t = Terminal(write=out.append)
        view.explain({"results": [{"status": "cancelled"}]})
        self.assertIn("se canceló", out[0])
        self.assertTrue(explainer.explainable({"results": [{"status": "invalid_args"}]}))


class Scripts(unittest.TestCase):
    """La ejecución real se prueba en las ISO; esto cuida que las protecciones no se pierdan."""

    def read(self, rel):
        return (TOOLS_DIR / rel).read_text(encoding="utf-8")

    def test_wifi_errors_are_only_from_wifi_drivers(self):
        """«b43» aparecía dentro de una dirección de memoria (Kali, notebook, 2026-12-14)."""
        script = self.read("networking/wifi_diagnostic/run.sh")
        drivers = re.compile(r"\b(" + re.search(r"wifi_drv='([^']+)'", script)[1] + ")")
        self.assertIn('grep -E "\\b($wifi_drv)"', script)
        self.assertIsNone(drivers.search("[ 19.7] systemd-ssh-ge[678]: segfault at 0 ip 00007f638dc5bb6b "
                                         "sp 00007fffdfb431a8 error 6 in libc.so.6"))
        for line in ("b43-phy0 ERROR: Firmware file not found", "iwlwifi 0000:02:00.0: Direct firmware load failed",
                     "usb 1-5: rtl8xxxu: failed to load", "wlan0: authentication timed out"):
            self.assertIsNotNone(drivers.search(line), line)

    def test_smart_on_emmc_is_not_an_error_with_json(self):
        script = self.read("storage/smart_health/run.sh")
        self.assertLess(script.index("/dev/mmcblk*) miia_die 5"), script.index("smartctl -j"))

    def test_own_drive_is_protected(self):
        for rel in ("storage/fs_repair/run.sh", "recovery/grub_repair/run.sh", "storage/mount/run.sh"):
            self.assertIn("miia_on_own_drive", self.read(rel), rel)
        repair = self.read("storage/fs_repair/run.sh")
        self.assertLess(repair.index("miia_on_own_drive"), repair.index("fsck.vfat -a"))
        grub = self.read("recovery/grub_repair/run.sh")
        self.assertLess(grub.index("miia_on_own_drive"), grub.index("grub-install --target"))

    def test_mount_never_says_ok_to_writing_when_it_is_read_only(self):
        text = self.read("storage/mount/run.sh")
        self.assertIn('if [ "$now" = "$mode" ]; then', text)
        self.assertNotIn("umount -l", text)
        self.assertNotIn("umount -f", text)

    def test_network_tools_explain_a_missing_network(self):
        self.assertIn("miia_link_hint", self.read("networking/ip_config/run.sh"))
        self.assertIn("miia_has_route", self.read("networking/route_trace/run.sh"))
        desktop = self.read("system/desktop_install/run.sh")
        self.assertLess(desktop.index("miia_has_route"), desktop.index("remount,size="))


if __name__ == "__main__":
    unittest.main()
