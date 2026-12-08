"""Detección con raíces sintéticas (tests/fixtures/roots/README.md)."""

import unittest

from miia.core.context_detector import detect, find_mount_point, host_fingerprint, parse_os_release
from miia.core.probe import Probe
from miia.core.schema import load_schema, validate
from tests.helpers import ROOTS

SCHEMA = load_schema("environment")


def run(name: str, uid: int = 1000, bundle: str | None = None):
    probe = Probe(ROOTS / name, path="", uid=uid, allow_commands=False)
    return detect(probe, {"smartctl"}, bundle=bundle)


class AdapterSelection(unittest.TestCase):
    def test_kali_live(self):
        d = run("kali_live", bundle="/media/kali/Ventoy/MIIA")
        ctx = d.context
        self.assertEqual(ctx["adapter"], "debian_live")
        self.assertEqual(ctx["os"]["id"], "kali")
        self.assertTrue(ctx["boot"]["live"])
        self.assertFalse(ctx["boot"]["persistence"])
        self.assertTrue(ctx["boot"]["ventoy"])
        self.assertEqual(ctx["boot"]["ventoy_mount"], "/media/kali/Ventoy")
        self.assertEqual(ctx["kernel"]["release"], "6.16.0-kali1-amd64")
        self.assertEqual(ctx["hardware"]["cpu_threads"], 2)
        self.assertIn("avx2", ctx["hardware"]["cpu_flags"])
        self.assertEqual(ctx["hardware"]["mem_available_mb"], 11000)
        self.assertEqual(ctx["hardware"]["gpus"][0]["vendor"], "intel")
        validate(ctx, SCHEMA)

    def test_ubuntu_casper_with_persistence(self):
        ctx = run("ubuntu_casper").context
        self.assertEqual(ctx["adapter"], "casper")
        self.assertTrue(ctx["boot"]["persistence"])
        self.assertFalse(ctx["boot"]["ventoy"])  # /dev/mapper existe pero sin 'ventoy'
        validate(ctx, SCHEMA)

    def test_arch_live(self):
        ctx = run("arch_live", uid=0).context
        self.assertEqual(ctx["adapter"], "archiso")
        self.assertTrue(ctx["privileges"]["is_root"])
        self.assertIsNone(ctx["privileges"]["sudo_noninteractive"])
        validate(ctx, SCHEMA)

    def test_tails_wins_over_debian_live(self):
        d = run("tails")
        self.assertEqual(d.context["adapter"], "tails")
        self.assertTrue(d.adapter.restrictive)
        self.assertTrue(any("Tails" in lim for lim in d.context["limitations"]))
        validate(d.context, SCHEMA)

    def test_unknown_installed_system_does_not_guess(self):
        ctx = run("installed_unknown").context
        self.assertEqual(ctx["adapter"], "generic")
        self.assertIsNone(ctx["boot"]["live"])
        self.assertIsNone(ctx["boot"]["persistence"])
        self.assertIsNone(ctx["boot"]["ventoy"])
        self.assertIsNone(ctx["hardware"]["mem_total_mb"])
        validate(ctx, SCHEMA)

    def test_missing_binaries_reported_as_null(self):
        ctx = run("kali_live").context
        self.assertIn("smartctl", ctx["capabilities"]["binaries"])
        self.assertIsNone(ctx["capabilities"]["binaries"]["smartctl"])


class Parsing(unittest.TestCase):
    def test_os_release_quotes_and_comments(self):
        parsed = parse_os_release('# c\nNAME="Linux Mint"\nID=linuxmint\nBAD LINE\nVERSION_ID=\'22.3\'\n')
        self.assertEqual(parsed, {"NAME": "Linux Mint", "ID": "linuxmint", "VERSION_ID": "22.3"})

    def test_mount_point_with_escaped_space(self):
        class P(Probe):
            def read_text(self, rel, limit=0):
                return "/dev/sdb1 /media/u/My\\040Disk exfat rw 0 0\n/dev/sda2 / ext4 rw 0 0\n"
        self.assertEqual(find_mount_point(P("/"), "/media/u/My Disk/MIIA"), "/media/u/My Disk")

    def test_fingerprint_without_data(self):
        self.assertEqual(host_fingerprint(Probe(ROOTS / "installed_unknown", path="")), "unknown-host")



class RealFixtures(unittest.TestCase):
    """Capturas reales (tests/fixtures/roots/README.md)."""

    def test_archiso_in_virtualbox(self):
        probe = Probe(ROOTS / "archiso_vbox_real", path="", uid=0, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/miiatest/MIIA").context
        self.assertEqual(ctx["adapter"], "archiso")
        self.assertEqual(ctx["os"]["id"], "arch")
        self.assertIsNone(ctx["os"]["version_id"])  # Arch es rolling: no hay VERSION_ID y no se inventa
        self.assertTrue(ctx["boot"]["live"])
        self.assertFalse(ctx["boot"]["persistence"])
        self.assertEqual(ctx["kernel"]["release"], "7.1.5-arch1-2")
        self.assertEqual(ctx["hardware"]["cpu_threads"], 2)
        # Regresión (VM 2026-12-07): correr desde /tmp se reportaba como montaje de Ventoy.
        self.assertIsNone(ctx["boot"]["ventoy_mount"])
        self.assertTrue(any("no es la partición Ventoy" in e for e in ctx["boot"]["evidence"]))
        validate(ctx, SCHEMA)

    def test_kali_in_virtualbox(self):
        probe = Probe(ROOTS / "kali_vbox_real", path="", uid=1000, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/miiatest/MIIA").context
        self.assertEqual(ctx["adapter"], "debian_live")
        self.assertEqual((ctx["os"]["id"], ctx["os"]["version_id"]), ("kali", "2026.3"))
        self.assertEqual(ctx["os"]["id_like"], ["debian"])
        self.assertTrue(ctx["boot"]["live"])
        self.assertFalse(ctx["boot"]["persistence"])
        self.assertEqual(ctx["kernel"]["release"], "7.1.5+kali-amd64")
        self.assertFalse(ctx["privileges"]["is_root"])
        self.assertIsNone(ctx["boot"]["ventoy_mount"])
        validate(ctx, SCHEMA)

    def test_ventoy_mount_requires_ventoy_device(self):
        ctx = run("kali_live", bundle="/media/kali/Ventoy/MIIA").context
        self.assertEqual(ctx["boot"]["ventoy_mount"], "/media/kali/Ventoy")
        ctx = run("kali_live", bundle="/run/live/medium/MIIA").context  # medio ISO, no la partición de datos
        self.assertIsNone(ctx["boot"]["ventoy_mount"])


if __name__ == "__main__":
    unittest.main()
