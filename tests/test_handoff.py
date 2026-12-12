"""Salir de MIIA y abrir el escritorio recién instalado (ADR 0019, 2026-12-10).

En Arch, "exit" sin barra no cerraba MIIA y después de instalar XFCE había que apagar el
equipo. Ahora salir/exit funcionan con o sin barra, y tras instalar un escritorio en el live
MIIA ofrece cerrarse y abrirlo con un comando fijo (startx o reiniciar la pantalla de inicio).
"""

import tempfile
import unittest
from pathlib import Path

from miia.core import handoff
from miia.core.probe import SAFE_PATH, Probe
from miia.interface.tui import App, Terminal, TerminalUI, is_exit
from tests.test_session_tui import build_session

LIGHTDM = "/lib/systemd/system/lightdm.service"


class FakeProbe(Probe):
    def __init__(self, which=(), link=None, files=()):
        super().__init__("/no-existe", path="", allow_commands=False)
        self._which = {name: f"/usr/bin/{name}" for name in which}
        self._link, self._files = link, set(files)

    def which(self, name):
        return self._which.get(name)

    def readlink(self, rel):
        return self._link if rel == handoff.DM_LINK else None

    def exists(self, rel):
        return rel in self._files


def entry(desktop="xfce", target="live", action="instalar", status="ok", tool_id=handoff.TOOL_ID):
    argv = ["/usr/bin/sudo", "-n", "/usr/bin/bash", "/tmp/miia/run.sh", "--", "--desktop", desktop,
            "--target", target, "--source", "auto", "--action", action]
    return {"results": [{"tool_id": tool_id, "status": status, "argv": argv}]}


class InstalledDesktop(unittest.TestCase):
    def test_only_a_successful_live_install(self):
        self.assertEqual(handoff.installed_desktop(entry()), "xfce")
        self.assertEqual(handoff.installed_desktop(entry("lxqt")), "lxqt")
        self.assertIsNone(handoff.installed_desktop(entry(status="error")))
        self.assertIsNone(handoff.installed_desktop(entry(target="disco")))
        self.assertIsNone(handoff.installed_desktop(entry(action="descargar")))
        self.assertIsNone(handoff.installed_desktop(entry(tool_id="storage.disk_usage")))
        self.assertIsNone(handoff.installed_desktop(entry(desktop="xfce; reboot")))
        self.assertIsNone(handoff.installed_desktop(None))


class PlanDesktop(unittest.TestCase):
    def test_arch_console_without_display_manager_uses_startx(self):
        plan = handoff.plan_desktop("xfce", FakeProbe(which=["startx", "startxfce4"]), {}, uid=0, sudo=None)
        self.assertEqual(plan.argv, ["/usr/bin/startx", "/usr/bin/startxfce4"])
        self.assertIsNone(plan.warning)
        self.assertIn("XFCE", plan.description)

    def test_startx_needs_both_binaries_and_a_known_session(self):
        self.assertIsNone(handoff.plan_desktop("xfce", FakeProbe(which=["startx"]), {}, uid=0, sudo=None))
        self.assertIsNone(handoff.plan_desktop("kde", FakeProbe(which=["startx", "startplasma-x11"]), {},
                                               uid=0, sudo=None))
        # Ya en un escritorio sin pantalla de inicio conocida: no se abre otro X encima.
        self.assertIsNone(handoff.plan_desktop("xfce", FakeProbe(which=["startx", "startxfce4"]),
                                               {"DISPLAY": ":0"}, uid=0, sudo=None))

    def test_kali_desktop_restarts_lightdm_with_sudo_and_warns(self):
        probe = FakeProbe(which=["systemctl"], link=LIGHTDM, files=[handoff.DM_DEFAULT_SESSION["lightdm"]])
        plan = handoff.plan_desktop("kde", probe, {"DISPLAY": ":0.0"}, uid=1000, sudo="/usr/bin/sudo")
        self.assertEqual(plan.argv, ["/usr/bin/sudo", "/usr/bin/systemctl", "restart", "display-manager.service"])
        self.assertIn("esta terminal", plan.warning)

    def test_root_console_with_display_manager(self):
        probe = FakeProbe(which=["systemctl", "startx", "startxfce4"], link=LIGHTDM,
                          files=[handoff.DM_DEFAULT_SESSION["lightdm"]])
        plan = handoff.plan_desktop("xfce", probe, {}, uid=0, sudo=None)
        self.assertEqual(plan.argv, ["/usr/bin/systemctl", "restart", "display-manager.service"])
        self.assertIsNone(plan.warning)

    def test_no_restart_when_the_default_session_was_not_set(self):
        # Sin el archivo de la herramienta (o con gdm) reiniciar volvería al escritorio anterior.
        self.assertIsNone(handoff.plan_desktop("kde", FakeProbe(which=["systemctl"], link=LIGHTDM), {},
                                               uid=0, sudo=None))
        gdm = FakeProbe(which=["systemctl"], link="/lib/systemd/system/gdm3.service")
        self.assertIsNone(handoff.plan_desktop("gnome", gdm, {}, uid=0, sudo=None))
        no_sudo = FakeProbe(which=["systemctl"], link=LIGHTDM, files=[handoff.DM_DEFAULT_SESSION["lightdm"]])
        self.assertIsNone(handoff.plan_desktop("xfce", no_sudo, {}, uid=1000, sudo=None))


class PlanPower(unittest.TestCase):
    def test_systemctl_with_sudo_when_not_root(self):
        plan = handoff.plan_power("apagar", FakeProbe(which=["systemctl"]), {}, uid=1000, sudo="/usr/bin/sudo")
        self.assertEqual(plan.argv, ["/usr/bin/sudo", "/usr/bin/systemctl", "poweroff"])
        plan = handoff.plan_power("reiniciar", FakeProbe(which=["systemctl"]), {"DISPLAY": ":0"}, uid=0, sudo=None)
        self.assertEqual(plan.argv, ["/usr/bin/systemctl", "reboot"])
        self.assertIn("ventanas", plan.warning)

    def test_without_systemd_or_sudo(self):
        self.assertEqual(handoff.plan_power("apagar", FakeProbe(which=["poweroff"]), {}, uid=0, sudo=None).argv,
                         ["/usr/bin/poweroff"])
        self.assertIsNone(handoff.plan_power("apagar", FakeProbe(), {}, uid=0, sudo=None))
        self.assertIsNone(handoff.plan_power("apagar", FakeProbe(which=["systemctl"]), {}, uid=1000, sudo=None))


class Launch(unittest.TestCase):
    def test_execs_the_fixed_command_with_a_safe_path(self):
        calls = []
        code = handoff.launch(handoff.Handoff(["/usr/bin/startx", "/usr/bin/startxfce4"], "x"), print,
                              execve=lambda path, argv, env: calls.append((path, argv, env)))
        self.assertEqual(code, 0)
        path, argv, env = calls[0]
        self.assertEqual((path, argv), ("/usr/bin/startx", ["/usr/bin/startx", "/usr/bin/startxfce4"]))
        self.assertEqual(env["PATH"], SAFE_PATH)
        self.assertNotIn("MIIA_BUNDLE", env)

    def test_failure_is_reported(self):
        warnings = []

        def fail(path, argv, env):
            raise FileNotFoundError(2, "no existe")
        self.assertEqual(handoff.launch(handoff.Handoff(["/usr/bin/startx"], "x"), warnings.append, execve=fail), 1)
        self.assertIn("no se pudo ejecutar /usr/bin/startx", warnings[0])


class AppFlow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def app(self, lines=(), answers=()):
        """lines: lo que se escribe en «Usuario>» (agotadas, «salir»); answers: el resto de
        las preguntas (agotadas, «n»: no guardar el informe, no activar la IA)."""
        out, lines, answers = [], iter(lines), iter(answers)

        def read(prompt):
            out.append(prompt)
            return next(lines, "salir") if "Usuario" in prompt else next(answers, "n")
        term = Terminal(read=read, write=out.append)
        session = build_session(self.base, TerminalUI(term, None))
        app = App(session, term, self.base / "data")
        app.env = {}
        return app, out

    def test_exit_words_with_or_without_slash(self):
        for word in ("salir", "exit", "EXIT", " quit ", "/salir", "/exit", "/q"):
            self.assertTrue(is_exit(word), word)
        for word in ("salir del disco", "exito", "/salirr"):
            self.assertFalse(is_exit(word), word)
        app, out = self.app(["exit", "no debería leerse"])
        self.assertEqual(app.run(), 0)
        self.assertEqual(sum("Usuario" in line for line in out), 1)
        self.assertIn("poweroff", "\n".join(out))   # en la consola dice cómo apagar

    def test_offer_after_installing_and_leave(self):
        app, out = self.app(answers=[""])   # Enter: acepta abrir el escritorio
        app.s.probe = FakeProbe(which=["startx", "startxfce4"])
        app.s.entries.append({**entry(), "request": None, "intent": {}, "plan": {}})
        app.offer_desktop()
        self.assertTrue(app.leaving)
        self.assertEqual(app.handoff.argv, ["/usr/bin/startx", "/usr/bin/startxfce4"])
        self.assertEqual(app.run(), 0)
        self.assertFalse(any("Usuario" in line for line in out))   # no vuelve a pedir nada
        text = "\n".join(out)
        self.assertIn("hay que abrir XFCE en esta pantalla (startx)", text)
        self.assertIn("Ahora voy a abrir XFCE", text)
        events = (self.base / "audit.jsonl").read_text(encoding="utf-8")
        self.assertIn('"event": "handoff"', events)

    def test_power_off_asks_and_then_leaves(self):
        app, out = self.app(["/apagar"], answers=["s"])
        app.s.probe = FakeProbe(which=["systemctl"])
        app.s.context["privileges"]["uid"] = 0
        self.assertEqual(app.run(), 0)
        self.assertEqual(app.handoff.argv, ["/usr/bin/systemctl", "poweroff"])
        self.assertIn("Ahora voy a apagar el equipo", "\n".join(out))
        self.assertIn('"power": "apagar"', (self.base / "audit.jsonl").read_text(encoding="utf-8"))

    def test_power_words_without_slash_and_default_no(self):
        app, out = self.app(["reiniciar"], answers=[""])   # Enter = no
        app.s.probe = FakeProbe(which=["systemctl"])
        app.s.context["privileges"]["uid"] = 0
        self.assertEqual(app.run(), 0)
        self.assertIsNone(app.handoff)
        self.assertIn("¿Reiniciar el equipo?", "\n".join(out))

    def test_restarting_the_computer_in_other_words_also_asks(self):
        # Martín, 2026-12-12: «resetear la compu». Enter = no; después «s» lo hace.
        app, out = self.app(["resetear la compu", "reiniciá el equipo"], answers=["", "s"])
        app.s.probe = FakeProbe(which=["systemctl"])
        app.s.context["privileges"]["uid"] = 0
        self.assertEqual(app.run(), 0)
        text = "\n".join(out)
        self.assertEqual(text.count("¿Reiniciar el equipo?"), 2)
        self.assertIn("no hago nada", text)
        self.assertEqual(app.handoff.argv, ["/usr/bin/systemctl", "reboot"])
        self.assertEqual(app.s.entries, [])    # ninguna herramienta en el medio

    def test_declined_or_untrusted_runtime_keeps_miia_open(self):
        app, out = self.app(answers=["n"])
        app.s.probe = FakeProbe(which=["startx", "startxfce4"])
        app.s.entries.append({**entry(), "request": None, "intent": {}, "plan": {}})
        app.offer_desktop()
        self.assertFalse(app.leaving)
        self.assertIsNone(app.handoff)
        app.s.config = app.s.config.__class__(**{**app.s.config.__dict__, "runtime_trusted": False})
        app.offer_desktop()   # sin firma válida no se ofrece nada que corra como root
        self.assertIsNone(app.handoff)


if __name__ == "__main__":
    unittest.main()
