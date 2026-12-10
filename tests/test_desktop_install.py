"""system.desktop_install (ADR 0013): elección de paquetes por distro y validación de argumentos.

Corre el script real con --dry-run, que muestra el plan sin cambiar nada. Necesita un bash
que funcione (Linux, o Git Bash en Windows); si no hay, los tests se saltean.
"""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "system" / "desktop_install" / "run.sh"

OS_RELEASE = {
    "arch": "NAME=\"Arch Linux\"\nID=arch\nBUILD_ID=rolling\n",
    "kali": "ID=kali\nID_LIKE=debian\nVERSION_ID=\"2026.3\"\nVERSION_CODENAME=kali-rolling\n",
    "debian": "ID=debian\nVERSION_ID=\"13\"\nVERSION_CODENAME=trixie\n",
    "mint": "ID=linuxmint\nID_LIKE=\"ubuntu debian\"\nVERSION_ID=\"22.3\"\nVERSION_CODENAME=zena\n",
    "fedora": "ID=fedora\nVERSION_ID=44\n",
    "tails": "ID=tails\nID_LIKE=\"debian\"\nVERSION_ID=\"7.11\"\n",
    "alpine": "ID=alpine\nVERSION_ID=3.22\n",
    "evil": "ID=\"$(reboot)\"\n",
}


def usable_bash():
    bash = shutil.which("bash")
    if not bash:
        return None
    try:
        out = subprocess.run([bash, "-c", "echo ok"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bash if out.stdout.strip() == "ok" else None


BASH = usable_bash()


@unittest.skipUnless(BASH, "no hay un bash que funcione")
class DesktopInstallPlan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def run_tool(self, distro, *args):
        osr = self.dir / distro
        osr.write_text(OS_RELEASE[distro], encoding="utf-8", newline="\n")
        proc = subprocess.run([BASH, SCRIPT.as_posix(), "--", *args, "--dry-run", "--os-release", osr.as_posix()],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        return proc.returncode, proc.stdout, proc.stderr

    def plan(self, distro, desktop, *extra):
        code, out, err = self.run_tool(distro, "--desktop", desktop, *extra)
        self.assertEqual(code, 0, err)
        fields = {}
        for line in out.splitlines():
            if line.startswith("  ") and ": " in line:
                k, v = line.strip().split(": ", 1)
                fields[k] = v
        return fields

    def test_packages_per_family(self):
        cases = {
            ("arch", "xfce"): ("pacman", "xfce4 xfce4-goodies lightdm lightdm-gtk-greeter xorg-server xorg-xinit"),
            ("arch", "gnome"): ("pacman", "gnome"),
            ("kali", "kde"): ("apt-get", "kali-desktop-kde"),
            ("kali", "lxqt"): ("apt-get", "task-lxqt-desktop"),
            ("debian", "mate"): ("apt-get", "task-mate-desktop"),
            ("mint", "lxqt"): ("apt-get", "lubuntu-desktop"),
            ("mint", "gnome"): ("apt-get", "ubuntu-desktop"),
            ("fedora", "xfce"): ("dnf", "@xfce-desktop-environment"),
        }
        for (distro, desktop), (pm, pkgs) in cases.items():
            with self.subTest(distro=distro, desktop=desktop):
                fields = self.plan(distro, desktop)
                self.assertIn(f"gestor {pm}", fields["sistema"])
                self.assertEqual(fields["paquetes"], pkgs)
                self.assertEqual(fields["origen"], "internet")   # fuera del bundle no hay paquetes en el USB

    def test_disk_target(self):
        fields = self.plan("fedora", "kde", "--target", "disco", "--root", "/mnt/sistema")
        self.assertEqual(fields["destino"], "disco (/mnt/sistema)")

    def test_invalid_arguments(self):
        cases = [
            (("arch", "--desktop", "cinnamon"), 2),
            (("arch", "--desktop", "xfce", "--target", "disco"), 2),          # falta --root
            (("arch", "--desktop", "xfce", "--target", "disco", "--root", "/"), 2),
            (("arch", "--desktop", "xfce", "--root", "/mnt/x"), 2),            # --root sin disco
            (("arch", "--desktop", "xfce", "--action", "descargar", "--source", "usb"), 2),
            (("arch", "--desktop", "xfce", "--source", "usb"), 5),             # no hay paquetes en el USB
            (("alpine", "--desktop", "xfce"), 5),
            (("tails", "--desktop", "xfce"), 0),   # Tails lo frena el manifiesto (supported_environments)
            (("evil", "--desktop", "xfce"), 5),    # os-release se lee como texto y se valida
        ]
        for (distro, *args), code in cases:
            with self.subTest(args=args, distro=distro):
                self.assertEqual(self.run_tool(distro, *args)[0], code)

    def test_os_release_override_needs_dry_run(self):
        osr = self.dir / "arch"
        osr.write_text(OS_RELEASE["arch"], encoding="utf-8")
        proc = subprocess.run([BASH, SCRIPT.as_posix(), "--", "--desktop", "xfce", "--os-release", osr.as_posix()],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2)


class DesktopInstallManifest(unittest.TestCase):
    def test_not_offered_in_tails(self):
        from miia.core.tool_registry import load_registry
        from tests.helpers import make_context
        reg = load_registry()
        ctx = make_context(all_binaries=True)
        ctx["adapter"] = "tails"
        self.assertEqual(reg.availability(reg.tools["system.desktop_install"], ctx).status, "unsupported")


if __name__ == "__main__":
    unittest.main()
