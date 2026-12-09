"""Tabla de casos del motor de políticas (ADR 0004)."""

import unittest

from miia.core.policy_engine import decide
from tests.helpers import default_config, make_context


def manifest(risk="R0", privilege="user", domain="system"):
    return {"risk": risk, "privilege": privilege, "domain": domain}


SUDO = {"sudo": "/usr/bin/sudo"}


class PolicyTable(unittest.TestCase):
    def test_cases(self):
        cfg = default_config()
        cfg_destructive = default_config(allow_destructive=True)
        cfg_strict = default_config(auto_allow_r0=False)
        user = make_context(SUDO)
        root = make_context(SUDO, privileges__is_root=True, privileges__uid=0)
        tails = make_context(SUDO)
        tails["adapter"] = "tails"
        no_sudo = make_context(privileges__sudo_noninteractive=None)

        cases = [
            # (descripción, manifest, contexto, config, origen, veredicto, elevate)
            ("R0 usuario se permite", manifest("R0"), user, cfg, "rules", "allow", False),
            ("R0 con auto_allow_r0=false confirma", manifest("R0"), user, cfg_strict, "rules", "confirm", False),
            ("R1 root desde usuario confirma y eleva", manifest("R1", "root"), user, cfg, "llm", "confirm", True),
            ("R1 siendo root confirma sin elevar", manifest("R1", "root"), root, cfg, "llm", "confirm", False),
            ("ser root no evita confirmar R3", manifest("R3", "root"), root, cfg, "manual", "confirm", False),
            ("R2 confirma", manifest("R2", "user", "networking"), user, cfg, "rules", "confirm", False),
            ("R2 de red en Tails se deniega", manifest("R2", "user", "networking"), tails, cfg, "manual", "deny", False),
            ("R3 de red en Tails se deniega", manifest("R3", "root", "networking"), tails, cfg, "manual", "deny", False),
            ("R4 desde llm siempre se deniega", manifest("R4", "root"), user, cfg_destructive, "llm", "deny", False),
            ("R4 desde reglas se deniega", manifest("R4", "root"), user, cfg_destructive, "rules", "deny", False),
            ("R4 manual sin habilitar se deniega", manifest("R4", "root"), user, cfg, "manual", "deny", False),
            ("R4 manual habilitado pide confirmación fuerte", manifest("R4", "root"), user, cfg_destructive, "manual", "confirm_strong", True),
            ("R4 en Tails se deniega", manifest("R4", "root"), tails, cfg_destructive, "manual", "deny", False),
            ("root requerido sin sudo se deniega", manifest("R1", "root"), no_sudo, cfg, "manual", "deny", False),
            ("origen desconocido se deniega", manifest("R0"), user, cfg, "web", "deny", False),
        ]
        for desc, m, ctx, config, source, verdict, elevate in cases:
            with self.subTest(desc):
                d = decide(m, ctx, config, source)
                self.assertEqual(d.verdict, verdict, d.reason)
                if verdict != "deny":
                    self.assertEqual(d.elevate, elevate)
                self.assertTrue(d.reason)


if __name__ == "__main__":
    unittest.main()
