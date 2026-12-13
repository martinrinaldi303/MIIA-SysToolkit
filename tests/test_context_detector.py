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

    def test_fedora_in_virtualbox(self):
        # Fedora 44 Workstation Live (2026-12-09): antes caía en generic con persistencia null.
        probe = Probe(ROOTS / "fedora_vbox_real", path="", uid=1000, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/miia5/MIIA").context
        self.assertEqual(ctx["adapter"], "dracut_live")
        self.assertEqual((ctx["os"]["id"], ctx["os"]["version_id"]), ("fedora", "44"))
        self.assertTrue(ctx["boot"]["live"])
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertTrue(any("/run/overlayfs (RAM)" in e for e in ctx["boot"]["evidence"]))
        self.assertIsNone(ctx["boot"]["ventoy_mount"])
        validate(ctx, SCHEMA)

    def test_ubuntu2610_via_ventoy(self):
        # Ubuntu 26.10 vía Ventoy 1.1.19 (VM, 2026-12-11): sin boot=casper, entraba por generic.
        probe = Probe(ROOTS / "ubuntu2610_ventoy_real", path="", uid=1000, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/cap/runtime").context
        self.assertEqual(ctx["adapter"], "casper")
        self.assertEqual((ctx["os"]["id"], ctx["os"]["version_id"]), ("ubuntu", "26.10"))
        self.assertTrue(ctx["boot"]["live"])
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertIn("squashfs montada en /rofs (casper)", ctx["boot"]["evidence"])
        self.assertEqual(ctx["kernel"]["release"], "7.3.0-9-generic")
        validate(ctx, SCHEMA)

    def test_fedora45_via_ventoy(self):
        # Fedora 45 vía Ventoy 1.1.19 (VM, 2026-12-11). El enlace /run/overlayfs no entra en la
        # captura (copia archivos, no enlaces): el destino es el que mostró la misma sesión.
        class LinkProbe(Probe):
            def readlink(self, rel):
                return "/run/initramfs/overlay/overlayfs" if rel == "/run/overlayfs" else super().readlink(rel)
        probe = LinkProbe(ROOTS / "fedora45_ventoy_real", path="", uid=1000, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/cap/runtime").context
        self.assertEqual(ctx["adapter"], "dracut_live")
        self.assertEqual((ctx["os"]["id"], ctx["os"]["version_id"]), ("fedora", "45"))
        self.assertTrue(ctx["boot"]["live"])
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertTrue(any("en tmpfs (RAM): sin persistencia" in e for e in ctx["boot"]["evidence"]))
        validate(ctx, SCHEMA)

    def test_clonezilla_via_ventoy(self):
        # Clonezilla 3.3.3-15 vía Ventoy 1.1.19 (VM, 2026-12-11), usuario `user`.
        probe = Probe(ROOTS / "clonezilla_ventoy_real", path="", uid=1000, allow_commands=False)
        ctx = detect(probe, set(), bundle="/tmp/cap/runtime").context
        self.assertEqual(ctx["adapter"], "debian_live")
        self.assertEqual(ctx["os"]["id"], "debian")
        self.assertTrue(ctx["boot"]["live"])
        self.assertIs(ctx["boot"]["persistence"], False)
        validate(ctx, SCHEMA)

    def test_puppy_via_ventoy(self):
        # TrixiePup64 2606 vía Ventoy 1.1.19 (VM, 2026-12-11), root. Antes entraba por generic.
        probe = Probe(ROOTS / "puppy_ventoy_real", path="", uid=0, allow_commands=False)
        d = detect(probe, set(), bundle="/tmp/cap/runtime")
        ctx = d.context
        self.assertEqual(ctx["adapter"], "puppy")
        self.assertEqual((ctx["os"]["id"], ctx["os"]["name"]), ("debian", "TrixiePup64Wayland 2606"))
        self.assertTrue(ctx["boot"]["live"])
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertIn("/etc/rc.d/PUPSTATE: PUPMODE=5", ctx["boot"]["evidence"])
        self.assertTrue(ctx["privileges"]["is_root"])
        self.assertFalse(d.adapter.restrictive)
        validate(ctx, SCHEMA)

    def test_tails_via_ventoy(self):
        # Tails 7.11 (.img) vía Ventoy 1.1.19 (VM, 2026-12-11), sin contraseña de administrador.
        # El cmdline trae boot=live, así que el orden de los adaptadores importa.
        probe = Probe(ROOTS / "tails_ventoy_real", path="", uid=1000, allow_commands=False)
        d = detect(probe, set(), bundle="/tmp/cap/runtime")
        ctx = d.context
        self.assertEqual(ctx["adapter"], "tails")
        self.assertTrue(d.adapter.restrictive)
        self.assertEqual((ctx["os"]["id"], ctx["os"]["version_id"]), ("tails", None))
        self.assertTrue(ctx["boot"]["live"])
        self.assertIsNone(ctx["boot"]["persistence"])  # Persistent Storage propio: no se adivina
        validate(ctx, SCHEMA)

    def test_ventoy_mount_requires_ventoy_device(self):
        ctx = run("kali_live", bundle="/media/kali/Ventoy/MIIA").context
        self.assertEqual(ctx["boot"]["ventoy_mount"], "/media/kali/Ventoy")
        ctx = run("kali_live", bundle="/run/live/medium/MIIA").context  # medio ISO, no la partición de datos
        self.assertIsNone(ctx["boot"]["ventoy_mount"])


class VentoyDeviceMapper(unittest.TestCase):
    """Regresión de la prueba con el USB real vía Ventoy 1.1.17 (VM, 2026-12-08):
    la partición de datos queda tomada por un dm del mismo tamaño, `/dev/mapper/sda1`
    en Arch y `/dev/dm-1` sin enlace en /dev/mapper en Kali."""

    def root(self, mapper_links: bool):
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)

        def put(rel, text=""):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        put("sys/class/block/sda1/size", "243644416\n")
        put("sys/class/block/dm-0/dm/name", "ventoy\n")
        put("sys/class/block/dm-0/size", "11598848\n")
        put("sys/class/block/dm-0/slaves/sda1/.keep")
        put("sys/class/block/dm-1/dm/name", "sda1\n")
        put("sys/class/block/dm-1/size", "243644416\n")
        put("sys/class/block/dm-1/slaves/sda1/.keep")
        (root / "dev/mapper").mkdir(parents=True)
        if mapper_links:
            put("dev/mapper/ventoy/.keep")
        source = "/dev/mapper/sda1" if mapper_links else "/dev/dm-1"
        put("proc/mounts", f"/dev/mapper/ventoy /run/live/medium iso9660 ro 0 0\n"
                           f"{source} /mnt/ventoy exfat rw 0 0\n")

        class LinkProbe(Probe):
            def readlink(self, rel):
                return "../../sda1" if rel == "/dev/disk/by-label/Ventoy" else super().readlink(rel)
        return LinkProbe(root, path="", uid=1000, allow_commands=False)

    def boot(self, probe, bundle="/mnt/ventoy/MIIA"):
        return detect(probe, set(), bundle=bundle).context["boot"]

    def test_arch_mapper_named_after_partition(self):
        boot = self.boot(self.root(mapper_links=True))
        self.assertTrue(boot["ventoy"])
        self.assertEqual(boot["ventoy_mount"], "/mnt/ventoy")

    def test_kali_dm_without_mapper_links(self):
        boot = self.boot(self.root(mapper_links=False))
        self.assertTrue(boot["ventoy"])
        self.assertEqual(boot["ventoy_mount"], "/mnt/ventoy")
        self.assertTrue(any("sin enlace" in e for e in boot["evidence"]))

    def test_iso_mapping_is_not_the_data_partition(self):
        boot = self.boot(self.root(mapper_links=False), bundle="/run/live/medium/MIIA")
        self.assertIsNone(boot["ventoy_mount"])


class FakeBoot(unittest.TestCase):
    """Arma una raíz con el cmdline y los montajes que se le pasen."""

    def ctx(self, cmdline: str, mounts: str = ""):
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "proc").mkdir()
        (root / "etc").mkdir()
        (root / "proc/cmdline").write_text(cmdline + "\n", encoding="utf-8")
        (root / "proc/mounts").write_text(mounts, encoding="utf-8")
        (root / "etc/os-release").write_text('ID=ubuntu\nVERSION_ID="26.10"\n', encoding="utf-8")
        return detect(Probe(root, path="", uid=1000, allow_commands=False), set()).context


class VentoyPersistence(FakeBoot):
    """Ventoy activa la persistencia sin tocar el cmdline: se ve en los montajes (Arch y Kali en VM, 2026-12-13)."""
    ARCH = "BOOT_IMAGE=/arch/boot/x86_64/vmlinuz-linux archisobasedir=arch archisosearchuuid=2026-12-01-16-10-24-00"
    ARCH_MOUNTS = ("{} /run/archiso/cowspace {} rw,relatime 0 0\n"
                   "airootfs / overlay rw,relatime,lowerdir=/run/archiso/airootfs,upperdir=/run/archiso/cowspace/"
                   "persistent_/x86_64/upperdir,workdir=/run/archiso/cowspace/persistent_/x86_64/workdir,uuid=on 0 0\n")
    KALI = "BOOT_IMAGE=/live/vmlinuz boot=live components quiet splash noeject"
    KALI_MOUNTS = ("tmpfs /run tmpfs rw 0 0\ntmpfs /run/live/overlay tmpfs rw,noatime 0 0\n"
                   "/dev/mapper/vtoy_persistent /run/live/persistence/dm-1 ext4 rw,noatime 0 0\n"
                   "overlay / overlay rw,noatime,lowerdir=/run/live/rootfs/filesystem.squashfs/,upperdir={}/rw,"
                   "workdir={}/work 0 0\n")

    def persistence(self, cmdline, mounts):
        boot = self.ctx(cmdline, mounts)["boot"]
        return boot["persistence"], any("capa de escritura de / en ext4" in e for e in boot["evidence"])

    def test_arch(self):
        self.assertEqual(self.persistence(self.ARCH, self.ARCH_MOUNTS.format("/dev/mapper/vtoy_persistent", "ext4")),
                         (True, True))
        self.assertEqual(self.persistence(self.ARCH, self.ARCH_MOUNTS.format("cowspace", "tmpfs")), (False, False))

    def test_kali(self):
        for layer, expected in (("/run/live/persistence/dm-1", True), ("/run/live/overlay", False)):
            self.assertEqual(self.persistence(self.KALI, self.KALI_MOUNTS.format(layer, layer)), (expected, expected))

    def test_hidden_layer_is_not_guessed(self):
        mounts = "/cow / overlay rw,lowerdir=/x,upperdir=/cow/upper,workdir=/cow/work 0 0\n"
        self.assertEqual(self.persistence("BOOT_IMAGE=/casper/vmlinuz ---", mounts), (False, False))


class Casper(FakeBoot):
    """Cómo se reconoce casper sin `boot=casper` (Ubuntu 26.10)."""

    def test_kernel_in_casper_folder_without_mounts(self):
        ctx = self.ctx("BOOT_IMAGE=/casper/vmlinuz --- quiet splash")
        self.assertEqual(ctx["adapter"], "casper")
        self.assertIn("cmdline: BOOT_IMAGE=/casper/vmlinuz", ctx["boot"]["evidence"])

    def test_persistent_still_counts(self):
        ctx = self.ctx("BOOT_IMAGE=/casper/vmlinuz persistent ---", "/dev/loop0 /rofs squashfs ro 0 0\n")
        self.assertEqual(ctx["adapter"], "casper")
        self.assertIs(ctx["boot"]["persistence"], True)

    def test_rofs_must_be_squashfs(self):
        ctx = self.ctx("BOOT_IMAGE=/boot/vmlinuz quiet", "/dev/sda2 /rofs ext4 ro 0 0\n")
        self.assertEqual(ctx["adapter"], "generic")


class Puppy(unittest.TestCase):
    """PUPMODE según el init y rc.shutdown de woof-CE."""

    def ctx(self, pupstate: str | None, os_release: str = 'NAME=Puppy\nID=debian\n'):
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "proc").mkdir()
        (root / "etc/rc.d").mkdir(parents=True)
        (root / "proc/cmdline").write_text("pmedia=cd\n", encoding="utf-8")
        (root / "etc/os-release").write_text(os_release, encoding="utf-8")
        if pupstate is not None:
            (root / "etc/rc.d/PUPSTATE").write_text(pupstate, encoding="utf-8")
        return detect(Probe(root, path="", uid=0, allow_commands=False), set()).context

    def test_save_file_modes_are_persistent(self):
        for mode in ("12", "13", "66", "77"):
            ctx = self.ctx(f"PUPMODE={mode}\nPUPSAVE='sda1,ext4,/pupsave'\n")
            self.assertEqual(ctx["adapter"], "puppy")
            self.assertTrue(ctx["boot"]["live"], mode)
            self.assertIs(ctx["boot"]["persistence"], True, mode)

    def test_full_install_is_not_live(self):
        ctx = self.ctx("PUPMODE=2\n")
        self.assertIs(ctx["boot"]["live"], False)
        self.assertIsNone(ctx["boot"]["persistence"])

    def test_unknown_mode_does_not_guess(self):
        ctx = self.ctx("PUPMODE=6\n")
        self.assertEqual(ctx["adapter"], "puppy")
        self.assertIsNone(ctx["boot"]["live"])
        self.assertIsNone(ctx["boot"]["persistence"])

    def test_os_release_without_pupstate(self):
        ctx = self.ctx(None)
        self.assertEqual(ctx["adapter"], "puppy")
        self.assertIsNone(ctx["boot"]["persistence"])

    def test_debian_without_pupstate_is_not_puppy(self):
        self.assertEqual(self.ctx(None, 'NAME="Debian GNU/Linux"\nID=debian\n')["adapter"], "generic")

    def test_capture_includes_pupstate(self):
        import tempfile
        from miia.core.context_detector import capture_fixture
        with tempfile.TemporaryDirectory() as dest:
            copied = capture_fixture(Probe(ROOTS / "puppy_ventoy_real", path=""), dest)
            self.assertIn("/etc/rc.d/PUPSTATE", copied)
            with open(f"{dest}/etc/rc.d/PUPSTATE", encoding="utf-8") as fh:
                self.assertTrue(fh.read().startswith("PUPMODE=5\n"))


class DracutLive(unittest.TestCase):
    """Persistencia de dmsquash-live según dracut.cmdline(7)."""

    def boot(self, cmdline: str, mounts: str = "", link: str | None = None):
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "proc").mkdir()
        (root / "etc").mkdir()
        (root / "proc/cmdline").write_text(cmdline + "\n", encoding="utf-8")
        (root / "proc/mounts").write_text(mounts, encoding="utf-8")
        (root / "etc/os-release").write_text('ID=fedora\nVERSION_ID="44"\n', encoding="utf-8")

        class LinkProbe(Probe):
            def readlink(self, rel):
                return link if rel == "/run/overlayfs" else super().readlink(rel)
        return detect(LinkProbe(root, path="", uid=1000, allow_commands=False), set()).context

    TMPFS_ROOT = "LiveOS_rootfs / overlay rw,lowerdir=/run/rootfsbase,upperdir=/run/overlayfs,workdir=/run/ovlwork 0 0\n"

    def test_rd_live_image_alone_is_dracut(self):
        ctx = self.boot("BOOT_IMAGE=/vmlinuz rd.live.image quiet", self.TMPFS_ROOT)
        self.assertEqual(ctx["adapter"], "dracut_live")
        self.assertIs(ctx["boot"]["persistence"], False)

    RUN = "tmpfs /run tmpfs rw,nosuid,nodev,mode=755 0 0\n"

    def test_persistent_overlay_is_a_link(self):
        ctx = self.boot("root=live:CDLABEL=F44 rd.live.image rd.overlay=LABEL=Ventoy:/persist",
                        self.RUN + "/dev/sdb1 /run/initramfs/overlayfs exfat rw 0 0\n" + self.TMPFS_ROOT,
                        link="/run/initramfs/overlayfs/persist")
        self.assertIs(ctx["boot"]["persistence"], True)
        self.assertTrue(any("en exfat: capa de escritura persistente" in e for e in ctx["boot"]["evidence"]))

    def test_fedora45_link_into_tmpfs_is_ram(self):
        # Fedora 45 vía Ventoy 1.1.19 (VM, 2026-12-11): enlace también sin rd.overlay, dentro de /run.
        mounts = (self.RUN + self.TMPFS_ROOT +
                  "/dev/ventoy /run/initramfs/live iso9660 ro,relatime 0 0\n")
        ctx = self.boot("root=live:CDLABEL=Fedora-WS-Live-45 rd.live.image rd.live.check", mounts,
                        link="/run/initramfs/overlay/overlayfs")
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertTrue(any("en tmpfs (RAM): sin persistencia" in e for e in ctx["boot"]["evidence"]))

    def test_link_with_unknown_filesystem_is_null(self):
        ctx = self.boot("root=live:CDLABEL=F45 rd.live.image", "", link="/run/initramfs/overlay/overlayfs")
        self.assertIsNone(ctx["boot"]["persistence"])

    def test_requested_but_fell_back_to_ram(self):
        ctx = self.boot("root=live:CDLABEL=F44 rd.overlay=LABEL=nope", self.TMPFS_ROOT)
        self.assertIs(ctx["boot"]["persistence"], False)
        self.assertTrue(any("quedó en /run" in e for e in ctx["boot"]["evidence"]))

    def test_none_and_readonly_are_not_persistent(self):
        self.assertIs(self.boot("root=live:CDLABEL=F44 rd.overlay=none")["boot"]["persistence"], False)
        ro = self.boot("root=live:CDLABEL=F44 rd.live.overlay=LABEL=p rd.live.overlay.readonly=1",
                       link="/run/initramfs/overlayfs")
        self.assertIs(ro["boot"]["persistence"], False)

    def test_unknown_overlay_state_is_null(self):
        # dm-snapshot (sin raíz overlay) y rd.overlay pedido: no se puede confirmar, no se adivina.
        ctx = self.boot("root=live:CDLABEL=F44 rd.overlay=LABEL=p", "/dev/mapper/live-rw / ext4 rw 0 0\n")
        self.assertIsNone(ctx["boot"]["persistence"])


if __name__ == "__main__":
    unittest.main()
