"""Chequeos estáticos de los scripts Bash (no requieren Linux).

La ejecución real de cada herramienta se valida en las ISO (Fase 2, criterio de salida).
"""

import re
import shutil
import subprocess
import unittest

from miia.core.paths import TOOLS_DIR
from miia.core.tool_registry import load_registry

LIB_LINE = '. "$(dirname "$0")/../../_lib/common.sh"'
FORBIDDEN = [
    (re.compile(r"(^|[\s;|&(])eval\s"), "eval"),
    (re.compile(r"(^|[\s;|&(])source\s+\$"), "source de ruta variable"),
    (re.compile(r"\bdd\s+"), "dd"),
    (re.compile(r"\b(mkfs|wipefs|fdisk|sfdisk|parted\s+\S+\s+(mklabel|rm|mkpart))\b"), "comando destructivo de disco"),
    (re.compile(r"\brm\s+-[a-zA-Z]*r"), "rm recursivo"),
    (re.compile(r"\bsmartctl\b.*\s-t\s"), "autotest SMART (escribe en el disco)"),
    (re.compile(r"\bbadblocks\b[^\n]*\s-[a-zA-Z]*[wn]\b"), "badblocks con escritura (-w o -n)"),
]


class ToolScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry()
        cls.scripts = [t.script for t in cls.registry.tools.values() if t.manifest["entrypoint"]["interpreter"] == "bash"]

    def test_scripts_load_common_lib(self):
        for script in self.scripts:
            with self.subTest(script=script.parent.name):
                lines = script.read_text(encoding="utf-8").splitlines()
                self.assertEqual(lines[0], "#!/usr/bin/env bash")
                self.assertEqual(lines[1], LIB_LINE)

    def test_no_forbidden_constructs(self):
        for script in self.scripts + [TOOLS_DIR / "_lib" / "common.sh"]:
            code = "\n".join(l for l in script.read_text(encoding="utf-8").splitlines()
                             if not l.lstrip().startswith("#"))
            for pattern, label in FORBIDDEN:
                with self.subTest(script=str(script.relative_to(TOOLS_DIR)), rule=label):
                    self.assertIsNone(pattern.search(code))

    def test_mount_tools_stay_safe(self):
        # Desmontar nunca fuerza (-f) ni deja diferido (-l): si está en uso, se avisa.
        unmount = "\n".join(line for line in (TOOLS_DIR / "storage" / "unmount" / "run.sh")
                            .read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#"))
        self.assertIsNone(re.search(r"\bumount\b[^\n]*\s-[a-zA-Z]*[lf]\b", unmount))
        # Montar en lectura: ro, noexec y sin reproducir el journal.
        mount = (TOOLS_DIR / "storage" / "mount" / "run.sh").read_text(encoding="utf-8")
        for option in ('opts="ro,noexec,$opts"', "noload", "norecovery", "nosuid,nodev"):
            self.assertIn(option, mount)

    def test_desktop_download_reaches_the_drive(self):
        # 2026-12-10, Arch: los paquetes iban a la copia en RAM y pacman 7 (DownloadUser=alpm)
        # no podía escribir en la carpeta temporal de root.
        text = (TOOLS_DIR / "system" / "desktop_install" / "run.sh").read_text(encoding="utf-8")
        self.assertIn('if [ -f "$miia_dir/unidad" ]; then', text)
        self.assertIn('chmod 755 "$stage"', text)

    def read(self, rel: str) -> str:
        return (TOOLS_DIR / rel).read_text(encoding="utf-8")

    def test_busy_filesystems_are_never_checked_or_repaired(self):
        # Revisión del 2026-12-10: la partición de la unidad Ventoy no figura montada (lo
        # montado es /dev/mapper/sda1) y la revisión y la reparación la tomaban como libre.
        common = self.read("_lib/common.sh")
        self.assertIn("holders/", common)
        self.assertIn('findmnt -rn -S "$majmin"', common)   # por número: ve lo de device-mapper
        for tool in ("storage/fs_check/run.sh", "storage/fs_repair/run.sh"):
            self.assertIn('if why="$(miia_device_busy "$device")"; then', self.read(tool), tool)
        self.assertIn('miia_mounts_of "$device"', self.read("forensics/disk_hash/run.sh"))

    def test_known_false_positives_stay_fixed(self):
        wifi = self.read("networking/wifi_diagnostic/run.sh")
        self.assertIn("systemd\\[[0-9]+\\]", wifi)          # SysFail de systemd en dmesg
        self.assertIn("rtl_nic/", wifi)                      # firmware de la placa por cable
        self.assertNotIn("grep -iE 'firmware|", wifi)        # cualquier firmware (video, Bluetooth)
        health = self.read("system/health_check/run.sh")
        self.assertNotIn("mce:", health)                     # "mce: CPU0: Thermal monitoring enabled"
        self.assertIn("(sr|fd|loop)", health)                # lectora, disquetera y loop
        self.assertIn("corrected error", health)             # errores de hardware corregidos
        self.assertIn("(( rc & 32 )) && notes+=", health)    # bajo el umbral alguna vez: AVISO
        self.assertIn("(( rc & 64 )) && notes+=", health)    # errores viejos en el registro: AVISO
        windows = self.read("forensics/windows_triage/run.sh")
        self.assertIn('[ "$sig" = HIBR ]', windows)          # hiberfil.sys existe casi siempre
        code = "\n".join(l for l in windows.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("pagefile.sys", code)                # existe siempre: no dice nada
        fs_check = self.read("storage/fs_check/run.sh")
        self.assertIn("NO CONCLUYENTE", fs_check)            # journal sin aplicar
        self.assertIn("skipping journal recovery", fs_check)
        linux = self.read("forensics/linux_triage/run.sh")
        self.assertIn('-path "$root/bin"', linux)             # su y mount de Debian 10
        self.assertIn('f="$root$link"', linux)               # os-release del disco, no del live
        grub = self.read("recovery/grub_repair/run.sh")
        self.assertIn('$2 == "/boot"', grub)                 # /boot en otra partición

    def test_portable_program_tools_keep_their_safeguards(self):
        # ADR 0023, herramientas del 2026-12-10.
        for tool in ("recovery/rescue_image/run.sh", "forensics/ewf_image/run.sh"):
            text = self.read(tool)
            self.assertIn('if why="$(miia_device_busy "$device")"; then', text, tool)
            self.assertIn('miia_require_other_disk "$device" "$dest"', text, tool)
        rescue = self.read("recovery/rescue_image/run.sh")
        self.assertIn('[ "$(cat -- "$origin")" = "$identity" ]', rescue)    # continuar solo el mismo disco
        self.assertIn("while IFS=$' \\t' read -r pos sz st _", rescue)      # common.sh deja IFS sin espacio
        self.assertIn("[[ \"$sz\" =~ ^0x[0-9A-Fa-f]{1,16}$ ]]", rescue)   # el mapa no se evalúa sin validar
        capture = self.read("networking/packet_capture/run.sh")
        self.assertIn("tcpdump -n -q -t -Z nobody -r -", capture)         # el resumen no parsea como root
        self.assertIn("[ ! -e \"$file\" ]", capture)
        binwalk = "\n".join(l for l in self.read("forensics/firmware_scan/run.sh").splitlines()
                            if not l.lstrip().startswith("#"))
        self.assertIsNone(re.search(r"binwalk\b[^\n]*\s(-e|--extract|-M|--matryoshka)\b", binwalk))
        gdb = self.read("forensics/core_backtrace/run.sh")
        for flag in ("-nx -nh -batch", "set auto-load off", "set debuginfod enabled off"):
            self.assertIn(flag, gdb)
        self.assertIn("rizin -N -q", self.read("forensics/binary_info/run.sh"))
        yara = self.read("security/yara_scan/run.sh")
        self.assertIn("yara -r -N -w", yara)
        self.assertIn("*:*)", yara)                                       # "a:b.yar" sería un espacio de nombres
        self.assertIn("--offline", self.read("forensics/memory_info/run.sh"))
        for tid in ("forensics.binary_info", "forensics.firmware_scan", "forensics.memory_info",
                    "forensics.core_backtrace", "security.yara_scan", "forensics.ewf_verify"):
            self.assertEqual(self.registry.tools[tid].manifest["privilege"], "user", tid)

    def test_busybox_systems_are_handled(self):
        # Puppy (VM, 2026-12-10): ip de BusyBox sin -j/-br, y sin ss.
        self.assertIn("ip -j link show >/dev/null", self.read("networking/interface_diagnostic/run.sh"))
        self.assertIn('ip -4 addr show dev "$iface"', self.read("networking/ip_config/run.sh"))
        self.assertIn("netstat -tuln", self.read("security/listening_ports/run.sh"))
        self.assertEqual(self.registry.tools["security.listening_ports"].manifest["dependencies"]["binaries"], [])

    def test_the_volatility_tool_carries_both_licenses(self):
        # ADR 0028: el aviso viaja en el runtime, junto a la herramienta.
        text = self.read("forensics/memory_info/LICENCIA.txt")
        self.assertIn("GNU General Public License versión 3", text)
        self.assertIn("Volatility Software License\nVersion 1.0", text)
        self.assertIn("LICENCIA.txt", self.read("forensics/memory_info/run.sh"))

    def test_lf_line_endings(self):
        for script in self.scripts + [TOOLS_DIR / "_lib" / "common.sh"]:
            with self.subTest(script=str(script.relative_to(TOOLS_DIR))):
                self.assertNotIn(b"\r\n", script.read_bytes())

    def test_root_tools_check_privileges(self):
        for tool in self.registry.tools.values():
            if tool.manifest["privilege"] == "root":
                with self.subTest(tool=tool.id):
                    self.assertIn("miia_require_root", tool.script.read_text(encoding="utf-8"))

    def test_python_tools_are_safe(self):
        py = [t.script for t in self.registry.tools.values() if t.manifest["entrypoint"]["interpreter"] == "python3"]
        self.assertTrue(py)
        forbidden = [r"shell\s*=\s*True", r"\beval\(", r"\bexec\(", r"os\.system", r"os\.popen",
                     r"\bsubprocess\b", r"shutil\.rmtree", r"os\.remove", r"os\.unlink", r"O_TRUNC"]
        for script in py:
            code = script.read_text(encoding="utf-8")
            compile(code, str(script), "exec")
            for pat in forbidden:
                with self.subTest(script=script.parent.name, rule=pat):
                    self.assertIsNone(re.search(pat, code))
            with self.subTest(script=script.parent.name, rule="O_EXCL"):
                self.assertIn("O_EXCL", code)  # nunca sobreescribe

    @unittest.skipUnless(shutil.which("bash"), "bash no disponible")
    def test_bash_syntax(self):
        for script in self.scripts + [TOOLS_DIR / "_lib" / "common.sh"]:
            with self.subTest(script=str(script.relative_to(TOOLS_DIR))):
                proc = subprocess.run([shutil.which("bash"), "-n", str(script)], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)

    @unittest.skipUnless(shutil.which("bash"), "bash no disponible")
    def test_tools_reject_unexpected_arguments(self):
        for tool in self.registry.tools.values():
            if tool.parameters:
                continue
            with self.subTest(tool=tool.id):
                proc = subprocess.run([shutil.which("bash"), str(tool.script), "--", "--evil"],
                                      capture_output=True, text=True, timeout=20)
                self.assertEqual(proc.returncode, 2, proc.stderr)


if __name__ == "__main__":
    unittest.main()
