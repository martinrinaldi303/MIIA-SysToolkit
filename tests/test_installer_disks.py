"""Instalador (ADR 0024): qué discos se ofrecen y cómo se llama a Ventoy.

Ningún test toca un disco: las listas salen de JSON y de raíces /sys falsas.
"""

import json
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from installer import InstallerError, disks, systems, ventoy
from installer.disks import DATA_START, EFI_SIZE, Disk, Partition
from miia.core.probe import Probe
from tests.helpers import ROOTS

REPO = Path(__file__).resolve().parents[1]
GB = 10**9


def tempdir(case: unittest.TestCase) -> Path:
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    return Path(tmp.name)


def usb(id="1", size=64 * GB, parts=(), blocked="", model="Kingston DataTraveler", serial="A1", bus="USB") -> Disk:
    return Disk(id, model, size, serial, bus, tuple(parts), blocked)


def ventoy_parts(size=64 * GB, label="Ventoy", mount="E:\\"):
    first = size - EFI_SIZE - DATA_START
    return (Partition(1, first, label, "exFAT", (mount,) if mount else (), "/dev/sdb1", DATA_START),
            Partition(2, EFI_SIZE, "VTOYEFI", "FAT", (), "/dev/sdb2", DATA_START + first))


def win_row(number, bus="USB", size=64 * GB, system=False, boot=False, parts=(), **kw):
    row = {"number": number, "model": "Kingston DataTraveler", "serial": "A1", "size": size, "bus": bus,
           "system": system, "boot": boot, "offline": False, "readonly": False, "sector": 512, "parts": list(parts)}
    return {**row, **kw}


def win_part(number, letter="", label="", fs="NTFS", size=GB, start=0, type=7):
    return {"number": number, "size": size, "letter": letter, "label": label, "fs": fs, "start": start,
            "type": type}


def win_ventoy(label2="VTOYEFI", fs2="FAT", letter2="\0", type2=0xEF):
    return [win_part(2, letter2, label2, fs2, EFI_SIZE, DATA_START + 60 * GB, type2),
            win_part(1, "D", "Ventoy", "exFAT", 60 * GB, DATA_START)]


class WindowsDisks(unittest.TestCase):
    PROTECTED = {"C": "es el disco del sistema", "F": "el instalador está corriendo desde este disco"}

    def parse(self, *rows):
        return disks.parse_windows(json.dumps(rows), self.PROTECTED)

    def blocked(self, **kw):
        return self.parse(win_row(1, **kw))[0].blocked

    def test_usb_disk_is_offered(self):
        d, = self.parse(win_row(1, parts=[win_part(1, "E", "FOTOS")]))
        self.assertEqual(d.blocked, "")
        self.assertEqual((d.id, d.partitions[0].mounts), ("1", ("E:\\",)))
        self.assertIsNone(d.data_partition)

    def test_system_and_internal_disks_are_never_offered(self):
        self.assertIn("sistema", self.blocked(bus="NVMe", system=True, boot=True))
        self.assertIn("interno", self.blocked(bus="SATA"))
        self.assertIn("interno", self.blocked(bus="File Backed Virtual"))
        self.assertIn("sistema", self.blocked(system=True))          # Windows instalado en un USB
        self.assertIn("sistema", self.blocked(parts=[win_part(1, "C")]))
        self.assertIn("sistema", self.blocked(boot=None))            # dato que falta: no se ofrece

    def test_installer_disk_and_unsupported_disks(self):
        self.assertIn("instalador", self.blocked(parts=[win_part(1, "f")]))
        self.assertIn("solo lectura", self.blocked(readonly=True))
        self.assertIn("512", self.blocked(sector=4096))
        self.assertIn("4 GB", self.blocked(size=2 * GB))
        self.assertIn("sin conexión", self.blocked(offline=True))
        # Visto el 2026-12-11: un pendrive fallado se presenta como "2307 PRAM", con 0 bytes y offline.
        self.assertIn("no responde", self.blocked(size=0, offline=True, readonly=True))

    def test_ventoy_is_recognized_by_its_layout(self):
        d, = self.parse(win_row(1, parts=win_ventoy()))
        self.assertEqual((d.data_partition.label, d.data_partition.mounts), ("Ventoy", ("D:\\",)))
        self.assertEqual(d.partitions[1].mounts, ())                 # "\0" no es una letra
        self.assertFalse(d.boot_is_broken)
        other, = self.parse(win_row(1, parts=[win_part(1, "D", "Ventoy", start=DATA_START),
                                              win_part(2, "", "VTOYEFI", size=GB, start=DATA_START + GB)]))
        self.assertIsNone(other.data_partition)

    def test_formatted_boot_partition_is_still_a_ventoy_disk(self):
        # Visto en el USB real (2026-12-11): Windows mostró la partición de arranque como E: y se formateó.
        for label in ("VTOYEFI", "", "NUEVO"):
            d, = self.parse(win_row(1, parts=win_ventoy(label, "exFAT", "E")))
            self.assertIsNotNone(d.data_partition)                   # si no, se ofrecería borrarlo como nuevo
            self.assertTrue(d.boot_is_broken)
            self.assertEqual(d.boot_partition.mounts, ("E:\\",))
        unread, = self.parse(win_row(1, parts=win_ventoy("", "")))
        self.assertFalse(unread.boot_is_broken)                      # no se pudo leer: no se afirma

    def test_boot_type_is_restored_and_verified(self):
        rows = [win_row(1, parts=win_ventoy(letter2="F", type2=7))]
        scripts = []

        def run(argv, **kw):
            if argv[0].endswith("diskpart.exe"):
                scripts.append(Path(argv[2]).read_text())
                if works:
                    rows[0] = win_row(1, parts=win_ventoy(letter2="F"))   # Windows recuerda la letra
                return subprocess.CompletedProcess(argv, 0, b"", b"")
            if "Remove-PartitionAccessPath" in argv[-1]:
                self.assertIn("-DiskNumber 1 -PartitionNumber 2 -AccessPath 'F:\\'", argv[-1])
                if works:
                    rows[0] = win_row(1, parts=win_ventoy())
                return subprocess.CompletedProcess(argv, 0, b"", b"")
            return subprocess.CompletedProcess(argv, 0, json.dumps(rows).encode(), b"")
        system = systems.Windows(Path("Z:/instalador"), run=run)
        disk, = system.list_disks()
        self.assertTrue(disk.boot_is_exposed)
        works = False
        self.assertFalse(system.hide_boot(disk))                     # no alcanza con que diskpart salga con 0
        works = True
        self.assertTrue(system.hide_boot(disk))
        self.assertEqual(scripts[-1].split("\n"), ["select disk 1", "select partition 2", "set id=EF override",
                                                   "exit", ""])
        count = len(scripts)
        self.assertTrue(system.hide_boot(system.list_disks()[0]))    # ya estaba bien: no corre nada
        self.assertEqual(len(scripts), count)

    def test_names_are_sanitized_and_garbage_is_an_error(self):
        row = win_row(1, model="\x1b[2JMalo\x07  USB")
        self.assertEqual(disks.parse_windows("\ufeff" + json.dumps(row), {})[0].model, "Malo USB")
        for bad in ("", "{}", "[1]", '[{"number":1}]'):
            with self.assertRaises(InstallerError):
                disks.parse_windows(bad, {})

    def test_query_travels_as_one_argument(self):
        self.assertNotIn('"', disks.WINDOWS_QUERY)
        seen = []

        def run(argv, **kw):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, json.dumps([win_row(1)]).encode(), b"")
        found = systems.Windows(Path("F:/instalador"), run=run).list_disks()
        self.assertEqual(found[0].id, "1")
        self.assertEqual(seen[0][-1], disks.WINDOWS_QUERY)


class FakeSys(Probe):
    """Los nombres con `:` de /run/udev y los enlaces de /sys no se pueden crear en Windows."""
    links: dict = {}

    def _p(self, rel):
        return super()._p(rel.replace(":", "_"))

    def readlink(self, rel):
        return self.links.get(rel) or super().readlink(rel)


class LinuxDisks(unittest.TestCase):
    def setUp(self):
        self.root = tempdir(self)
        self.probe = FakeSys(self.root, path="", allow_commands=False)
        self.probe.links = {}
        self.put("proc/mounts", "/dev/sda2 / ext4 rw 0 0\n")
        self.put("proc/self/mountinfo", "22 1 8:2 / / rw - ext4 /dev/root rw\n")
        self.put("proc/swaps", "Filename Type Size Used Priority\n")
        self.disk("sda", 0, "ata1", parts=[(1, GB, "", "vfat"), (2, 400 * GB, "", "ext4")], size=500 * GB)

    def put(self, rel, text=""):
        path = self.root / rel.replace(":", "_")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def disk(self, name, minor, bus, parts=(), size=64 * GB, sector=512, ro=0):
        base = f"sys/block/{name}"
        self.probe.links[f"/{base}"] = f"../devices/pci0000:00/{bus}/host1/target1/1:0:0:0/block/{name}"
        self.put(f"{base}/size", str(size // 512))
        self.put(f"{base}/dev", f"8:{minor}\n")
        self.put(f"{base}/ro", f"{ro}\n")
        self.put(f"{base}/device/model", "DataTraveler 3.0\n")
        self.put(f"{base}/queue/logical_block_size", f"{sector}\n")
        self.put(f"run/udev/data/b8:{minor}", "E:ID_SERIAL_SHORT=XYZ\n")
        start = DATA_START
        for n, psize, label, fs in parts:
            p = f"{base}/{name}{n}"
            self.put(f"{p}/partition", str(n))
            self.put(f"{p}/size", str(psize // 512))
            self.put(f"{p}/start", str(start // 512))
            start += psize // 512 * 512
            self.put(f"{p}/dev", f"8:{minor + n}\n")
            kind = "0xef" if label == "VTOYEFI" else "0x7"
            self.put(f"run/udev/data/b8:{minor + n}",
                     f"E:ID_FS_LABEL={label}\nE:ID_FS_TYPE={fs}\nE:ID_PART_ENTRY_TYPE={kind}\n")

    def list(self, installer_dir="/home/u/instalador"):
        return {d.id: d for d in disks.list_linux(self.probe, installer_dir)}

    def test_usb_is_offered_and_the_system_is_not(self):
        self.disk("sdb", 16, "usb2/2-1", parts=[(1, 60 * GB, "FOTOS", "vfat")])
        found = self.list()
        self.assertIn("sistema", found["/dev/sda"].blocked)
        d = found["/dev/sdb"]
        self.assertEqual((d.blocked, d.bus, d.serial, d.model), ("", "USB", "XYZ", "DataTraveler 3.0"))
        self.assertEqual((d.partitions[0].path, d.partitions[0].label), ("/dev/sdb1", "FOTOS"))

    def test_ventoy_disk(self):
        self.disk("sdb", 16, "usb2/2-1", parts=[(1, 60 * GB, "Ventoy", "exfat"), (2, EFI_SIZE, "VTOYEFI", "vfat")])
        self.disk("sdc", 32, "usb2/2-2", parts=[(1, 60 * GB, "Ventoy", "exfat"), (2, EFI_SIZE, "", "exfat")])
        found = self.list()
        self.assertEqual(found["/dev/sdb"].data_partition.path, "/dev/sdb1")
        self.assertFalse(found["/dev/sdb"].boot_is_broken)
        self.assertIsNotNone(found["/dev/sdc"].data_partition)
        self.assertTrue(found["/dev/sdc"].boot_is_broken)
        self.assertEqual((found["/dev/sdb"].boot_is_exposed, found["/dev/sdc"].boot_is_exposed), (False, True))

    def test_second_internal_disk(self):
        self.disk("sdc", 32, "ata2")
        self.assertIn("interno", self.list()["/dev/sdc"].blocked)

    def test_system_running_from_usb_is_found_by_device_number(self):
        # El origen dice /dev/root: solo el número de dispositivo señala al disco.
        self.disk("sdb", 16, "usb2/2-1", parts=[(1, 60 * GB, "", "ext4")])
        self.put("proc/mounts", "/dev/root / ext4 rw 0 0\n")
        self.put("proc/self/mountinfo", "22 1 8:17 / / rw - ext4 /dev/root rw\n")
        self.assertIn("sistema", self.list()["/dev/sdb"].blocked)

    def test_disks_in_use(self):
        self.disk("sdb", 16, "usb2/2-1", parts=[(1, 60 * GB, "datos", "ext4")])
        self.put("proc/self/mountinfo", "30 1 8:17 / /srv/datos rw - ext4 /dev/sdb1 rw\n")
        self.assertIn("/srv/datos", self.list()["/dev/sdb"].blocked)
        self.put("proc/self/mountinfo", "30 1 8:17 / /run/media/u/datos rw - ext4 /dev/sdb1 rw\n")
        self.assertEqual(self.list()["/dev/sdb"].blocked, "")        # lo montó el escritorio: se suelta
        self.assertIn("instalador", self.list("/run/media/u/datos/MIIA-1")["/dev/sdb"].blocked)
        self.put("proc/swaps", "Filename Type Size Used Priority\n/dev/sdb1 partition 1 0 -2\n")
        self.assertIn("swap", self.list()["/dev/sdb"].blocked)
        self.put("proc/swaps")
        self.put("sys/block/sdb/sdb1/holders/dm-0/x")                # LUKS, LVM o el live vía Ventoy
        self.assertIn("en uso", self.list()["/dev/sdb"].blocked)

    def test_unsupported(self):
        self.disk("sdb", 16, "usb2/2-1", sector=4096)
        self.disk("sdc", 32, "usb2/2-2", ro=1)
        found = self.list()
        self.assertIn("512", found["/dev/sdb"].blocked)
        self.assertIn("solo lectura", found["/dev/sdc"].blocked)

    def test_synthetic_inventory_offers_nothing(self):
        # SSD interno, NVMe y el USB Ventoy desde el que arrancó la sesión.
        probe = FakeSys(ROOTS / "inventory", path="", allow_commands=False)
        probe.links = {}
        found = disks.list_linux(probe)
        self.assertEqual(len(found), 3)
        self.assertEqual([d.id for d in found if not d.blocked], [])


class SameDisk(unittest.TestCase):
    def test_any_change_cancels(self):
        chosen = usb()
        self.assertIs(disks.same_disk(chosen, [usb(id="0", serial="Z"), chosen]), chosen)
        for now in ([], [usb(serial="B2")], [usb(size=32 * GB)], [usb(id="2")], [usb(model="Otro")],
                    [usb(blocked="está en uso")]):
            with self.assertRaises(InstallerError):
                disks.same_disk(chosen, now)


class VentoyCommand(unittest.TestCase):
    def test_windows_arguments(self):
        folder = Path("v")
        argv = ventoy.windows_argv(folder, usb("3"), update=False)
        self.assertEqual(argv[1:], ["VTOYCLI", "/I", "/PhyDrive:3", "/FS:EXFAT"])
        self.assertIn("/GPT", ventoy.windows_argv(folder, usb("3", size=4 * 10**12), False))
        self.assertEqual(ventoy.windows_argv(folder, usb("3", size=4 * 10**12), True)[1:],
                         ["VTOYCLI", "/U", "/PhyDrive:3"])

    def test_linux_arguments(self):
        self.assertEqual(ventoy.linux_argv(usb("/dev/sdb"), False), ["sh", "./Ventoy2Disk.sh", "-i", "/dev/sdb"])
        again = usb("/dev/sdb", parts=ventoy_parts())
        self.assertEqual(ventoy.linux_argv(again, False)[2], "-I")
        self.assertEqual(ventoy.linux_argv(again, True)[2:], ["-u", "/dev/sdb"])
        self.assertIn("-g", ventoy.linux_argv(usb("/dev/sdb", size=3 * 1024**4), False))

    def test_internal_blocked_or_odd_disks_are_refused_again(self):
        for make, good in ((lambda d: ventoy.windows_argv(Path("v"), d, False), "1"),
                           (lambda d: ventoy.linux_argv(d, False), "/dev/sdb")):
            for bad in (usb(good, bus="SATA"), usb(good, blocked="es el disco del sistema"), usb("1 /NOUSBCheck"),
                        usb("/dev/sdb1"), usb("/dev/nvme0n1"), usb("")):
                with self.subTest(bad=bad), self.assertRaises(InstallerError):
                    make(bad)

    def test_the_usb_check_of_ventoy_is_never_disabled(self):
        code = re.sub(r'""".*?"""', "", (REPO / "installer" / "ventoy.py").read_text(encoding="utf-8"), flags=re.S)
        self.assertNotIn("nousbcheck", code.lower())

    def windows(self, done, log="linea\nfalla X", percent="40"):
        folder = tempdir(self)
        seen = []

        class Proc:
            def poll(self):
                return 0

        def popen(argv, **kw):
            self.assertFalse((folder / "cli_done.txt").exists())     # el resultado anterior no cuenta
            for name, text in (("cli_percent.txt", percent), ("cli_log.txt", log), ("cli_done.txt", done)):
                if text is not None:
                    (folder / name).write_text(text)
            return Proc()
        (folder / "cli_done.txt").write_text("0")
        ticks = iter(range(0, 10**6, 5))
        ventoy.run_windows(folder, usb(), False, seen.append, popen, lambda: next(ticks), lambda s: None)
        return seen

    def test_windows_result_comes_from_cli_done(self):
        self.windows("0")
        with self.assertRaisesRegex(InstallerError, "falla X"):
            self.windows("1")
        with self.assertRaisesRegex(InstallerError, "no dejó resultado"):
            self.windows(None)

    def test_linux_needs_the_final_message(self):
        def fake(out, code=0):
            def run(argv, **kw):
                self.assertEqual(kw["input"], "y\ny\n")
                return subprocess.CompletedProcess(argv, code, out, "")
            return run
        ventoy.run_linux(Path("."), usb("/dev/sdb"), False, fake("Install Ventoy to /dev/sdb successfully finished."))
        for bad in (fake(""), fake("successfully finished", 1)):
            with self.assertRaises(InstallerError):
                ventoy.run_linux(Path("."), usb("/dev/sdb"), False, bad)

    def test_extract_refuses_paths_outside(self):
        base = tempdir(self)
        with zipfile.ZipFile(base / "v.zip", "w") as z:
            z.writestr(f"ventoy-{ventoy.VERSION}/Ventoy2Disk.exe", "x")
            z.writestr("../afuera.txt", "x")
        self.assertTrue((ventoy.extract(base / "v.zip", base / "out") / "Ventoy2Disk.exe").is_file())
        self.assertFalse((base / "afuera.txt").exists())


if __name__ == "__main__":
    unittest.main()
