"""Elegir con un número (2026-12-10): lo que MIIA encuentra en el equipo para cada parámetro.

Usa la raíz sintética tests/fixtures/roots/inventory (ver su README): discos SATA, NVMe y el
USB Ventoy, carpetas montadas, placas de red y rutas.
"""

import sys
import tempfile
import unittest
from pathlib import Path

from miia.core import inventory
from miia.core.probe import Probe
from miia.interface.tui import Terminal, TerminalUI
from tests.helpers import ROOTS

ROOT = ROOTS / "inventory"
MOUNT_ROOTS = ["/mnt", "/media", "/run/media"]


class FixtureProbe(Probe):
    """Los datos de udev se llaman b8:0 en el equipo; en la fixture, b8_0 (Windows no
    admite ':' en nombres de archivo)."""

    def _p(self, rel: str) -> Path:
        return super()._p(rel.replace(":", "_"))


def probe(root=ROOT) -> Probe:
    return FixtureProbe(root, path="", allow_commands=False)


def values(options):
    return [o.value for o in options]


def label(options, value):
    return next(o.label for o in options if o.value == value)


class BlockDevices(unittest.TestCase):
    def test_disks_and_partitions(self):
        opts = inventory.block_device_options(probe())
        self.assertEqual(values(opts), [
            "/dev/nvme0n1", "/dev/nvme0n1p1", "/dev/nvme0n1p2",
            "/dev/sda", "/dev/sda1", "/dev/sda2", "/dev/sda5",   # sin la extendida (1 KB)
            "/dev/sdb", "/dev/sdb1", "/dev/sdb2"])              # sin sdc vacío, loop0, sr0 ni dm-1

    def test_kind_filters(self):
        self.assertEqual(values(inventory.block_device_options(probe(), "disk")),
                         ["/dev/nvme0n1", "/dev/sda", "/dev/sdb"])
        parts = values(inventory.block_device_options(probe(), "partition"))
        self.assertNotIn("/dev/sda", parts)
        self.assertIn("/dev/sda2", parts)

    def test_labels_say_what_each_one_is(self):
        opts = inventory.block_device_options(probe())
        self.assertEqual(label(opts, "/dev/nvme0n1"), "NVMe · Samsung SSD 980 500GB · 500.1 GB · 2 particiones")
        self.assertTrue(label(opts, "/dev/sda").startswith("SATA SSD · CT500MX500SSD1 · 256.1 GB"))
        self.assertEqual(label(opts, "/dev/sda1"), "partición de sda (SATA SSD) · datos de Windows (C: u otra unidad)"
                                                   " · ntfs «Windows» · 104.9 GB · montada en /mnt/windows")
        self.assertIn("sin sistema de archivos reconocido", label(opts, "/dev/sda5"))

    def test_partition_role_comes_from_the_table(self):
        # 2026-12-10: en la lista no se veía cuál era la EFI y cuál la de Windows.
        opts = inventory.block_device_options(probe(), "partition")
        self.assertIn("· arranque EFI · vfat", label(opts, "/dev/nvme0n1p1"))   # GUID en mayúsculas
        self.assertIn("· Linux · ext4", label(opts, "/dev/sda2"))
        self.assertNotIn("Linux", label(opts, "/dev/nvme0n1p2"))               # sin tipo: no se adivina
        self.assertNotIn("0x7", label(opts, "/dev/sdb1"))                       # tipo sin rol conocido

    def test_the_ventoy_drive_is_marked(self):
        opts = inventory.block_device_options(probe())
        self.assertIn("USB", label(opts, "/dev/sdb"))
        self.assertIn("ES LA UNIDAD VENTOY DE MIIA", label(opts, "/dev/sdb"))
        # Ventoy toma la partición con device-mapper: lo montado es /dev/mapper/sdb1.
        self.assertIn("montada en /mnt/ventoy", label(opts, "/dev/sdb1"))
        self.assertNotIn("VENTOY", label(opts, "/dev/sda"))

    def test_nothing_readable_gives_an_empty_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(inventory.block_device_options(probe(tmp)), [])


class Mounts(unittest.TestCase):
    def test_only_real_disks_under_the_allowed_roots(self):
        opts = inventory.mount_options(probe(), MOUNT_ROOTS)
        self.assertEqual(values(opts), ["/mnt/windows", "/mnt/sistema", "/mnt/sistema/boot/efi",
                                        "/mnt/ventoy", "/media/kali/Datos USB"])  # sin tmpfs ni el CD

    def test_labels_say_what_is_inside(self):
        opts = inventory.mount_options(probe(), MOUNT_ROOTS)
        self.assertEqual(label(opts, "/mnt/windows"), "ntfs3 «Windows» en /dev/sda1 · Windows")
        self.assertEqual(label(opts, "/mnt/sistema"), "ext4 en /dev/sda2 · Linux: Ubuntu 24.04.3 LTS")
        self.assertIn("partición EFI", label(opts, "/mnt/sistema/boot/efi"))
        self.assertIn("unidad Ventoy de MIIA", label(opts, "/mnt/ventoy"))

    def test_roots_are_respected(self):
        self.assertEqual(values(inventory.mount_options(probe(), ["/media"])), ["/media/kali/Datos USB"])


@unittest.skipUnless(sys.byteorder == "little", "la fixture de rutas está en orden little-endian")
class Network(unittest.TestCase):
    def test_interfaces_physical_and_connected_first(self):
        opts = inventory.interface_options(probe())
        self.assertEqual(values(opts), ["eth0", "wlan0", "docker0"])  # sin lo
        self.assertEqual(label(opts, "eth0"), "cableada · conectada · red 192.168.1.0/24 · salida por 192.168.1.1")
        self.assertEqual(label(opts, "wlan0"), "Wi-Fi · desconectada")
        self.assertTrue(label(opts, "docker0").startswith("virtual"))

    def test_current_gateway_is_suggested(self):
        opts = inventory.options_for({"name": "gateway", "type": "ipv4_interface", "suggest": "gateway"}, probe())
        self.assertEqual(values(opts), ["192.168.1.1"])
        self.assertIn("eth0", opts[0].label)

    def test_only_scannable_networks_are_offered(self):
        # 172.17.0.0/16 es demasiado grande (mínimo /22) y la ruta caída de wlan0 no cuenta.
        self.assertEqual(values(inventory.network_options(probe())), ["192.168.1.0/24"])


class SameDisk(unittest.TestCase):
    """Un destino en el mismo disco que el origen se marca antes de elegirlo."""

    def test_disks_of_devices_and_paths(self):
        p = probe()
        self.assertEqual(inventory.source_disks(p, "/dev/sda2"), {"sda"})
        self.assertEqual(inventory.source_disks(p, "/dev/mapper/sdb1"), {"sdb"})   # Ventoy vía dm-1
        self.assertEqual(inventory.source_disks(p, "/dev/nvme0n1"), {"nvme0n1"})
        self.assertEqual(inventory.path_disks(p, "/mnt/windows/Users/Ana"), {"sda"})
        self.assertEqual(inventory.path_disks(p, "/mnt/sistema/boot/efi/EFI"), {"nvme0n1"})  # el montaje más largo
        self.assertEqual(inventory.path_disks(p, "/tmp"), set())

    def test_destination_on_the_same_disk_is_marked(self):
        params = [{"name": "device", "type": "block_device"},
                  {"name": "destination", "type": "path", "allowed_roots": MOUNT_ROOTS, "other_disk_than": "device"}]
        opts = inventory.options_for(params[1], probe(), {"device": "/dev/sda1"}, params)
        self.assertIn("MISMO DISCO QUE /dev/sda1", label(opts, "/mnt/windows"))
        self.assertIn("MISMO DISCO", label(opts, "/mnt/sistema"))
        self.assertNotIn("MISMO DISCO", label(opts, "/media/kali/Datos USB"))
        self.assertNotIn("MISMO DISCO", label(opts, "/mnt/ventoy"))
        # Sin el origen elegido todavía, no se marca nada.
        plain = inventory.options_for(params[1], probe(), {}, params)
        self.assertFalse(any("MISMO DISCO" in o.label for o in plain))

    def test_backup_source_is_a_path(self):
        params = [{"name": "source", "type": "path"},
                  {"name": "destination", "type": "path", "allowed_roots": MOUNT_ROOTS, "other_disk_than": "source"}]
        opts = inventory.options_for(params[1], probe(), {"source": "/mnt/windows/Users/Ana"}, params)
        self.assertIn("MISMO DISCO", label(opts, "/mnt/sistema"))
        self.assertNotIn("MISMO DISCO", label(opts, "/media/kali/Datos USB"))


class OptionsFor(unittest.TestCase):
    def test_by_parameter_type(self):
        p = probe()
        self.assertIsNone(inventory.options_for({"name": "days", "type": "integer"}, p))
        self.assertIsNone(inventory.options_for({"name": "x", "type": "string", "pattern": "^a$"}, p))
        iface = inventory.options_for({"name": "interface", "type": "string", "pattern": ".", "suggest": "interface"}, p)
        self.assertIn("eth0", values(iface))
        disks = inventory.options_for({"name": "disk", "type": "block_device", "suggest": "disk"}, p)
        self.assertEqual(len(disks), 3)

    def test_enum_marks_the_boot_mode(self):
        opts = inventory.options_for({"name": "mode", "type": "enum", "choices": ["bios", "uefi"]}, probe())
        self.assertEqual(values(opts), ["bios", "uefi"])
        self.assertEqual(label(opts, "bios"), "")
        self.assertIn("arrancó", label(opts, "uefi"))   # la fixture tiene /sys/firmware/efi


class AskParamTui(unittest.TestCase):
    def ask(self, answers, param, options):
        out, it = [], iter(answers)
        ui = TerminalUI(Terminal(read=lambda prompt: (out.append(prompt), next(it))[1], write=out.append), None)
        tool = type("T", (), {"id": "storage.smart_health"})()
        return ui.ask_param(tool, param, None, options), "\n".join(out)

    def test_pick_by_number(self):
        opts = inventory.block_device_options(probe(), "disk")
        value, text = self.ask(["2"], {"name": "device", "type": "block_device"}, opts)
        self.assertEqual(value, "/dev/sda")
        self.assertIn("   1. /dev/nvme0n1", text)
        self.assertIn("NVMe · Samsung", text)
        self.assertIn("Elegí un número o escribí otro valor", text)

    def test_out_of_range_asks_again_and_text_passes_through(self):
        opts = inventory.block_device_options(probe(), "disk")
        value, text = self.ask(["9", "/dev/sdb"], {"name": "device", "type": "block_device"}, opts)
        self.assertEqual(value, "/dev/sdb")   # se valida después, como si se hubiera escrito
        self.assertIn("elegí un número entre 1 y 3", text)

    def test_enum_and_cancel(self):
        opts = [inventory.Option("live"), inventory.Option("disco")]
        value, text = self.ask(["2"], {"name": "target", "type": "enum", "choices": ["live", "disco"]}, opts)
        self.assertEqual(value, "disco")
        self.assertNotIn("escribí otro valor", text)
        self.assertIsNone(self.ask([""], {"name": "target", "type": "enum"}, opts)[0])

    def test_nothing_found_explains_and_lets_you_type(self):
        value, text = self.ask(["/mnt/x"], {"name": "root", "type": "path", "allowed_roots": ["/mnt", "/media"]}, [])
        self.assertEqual(value, "/mnt/x")
        self.assertIn("no hay ningún disco montado en /mnt, /media", text)

    def test_optional_question_enter_keeps_the_default(self):
        param = {"name": "action", "type": "enum", "choices": ["instalar", "descargar"], "default": "instalar",
                 "ask_if": {}}
        opts = [inventory.Option("instalar"), inventory.Option("descargar")]
        value, text = self.ask([""], param, opts)
        self.assertEqual(value, "")             # la sesión deja el valor por defecto
        self.assertIn("Enter: instalar", text)
        self.assertIn("pregunta 'action'", text)
        self.assertEqual(self.ask(["2"], param, opts)[0], "descargar")
        free = {"name": "gateway", "type": "ipv4_interface", "ask_if": {"mode": ["agregar"]}}
        value, text = self.ask([""], free, None)
        self.assertEqual(value, "")
        self.assertIn("Enter: ninguno", text)

    def test_mount_action_is_listed_and_returned(self):
        mount = inventory.Option(inventory.MOUNT_ACTION, "montar una partición ahora", action=True)
        param = {"name": "root", "type": "path", "allowed_roots": ["/mnt"]}
        value, text = self.ask(["1"], param, [mount])
        self.assertEqual(value, inventory.MOUNT_ACTION)
        self.assertIn("podés montar una ahora", text)
        self.assertIn("1. → montar una partición ahora", text)
        self.assertNotIn("\0", text)

    def test_labels_from_the_disk_are_sanitized(self):
        opts = [inventory.Option("/dev/sda", "modelo \x1b[2J\x1b[31mfalso")]
        _, text = self.ask(["1"], {"name": "device", "type": "block_device"}, opts)
        self.assertNotIn("\x1b", text)


class SessionOffersTheOptions(unittest.TestCase):
    def test_session_passes_what_it_found_and_validates_the_choice(self):
        from tests.test_session_tui import ScriptedUI, build_session
        with tempfile.TemporaryDirectory() as tmp:
            ui = ScriptedUI(params=["/dev/sda"], confirms=[False])
            session = build_session(Path(tmp), ui)
            session.probe = probe()
            session.handle_tool("demo.disk", {})
        self.assertIn("/dev/sda", values(ui.options[0]))
        self.assertEqual(ui.confirm_calls, [("demo.disk", {"device": "/dev/sda"})])


if __name__ == "__main__":
    unittest.main()
