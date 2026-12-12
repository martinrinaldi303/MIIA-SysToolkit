"""ventoy.json con comodines y carpeta, para que MIIA no desaparezca al actualizar una ISO."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from deploy import ventoy_config as vc

ON_THE_DRIVE = [
    "kali-linux-2026.3-live-amd64.iso", "archlinux-2026.08.01-x86_64.iso", "archlinux-2026.12.01-x86_64.iso",
    "Fedora-Workstation-Live-44-1.7.x86_64.iso", "Fedora-Workstation-Live-45-1.4.x86_64.iso",
    "linuxmint-22.3-mate-64bit.iso", "linuxmint-22.3-cinnamon-64bit.iso", "ubuntu-26.10-desktop-amd64.iso",
    "TrixiePup64-Wayland-2606-261203.iso", "gparted-live-1.8.1-3-amd64.iso", "clonezilla-live-3.3.3-15-amd64.iso",
    "Rocky-10.3-Workstation-x86_64.iso", "HBCD_PE_x64.iso", "Win11_25H2_Spanish_Mexico_x64_v2.iso",
]


def covered(data: dict, name: str) -> bool:
    return any(vc.ventoy_match(e["image"][1:], name) for e in data["injection"] if "image" in e)


class WildcardTests(unittest.TestCase):
    def setUp(self):
        self.data = vc.merge(None, ON_THE_DRIVE)

    def test_future_versions_keep_miia(self):
        for name in ("archlinux-2027.01.01-x86_64.iso", "kali-linux-2027.1-live-amd64.iso",
                     "Fedora-Workstation-Live-46-1.2.x86_64.iso", "linuxmint-23.1-cinnamon-64bit.iso",
                     "ubuntu-27.04-desktop-amd64.iso", "ubuntu-26.04.1-desktop-amd64.iso",
                     "clonezilla-live-3.3.4-12-amd64.iso"):
            with self.subTest(name=name):
                self.assertTrue(covered(self.data, name))

    def test_untested_isos_get_nothing(self):
        untested = [n for n in ON_THE_DRIVE[8:] if not n.startswith("clonezilla-")]
        for name in untested + ["ubuntu-26.04-live-server-amd64.iso", "tails-amd64-7.11.iso",
                                "clonezilla-live-20251124-questing-amd64.iso"]:
            with self.subTest(name=name):
                self.assertFalse(covered(self.data, name))

    def test_one_entry_per_pattern_and_one_folder(self):
        images = [e["image"] for e in self.data["injection"] if "image" in e]
        self.assertEqual(len(images), len(set(images)))
        self.assertIn("/archlinux-****.**.**-x**_**.iso", images)  # las dos Arch, un solo comodín
        self.assertEqual(sum("*" in i for i in images), 8)
        self.assertIn("/clonezilla-live-*.*.*-**-amd**.iso", images)

    def test_empty_drive_already_covers_the_tested_families(self):
        data = vc.merge(None, [])
        for name in vc.TESTED + ("kali-linux-2027.1-live-amd64.iso", "ubuntu-26.04.1-desktop-amd64.iso"):
            self.assertTrue(covered(data, name), name)
        self.assertFalse([e for e in data["injection"] if "*" not in e.get("image", "*")])

    def test_write_is_idempotent_and_keeps_the_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(vc.write(root, vc.plan(root)))
            self.assertFalse(vc.write(root, vc.plan(root)))
            self.assertFalse((root / "ventoy/ventoy.json.anterior").exists())
            (root / vc.TESTED[1]).write_bytes(b"")
            self.assertTrue(vc.write(root, vc.plan(root)))
            self.assertTrue((root / "ventoy/ventoy.json.anterior").exists())
            self.assertTrue((root / "MIIA-ISO").is_dir())

    def test_exact_names_come_first_in_case_ventoy_has_no_wildcards(self):
        images = [e["image"] for e in self.data["injection"] if "image" in e]
        exact = [i for i in images if "*" not in i]
        self.assertIn("/archlinux-2026.12.01-x86_64.iso", exact)
        self.assertEqual(images[:len(exact)], exact)
        self.assertEqual(len(exact), 9)  # las 9 ISO probadas de la lista, ninguna de las otras
        parents = [e for e in self.data["injection"] if "parent" in e]
        self.assertEqual(parents, [{"parent": "/MIIA-ISO", "archive": vc.ARCHIVE}])

    def test_ventoy_star_is_exactly_one_character(self):
        self.assertTrue(vc.ventoy_match("abc*.iso", "abc1.iso"))
        self.assertFalse(vc.ventoy_match("abc*.iso", "abc12.iso"))  # el ejemplo de la documentación

    def test_passes_the_check(self):
        vc.check(self.data)
        with self.assertRaises(ValueError):
            vc.check({"injection": [{"image": "/ISO*/x.iso", "archive": vc.ARCHIVE}]})


class MergeTests(unittest.TestCase):
    def test_user_entries_and_other_plugins_are_kept(self):
        existing = {"control": [{"VTOY_DEFAULT_MENU_MODE": "1"}],
                    "injection": [{"image": "/kali-linux-2026.3-live-amd64.iso", "archive": vc.ARCHIVE},
                                  {"image": "/win10.iso", "archive": "/driver/win.zip"}]}
        data = vc.merge(existing, ["kali-linux-2026.3-live-amd64.iso"])
        self.assertEqual(data["control"], existing["control"])
        self.assertIn({"image": "/win10.iso", "archive": "/driver/win.zip"}, data["injection"])
        self.assertEqual(data["injection"].count({"image": "/kali-linux-2026.3-live-amd64.iso", "archive": vc.ARCHIVE}), 1)
        self.assertTrue(covered(data, "kali-linux-2026.3-live-amd64.iso"))

    def test_a_broken_injection_list_is_not_touched(self):
        with self.assertRaises(ValueError):
            vc.merge({"injection": {"image": "x"}}, [])


class WriteTests(unittest.TestCase):
    def test_writes_keeps_the_previous_file_and_creates_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ventoy").mkdir()
            old = {"injection": [{"image": "/kali-linux-2026.3-live-amd64.iso", "archive": vc.ARCHIVE}]}
            (root / "ventoy" / "ventoy.json").write_text(json.dumps(old), encoding="utf-8")
            (root / "kali-linux-2026.3-live-amd64.iso").write_bytes(b"")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(vc.main([str(root), "--escribir"]), 0)
            self.assertEqual(json.loads((root / "ventoy" / "ventoy.json.anterior").read_text(encoding="utf-8")), old)
            new = json.loads((root / "ventoy" / "ventoy.json").read_text(encoding="utf-8"))
            self.assertTrue(covered(new, "kali-linux-2026.4-live-amd64.iso"))
            self.assertTrue((root / "MIIA-ISO").is_dir())


if __name__ == "__main__":
    unittest.main()
