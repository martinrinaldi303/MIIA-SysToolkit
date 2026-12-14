"""Instalador (ADR 0024): descargas, paquete firmado, copia a la unidad y recorrido completo.

La unidad es una carpeta temporal, Ventoy es falso y las descargas salen de un servidor local.
"""

import contextlib
import hashlib
import http.server
import io
import json
import re
import shutil
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from deploy import make_release, ventoy_config
from installer import Cancelled, InstallerError, download, flow, isos, package, setup_drive, systems, ventoy
from installer.disks import Disk, Partition
from installer.download import Asset
from miia.ai.model_manager import load_catalog
from miia.core import ed25519, integrity
from miia.core.probe import Probe
from tests.test_installer_disks import GB, REPO, tempdir, usb, ventoy_parts

SECRET = bytes(range(32))
KEY = ed25519.public_key(SECRET).hex()


class Server(http.server.BaseHTTPRequestHandler):
    data = b""
    ranges = True
    fail_first = 0      # cuántas respuestas cortar a la mitad
    requests: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        cls, start = type(self), 0
        cls.requests.append(self.headers.get("Range"))
        if cls.ranges and (m := re.fullmatch(r"bytes=(\d+)-", self.headers.get("Range", ""))):
            start = int(m.group(1))
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{len(cls.data) - 1}/{len(cls.data)}")
        else:
            self.send_response(200)
        body = cls.data[start:]
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if cls.fail_first:
            cls.fail_first -= 1
            body = body[:len(body) // 2]
        self.wfile.write(body)
        self.close_connection = True


class Downloads(unittest.TestCase):
    def setUp(self):
        self.handler = type("H", (Server,), {"data": bytes(range(256)) * 5000, "requests": []})
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.folder = tempdir(self) / "descargas"
        data = self.handler.data
        self.asset = Asset("a.bin", f"http://127.0.0.1:{self.server.server_address[1]}/a.bin",
                           hashlib.sha256(data).hexdigest(), len(data))

    def get(self, asset=None, **kw):
        return download.fetch(asset or self.asset, self.folder, opener=urllib.request.build_opener(),
                              sleep=lambda s: None, **kw)

    def test_downloads_once_and_then_works_offline(self):
        seen = []
        path = self.get(progress=seen.append)
        self.assertEqual(path.read_bytes(), self.handler.data)
        self.assertEqual(seen[-1], self.asset.size)
        self.get()
        self.assertEqual(len(self.handler.requests), 1)

    def test_resumes_after_a_cut(self):
        self.handler.fail_first = 2
        self.assertEqual(self.get().read_bytes(), self.handler.data)
        self.assertIsNone(self.handler.requests[0])
        self.assertRegex(self.handler.requests[-1], r"^bytes=[1-9]\d*-$")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["a.bin"])

    def test_server_without_ranges_starts_again(self):
        self.handler.ranges, self.handler.fail_first = False, 1
        self.assertEqual(self.get().read_bytes(), self.handler.data)

    def test_wrong_hash_is_discarded(self):
        with self.assertRaisesRegex(InstallerError, "SHA-256"):
            self.get(Asset("a.bin", self.asset.url, "0" * 64, self.asset.size))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_more_data_than_expected_is_refused(self):
        with self.assertRaisesRegex(InstallerError, "más datos"):
            self.get(Asset("a.bin", self.asset.url, self.asset.sha256, 1000))

    def test_only_https_and_no_downgrade(self):
        with self.assertRaisesRegex(InstallerError, "https"):
            download.fetch(self.asset, self.folder)
        req = urllib.request.Request("https://github.com/x")
        with self.assertRaises(urllib.error.URLError):
            download._SecureRedirects().redirect_request(req, None, 302, "", {}, "http://malo/x")

    def test_pinned_assets_are_official(self):
        for a in (ventoy.WINDOWS, ventoy.LINUX):
            self.assertTrue(a.url.startswith("https://github.com/ventoy/Ventoy/releases/download/v"))
            self.assertIn(ventoy.VERSION, a.name)
            self.assertRegex(a.sha256, r"^[0-9a-f]{64}$")


def mini_package(root: Path, marker: str = "1") -> package.Package:
    """Un paquete chico, con la misma forma que el de verdad y firmado con una clave de prueba."""
    runtime = root / "MIIA" / "runtime"
    (runtime / "config").mkdir(parents=True)
    (runtime / "run_miia.py").write_text(f"# version {marker}\n", newline="\n")
    shutil.copyfile(REPO / "config" / "models.catalog.json", runtime / "config" / "models.catalog.json")
    integrity.sign_runtime(runtime, SECRET, marker)
    files = {"MIIA/miia.sh": f"#!/bin/sh\n# {marker}\n", "MIIA/config/miia.example.toml": "x=1\n",
             "MIIA/bin/linux-x86_64/llama-server": "bin", "MIIA/portable/linux-x86_64/bin/x": "port",
             package.INJECTION: f"inyeccion {marker}", "installer/flow.py": "pass\n", "LEEME.txt": "hola\n"}
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, newline="\n")
    package.sign(root, SECRET, marker)
    return package.load(root, KEY)


class PackageCheck(unittest.TestCase):
    def setUp(self):
        self.root = tempdir(self) / "pkg"
        self.pkg = mini_package(self.root)

    def test_whole_package(self):
        self.assertEqual(self.pkg.version, "1")
        self.assertIn("MIIA/runtime/MANIFEST.json", self.pkg.files)  # la firma interna también queda cubierta
        (self.root / "descargas").mkdir()
        (self.root / "descargas" / "modelo.gguf").write_text("x")    # tiene su propio hash
        package.load(self.root, KEY)

    def expect(self, text):
        with self.assertRaisesRegex(InstallerError, re.escape(text)):
            package.load(self.root, KEY)

    def test_changed_missing_and_added_files(self):
        (self.root / "MIIA/miia.sh").write_text("malo")
        self.expect("modificado: MIIA/miia.sh")
        (self.root / "MIIA/miia.sh").unlink()
        self.expect("falta: MIIA/miia.sh")
        (self.root / "python").mkdir()
        (self.root / "python/x.dll").write_text("")
        self.expect("agregado: python/x.dll")

    def test_another_key_is_refused(self):
        with self.assertRaisesRegex(InstallerError, "firma"):
            package.load(self.root)              # la clave de verdad no firmó este paquete
        package.sign(self.root, bytes(32), "1")
        self.expect("la firma del paquete no es válida")

    def test_without_manifest(self):
        (self.root / "MANIFEST.sig").unlink()
        self.expect("falta la firma")


class SetupDrive(unittest.TestCase):
    def setUp(self):
        self.base = tempdir(self)
        self.pkg = mini_package(self.base / "pkg")
        self.drive = self.base / "unidad"
        self.drive.mkdir()
        self.said = []

    def install(self, pkg=None, **kw):
        args = {"model": None, "entry": None, "ventoy_version": "1.1.19", **kw}
        progress = []
        setup_drive.install(self.drive, pkg or self.pkg, say=self.said.append,
                            progress=lambda d, t: progress.append((d, t)), **args)
        return progress

    def read(self, rel):
        return (self.drive / rel).read_text(encoding="utf-8")

    def test_empty_drive(self):
        progress = self.install()
        self.assertEqual(progress[-1][0], progress[-1][1])
        self.assertEqual(integrity.check(self.drive / "MIIA/runtime", required=True).status, "ok")
        self.assertEqual(self.read("MIIA/bin/linux-x86_64/llama-server"), "bin")
        self.assertEqual(self.read(package.INJECTION), "inyeccion 1")
        self.assertTrue((self.drive / "MIIA-ISO").is_dir())
        self.assertEqual(json.loads(self.read("MIIA/instalacion.json"))["ventoy"], "1.1.19")
        self.assertFalse(list(self.drive.rglob("*.parcial")) + list(self.drive.rglob("runtime.new")))
        self.assertFalse((self.drive / "installer").exists())        # el instalador no va a la unidad
        # Sin ninguna ISO todavía: lo que se copie después ya recibe el comando `miia`.
        images = [e["image"][1:] for e in json.loads(self.read("ventoy/ventoy.json"))["injection"] if "image" in e]
        for name in ventoy_config.TESTED:
            self.assertTrue(any(ventoy_config.ventoy_match(i, name) for i in images), name)

    def test_update_keeps_everything_of_the_user(self):
        self.install()
        kept = {"MIIA/data/miia.db": "memoria", "MIIA/config/miia.toml": "mio", "MIIA/models/otro.gguf": "modelo",
                "kali-linux-2026.3-live-amd64.iso": "iso", "fotos/a.jpg": "foto"}
        for rel, text in kept.items():
            (self.drive / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.drive / rel).write_text(text)
        user = json.loads(self.read("ventoy/ventoy.json"))
        user["control"] = [{"VTOY_DEFAULT_MENU_MODE": "1"}]
        (self.drive / "ventoy/ventoy.json").write_text(json.dumps(user))
        self.install(mini_package(self.base / "pkg2", "2"), ventoy_version=None)
        for rel, text in kept.items():
            self.assertEqual(self.read(rel), text)
        self.assertEqual(self.read("MIIA/runtime/run_miia.py"), "# version 2\n")
        self.assertEqual(self.read("MIIA/runtime.old/run_miia.py"), "# version 1\n")
        self.assertIn("control", json.loads(self.read("ventoy/ventoy.json")))
        self.assertEqual(json.loads(self.read("MIIA/instalacion.json"))["ventoy"], "1.1.19")

    def test_second_run_copies_nothing(self):
        self.install()
        before = {p: p.stat().st_mtime_ns for p in self.drive.rglob("*")
                  if p.is_file() and p.name != "instalacion.json"}
        self.assertEqual(self.install(), [])
        self.assertTrue(any("al día" in s for s in self.said))
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})

    def test_damaged_runtime_is_replaced(self):
        self.install()
        (self.drive / "MIIA/runtime/run_miia.py").write_text("roto")
        self.install()
        self.assertEqual(self.read("MIIA/runtime/run_miia.py"), "# version 1\n")

    def test_broken_ventoy_json_stops_before_writing(self):
        (self.drive / "ventoy").mkdir()
        (self.drive / "ventoy/ventoy.json").write_text("{roto")
        with self.assertRaisesRegex(InstallerError, "ventoy.json"):
            self.install()
        self.assertFalse((self.drive / "MIIA").exists())

    def test_no_space(self):
        with self.assertRaisesRegex(InstallerError, "no hay lugar"):
            setup_drive.check_space(self.drive, setup_drive.items(self.pkg), 0, free=1000)

    def test_source_changed_while_copying(self):
        item = setup_drive.items(self.pkg)[0]
        item.src.write_bytes(b"z" * item.size)
        with self.assertRaisesRegex(InstallerError, "cambió"):
            setup_drive.copy_item(self.drive, item)
        self.assertEqual([p for p in self.drive.rglob("*") if p.is_file()], [])


class Isos(unittest.TestCase):
    def test_status_only_claims_what_was_tested(self):
        self.assertIn("probada con MIIA", isos.status("archlinux-2026.12.01-x86_64.iso"))
        self.assertIn("no se probó", isos.status("archlinux-2027.01.01-x86_64.iso"))
        self.assertIn("no corre", isos.status("HBCD_PE_x64.iso"))
        self.assertIn("a mano", isos.status("gparted-live-1.8.1-3-amd64.iso"))
        self.assertIn("se probó la 1.8.1-3", isos.status("gparted-live-9.9.9-amd64.iso"))     # no dice que esa se probó
        self.assertIn("administrador", isos.status("tails-amd64-7.11.img"))
        self.assertEqual(isos.status("debian-13.iso"), "sin probar con MIIA")
        self.assertIn("MIIA-ISO", isos.status("MIIA-ISO/debian-13.iso"))

    def test_copy(self):
        base = tempdir(self)
        drive = base / "u"
        drive.mkdir()
        (base / "a.iso").write_bytes(b"iso")
        self.assertEqual(isos.copy_to_drive(base / "a.iso", drive).read_bytes(), b"iso")
        (base / "b.txt").write_text("x")
        for bad in (base / "a.iso", base / "b.txt", base / "falta.iso"):   # ya está, no es ISO, no existe
            with self.assertRaises(InstallerError):
                isos.copy_to_drive(bad, drive)


class ScriptedConsole(flow.Console):
    def __init__(self, answers):
        super().__init__()
        self.answers, self.lines, self.prompts = list(answers), [], []

    def say(self, text=""):
        self.lines.append(text)

    def ask(self, prompt):
        self.prompts.append(prompt)
        if not self.answers:
            raise Cancelled
        return self.answers.pop(0)

    def progress(self, label, done, total):
        pass

    @property
    def text(self):
        return "\n".join(self.lines)


class FakeSystem(systems.System):
    """Un equipo con un disco interno y un USB. "Ventoy" crea las particiones y vacía la carpeta."""
    ventoy_asset = ventoy.LINUX

    def __init__(self, drive: Path, disk: Disk):
        self.drive, self.disk = drive, disk
        self.internal = usb("0", model="ADATA", serial="S", bus="NVMe", blocked="es el disco del sistema")
        self.calls = []

    def list_disks(self):
        return [self.internal, self.disk]

    def run_ventoy(self, folder, disk, update, progress):
        self.calls.append(("ventoy", disk.id, update))
        if not update:
            shutil.rmtree(self.drive)
            self.drive.mkdir()
        data, boot = ventoy_parts(mount=str(self.drive))
        # Como Ventoy: reescribe la partición, pero no repone el tipo.
        self.disk = usb(disk.id, parts=(data, replace(boot, type=disk.boot_partition.type if update else 0xEF)))

    def _set_boot_type(self, disk):
        self.calls.append(("tipo", disk.id))
        data, boot = self.disk.partitions
        self.disk = usb(disk.id, parts=(data, replace(boot, type=0xEF)))

    def mount(self, disk):
        self.calls.append(("mount", disk.id))
        return self.drive

    def finish(self, root):
        self.calls.append(("finish",))


class Flow(unittest.TestCase):
    MODEL = "Kingston DataTraveler"

    def setUp(self):
        self.base = tempdir(self)
        self.pkg = mini_package(self.base / "pkg")
        self.catalog = load_catalog()
        self.drive = self.base / "unidad"
        self.drive.mkdir()
        (self.drive / "fotos.zip").write_text("fotos")
        self.fetched = []

    def run_flow(self, system, *answers, simulate=False, fail=()):
        def fetch(asset, folder, progress=None):
            self.fetched.append((asset.name, [c[0] for c in system.calls]))
            if asset.name in fail:
                raise InstallerError("sin Internet")
            path = self.base / asset.name
            path.write_bytes(b"x")
            return path
        self.ui = ScriptedConsole(answers)
        self.installer = flow.Installer(self.ui, system, self.pkg, self.catalog, fetch=fetch, simulate=simulate)
        with mock.patch.object(ventoy, "extract", lambda archive, dest: dest):
            self.installer.run()

    def test_new_disk(self):
        system = FakeSystem(self.drive, usb(parts=[Partition(1, GB, "FOTOS", "exFAT", ("E:\\",))]))
        self.run_flow(system, "1", "1", self.MODEL.lower(), "")
        self.assertEqual([c[0] for c in system.calls], ["ventoy", "mount", "finish"])
        self.assertFalse((self.drive / "fotos.zip").exists())
        self.assertTrue((self.drive / "MIIA/runtime/run_miia.py").is_file())
        self.assertEqual(self.fetched, [(ventoy.LINUX.name, [])])    # se baja antes de borrar
        self.assertIn("ADATA", self.ui.text)
        self.assertNotIn("1. ADATA", self.ui.text)
        self.assertIn("FOTOS", self.ui.text.split("BORRAR TODO")[1])  # muestra qué se pierde

    def test_wrong_confirmation_touches_nothing(self):
        for typed in ("", "si", "s", "borrar", "Kingston"):
            system = FakeSystem(self.drive, usb())
            with self.subTest(typed=typed), self.assertRaises(Cancelled):
                self.run_flow(system, "1", "1", typed)
            self.assertEqual(system.calls, [])
            self.assertFalse(self.installer.touched)
        self.assertTrue((self.drive / "fotos.zip").exists())

    def test_failed_download_happens_before_erasing(self):
        system = FakeSystem(self.drive, usb())
        with self.assertRaisesRegex(InstallerError, "Internet"):
            self.run_flow(system, "1", "1", self.MODEL, fail=(ventoy.LINUX.name,))
        self.assertEqual(system.calls, [])

    def test_disk_swapped_after_confirming(self):
        system = FakeSystem(self.drive, usb())
        lists = iter([system.list_disks(), [system.internal, usb(serial="OTRO")]])
        system.list_disks = lambda: next(lists)
        with self.assertRaisesRegex(InstallerError, "cambió"):
            self.run_flow(system, "1", "1", self.MODEL)
        self.assertEqual(system.calls, [])

    def test_existing_ventoy_is_kept_by_default(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_flow(system, "1", "", "1", "")
        self.assertEqual([c[0] for c in system.calls], ["mount", "finish"])
        self.assertEqual((self.drive / "fotos.zip").read_text(), "fotos")
        self.assertTrue((self.drive / "MIIA/miia.sh").is_file())
        self.assertEqual(self.fetched, [])                           # no hace falta Internet
        self.assertFalse(any("confirmar" in p for p in self.ui.prompts))

    def test_updating_ventoy_does_not_erase(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_flow(system, "1", "2", "1", "")
        self.assertIn(("ventoy", "1", True), system.calls)
        self.assertTrue((self.drive / "fotos.zip").exists())

    def test_formatted_boot_partition_is_repaired_without_erasing(self):
        data, boot = ventoy_parts()
        broken = replace(boot, fstype="exFAT", label="", mounts=("E:\\",), type=7)
        system = FakeSystem(self.drive, usb(parts=(data, broken)))
        self.run_flow(system, "1", "", "1", "")
        self.assertEqual(system.calls[:2], [("ventoy", "1", True), ("tipo", "1")])   # actualizar, no instalar
        self.assertTrue((self.drive / "fotos.zip").exists())
        self.assertIn("E:\\", self.ui.text)
        self.assertIn("fue formateada", self.ui.text)

    def test_model_already_on_the_drive_is_not_downloaded_again(self):
        lite = next(m for m in self.catalog.models if m.profile == "lite")
        models = self.drive / "MIIA" / "models"
        models.mkdir(parents=True)
        (models / lite.file).write_bytes(b"m")
        small = replace(lite, size_bytes=1, sha256=hashlib.sha256(b"m").hexdigest())
        self.catalog = replace(self.catalog, models=tuple(small if m is lite else m for m in self.catalog.models))
        for mode in ("1", "2"):                                      # conservar; actualizar Ventoy
            self.fetched.clear()
            system = FakeSystem(self.drive, usb(parts=ventoy_parts(mount=str(self.drive))))
            self.run_flow(system, "1", mode, "", "")
            self.assertIn("Ya está en la unidad", self.ui.text)
            self.run_flow(system, "1", mode, "2", "")                # lo pide igual: no se baja
            self.assertNotIn(lite.file, [name for name, _ in self.fetched])
            self.assertEqual((models / lite.file).read_bytes(), b"m")

    def test_starting_over_needs_the_confirmation_too(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        with self.assertRaises(Cancelled):
            self.run_flow(system, "1", "3", "1", "no")
        self.assertEqual(system.calls, [])

    def test_renamed_data_partition(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts(label="MIPEN")))
        with self.assertRaises(Cancelled):
            self.run_flow(system, "1", "")
        self.assertIn("MIPEN", self.ui.text)

    def test_only_listed_numbers_are_accepted(self):
        system = FakeSystem(self.drive, usb())
        with self.assertRaises(Cancelled):
            self.run_flow(system, "2", "0", "-1", "²", "ADATA", "salir")
        self.assertEqual(system.calls, [])

    def test_simulation_writes_nothing(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_flow(system, "1", "3", "3", simulate=True)
        self.assertEqual((system.calls, self.fetched), ([], []))
        self.assertIn("Simulación", self.ui.text)

    def test_model_too_big_for_the_disk(self):
        system = FakeSystem(self.drive, usb(size=5 * GB))
        self.run_flow(system, "1", "4", "1", simulate=True)
        self.assertIn("no entra", self.ui.text)

    def test_cutting_at_the_iso_step_still_closes_the_drive(self):
        system = FakeSystem(self.drive, usb(parts=ventoy_parts()))
        self.run_flow(system, "1", "", "1")                          # sin más respuestas: corta en las ISO
        self.assertEqual(system.calls[-1], ("finish",))
        self.assertIn("ya quedó instalada", self.ui.text)

    def test_ventoy_that_leaves_no_partition_is_an_error(self):
        system = FakeSystem(self.drive, usb())
        ticks = iter(range(0, 10**6, 30))
        with self.assertRaisesRegex(InstallerError, "no aparece la partición"):
            system.wait_for_ventoy(system.disk, sleep=lambda s: None, clock=lambda: next(ticks))


class LinuxSystem(unittest.TestCase):
    def test_mount_options_and_unmount(self):
        calls = []

        def run(argv, **kw):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, "", "")
        s = systems.Linux(Path("/x"), probe=Probe("/", allow_commands=False), run=run)
        disk = usb("/dev/sdb", parts=ventoy_parts())
        with mock.patch.object(systems.Linux, "wait_for_ventoy", lambda self, d: d):
            root = s.mount(disk)
        self.assertEqual(calls[0][:4], ["mount", "-o", "rw,nosuid,nodev,noexec", "/dev/sdb1"])
        s.finish(root)
        self.assertEqual([c[0] for c in calls[1:]], ["sync", "umount"])
        self.assertFalse(root.exists())


class Release(unittest.TestCase):
    def test_package_is_reproducible_and_runs_alone(self):
        base = tempdir(self)
        with zipfile.ZipFile(base / "py.zip", "w") as z:
            z.writestr("python.exe", "x")
        hashes = []
        with mock.patch.object(make_release, "copy_bin"), mock.patch.object(make_release, "copy_portable"):
            for n in ("a", "b"):
                root = base / n / "MIIA-SysToolkit-X"
                make_release.assemble(root, SECRET, base / "py.zip", b"iny", base, base)
                pkg = package.load(root, KEY)
                hashes.append(make_release.write_zip(root, base / f"{n}.zip"))
        self.assertEqual(hashes[0], hashes[1])
        self.assertEqual(integrity.check(root / "MIIA/runtime", required=True).status, "ok")
        for rel in ("Instalar-MIIA.exe", "Instalar-alternativo.cmd", "instalar.sh", "instalar.py", "python/python.exe", "installer/flow.py",
                    "installer/gtk_ui.py", "installer/ventanas.ps1",
                    "installer/miia.ico", "installer/miia.png", "deploy/ventoy_config.py", "LICENSE", "LEEME.txt", package.INJECTION):
            self.assertIn(rel, pkg.files)
        for name in ("miia.ico", "miia.png"):      # un cambio de fin de línea los rompería
            self.assertEqual((root / "installer" / name).read_bytes(), (REPO / "installer" / name).read_bytes())
        self.assertFalse([p for p in pkg.files if p.endswith((".key", ".pyc")) or "CLAUDE" in p])
        readme = (root / "LEEME.txt").read_text(encoding="utf-8-sig")
        self.assertIn(pkg.fingerprint, readme)
        self.assertIn(ventoy.WINDOWS.url, readme)
        self.assertNotIn("{", readme)
        with zipfile.ZipFile(base / "a.zip") as z:
            info = z.getinfo("MIIA-SysToolkit-X/instalar.sh")
            self.assertEqual(info.external_attr >> 16 & 0o777, 0o755)
        # Se basta solo: arranca con lo que trae, sin el repo en sys.path.
        r = subprocess.run([sys.executable, "-I", "-B", str(root / "instalar.py"), "--help"], cwd=base,
                           capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--simular", r.stdout)

    def test_components_are_checked_against_the_catalogs(self):
        base = tempdir(self)
        (base / "src").mkdir()
        (base / "src" / "x").write_bytes(b"1")
        good = hashlib.sha256(b"1").hexdigest()
        make_release.copy_portable(base / "src", base / "ok", {"files": [{"path": "x", "sha256": good}]})
        self.assertIn("json-c", (base / "ok/licenses/nvme-cli.incluye.txt").read_text(encoding="utf-8"))
        self.assertIn("musl", (base / "ok/licenses/rizin.incluye.txt").read_text(encoding="utf-8"))
        self.assertEqual((base / "ok" / "x").read_bytes(), b"1")
        with self.assertRaises(make_release.ReleaseError):
            make_release.copy_portable(base / "src", base / "mal", {"files": [{"path": "x", "sha256": "0" * 64}]})

    def run_main(self, base: Path, key: Path):
        (base / "p.zip").write_bytes(b"x")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = make_release.main(["--python", str(base / "p.zip"), "--liveinjection", str(base / "p.zip"),
                                      "--bin", str(base), "--portable", str(base), "--dest", str(base / "d"),
                                      "--clave", str(key)])
        self.assertEqual(code, 1)
        self.assertFalse((base / "d").exists())
        return err.getvalue()

    def test_key_and_inputs_have_to_be_the_expected_ones(self):
        base = tempdir(self)
        (base / "k").write_text(SECRET.hex())
        self.assertIn("RELEASE_KEY", self.run_main(base, base / "k"))   # con otra clave ni siquiera empieza
        with mock.patch.object(package, "RELEASE_KEY", KEY):
            self.assertIn("oficial", self.run_main(base, base / "k"))


class Launchers(unittest.TestCase):
    LAUNCH = REPO / "installer" / "launch"

    def test_cmd(self):
        data = (self.LAUNCH / "Instalar-alternativo.cmd").read_bytes()
        data.decode("ascii")
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertIn(b"python\\pythonw.exe", data)          # sin consola negra atras
        self.assertIn(b"--ventanas", data)
        self.assertNotIn(b"%*", data)

    def test_shell_script(self):
        data = (self.LAUNCH / "instalar.sh").read_bytes()
        self.assertNotIn(b"\r", data)
        data.decode("ascii")
        if sh := shutil.which("sh"):
            r = subprocess.run([sh, "-n"], input=data, capture_output=True, timeout=30, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
