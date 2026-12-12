"""Ejecutor con herramientas falsas en Python (corren en Windows y Linux)."""

import json
import tempfile
import time
import unittest
from pathlib import Path

from miia.core.executor import Interpreters, _popen_kwargs, _status, build_argv, execute
from miia.core.schema import load_schema, validate
from tests.helpers import PYTHON, python_tool

SCHEMA = load_schema("execution-result")
INTERP = Interpreters(bash=None, python=PYTHON, sudo="/usr/bin/sudo")


class ExecutorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def run_tool(self, tool, values=None, elevate=False):
        res = execute(tool, values or {}, plan_id="0a1b2c3d4e5f", step=1, elevate=elevate,
                      interpreters=INTERP, default_max_bytes=262144)
        validate(res, SCHEMA)
        return res

    def test_json_output_parsed(self):
        tool = python_tool(self.base / "j", "t.json", 'import json; print(json.dumps({"ok": 1}))', fmt="json")
        res = self.run_tool(tool)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["parsed"], {"ok": 1})

    def test_invalid_json_is_not_parsed(self):
        tool = python_tool(self.base / "j", "t.badjson", 'print("{no json")', fmt="json")
        res = self.run_tool(tool)
        self.assertNotIn("parsed", res)
        self.assertIn("JSON", res["stderr"])

    def test_exit_codes_map_to_status(self):
        expected = {0: "ok", 1: "error", 2: "invalid_args", 3: "missing_dependency",
                    4: "insufficient_privilege", 5: "unsupported", 42: "error"}
        for code, status in expected.items():
            tool = python_tool(self.base / f"c{code}", "t.code", f"import sys; sys.exit({code})")
            with self.subTest(code=code):
                self.assertEqual(self.run_tool(tool)["status"], status)

    def test_args_arrive_as_separate_argv_items(self):
        tool = python_tool(self.base / "a", "t.args", "import sys, json; print(json.dumps(sys.argv[1:]))",
                           parameters=[{"name": "x", "type": "string", "required": True, "pattern": ".*"}],
                           argv=["--x", "{x}"], fmt="json")
        res = self.run_tool(tool, {"x": "a b; $(reboot) `id`"})
        self.assertEqual(res["parsed"], ["--", "--x", "a b; $(reboot) `id`"])

    def test_output_is_bounded_and_hashed_completely(self):
        tool = python_tool(self.base / "big", "t.big", "import sys; sys.stdout.write('x' * 500000)", max_bytes=1024)
        res = self.run_tool(tool)
        self.assertTrue(res["truncated"])
        self.assertEqual(len(res["stdout"]), 1024)
        import hashlib
        self.assertEqual(res["stdout_sha256"], hashlib.sha256(b"x" * 500000).hexdigest())

    def test_timeout_kills_process(self):
        tool = python_tool(self.base / "slow", "t.slow", "import time; time.sleep(30)", timeout=1)
        t0 = time.monotonic()
        res = self.run_tool(tool)
        self.assertEqual(res["status"], "timeout")
        self.assertIsNone(res["exit_code"])
        self.assertLess(time.monotonic() - t0, 15)

    def test_environment_is_minimal(self):
        import os
        os.environ["MIIA_TEST_SECRET"] = "no-debe-filtrarse"
        self.addCleanup(os.environ.pop, "MIIA_TEST_SECRET")
        tool = python_tool(self.base / "env", "t.env", "import os, json; print(json.dumps(sorted(os.environ)))", fmt="json")
        env = self.run_tool(tool)["parsed"]
        self.assertNotIn("MIIA_TEST_SECRET", env)
        self.assertIn("LC_ALL", env)

    def test_stdin_is_closed(self):
        tool = python_tool(self.base / "in", "t.stdin", "import sys; print(repr(sys.stdin.read()))")
        self.assertEqual(self.run_tool(tool)["stdout"].strip(), "''")

    def test_missing_bash_interpreter(self):
        tool = python_tool(self.base / "b", "t.bash", "")
        tool.manifest["entrypoint"]["interpreter"] = "bash"
        res = self.run_tool(tool)
        self.assertEqual(res["status"], "missing_dependency")


class SudoLaunchTests(unittest.TestCase):
    """Fedora 45 live (VM, 2026-12-11): sudo autoriza por terminal; con sesión nueva no la ve."""

    def test_elevated_tools_keep_the_terminal_session(self):
        self.assertEqual(_popen_kwargs(True, posix=True), {"process_group": 0})
        self.assertEqual(_popen_kwargs(False, posix=True), {"start_new_session": True})
        self.assertEqual(_popen_kwargs(True, posix=False), {})

    def test_sudo_without_authorization_is_insufficient_privilege(self):
        err = b"sudo: a password is required\n"
        self.assertEqual(_status(1, err, elevate=True), "insufficient_privilege")
        self.assertEqual(_status(1, err, elevate=False), "error")       # sin elevar no fue sudo
        self.assertEqual(_status(1, b"otra cosa", elevate=True), "error")
        self.assertEqual(_status(0, err, elevate=True), "ok")
        self.assertEqual(_status(4, b"", elevate=True), "insufficient_privilege")


class ArgvTests(unittest.TestCase):
    def test_elevation_uses_sudo_noninteractive(self):
        with tempfile.TemporaryDirectory() as d:
            tool = python_tool(Path(d), "t.root", "", privilege="root")
            argv = build_argv(tool, {}, INTERP, elevate=True)
            self.assertEqual(argv[:3], ["/usr/bin/sudo", "-n", "--"])
            self.assertEqual(argv[3:5], [PYTHON, "-I"])
            self.assertNotIn("-S", argv)  # nunca leer contraseña por stdin

    def test_no_elevation_without_sudo(self):
        with tempfile.TemporaryDirectory() as d:
            tool = python_tool(Path(d), "t.root", "", privilege="root")
            with self.assertRaises(FileNotFoundError):
                build_argv(tool, {}, Interpreters(bash=None, python=PYTHON, sudo=None), elevate=True)


class LocaleTests(unittest.TestCase):
    """Puppy no trae C.UTF-8 y bash avisaba en cada herramienta (VM, 2026-12-10)."""

    def detect(self, fails: bool) -> tuple[str, list]:
        import locale
        from types import SimpleNamespace
        from unittest import mock
        from miia.core import executor
        calls = []

        def fake(category, value=None):
            calls.append(value)
            if value == "C.UTF-8" and fails:
                raise locale.Error("unsupported locale setting")
            return "C"
        with mock.patch.object(executor, "os", SimpleNamespace(name="posix")):
            return executor.detect_locale(fake), calls

    def test_uses_c_utf8_when_available(self):
        self.assertEqual(self.detect(fails=False)[0], "C.UTF-8")

    def test_falls_back_to_c_and_restores_the_previous_locale(self):
        result, calls = self.detect(fails=True)
        self.assertEqual(result, "C")
        self.assertEqual(calls, [None, "C.UTF-8", "C"])


if __name__ == "__main__":
    unittest.main()
