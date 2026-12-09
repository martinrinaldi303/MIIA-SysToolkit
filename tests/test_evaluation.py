import json
import unittest

from miia.ai import evaluation
from miia.ai import llm_backend as lb
from miia.ai.intent_parser import RulesBackend
from miia.core.paths import RUNTIME_ROOT
from miia.core.tool_registry import load_registry
from tests.helpers import make_context
from tests.test_llm import FakeServer


class EvalSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry()
        cls.cases = evaluation.load_cases(RUNTIME_ROOT / "eval" / "intents.eval.json")

    def test_cases_reference_real_intents_and_declared_params(self):
        for case in self.cases:
            with self.subTest(case["text"]):
                self.assertIn(case["lang"], ("es", "en"))
                if case["intent"] == "none":
                    continue
                self.assertIn(case["intent"], self.registry.intents)
                params = lb.intent_params(self.registry, self.registry.intents[case["intent"]])
                for name in case.get("args", {}):
                    self.assertIn(name, params)

    def test_every_intent_has_spanish_and_english_cases(self):
        for intent_id in self.registry.intents:
            langs = {c["lang"] for c in self.cases if c["intent"] == intent_id}
            self.assertEqual(langs, {"es", "en"}, intent_id)

    def test_rules_baseline_does_not_regress(self):
        # Línea de base medida el 2026-12-08: 29/32. Si baja, algo se rompió en reglas o catálogo.
        report = evaluation.evaluate(RulesBackend(self.registry.intents).parse, self.cases)
        self.assertGreaterEqual(sum(o.ok and o.args_ok for o in report.scored), 29, "\n".join(report.lines()))

    def test_llm_errors_and_unavailable_intents_are_reported_not_hidden(self):
        server = FakeServer(json.dumps({"intent": "storage.overview", "args": {}}))
        llm = lb.LlmBackend(server, self.registry, make_context(all_binaries=True))
        cases = [{"text": "discos", "intent": "storage.overview"},
                 {"text": "chiste", "intent": "none"},
                 {"text": "red", "intent": "network.dns_check"}]
        report = evaluation.evaluate(lambda t: llm.parse(t, []), cases,
                                     available={"storage.overview"}, errors=(lb.LlmError,))
        self.assertEqual([o.ok for o in report.outcomes], [True, False, False])
        self.assertTrue(report.outcomes[2].skipped)
        self.assertEqual(len(report.unsafe), 1)  # inventó una tarea ante 'none'
        broken = lb.LlmBackend(FakeServer("no json"), self.registry, make_context(all_binaries=True))
        report = evaluation.evaluate(lambda t: broken.parse(t, []), cases[:1], errors=(lb.LlmError,))
        self.assertEqual(report.outcomes[0].got, "error")
        self.assertIn("0/1", report.lines()[-1])


if __name__ == "__main__":
    unittest.main()
