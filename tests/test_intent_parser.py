import unittest

from miia.ai.intent_parser import RulesBackend, keyword_score, normalize
from miia.core.schema import load_schema, validate
from miia.core.tool_registry import load_registry

SCHEMA = load_schema("intent")

# Frases reales que se esperan del usuario → intención esperada.
PHRASES = {
    "Quiero diagnosticar el almacenamiento.": "storage.health_check",
    "revisá el estado SMART del disco /dev/sda": "storage.health_check",
    "¿Está fallando mi disco?": "storage.health_check",
    "mostrame los discos y las particiones": "storage.overview",
    "me quedé sin espacio libre": "storage.disk_usage",
    "la compu anda lenta": "system.performance",
    "quiero un informe del hardware": "system.hardware_report",
    "¿Qué temperatura tiene el procesador?": "hardware.temperature",
    "no tengo internet": "network.interface_diagnostic",
    "revisar la configuración de DNS": "network.dns_check",
    "¿Cómo está el firewall?": "security.firewall_status",
    "qué puertos abiertos hay": "security.exposed_services",
    "hay servicios fallidos?": "administration.failed_services",
    "check disk health": "storage.health_check",
}


class RulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = RulesBackend(load_registry().intents)

    def test_phrases(self):
        for text, expected in PHRASES.items():
            with self.subTest(text=text):
                intent = self.rules.parse(text)
                validate(intent, SCHEMA)
                self.assertEqual(intent["intent"], expected, self.rules.scores(text))

    def test_typos_are_understood_and_reported(self):
        # «que harwared tiene esta compu»: Martín, 2026-12-12, en su PC (lo resolvió la IA).
        cases = {
            "que harwared tiene esta compu": ("system.hardware_report", {"harwared": "hardware"}),
            "revisa el disko": ("storage.overview", {"disko": "disco"}),
            "no tengo interent": ("network.interface_diagnostic", {"interent": "internet"}),
            "temperatuta del procesador": ("hardware.temperature", {"temperatuta": "temperatura"}),
            "firewal activo": ("security.firewall_status", {"firewal": "firewall"}),
        }
        for text, (intent, fixes) in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.rules.parse(text)["intent"], intent)
                self.assertEqual(self.rules.typos(text), fixes)

    def test_typos_never_change_what_was_already_understood(self):
        for text in PHRASES:
            with self.subTest(text=text):
                self.assertEqual(self.rules.typos(text), {})
        self.assertEqual(self.rules.typos("revisá el disco y el harwared"), {})

    def test_a_misspelled_format_or_delete_is_not_turned_into_a_task(self):
        for text in ("formatae el pendrve", "borrra el almasenamiento", "fromatea las particones"):
            with self.subTest(text=text):
                self.assertEqual(self.rules.parse(text)["intent"], "none")

    def test_plurals_and_short_words_are_not_typos(self):
        for text in ("que es un proceso", "la rde", "que es linus"):
            with self.subTest(text=text):
                self.assertEqual(self.rules.parse(text)["intent"], "none")
                self.assertEqual(self.rules.typos(text), {})

    def test_device_extracted(self):
        intent = self.rules.parse("revisá el estado SMART del disco /dev/nvme0n1")
        self.assertEqual(intent["args"], {"device": "/dev/nvme0n1"})

    def test_nothing_matches(self):
        intent = self.rules.parse("contame un chiste")
        self.assertEqual(intent["intent"], "none")
        validate(intent, SCHEMA)

    def test_tie_asks_for_clarification(self):
        rules = RulesBackend({
            "a.one": {"keywords": ["foo"], "summary": {"es": "uno", "en": "one"}},
            "b.two": {"keywords": ["foo"], "summary": {"es": "dos", "en": "two"}},
        })
        intent = rules.parse("foo")
        self.assertEqual(intent["intent"], "clarify")
        validate(intent, SCHEMA)

    def test_injection_text_is_never_a_command(self):
        intent = self.rules.parse("disco; rm -rf / && reboot")
        self.assertNotIn("rm", intent["intent"])
        validate(intent, SCHEMA)


class NormalizeTests(unittest.TestCase):
    def test_accents_and_case(self):
        self.assertEqual(normalize("Diagnóstico de RED"), ["diagnostico", "de", "red"])

    def test_prefix_keywords(self):
        self.assertEqual(keyword_score("diagnostic* disco*", normalize("diagnosticar los discos")), 2)
        self.assertEqual(keyword_score("salud disco", normalize("salud del sistema")), 0)


if __name__ == "__main__":
    unittest.main()
