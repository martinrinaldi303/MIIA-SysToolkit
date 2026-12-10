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
