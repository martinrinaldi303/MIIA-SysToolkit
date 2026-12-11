"""Almacén SQLite (ADR 0009): migraciones, apertura defensiva, invariantes de confianza,
degradación ante cortes y registro desde la sesión."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from miia.core.tool_registry import Availability
from miia.database import database_manager as dbm
from miia.database.database_migrations import LATEST_VERSION, MIGRATIONS, _statements, migrate, schema_version
from tests.helpers import make_context, python_tool
from tests.test_session_tui import ScriptedUI, build_session

REQUIRED_TABLES = {"sessions", "environments", "tools", "executions", "diagnostics", "solutions",
                   "feedback", "knowledge", "models", "system_events"}
EMPTY_SHA = hashlib.sha256(b"").hexdigest()


def _result(step=1, stdout="", stderr="", status="ok", plan_id="p1"):
    return {"plan_id": plan_id, "step": step, "tool_id": "x", "status": status, "exit_code": 0,
            "started_at": "2026-12-08T10:00:00Z", "duration_ms": 5, "argv": ["bash", "run.sh"],
            "elevated": False, "stdout": stdout, "stderr": stderr, "truncated": False,
            "stdout_sha256": EMPTY_SHA}


def _intent(source="rules"):
    return {"intent": "demo.check", "args": {}, "source": source}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.data = self.base / "data"
        self.tool = python_tool(self.base / "t", "demo.read", "print('x')")

    def open(self, **kw):
        store = dbm.open_store(self.data, **kw)
        self.addCleanup(store.close)  # Windows no borra el temporal con la base abierta
        return store

    def begin(self, store, sid="sess0001", ctx=None, host="host-a"):
        ctx = ctx or make_context()
        return store.begin_session(sid, ctx, host, "0.test", [(self.tool, Availability("available"))])


class Migrations(Base):
    def test_fresh_schema_has_required_tables_and_version(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(conn.close)
        self.assertEqual(migrate(conn), [v for v, _, _ in MIGRATIONS])
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue(REQUIRED_TABLES <= tables, REQUIRED_TABLES - tables)
        self.assertEqual(schema_version(conn), LATEST_VERSION)
        self.assertEqual(migrate(conn), [])  # idempotente

    def test_statement_splitter_keeps_trigger_bodies_whole(self):
        stmts = _statements(MIGRATIONS[0][2])
        triggers = [s for s in stmts if s.startswith("CREATE TRIGGER")]
        self.assertEqual(len(triggers), 3)
        self.assertTrue(all(s.rstrip().endswith("END;") for s in triggers))

    def test_failed_migration_rolls_back_completely(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(conn.close)
        bad = ((1, "rota", "CREATE TABLE a (x INTEGER);\nCREATE TABLE a (x INTEGER);\n"),)
        with mock.patch("miia.database.database_migrations.MIGRATIONS", bad), \
                mock.patch("miia.database.database_migrations.LATEST_VERSION", 1):
            with self.assertRaises(sqlite3.OperationalError):
                migrate(conn)
        self.assertEqual(schema_version(conn), 0)
        self.assertEqual(conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0], 0)


class Opening(Base):
    def test_persistent_store_uses_rollback_journal_and_survives_reopen(self):
        store = self.open()
        self.assertEqual(store.status.mode, dbm.PERSISTENT)
        self.assertEqual(store.conn.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        self.assertEqual(store.conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.begin(store, "kali0001", make_context())
        store.end_session("kali0001")
        store.close()
        db_dir = self.data / "db"
        # En reposo hay un único archivo: nada de -wal, -shm ni -journal que se pueda separar.
        self.assertEqual(sorted(p.name for p in db_dir.iterdir() if p.is_file()), ["miia.sqlite3"])

        # "Reinicio" en otra distro: la memoria anterior sigue ahí.
        arch = make_context()
        arch["adapter"], arch["os"]["id"], arch["os"]["name"] = "archiso", "arch", "Arch Linux"
        store2 = self.open()
        self.begin(store2, "arch0001", arch)
        rows = {r["id"]: r for r in store2.recent_sessions()}
        self.assertEqual(rows["kali0001"]["status"], "closed")
        self.assertEqual(rows["arch0001"]["os_name"], "Arch Linux")
        self.assertEqual(rows["arch0001"]["host_id"], rows["kali0001"]["host_id"])  # mismo equipo
        self.assertEqual(store2.counts()["environments"], 2)

    def test_same_distro_on_same_host_reuses_environment(self):
        store = self.open()
        e1 = self.begin(store, "aaaa0001")
        store.end_session("aaaa0001")
        e2 = self.begin(store, "aaaa0002")
        self.assertEqual(e1, e2)

    def test_unclosed_session_is_marked_interrupted(self):
        store = self.open()
        self.begin(store, "cut00001")  # se "desenchufa": nunca llega end_session
        store.close()
        store = self.open()
        self.begin(store, "next0001")
        status = store.conn.execute("SELECT status FROM sessions WHERE id = 'cut00001'").fetchone()[0]
        self.assertEqual(status, "interrupted")
        kinds = [r[0] for r in store.conn.execute("SELECT kind FROM system_events")]
        self.assertIn("sessions_interrupted", kinds)

    def test_second_miia_does_not_interrupt_a_live_session(self):
        # Dos MIIA a la vez (dos terminales, 2026-12-10): la primera sigue viva.
        first = self.open()
        self.addCleanup(first.close)
        self.begin(first, "live0001")
        second = self.open()
        self.addCleanup(second.close)
        self.begin(second, "live0002")
        status = second.conn.execute("SELECT status FROM sessions WHERE id = 'live0001'").fetchone()[0]
        self.assertEqual(status, "open")
        first.close()  # la primera termina sin end_session (corte): ahora sí queda sin dueño
        third = self.open()
        self.addCleanup(third.close)
        self.begin(third, "live0003")
        rows = dict(third.conn.execute("SELECT id, status FROM sessions").fetchall())
        self.assertEqual(rows["live0001"], "interrupted")
        self.assertEqual(rows["live0002"], "open")

    def test_corrupt_file_is_left_untouched_and_memory_is_temporary(self):
        db_dir = self.data / "db"
        db_dir.mkdir(parents=True)
        garbage = b"esto no es una base SQLite" * 200
        (db_dir / "miia.sqlite3").write_bytes(garbage)
        store = self.open()
        self.assertEqual(store.status.mode, dbm.TEMPORARY)
        self.assertIn("no se modificó", store.status.reason)
        self.assertEqual((db_dir / "miia.sqlite3").read_bytes(), garbage)
        self.assertIsNotNone(store.pop_warning())
        self.assertIsNone(store.pop_warning())  # se avisa una sola vez
        self.assertIsNotNone(self.begin(store))  # la sesión funciona igual, en RAM

    def test_newer_schema_is_not_written(self):
        db_dir = self.data / "db"
        db_dir.mkdir(parents=True)
        conn = sqlite3.connect(db_dir / "miia.sqlite3")
        conn.execute("CREATE TABLE futuro (x)")
        conn.execute(f"PRAGMA user_version = {LATEST_VERSION + 5}")
        conn.commit()
        conn.close()
        before = (db_dir / "miia.sqlite3").read_bytes()
        store = self.open()
        self.assertEqual(store.status.mode, dbm.TEMPORARY)
        self.assertIn("más nueva", store.status.reason)
        self.assertEqual((db_dir / "miia.sqlite3").read_bytes(), before)

    def test_existing_older_database_is_backed_up_before_migrating(self):
        db_dir = self.data / "db"
        db_dir.mkdir(parents=True)
        conn = sqlite3.connect(db_dir / "miia.sqlite3")
        conn.execute("CREATE TABLE notas_viejas (x)")
        conn.commit()
        conn.close()
        store = self.open()
        self.assertEqual(store.status.mode, dbm.PERSISTENT)
        backups = list((db_dir / "backups").glob("*.sqlite3"))
        self.assertEqual(len(backups), 1)
        self.assertIn("-v0-", backups[0].name)
        kinds = [r[0] for r in store.conn.execute("SELECT kind FROM system_events")]
        self.assertEqual(kinds, ["migration"])

    def test_read_only_location_falls_back_to_memory(self):
        with mock.patch.object(dbm, "_check_writable", side_effect=PermissionError("read-only file system")):
            store = self.open()
        self.assertEqual(store.status.mode, dbm.TEMPORARY)
        self.assertIn("read-only", store.status.reason)
        self.assertFalse((self.data / "db" / "miia.sqlite3").exists())

    def test_excluded_path_is_never_created(self):
        store = self.open(excluded=("*/data/db/*",))
        self.assertEqual(store.status.mode, dbm.TEMPORARY)
        self.assertFalse((self.data / "db" / "miia.sqlite3").exists())

    def test_temporary_reason_skips_the_drive(self):
        store = self.open(temporary_reason="Tails no escribe en la unidad por defecto")
        self.assertEqual(store.status.mode, dbm.TEMPORARY)
        self.assertFalse((self.data / "db").exists())

    def test_manual_backup_is_a_consistent_copy(self):
        store = self.open()
        self.begin(store)
        path = store.backup("manual")
        copy = sqlite3.connect(path)
        self.addCleanup(copy.close)
        self.assertEqual(copy.execute("SELECT id FROM sessions").fetchall(), [("sess0001",)])
        self.assertEqual(copy.execute("PRAGMA quick_check").fetchone()[0], "ok")


class Privacy(Base):
    def test_output_is_sanitized_redacted_and_request_clipped(self):
        store = self.open()
        self.begin(store)
        out = "\x1b[2Jiface eth0 link/ether 52:54:00:12:34:56 up\n"
        eid = store.record_execution("sess0001", _intent(), "revisá la red " + "x" * 5000, self.tool,
                                     _result(stdout=out, stderr="aviso 52:54:00:12:34:56"))
        row = store.conn.execute("SELECT output_excerpt, stderr_excerpt, request FROM executions WHERE id = ?",
                                 (eid,)).fetchone()
        self.assertNotIn("\x1b", row[0])
        self.assertNotIn("52:54:00", row[0] + row[1])
        self.assertLess(len(row[2]), 1100)

    def test_sensitive_tool_keeps_only_its_summary(self):
        tool = python_tool(self.base / "s", "demo.smart", "print(1)", fmt="json")
        tool.manifest["output"].update({"sensitive": True, "summary": ["model_name", "serial_number"]})
        store = self.open()
        self.begin(store)
        res = _result(stdout='{"model_name": "Disco X", "serial_number": "S3RIAL"}')
        res["parsed"] = {"model_name": "Disco X", "serial_number": "S3RIAL"}
        eid = store.record_execution("sess0001", _intent(), None, tool, res)
        output, summary = store.conn.execute(
            "SELECT output_excerpt, summary_json FROM executions WHERE id = ?", (eid,)).fetchone()
        self.assertIsNone(output)
        self.assertIn("Disco X", summary)
        self.assertNotIn("S3RIAL", summary)

    def test_environment_context_is_stored_redacted(self):
        ctx = make_context()
        ctx["hardware"]["gpus"] = [{"serial": "GPU-SERIAL-1"}]
        store = self.open()
        self.begin(store, ctx=ctx)
        blob = store.conn.execute("SELECT context_json FROM environments").fetchone()[0]
        self.assertNotIn("GPU-SERIAL-1", blob)

    def test_delete_session_removes_its_executions(self):
        store = self.open()
        self.begin(store)
        store.record_execution("sess0001", _intent(), None, self.tool, _result())
        self.assertTrue(store.delete_session("sess0001"))
        self.assertEqual(store.counts()["executions"], 0)
        self.assertFalse(store.delete_session("sess0001"))


class TrustInvariants(Base):
    """Las reglas de confianza valen en la base aunque el código tenga un bug."""

    def setUp(self):
        super().setUp()
        self.store = dbm.open_temporary("test")
        self.addCleanup(self.store.close)
        self.begin(self.store)
        self.now = "2026-12-08T10:00:00Z"

    def diag(self, kind="proposed", source="rules"):
        return self.store.transaction(lambda c: c.execute(
            "INSERT INTO diagnostics (session_id, problem, summary, kind, source, created_at) "
            "VALUES ('sess0001', 'p', 's', ?, ?, ?)", (kind, source, self.now)).lastrowid)

    def solution(self, diag_id, state="recommended"):
        return self.store.transaction(lambda c: c.execute(
            "INSERT INTO solutions (diagnostic_id, description, source, state, created_at, updated_at) "
            "VALUES (?, 'd', 'llm', ?, ?, ?)", (diag_id, state, self.now, self.now)).lastrowid)

    def feedback(self, solution_id=None, diagnostic_id=None, verdict="worked", comment=None):
        return self.store.transaction(lambda c: c.execute(
            "INSERT INTO feedback (session_id, diagnostic_id, solution_id, verdict, comment, created_at) "
            "VALUES ('sess0001', ?, ?, ?, ?, ?)", (diagnostic_id, solution_id, verdict, comment, self.now)))

    def set_state(self, sid, state):
        return self.store.transaction(lambda c: c.execute("UPDATE solutions SET state = ? WHERE id = ?", (state, sid)))

    def knowledge(self, solution_id, trust="validated", origin="verified_solution"):
        return self.store.transaction(lambda c: c.execute(
            "INSERT INTO knowledge (title, body, origin, trust, solution_id, content_sha256, created_at, updated_at) "
            "VALUES ('t', 'b', ?, ?, ?, ?, ?, ?)",
            (origin, trust, solution_id, hashlib.sha256(str(solution_id).encode()).hexdigest(), self.now, self.now)))

    def test_llm_cannot_record_an_observed_diagnosis(self):
        with self.assertRaises(dbm.StoreRejected):
            self.diag(kind="observed", source="llm")
        self.assertIsNotNone(self.diag(kind="observed", source="tool"))

    def test_solution_is_verified_only_after_user_says_it_worked(self):
        sid = self.solution(self.diag())
        with self.assertRaises(dbm.StoreRejected):
            self.set_state(sid, "verified")
        with self.assertRaises(dbm.StoreRejected):
            self.solution(self.diag(), state="verified")
        self.feedback(solution_id=sid, verdict="did_not_work")
        with self.assertRaises(dbm.StoreRejected):
            self.set_state(sid, "verified")
        self.feedback(solution_id=sid, verdict="worked")
        self.set_state(sid, "verified")

    def test_validated_knowledge_requires_a_verified_solution(self):
        sid = self.solution(self.diag())
        with self.assertRaises(dbm.StoreRejected):
            self.knowledge(sid)
        with self.assertRaises(dbm.StoreRejected):
            self.knowledge(None, trust="validated", origin="user_note")
        self.feedback(solution_id=sid)
        self.set_state(sid, "verified")
        self.knowledge(sid)
        self.knowledge(None, trust="unvalidated", origin="user_note")

    def test_feedback_targets_exactly_one_thing_and_corrections_need_text(self):
        did = self.diag()
        sid = self.solution(did)
        with self.assertRaises(dbm.StoreRejected):
            self.feedback(solution_id=sid, diagnostic_id=did)
        with self.assertRaises(dbm.StoreRejected):
            self.feedback(diagnostic_id=did, verdict="correction")
        self.feedback(diagnostic_id=did, verdict="correction", comment="era la fuente, no el disco")


class _BrokenConnection:
    """Simula la unidad desenchufada: toda operación da error de E/S."""
    in_transaction = False

    def execute(self, *a, **kw):
        raise sqlite3.OperationalError("disk I/O error")

    def close(self):
        pass


class Disconnection(Base):
    def test_io_error_degrades_once_and_stops_writing(self):
        store = self.open()
        self.begin(store)
        real = store._conn
        self.addCleanup(real.close)
        store._conn = _BrokenConnection()
        self.assertIsNone(store.record_execution("sess0001", _intent(), None, self.tool, _result()))
        self.assertEqual(store.status.mode, dbm.DEGRADED)
        self.assertIn("disk I/O error", store.pop_warning())
        self.assertIsNone(store.record_execution("sess0001", _intent(), None, self.tool, _result(step=2)))
        self.assertIsNone(store.pop_warning())
        self.assertIsNone(store.conn)
        self.assertEqual(store.counts(), {})


class SessionIntegration(Base):
    def test_session_records_steps_and_closes(self):
        ui = ScriptedUI(params=["/dev/sda"], confirms=[False])
        s = build_session(self.base / "s", ui)
        s.store = dbm.open_store(self.data)
        s.start("host-a", "0.test")
        s.handle_intent({"intent": "demo.check", "args": {}, "source": "rules"}, "demo")
        conn = s.store.conn
        rows = conn.execute("SELECT tool_id, status, intent_source, request FROM executions ORDER BY step").fetchall()
        self.assertEqual(rows, [("demo.read", "ok", "rules", "demo"), ("demo.disk", "cancelled", "rules", "demo")])
        avail = dict(conn.execute("SELECT tool_id, status FROM environment_tools").fetchall())
        self.assertEqual(set(avail), {"demo.read", "demo.disk"})
        s.close()
        check = sqlite3.connect(self.data / "db" / "miia.sqlite3")
        self.addCleanup(check.close)
        self.assertEqual(check.execute("SELECT status FROM sessions").fetchone()[0], "closed")

    def test_disconnection_mid_session_warns_but_keeps_running(self):
        ui = ScriptedUI(params=["/dev/sda"], confirms=[False])
        s = build_session(self.base / "s", ui)
        s.store = dbm.open_store(self.data)
        self.addCleanup(s.store.close)
        s.start("host-a", "0.test")
        real = s.store._conn
        self.addCleanup(real.close)
        s.store._conn = _BrokenConnection()
        entry = s.handle_intent({"intent": "demo.check", "args": {}, "source": "rules"}, "demo")
        self.assertEqual([r["status"] for r in entry["results"]], ["ok", "cancelled"])
        self.assertEqual(sum("base de datos" in n for n in ui.notes), 1)


if __name__ == "__main__":
    unittest.main()
