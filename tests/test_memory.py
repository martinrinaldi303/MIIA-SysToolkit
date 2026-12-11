"""Memoria persistente (Fase 3): experiencias observadas, feedback, conocimiento,
recuperación entre sesiones y distros, y los comandos /memoria de la TUI."""

import tempfile
import unittest
from pathlib import Path

from miia.core.tool_registry import Availability
from miia.database import database_manager as dbm
from miia.interface.tui import App, Terminal, TerminalUI
from miia.memory import retrieval_engine as re_
from miia.memory.experience_collector import Step, collect
from miia.memory.feedback_manager import FeedbackError
from miia.memory.knowledge_manager import KnowledgeError
from miia.memory.memory_manager import MemoryManager
from tests.helpers import make_context, python_tool
from tests.test_database import _result
from tests.test_session_tui import ScriptedUI, build_session

EXCLUDED = ("*/secreto", "*/secreto/*", "*.key")


def arch_context():
    ctx = make_context()
    ctx["adapter"], ctx["os"]["id"], ctx["os"]["name"] = "archiso", "arch", "Arch Linux"
    return ctx


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.tool = python_tool(self.base / "t", "demo.smart", "print(1)", fmt="json")
        self.tool.manifest["output"]["summary"] = ["smart_status.passed", "serial_number"]
        self.store = dbm.open_temporary("test")
        self.addCleanup(self.store.close)
        self.mem = MemoryManager(self.store, EXCLUDED)

    def session(self, sid, ctx=None, host="host-a"):
        self.store.begin_session(sid, ctx or make_context(), host, "0.test", [(self.tool, Availability("available"))])

    def experience(self, sid, request="el disco hace ruido y anda lento", intent="storage.health_check",
                   status="ok", passed=False):
        self._n = getattr(self, "_n", 0) + 1
        res = _result(status=status, plan_id=f"plan-{sid}-{self._n}")
        res["parsed"] = {"smart_status": {"passed": passed}, "serial_number": "S3RIAL-123"}
        eid = self.store.record_execution(sid, {"intent": intent, "source": "rules"}, request, self.tool, res)
        return collect(self.store, sid, {"intent": intent}, request, "Estado SMART", [Step(self.tool, res, eid)])


class Collector(Base):
    def test_observed_experience_has_evidence_and_no_serials(self):
        self.session("sess0001")
        did = self.experience("sess0001")
        exp, evidence = self.mem.experience(did)
        self.assertEqual(exp.review, "unreviewed")
        self.assertIn("demo.smart: ok", exp.summary)
        self.assertIn("smart_status.passed=no", exp.summary)
        self.assertNotIn("S3RIAL", exp.summary)
        self.assertEqual([e["tool_id"] for e in evidence], ["demo.smart"])
        kind, source = self.store.conn.execute("SELECT kind, source FROM diagnostics").fetchone()
        self.assertEqual((kind, source), ("observed", "tool"))

    def test_nothing_is_recorded_when_no_step_ran(self):
        self.session("sess0001")
        self.assertIsNone(self.experience("sess0001", status="cancelled"))
        self.assertEqual(self.store.counts()["diagnostics"], 0)


class Feedback(Base):
    def setUp(self):
        super().setUp()
        self.session("sess0001")
        self.did = self.experience("sess0001")

    def test_review_needs_existing_target_and_text_for_corrections(self):
        with self.assertRaises(FeedbackError):
            self.mem.review("sess0001", 999, "confirmed")
        with self.assertRaises(FeedbackError):
            self.mem.review("sess0001", self.did, "correction", "  ")
        self.mem.review("sess0001", self.did, "correction", "era el cable SATA")
        exp, _ = self.mem.experience(self.did)
        self.assertEqual((exp.review, exp.correction), ("corrected", "era el cable SATA"))

    def test_worked_verifies_and_consolidates_and_a_later_failure_unvalidates(self):
        sid = self.mem.add_solution(self.did, "cambiar el cable SATA", executed=True)
        state = self.store.conn.execute("SELECT state FROM solutions WHERE id = ?", (sid,)).fetchone()[0]
        self.assertEqual(state, "executed")
        kid = self.mem.report_solution("sess0001", sid, True)
        item = self.mem.knowledge_item(kid)
        self.assertEqual(item["trust"], "validated")
        self.assertIn("cambiar el cable SATA", item["body"])
        self.assertIn("Kali", item["body"])

        self.assertIsNone(self.mem.report_solution("sess0001", sid, False, "volvió a fallar"))
        self.assertEqual(self.mem.knowledge_item(kid)["trust"], "unvalidated")
        self.assertEqual(self.mem.report_solution("sess0001", sid, True), kid)
        self.assertEqual(self.mem.knowledge_item(kid)["trust"], "validated")

    def test_unknown_solution_is_rejected_without_side_effects(self):
        with self.assertRaises(FeedbackError):
            self.mem.report_solution("sess0001", 42, True)
        self.assertEqual(self.store.conn.execute("SELECT count(*) FROM feedback").fetchone()[0], 0)

    def test_deleting_the_session_that_verified_reverts_the_verification(self):
        sid = self.mem.add_solution(self.did, "cambiar el cable", executed=True)
        self.session("sess0002")  # el usuario lo verifica en otra sesión
        kid = self.mem.report_solution("sess0002", sid, True)
        self.assertTrue(self.mem.delete_session("sess0002"))
        state = self.store.conn.execute("SELECT state FROM solutions WHERE id = ?", (sid,)).fetchone()[0]
        self.assertEqual(state, "executed")
        self.assertEqual(self.mem.knowledge_item(kid)["trust"], "unvalidated")


class Knowledge(Base):
    def test_document_import_respects_exclusions_type_and_encoding(self):
        secret = self.base / "SECRETO" / "notas.txt"
        secret.parent.mkdir()
        secret.write_text("no leer", encoding="utf-8")
        with self.assertRaises(KnowledgeError):
            self.mem.import_document(str(secret))
        binary = self.base / "imagen.bin"
        binary.write_bytes(b"\x00\x01")
        with self.assertRaises(KnowledgeError):
            self.mem.import_document(str(binary))
        latin = self.base / "viejo.txt"
        latin.write_bytes("configuración".encode("latin-1"))
        with self.assertRaises(KnowledgeError):
            self.mem.import_document(str(latin))
        big = self.base / "grande.txt"
        big.write_text("x" * (300 * 1024), encoding="utf-8")
        with self.assertRaises(KnowledgeError):
            self.mem.import_document(str(big))

    def test_document_is_sanitized_reference_and_deduplicated(self):
        doc = self.base / "smart.md"
        doc.write_text("\x1b[31mGuía SMART\x1b[0m: atributo 5 = sectores reasignados", encoding="utf-8")
        kid = self.mem.import_document(str(doc))
        item = self.mem.knowledge_item(kid)
        self.assertEqual(item["trust"], "reference")
        self.assertNotIn("\x1b", item["body"])
        self.assertEqual(self.mem.import_document(str(doc)), kid)

    def test_notes_are_unvalidated(self):
        kid = self.mem.add_note("BIOS", "en este equipo F12 abre el menú de arranque")
        self.assertEqual(self.mem.knowledge_item(kid)["trust"], "unvalidated")
        with self.assertRaises(KnowledgeError):
            self.mem.add_note("", "texto")


class Retrieval(Base):
    def test_tokens_ignore_accents_case_and_stopwords(self):
        self.assertEqual(re_.tokens("Quiero REVISAR el Almacenamiento del disco"),
                         frozenset({"almacenamiento", "disco"}))

    def test_related_experiences_rank_and_filter(self):
        self.session("old00001")
        verified = self.experience("old00001", request="el disco hace ruido")
        sol = self.mem.add_solution(verified, "cambiar el cable", executed=True)
        self.mem.report_solution("old00001", sol, True)
        plain = self.experience("old00001", request="disco lento")
        wrong = self.experience("old00001", request="disco con ruido raro")
        self.mem.review("old00001", wrong, "rejected")
        unrelated = self.experience("old00001", request="la red no anda", intent="network.interface_diagnostic")
        self.session("now00001")
        current = self.experience("now00001", request="el disco hace ruido")

        exps, hits = self.mem.recall(intent="storage.health_check", request="el disco hace ruido",
                                     context=make_context(), host_id="host-a", session_id="now00001")
        ids = [e.diagnostic_id for e in exps]
        self.assertEqual(ids[0], verified)          # misma intención + texto + solución verificada
        self.assertIn(plain, ids)
        self.assertNotIn(wrong, ids)                # rechazada por el usuario
        self.assertNotIn(unrelated, ids)
        self.assertNotIn(current, ids)              # la sesión en curso no se "recuerda" a sí misma
        self.assertEqual([h.trust for h in hits][:1], ["validated"])

    def test_text_alone_can_find_an_experience_from_another_intent(self):
        self.session("old00001")
        did = self.experience("old00001", request="temperatura altísima del procesador", intent="hardware.sensors")
        exps, _ = self.mem.recall(intent="system.performance", request="el procesador tiene temperatura alta",
                                  context=make_context(), host_id=None, session_id=None)
        self.assertEqual([e.diagnostic_id for e in exps], [did])

    def test_knowledge_lists_validated_before_notes(self):
        self.mem.add_note("disco ruido", "nota sobre el disco que hace ruido", "storage.health_check")
        self.session("s0000001")
        did = self.experience("s0000001")
        sol = self.mem.add_solution(did, "reemplazar el disco", executed=True)
        self.mem.report_solution("s0000001", sol, True)
        _, hits = self.mem.recall(intent="storage.health_check", request="ruido en el disco", context=make_context(),
                                  host_id=None, session_id=None)
        self.assertEqual([h.trust for h in hits], ["validated", "unvalidated"])


class _MalformedConnection:
    """La unidad se desenchufó: SQLite lee páginas basura del caché del kernel."""
    in_transaction = False

    def execute(self, *a, **kw):
        import sqlite3
        raise sqlite3.DatabaseError("database disk image is malformed")

    def close(self):
        pass


class Unplugged(Base):
    """Regresión de la prueba en VM (2026-12-08): desconectar la unidad a mitad de sesión
    tiraba abajo MIIA en la primera lectura de memoria y al cerrar la auditoría."""

    def test_reads_degrade_instead_of_raising(self):
        self.session("sess0001", arch_context())
        self.experience("sess0001")
        real = self.store._conn
        self.addCleanup(real.close)
        self.store._conn = _MalformedConnection()
        self.assertEqual(self.mem.recall(intent="storage.health_check", request="disco", context=arch_context(),
                                         host_id="h", session_id="x"), ([], []))
        self.assertEqual(self.store.status.mode, dbm.DEGRADED)
        self.assertIn("malformed", self.store.pop_warning())
        self.assertEqual(self.mem.recent_experiences(), [])
        self.assertEqual(self.mem.experience(1), (None, []))
        self.assertEqual(self.mem.search("disco"), ([], []))
        self.assertEqual(self.mem.knowledge(), [])
        self.assertIsNone(self.mem.knowledge_item(1))
        self.assertIsNone(self.store.pop_warning())

    def test_audit_write_failure_warns_once_and_keeps_going(self):
        from miia.core.audit import AuditLog
        log = AuditLog(self.base / "logs" / "s.jsonl", "s")
        log.record("one")
        log.path = self.base / "no-existe" / "s.jsonl"  # el directorio desapareció con la unidad
        entry = log.record("two", x=1)
        self.assertEqual(entry["event"], "two")
        self.assertIsNone(log.path)
        self.assertIn("auditoría", log.pop_warning())
        log.record("three")
        self.assertIsNone(log.pop_warning())


class AcrossDistros(unittest.TestCase):
    """El caso del pedido: guardo en Kali, reinicio, arranco Arch y MIIA lo recuerda."""

    def test_kali_experience_is_recalled_from_arch_after_reopening(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            data = base / "data"
            ui = ScriptedUI(params=["/dev/sda"], confirms=[False])
            kali = build_session(base / "k", ui)
            kali.store = dbm.open_store(data)
            kali.start("host-a", "0.test")
            kali.handle_intent({"intent": "demo.check", "args": {}, "source": "rules"}, "demo del disco lento")
            did = kali.last_experience_id
            sol = kali.memory.add_solution(did, "desfragmentar no, cambiar el disco", executed=True)
            kali.memory.report_solution(kali.session_id, sol, True)
            kali.close()

            arch = build_session(base / "a", ScriptedUI())
            arch.detection.context.update(arch_context())
            arch.session_id = "arch00000001"
            arch.store = dbm.open_store(data)
            try:
                arch.start("host-a", "0.test")
                exps, hits = arch.memory.recall(intent="demo.check", request="el disco anda lento",
                                                context=arch.context, host_id="host-a", session_id=arch.session_id)
                self.assertEqual(exps[0].diagnostic_id, did)
                self.assertEqual(exps[0].os_name, "Kali GNU/Linux Rolling")
                self.assertEqual(exps[0].verified_solutions[0]["description"], "desfragmentar no, cambiar el disco")
                self.assertEqual(hits[0].trust, "validated")
            finally:
                arch.close()


class MemoryTui(unittest.TestCase):
    def test_offer_reference_then_record_and_verify_a_solution(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out: list[str] = []
            # Primera sesión: deja una experiencia "demo".
            first = build_session(base / "1", ScriptedUI(confirms=[False]))
            first.store = dbm.open_store(base / "data")
            first.start("host-a", "0.test")
            first.handle_intent({"intent": "demo.check", "args": {}, "source": "rules"}, "demo disco")
            old = first.last_experience_id
            first.close()

            answers = iter(["demo disco", "s",               # pedido y "¿verlo como referencia?"
                            "/memoria", f"/memoria solucion {old}", "cambiar el cable", "s",
                            "/memoria funciono 1", "", "/memoria conocimiento", "/memoria ver 999",
                            "/memoria inventado", "/salir", "n"])
            term = Terminal(read=lambda prompt: next(answers), write=out.append)
            session = build_session(base / "2", TerminalUI(term, None))
            session.ui.term.read = lambda prompt: "" if "(vacío cancela)" in prompt else next(answers)
            session.store = dbm.open_store(base / "data")
            session.start("host-a", "0.test")
            try:
                App(session, term, base / "data").run()
            finally:
                session.close()
            text = "\n".join(out)
            self.assertIn("encontré una experiencia anterior relacionada", text)
            self.assertIn(f"Experiencia #{old}", text)
            self.assertIn("Guardé la experiencia #", text)
            self.assertIn("solución 1 anotada", text)
            self.assertIn("quedó como conocimiento validado K1", text)
            self.assertIn("[validado]", text)
            self.assertIn("no existe la experiencia #999", text)
            self.assertIn("subcomando desconocido", text)


    def test_persistence_shows_the_host_id_and_marks_other_hosts(self):
        # docs/prueba-pc-real.md: con esto se ve si dos distros reconocen el mismo equipo.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            first = build_session(base / "1", ScriptedUI(confirms=[False]))
            first.store = dbm.open_store(base / "data")
            first.start("host-a", "0.test")
            first.close()
            out: list[str] = []
            answers = iter(["/persistencia", "/salir", "n"])
            term = Terminal(read=lambda prompt: next(answers), write=out.append)
            session = build_session(base / "2", TerminalUI(term, None))
            session.store = dbm.open_store(base / "data")
            session.start("host-b", "0.test")
            try:
                App(session, term, base / "data").run()
            finally:
                session.close()
            text = "\n".join(out)
            self.assertIn("equipo (huella anónima): host-b", text)
            lines = [line for line in out if line.lstrip().startswith("sesión")]
            self.assertTrue(any("(esta)" in line and "otro equipo" not in line for line in lines), lines)
            self.assertTrue(any("otro equipo" in line for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
