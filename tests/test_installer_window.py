"""El asistente con ventanas (ADR 0026): páginas, canal con las ventanas y permisos."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from deploy import make_icon, make_launcher
from miia.core import user_tools
from installer import (Cancelled, InstallerError, flow, gtk_ui, setup_drive, taskbar, ventoy, window, windows_ui,
                       wizard)
from installer.disks import Partition
from installer.flow import ERASE, KEEP, KEEP_AND_UPDATE
from miia.ai.model_manager import load_catalog
from tests.test_installer import GB, KEY, FakeSystem, mini_package
from tests.test_installer import tempdir, usb, ventoy_parts

REPO = Path(__file__).resolve().parents[1]


class Script:
    """Hace de ventana: contesta cada página con lo anotado y revisa que la respuesta sea válida.

    Cada respuesta es `(título, evento)`; el título confirma que se mostró la página esperada."""

    def __init__(self, *answers):
        self.answers, self.pages, self.stages, self.log, self.closed = list(answers), [], [], [], False
        self.cancellable = True

    def show(self, page, refresh=None, every=3.0):
        json.dumps(page)                # todo lo que se manda tiene que poder ir por el canal
        self.pages.append(page)
        if not self.answers:
            raise AssertionError(f"página sin respuesta: {page['title']}: {page['text']}")
        title, event = self.answers.pop(0)
        if title not in page["title"]:
            raise AssertionError(f"se esperaba «{title}» y apareció «{page['title']}»: {page.get('error')}")
        if event == "refrescar":
            assert refresh()
            return None
        if event == "seguir":           # lo que hace la ventana al apretar Siguiente sin tocar nada
            event = {"event": "next", "choice": page.get("choice", {}).get("selected")}
        if "files" in page and "checked" not in event:
            event = {**event, "checked": [i for i, it in enumerate(page["files"]["items"]) if it["checked"]]}
        return window.check_event(event, page)

    def say(self, text=""):
        self.log.append(text)

    def stage(self, title, cancellable=True):
        self.stages.append(title)
        self.cancellable = cancellable

    def progress(self, label, done, total):
        pass

    def close(self):
        self.closed = True

    def page(self, title):
        return next(p for p in reversed(self.pages) if title in p["title"])


def pick(n):
    return {"event": "next", "choice": n}


BACK = {"event": "back"}
START, DISK, MODE, AI, ISO, TOOLS = (("Instalador", "seguir"), ("¿Qué disco", "seguir"), ("¿Qué hacemos", "seguir"),
                              ("¿Agregamos la IA", pick(0)), ("¿Qué ISO", "seguir"), ("¿Agregamos herramientas", "seguir"))
GO, ERASE_IT, END = (("Todo listo", "seguir"), ("Todo listo", {"event": "next", "check": True}),
                     ("Listo.", "seguir"))


class PagesCase(unittest.TestCase):
    def setUp(self):
        self.base = tempdir(self)
        self.pkg = mini_package(self.base / "pkg")
        self.drive = self.base / "unidad"
        self.drive.mkdir()
        (self.drive / "fotos.zip").write_text("fotos")
        self.fetched = []

    def iso(self, name, data=b"iso", folder="isos"):
        path = self.base / folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def run_wizard(self, system, *answers, simulate=False):
        def fetch(asset, folder, progress=None):
            self.fetched.append(asset.name)
            path = self.base / asset.name
            path.write_bytes(b"x")
            return path
        self.ui = Script(*answers)
        self.engine = wizard.Wizard(self.ui, system, self.pkg, load_catalog(), fetch=fetch, simulate=simulate)
        # En la PC de pruebas el lugar libre puede ser cualquiera.
        usage = mock.Mock(free=100 * GB)
        with mock.patch.object(ventoy, "extract", lambda archive, dest: dest), \
                mock.patch.object(wizard.shutil, "disk_usage", lambda _p: usage):
            self.engine.run()
        self.assertEqual(self.ui.answers, [])


class Pages(PagesCase):
    def test_new_disk_only_with_clicks(self):
        system = FakeSystem(self.drive, usb(parts=[Partition(1, GB, "FOTOS", "exFAT", ("E:\\",))]))
        kali = self.iso("kali-linux-2026.3-live-amd64.iso")
        self.run_wizard(system, START, DISK, AI, ("¿Qué ISO", {"event": "add_files", "paths": [kali]}), ISO,
                        TOOLS, ERASE_IT, END)
        self.assertEqual([c[0] for c in system.calls], ["ventoy", "mount", "finish"])
        self.assertTrue((self.drive / "MIIA/runtime/run_miia.py").is_file())
        self.assertEqual((self.drive / "kali-linux-2026.3-live-amd64.iso").read_bytes(), b"iso")
        confirm = self.ui.page("Todo listo")
        self.assertIn("FOTOS", confirm["error"])                # muestra qué se pierde
        self.assertEqual(confirm["kind"], "danger")
        self.assertIn("ADATA", self.ui.page("¿Qué disco")["note"])
        self.assertFalse(self.ui.page("Listo.")["back"])

    def test_erasing_needs_the_check(self):
        system = FakeSystem(self.drive, usb())
        with self.assertRaisesRegex(InstallerError, "sin confirmar"):
            self.run_wizard(system, START, DISK, AI, ISO, TOOLS, GO)
        self.assertEqual((system.calls, self.fetched), ([], []))
        self.assertTrue((self.drive / "fotos.zip").exists())

    def test_existing_ventoy_is_kept_by_default(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, MODE, AI, ISO, TOOLS, GO, END)
        self.assertEqual([c[0] for c in system.calls], ["mount", "finish"])
        self.assertTrue((self.drive / "fotos.zip").exists())
        self.assertEqual(self.fetched, [])
        self.assertNotIn("check", self.ui.page("Todo listo"))

    def test_update_and_start_over(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, ("¿Qué hacemos", pick(1)), AI, ISO, TOOLS, GO, END)
        self.assertEqual((self.engine.mode, system.calls[0]), (KEEP_AND_UPDATE, ("ventoy", "1", True)))
        self.assertTrue((self.drive / "fotos.zip").exists())
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, ("¿Qué hacemos", pick(2)), AI, ISO, TOOLS, ERASE_IT, END)
        self.assertEqual((self.engine.mode, system.calls[0]), (ERASE, ("ventoy", "1", False)))

    def test_going_back_undoes_the_choice(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, MODE, AI, ISO, TOOLS, ("Todo listo", BACK), ("¿Agregamos herramientas", BACK), ("¿Qué ISO", BACK),
                        ("¿Agregamos la IA", BACK), ("¿Qué hacemos", BACK), ("¿Qué disco", BACK), START, DISK, MODE, AI,
                        ISO, TOOLS, GO, END)
        # Al volver a elegir qué hacer, se suelta lo que se había montado para mirar.
        self.assertEqual([c[0] for c in system.calls], ["mount", "finish", "mount", "finish"])
        self.assertEqual(self.engine.mode, KEEP)

    def test_without_ventoy_back_skips_the_mode_page(self):
        system = FakeSystem(self.drive, usb())
        with self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, ("¿Agregamos la IA", BACK), ("¿Qué disco", {"event": "cancel"}))
        self.assertEqual(system.calls, [])

    def test_renamed_or_broken_ventoy(self):
        from dataclasses import replace
        data, boot = ventoy_parts()
        system = FakeSystem(self.drive, usb(parts=(replace(data, label="Mis cosas"), boot)))
        with self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, ("¿Qué hacemos", {"event": "cancel"}))
        mode = self.ui.page("¿Qué hacemos")
        self.assertIn("Mis cosas", mode["text"])
        self.assertIsNone(mode["choice"]["selected"])           # nada que borre viene marcado
        broken = replace(boot, fstype="exFAT", label="", mounts=("E:\\",), type=7)
        system = FakeSystem(self.drive, usb(parts=(data, broken)))
        self.run_wizard(system, START, DISK, MODE, AI, ISO, TOOLS, GO, END)
        self.assertEqual(system.calls[:2], [("ventoy", "1", True), ("tipo", "1")])

    def test_disk_plugged_in_later_appears_alone(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        stick, plugged = system.disk, []
        system.list_disks = lambda: [system.internal, *plugged]

        def plug(*_a):
            plugged[:] = [stick]
        self.ui = Script(START, ("¿Qué disco", "refrescar"), DISK, ("¿Qué hacemos", {"event": "cancel"}))
        engine = wizard.Wizard(self.ui, system, self.pkg, load_catalog())
        show = self.ui.show

        def show_and_plug(page, refresh=None, every=3.0):
            if "¿Qué disco" in page["title"]:
                plug()
            return show(page, refresh, every)
        self.ui.show = show_and_plug
        with self.assertRaises(Cancelled):
            engine.run()
        first, second = [p for p in self.ui.pages if "¿Qué disco" in p["title"]]
        self.assertEqual((first["choice"]["options"], first["choice"]["selected"]), ([], None))
        self.assertEqual(second["choice"]["selected"], 0)

    def test_disk_that_changed_is_not_accepted(self):
        system = FakeSystem(self.drive, usb())
        other = [system.internal, usb(serial="OTRO")]
        lists = iter([system.list_disks(), other, other])
        system.list_disks = lambda: next(lists)
        with self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, ("¿Qué disco", {"event": "cancel"}))
        self.assertIn("cambió", self.ui.page("¿Qué disco")["error"])

    def test_iso_list(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        (self.drive / "ya.iso").write_bytes(b"1")
        data, boot = ventoy_parts(mount=str(self.drive))
        system.disk = usb(parts=(data, boot))
        own = self.drive / "sub"
        own.mkdir()
        (own / "otra.iso").write_bytes(b"1")
        ok, text = self.iso("gparted-live-1.8.1-3-amd64.iso"), self.iso("nota.txt")
        folder = str(self.base / "isos")
        self.run_wizard(
            system, START, DISK, MODE, AI,
            ("¿Qué ISO", {"event": "add_files", "paths": [text, str(self.base / "no-esta.iso"), self.iso("ya.iso"),
                                                          str(own / "otra.iso")]}),
            ("¿Qué ISO", {"event": "add_folder", "paths": [folder]}),
            ("¿Qué ISO", {"event": "add_folder", "paths": [str(self.drive / "MIIA-nada")]}),
            ("¿Qué ISO", {"event": "add_files", "paths": [ok]}),        # repetida: no se duplica
            ("¿Qué ISO", {"event": "next", "checked": [0]}), TOOLS, GO, END)
        errors = [p["error"] for p in self.ui.pages if "files" in p]
        for part in ("nota.txt no es una ISO", "no-esta.iso no es una ISO", "ya.iso ya está en la unidad",
                     "otra.iso está en el disco"):
            self.assertIn(part, errors[1])
        self.assertIn("no se puede leer", errors[3])
        self.assertEqual([i["name"] for i in self.ui.page("¿Qué ISO")["files"]["items"]],
                         ["gparted-live-1.8.1-3-amd64.iso"])
        self.assertTrue((self.drive / "gparted-live-1.8.1-3-amd64.iso").is_file())

    def test_isos_that_do_not_fit(self):
        system = FakeSystem(self.drive, usb(size=5 * GB))
        self.iso("a.iso")
        self.iso("b.iso")
        with mock.patch.object(wizard.Wizard, "room", lambda self, entry: 5 if self.mode else 0), \
                self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, AI,
                            ("¿Qué ISO", {"event": "add_folder", "paths": [str(self.base / "isos")]}),
                            ("¿Qué ISO", {"event": "next", "checked": [0, 1]}), ("¿Qué ISO", {"event": "cancel"}))
        pages = [p for p in self.ui.pages if "files" in p]
        self.assertEqual([i["checked"] for i in pages[1]["files"]["items"]], [False, False])
        self.assertIn("No entran todas", pages[2]["error"])

    def test_iso_that_fails_does_not_lose_the_rest(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        gone, good = self.iso("a.iso"), self.iso("b.iso")
        start = system.mount

        def mount(disk):
            return start(disk)
        system.mount = mount
        real = wizard.isos.copy_to_drive

        def copy(source, root, progress=None):
            if source.name == "a.iso":
                raise InstallerError("no se pudo copiar a.iso")
            return real(source, root, progress)
        with mock.patch.object(wizard.isos, "copy_to_drive", copy):
            self.run_wizard(system, START, DISK, MODE, AI, ("¿Qué ISO", {"event": "add_files", "paths": [gone, good]}),
                            ISO, TOOLS, GO, END)
        self.assertTrue((self.drive / "b.iso").is_file())
        self.assertEqual(self.ui.pages[-1]["kind"], "warning")
        self.assertIn("a.iso", self.ui.pages[-1]["text"])

    def test_models_already_there_or_too_big_cannot_be_picked(self):
        system = FakeSystem(self.drive, usb(size=5 * GB))
        with self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, ("¿Agregamos la IA", {"event": "cancel"}))
        options = self.ui.page("¿Agregamos")["choice"]["options"]
        self.assertEqual([o.get("enabled", True) for o in options], [True, True, True, False])
        self.assertEqual(self.ui.page("¿Agregamos")["choice"]["selected"], 2)      # el mediano
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        catalog = load_catalog()
        with mock.patch.object(flow.Engine, "present_models", lambda self, root: [catalog.models[0]]), \
                self.assertRaises(Cancelled):
            self.run_wizard(system, START, DISK, MODE, ("¿Agregamos la IA", {"event": "cancel"}))
        page = self.ui.page("¿Agregamos")
        self.assertEqual(page["choice"]["selected"], 0)
        self.assertFalse(page["choice"]["options"][1]["enabled"])

    def test_simulation_writes_nothing(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, MODE, AI, ISO, TOOLS, GO, ("Simulación", "seguir"), simulate=True)
        self.assertEqual((system.calls, self.fetched), ([], []))
        self.assertFalse((self.drive / "MIIA").exists())


class OwnTools(PagesCase):
    """Página de herramientas propias (ADR 0029)."""
    GOOD = "# miia-descripcion: Saludar\n# miia-palabras: saludar\necho hola\n"

    def script(self, name, text=GOOD):
        return self.iso(name, text.encode(), "scripts")

    def index(self):
        return json.loads((self.drive / "MIIA/herramientas-propias/indice.json").read_text())["herramientas"]

    def test_added_listed_and_removed(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        add = ("¿Agregamos herramientas", {"event": "add_files", "paths": [
            self.script("saludo.sh"), self.script("mala.sh", "echo nada\n"), self.script("b.txt")]})
        self.run_wizard(system, START, DISK, MODE, AI, ISO, add, TOOLS, GO, END)
        page = self.ui.page("¿Agregamos herramientas")
        self.assertIn("mala.sh: falta la línea", page["error"])
        self.assertIn("b.txt: tiene que ser", page["error"])
        self.assertIn("no puede revisar", page["text"])
        self.assertNotIn("add_folder", page["files"])
        self.assertIn("saludo.sh", self.ui.page("Todo listo")["text"])
        self.assertEqual(list(self.index()), ["saludo.sh"])
        # La segunda vez aparece tildada; destildarla la saca.
        self.run_wizard(system, START, DISK, MODE, AI, ISO,
                        ("¿Agregamos herramientas", {"event": "next", "checked": []}), GO, END)
        self.assertIn("Se sacan de la unidad tus herramientas: saludo.sh", self.ui.page("Todo listo")["text"])
        self.assertEqual(self.index(), {})
        self.assertFalse((self.drive / "MIIA/herramientas-propias/saludo.sh").exists())

    def test_changing_the_disk_keeps_the_tools_of_the_second_one(self):
        """Volver atrás y elegir otro disco borraba las herramientas del segundo (2026-12-14)."""
        class TwoDrives(FakeSystem):
            def list_disks(self):
                return [self.disk, self.other]

            def mount(self, disk):
                super().mount(disk)
                return self.drive if disk.id == self.disk.id else self.second

        system = TwoDrives(self.drive, usb(parts=ventoy_parts()))
        system.other = usb("2", model="Otro", serial="B", parts=ventoy_parts())
        system.second = self.base / "segunda"
        system.second.mkdir()
        folder = system.second / "MIIA" / user_tools.FOLDER
        user_tools.save(folder, [user_tools.parse("saludo.sh", self.GOOD.encode())])
        add = ("¿Agregamos herramientas", {"event": "add_files", "paths": [self.script("nueva.sh")]})
        self.run_wizard(system, START, ("¿Qué disco", pick(0)), MODE, AI, ISO, add, TOOLS,
                        ("Todo listo", BACK), ("¿Agregamos herramientas", BACK), ("¿Qué ISO", BACK),
                        ("¿Agregamos la IA", BACK), ("¿Qué hacemos", BACK), ("¿Qué disco", pick(1)),
                        MODE, AI, ISO, TOOLS, GO, END)
        self.assertNotIn("Se sacan", self.ui.page("Todo listo")["text"])
        self.assertEqual([t.filename for t in user_tools.installed(folder)[0]], ["nueva.sh", "saludo.sh"])

    def test_updating_never_loses_the_tools(self):
        """Ni al actualizar derecho ni al arrepentirse de «Empezar de cero» (2026-12-14)."""
        folder = self.drive / "MIIA" / user_tools.FOLDER
        regret = (("¿Qué hacemos", pick(2)), AI, ISO, TOOLS, ("Todo listo", BACK), ("¿Agregamos herramientas", BACK),
                  ("¿Qué ISO", BACK), ("¿Agregamos la IA", BACK))
        for name, before in (("derecho", ()), ("otra vez", ()), ("arrepentido", regret)):
            with self.subTest(name):
                user_tools.save(folder, [user_tools.parse("saludo.sh", self.GOOD.encode())])
                system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
                self.run_wizard(system, START, DISK, *before, ("¿Qué hacemos", pick(0)), AI, ISO, TOOLS, GO, END)
                self.assertEqual(list(self.index()), ["saludo.sh"])

    def test_without_tools_nothing_is_written(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_wizard(system, START, DISK, MODE, AI, ISO, TOOLS, GO, END)
        self.assertFalse((self.drive / "MIIA/herramientas-propias").exists())


class Session(unittest.TestCase):
    """Lo que falle tiene que verse en la ventana: no hay consola donde leerlo."""

    def setUp(self):
        self.base = tempdir(self)
        mini_package(self.base / "pkg")
        (self.base / "unidad").mkdir()
        self.system = FakeSystem(self.base / "unidad", usb(parts=ventoy_parts()))
        self.system.is_admin = lambda: True

    def run_session(self, *answers, make=wizard.Wizard, root="pkg"):
        self.ui = Script(*answers)
        code = wizard.session(self.ui, self.system, self.base / root, make=make, key=KEY)
        self.assertTrue(self.ui.closed)
        return code

    def test_whole_installation(self):
        self.assertEqual(self.run_session(START, DISK, MODE, AI, ISO, TOOLS, GO, END), 0)

    def test_without_permission_or_with_a_bad_package(self):
        self.system.is_admin = lambda: False
        self.assertEqual(self.run_session(("No se pudo", "seguir")), 1)
        self.assertIn("administrador", self.ui.pages[-1]["text"])
        self.system.is_admin = lambda: True
        self.assertEqual(self.run_session(("No se pudo", "seguir"), root="no-esta"), 1)
        self.assertIn("firma", self.ui.pages[-1]["text"])

    def test_cancelling_early_closes_without_more_questions(self):
        self.assertEqual(self.run_session(START, ("¿Qué disco", {"event": "cancel"})), 130)

    def test_failure_halfway_says_so(self):
        with mock.patch.object(setup_drive, "install", side_effect=InstallerError("se llenó")):
            self.assertEqual(self.run_session(START, DISK, MODE, AI, ISO, TOOLS, GO, ("No se pudo", "seguir")), 1)
        self.assertIn("se llenó", self.ui.pages[-1]["text"])
        self.assertIn("incompleta", self.ui.pages[-1]["text"])
        self.assertEqual(self.system.calls[-1], ("finish",))        # igual se suelta la unidad
        with mock.patch.object(setup_drive, "install", side_effect=Cancelled):
            self.assertEqual(self.run_session(START, DISK, MODE, AI, ISO, TOOLS, GO, ("cancelada", "seguir")), 130)

    def test_unexpected_error_is_saved(self):
        class Broken(wizard.Wizard):
            def run(self):
                raise RuntimeError("rara")
        self.assertEqual(self.run_session(("Error inesperado", "seguir"), make=Broken), 1)
        saved = Path(self.ui.pages[-1]["text"].splitlines()[-1])
        self.addCleanup(saved.unlink)
        self.assertIn("RuntimeError: rara", saved.read_text(encoding="utf-8"))


class Channel(unittest.TestCase):
    PAGE = {"title": "x", "choice": {"options": [{}, {"enabled": False}]}}

    def setUp(self):
        r1, w1 = os.pipe()
        r2, w2 = os.pipe()
        self.to_engine, self.from_engine = os.fdopen(w1, "wb"), os.fdopen(r2, "rb")
        out = os.fdopen(w2, "wb")
        self.window = window.Window(os.fdopen(r1, "rb"), out, clock=lambda: 0.0)
        for f in (self.to_engine, self.from_engine, out):
            self.addCleanup(f.close)

    def send(self, **event):
        self.to_engine.write(json.dumps(event).encode() + b"\n")
        self.to_engine.flush()

    def test_old_answers_and_noise_are_ignored(self):
        self.to_engine.write(b"basura\n[1]\n")
        self.send(event="next", seq=0, choice=0)
        self.send(event="next", seq=1, choice=0)
        self.assertEqual(self.window.show(self.PAGE), {"event": "next", "choice": 0})
        self.assertEqual(json.loads(self.from_engine.readline())["seq"], 1)
        self.send(event="next", seq=1, choice=0)        # el segundo clic de un doble clic
        self.send(event="back", seq=2)
        self.assertEqual(self.window.show(self.PAGE), {"event": "back"})

    def test_closed_window_cancels(self):
        self.to_engine.close()
        with self.assertRaises(Cancelled):
            self.window.show(self.PAGE)
        self.window.stage("Ventoy", cancellable=False)      # pero no corta a Ventoy a mitad de camino
        self.window.progress("x", 1, 2)
        with self.assertRaises(Cancelled):
            self.window.stage("Copia")

    def test_cancel_waits_until_it_is_safe(self):
        self.window.stage("Ventoy", cancellable=False)
        self.send(event="cancel", seq=0)
        limit = time.monotonic() + 20
        while not self.window._cancelled and time.monotonic() < limit:
            self.window.check_cancel()                      # el pedido llega, pero acá no se corta
            time.sleep(0.01)
        self.window.cancellable = True
        with self.assertRaises(Cancelled):
            self.window.progress("x", 1, 2)
        sent = json.loads(self.from_engine.readline())
        self.assertEqual((sent["cancel"], sent["percent"]), (False, None))

    def test_messages_are_one_ascii_line(self):
        self.window.say("línea 1\nlínea 2")
        line = self.from_engine.readline()
        line.decode("ascii")
        self.assertEqual(json.loads(line), {"type": "log", "text": "línea 1\nlínea 2"})

    def test_window_that_does_not_open(self):
        with self.assertRaises(window.WindowError):
            self.window.wait_ready(0.01)

    def test_only_offered_answers_are_accepted(self):
        files = {"title": "x", "files": {"items": [{}], "add_files": "x", "add_folder": "x"}}
        bad = [(self.PAGE, {"event": "borrar"}), (self.PAGE, {"event": "next"}), (self.PAGE, {"event": "next", "choice": 1}),
               (self.PAGE, {"event": "next", "choice": 2}), (self.PAGE, {"event": "next", "choice": True}),
               (self.PAGE, {"event": "next", "choice": -1}), (self.PAGE, {"event": "add_files", "paths": ["/x"]}),
               (files, {"event": "next", "checked": [1]}), (files, {"event": "next", "checked": [[0]]}),
               (files, {"event": "add_files", "paths": [1]}), (files, {"event": "add_files", "paths": ["a\0b"]}),
               (files, {"event": "add_files", "paths": ["x"] * 201}),
               ({"title": "x", "check": "borrar"}, {"event": "next", "check": "sí"})]
        for page, event in bad:
            with self.subTest(event=event), self.assertRaises(InstallerError):
                window.check_event(event, page)
        self.assertEqual(window.check_event({"event": "add_folder", "paths": ["/x"], "otro": 1}, files),
                         {"event": "add_folder", "paths": ["/x"], "checked": []})


class LinuxWindow(unittest.TestCase):
    def argv(self, *found, uid=1000, simulate=False, sudo_code=0):
        return gtk_ui.engine_argv(Path("/x"), simulate, uid, which=lambda n: f"/usr/bin/{n}" if n in found else None,
                                  call=lambda *a, **k: sudo_code)

    def test_how_the_engine_gets_root(self):
        base = [sys.executable, "-I", "-B", str(Path("/x/instalar.py")), "--motor", "--idioma", "es"]
        self.assertEqual(self.argv("sudo", "pkexec"), ["/usr/bin/sudo", "-n", "--", *base])
        self.assertEqual(self.argv("sudo", "pkexec", sudo_code=1), ["/usr/bin/pkexec", *base])    # pide contraseña
        self.assertEqual(self.argv("pkexec"), ["/usr/bin/pkexec", *base])
        self.assertIsNone(self.argv())
        self.assertEqual(self.argv(uid=0), base)
        self.assertEqual(self.argv("sudo", simulate=True), [*base, "--simular"])                # mirar no pide root

    def test_without_a_desktop_text_mode_follows(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("DISPLAY", None)
            os.environ.pop("WAYLAND_DISPLAY", None)
            self.assertEqual(gtk_ui.run(Path("/x")), gtk_ui.NO_WINDOW)


class WindowsWindow(unittest.TestCase):
    SCRIPT = REPO / "installer" / "ventanas.ps1"

    def test_script_only_draws(self):
        text = self.SCRIPT.read_bytes().decode("ascii")     # PowerShell 5.1 lee sin BOM como ANSI
        for word in ("Invoke-Expression", "iex ", "Get-Disk", "Start-Process", "Remove-", "Clear-Disk", "Out-File",
                     "Set-Content", "Invoke-WebRequest", "Add-Type -TypeDefinition", "DllImport"):
            self.assertNotIn(word.lower(), text.lower())

    def test_a_minimized_window_does_not_lose_the_text(self):
        """La última página salía vacía si llegaba con la ventana minimizada (2026-12-14)."""
        script = windows_ui.SCRIPT.read_text(encoding="utf-8-sig")
        self.assertIn("$form.WindowState -ne 'Minimized'", script)
        self.assertIn("$body.Add_Resize", script)
        self.assertEqual(script.count("$body.ClientSize.Width"), 1)

    def test_the_window_has_its_own_icon(self):
        # Martín, 2026-12-12: que en la ventana y en la barra no se vea el de PowerShell.
        self.assertIn("miia.ico", self.SCRIPT.read_text(encoding="ascii"))
        if sys.platform != "win32":
            return
        opened = []
        with mock.patch.object(windows_ui.subprocess, "Popen", return_value=mock.Mock(pid=4321)), \
                mock.patch.object(windows_ui, "Window", side_effect=lambda *pipes: opened.extend(pipes) or mock.Mock()), \
                mock.patch.object(windows_ui.taskbar, "own_button") as own:
            windows_ui.open_window()
        own.assert_called_once_with(4321)
        for pipe in opened:
            pipe.close()

    def test_without_a_window_the_taskbar_is_left_alone(self):
        self.assertFalse(taskbar.own_button(0))       # no hay ventanas de ese proceso, o no es Windows

    @unittest.skipUnless(sys.platform == "win32", "necesita Windows PowerShell")
    def test_script_parses(self):
        code = ("$e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile($env:MIIA_PS1, [ref]$null, "
                "[ref]$e); $e | ForEach-Object { $_.ToString() }; exit $e.Count")
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", code], capture_output=True, text=True,
                           errors="replace", timeout=60, check=False, env={**os.environ, "MIIA_PS1": str(self.SCRIPT)})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(sys.platform == "win32", "necesita Windows PowerShell")
    def test_if_the_window_fails_the_console_follows(self):
        with self.assertRaises(window.WindowError):
            windows_ui.open_window(tempdir(self) / "no-esta.ps1")
        with mock.patch.object(windows_ui, "open_window", side_effect=window.WindowError), \
                mock.patch.object(windows_ui.subprocess, "call", return_value=7) as call:
            self.assertEqual(windows_ui.run(Path("C:/x"), simulate=True), 7)
        argv = call.call_args.args[0]
        self.assertEqual(Path(argv[0]).name, "python.exe")      # pythonw no tiene consola
        self.assertEqual(argv[3:], [str(Path("C:/x/instalar.py")), "--pausa", "--simular"])


class Icon(unittest.TestCase):
    def test_the_versioned_icon_has_every_size(self):
        data = (REPO / "installer" / "miia.ico").read_bytes()
        kind, count = struct.unpack_from("<HH", data, 2)
        self.assertEqual((kind, count), (1, len(make_icon.SIZES)))
        for i, size in enumerate(make_icon.SIZES):
            width, height, _, _, _, bits, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
            with self.subTest(size=size):
                self.assertEqual((width, height, bits), (size % 256, size % 256, 32))
                self.assertLessEqual(offset + length, len(data))
                image = data[offset:offset + length]
                # Windows Forms no dibuja los PNG de un .ico: solo el de 256, que usa el Explorador.
                self.assertEqual(image.startswith(b"\x89PNG"), size == 256)
                if size < 256:
                    self.assertEqual(struct.unpack_from("<Iii", image), (40, size, size * 2))
        png = (REPO / "installer" / "miia.png").read_bytes()
        self.assertEqual(struct.unpack_from(">II", png, 16), (256, 256))

    def test_the_launcher_was_built_from_the_versioned_source(self):
        exe = make_launcher.EXE.read_bytes()
        self.assertTrue(exe.startswith(b"MZ"))
        self.assertIn(f"fuente {make_launcher.source_hash()}".encode(), exe)     # ADR 0030
        ico = (REPO / "installer" / "miia.ico").read_bytes()
        length, offset = struct.unpack_from("<II", ico, 6 + 8)
        self.assertIn(ico[offset:offset + length], exe)

    def test_the_versioned_icon_is_the_one_the_script_draws(self):
        data = (REPO / "installer" / "miia.ico").read_bytes()
        length, offset = struct.unpack_from("<II", data, 6 + 8)      # el primero: 16 px
        self.assertEqual(data[offset:offset + length], make_icon.bmp(make_icon.render(16)))


if __name__ == "__main__":
    unittest.main()
