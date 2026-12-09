import json
import tempfile
import unittest
from pathlib import Path

from miia.core.reporting import ReportError, build_report, render_markdown, write_report
from miia.core.schema import load_schema, validate
from miia.core.textsafe import markdown_fence, redact, sanitize_text
from tests.helpers import make_context

RESULT = {
    "plan_id": "0a1b2c3d4e5f", "step": 1, "tool_id": "network.interface_diagnostic", "status": "ok",
    "exit_code": 0, "started_at": "2026-12-07T23:40:00Z", "duration_ms": 5, "argv": ["bash", "run.sh", "--"],
    "elevated": False, "stdout": "link/ether aa:bb:cc:dd:ee:ff\n\x1b[2J\x1b[31mFALSO\x1b[0m\n~~~\n# título inyectado",
    "stderr": "", "truncated": False, "stdout_sha256": "0" * 64,
    "parsed": {"address": "aa:bb:cc:dd:ee:ff", "serial_number": "WD-123456"},
}


def entries():
    return [{"request": "no tengo internet", "intent": {"intent": "network.interface_diagnostic", "args": {}, "source": "rules"},
             "plan": {"plan_id": "0a1b2c3d4e5f", "intent": "network.interface_diagnostic", "steps": [], "unavailable": []},
             "results": [dict(RESULT)]}]


class ReportTests(unittest.TestCase):
    def test_report_matches_schemas(self):
        report = build_report("abcdef012345", "unknown-host", make_context(), entries(), redacted=True)
        validate(report, load_schema("report"))
        validate(report["environment"], load_schema("environment"))
        for res in report["entries"][0]["results"]:
            validate(res, load_schema("execution-result"))

    def test_redaction(self):
        report = build_report("abcdef012345", "unknown-host", make_context(), entries(), redacted=True)
        res = report["entries"][0]["results"][0]
        self.assertNotIn("aa:bb:cc:dd:ee:ff", json.dumps(report))
        self.assertEqual(res["parsed"]["serial_number"], "[redactado]")

    def test_no_redaction_when_disabled(self):
        report = build_report("abcdef012345", "unknown-host", make_context(), entries(), redacted=False)
        self.assertIn("aa:bb:cc:dd:ee:ff", json.dumps(report))

    def test_markdown_neutralizes_untrusted_output(self):
        md = render_markdown(build_report("abcdef012345", "unknown-host", make_context(), entries(), redacted=True))
        self.assertNotIn("\x1b", md)
        self.assertIn("~~~~\n", md)  # cerca más larga que la '~~~' del contenido
        self.assertNotIn("\n# título inyectado", md.split("~~~~")[0])

    def test_write_never_overwrites_and_respects_exclusions(self):
        report = build_report("abcdef012345", "unknown-host", make_context(), entries(), redacted=True)
        with tempfile.TemporaryDirectory() as d:
            json_path, md_path = write_report(report, Path(d), ())
            self.assertTrue(json_path.is_file() and md_path.is_file())
            validate(json.loads(json_path.read_text(encoding="utf-8")), load_schema("report"))
            with self.assertRaises(ReportError):
                write_report(report, Path(d) / "SECRETO", ("*/secreto/*",))


class TextSafeTests(unittest.TestCase):
    def test_sanitize(self):
        self.assertEqual(sanitize_text("a\x1b[1;31mb\x1b[0m\r\nc\x07\x00"), "ab\nc")
        self.assertEqual(sanitize_text("osc\x1b]0;titulo\x07fin"), "oscfin")

    def test_fence_grows(self):
        self.assertTrue(markdown_fence("x ~~~~~ y").startswith("~~~~~~\n"))

    def test_redact_nested(self):
        self.assertEqual(redact({"a": [{"wwn": {"x": 1}}]}), {"a": [{"wwn": "[redactado]"}]})


if __name__ == "__main__":
    unittest.main()
