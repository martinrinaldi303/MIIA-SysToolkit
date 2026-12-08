"""Los contratos de schemas/ aceptan los ejemplos válidos y rechazan los inválidos.

Convención de fixtures: tests/fixtures/contracts/{valid,invalid}/<schema>__<caso>.json
"""

import json
import unittest
from pathlib import Path

from miia.core.schema import SCHEMA_DIR, SchemaError, ValidationError, load_schema, validate

FIXTURES = Path(__file__).parent / "fixtures" / "contracts"


def _cases(kind: str):
    for path in sorted((FIXTURES / kind).glob("*.json")):
        schema_name = path.stem.split("__", 1)[0]
        yield path, schema_name, json.loads(path.read_text(encoding="utf-8"))


class SchemasAreWellFormed(unittest.TestCase):
    def test_every_schema_is_supported_by_validator(self):
        # Validar algo trivial recorre el schema raíz; las palabras clave no soportadas
        # dentro de subschemas se detectan con los fixtures válidos.
        names = [p.name.removesuffix(".schema.json") for p in SCHEMA_DIR.glob("*.schema.json")]
        self.assertGreaterEqual(len(names), 7)
        for name in names:
            schema = load_schema(name)
            with self.subTest(schema=name):
                with self.assertRaises(ValidationError):
                    validate(None, schema)

    def test_every_schema_has_valid_and_invalid_fixture(self):
        names = {p.name.removesuffix(".schema.json") for p in SCHEMA_DIR.glob("*.schema.json")}
        for kind in ("valid", "invalid"):
            covered = {name for _, name, _ in _cases(kind)}
            self.assertEqual(names, covered, f"falta un fixture {kind}")


class ContractFixtures(unittest.TestCase):
    def test_valid_fixtures_pass(self):
        for path, name, data in _cases("valid"):
            with self.subTest(fixture=path.name):
                validate(data, load_schema(name))

    def test_invalid_fixtures_fail(self):
        for path, name, data in _cases("invalid"):
            with self.subTest(fixture=path.name):
                with self.assertRaises(ValidationError):
                    validate(data, load_schema(name))


class ValidatorBehaviour(unittest.TestCase):
    def test_bool_is_not_integer(self):
        with self.assertRaises(ValidationError):
            validate(True, {"type": "integer"})

    def test_unknown_keyword_is_rejected(self):
        with self.assertRaises(SchemaError):
            validate("x", {"type": "string", "format": "email"})

    def test_all_errors_are_reported(self):
        with self.assertRaises(ValidationError) as ctx:
            validate({}, {"type": "object", "required": ["a", "b"]})
        self.assertEqual(len(ctx.exception.errors), 2)

    def test_schema_name_cannot_traverse(self):
        with self.assertRaises(ValueError):
            load_schema("../secrets")


if __name__ == "__main__":
    unittest.main()
