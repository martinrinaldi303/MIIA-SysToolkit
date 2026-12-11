"""Almacén SQLite portátil (ADR 0009).

Una sola base en la unidad (`<data_dir>/db/miia.sqlite3`) compartida por todas las
distros. Diseñada para un USB que se puede desenchufar o montarse de solo lectura:

- `journal_mode=DELETE` y `synchronous=EXTRA`: en reposo hay un único archivo, sin
  `-wal`/`-shm` que se puedan separar de la base.
- Al abrir: prueba de escritura, `quick_check`, versión del esquema, backup antes de
  migrar. Si algo no da, se sigue en **memoria temporal** (`:memory:`, mismo esquema)
  y nunca se borra ni se "repara" el archivo.
- Un error de E/S durante la sesión pasa el almacén a **degradado**: deja de
  escribir y avisa una vez, pero la sesión sigue.

Todo lo que entra (pedido del usuario, salida de herramientas, contexto) es dato no
confiable: se guarda sanitizado, redactado y acotado.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:  # Algunas builds de Python vienen sin el módulo; MIIA tiene que seguir andando.
    import sqlite3
except ImportError:  # pragma: no cover - depende del Python de la ISO
    sqlite3 = None  # type: ignore[assignment]

from miia.core.audit import utc_now
from miia.core.paths import is_excluded
from miia.core.textsafe import redact, redact_text, sanitize_text
from miia.database.session_lock import SessionLocks
from miia.core.tool_registry import Availability, Tool, summarize

DB_NAME = "miia.sqlite3"
BUSY_TIMEOUT_MS = 5000
MAX_REQUEST_CHARS = 1000
MAX_OUTPUT_CHARS = 16384
MAX_STDERR_CHARS = 2000

# Modos del almacén.
PERSISTENT = "persistent"    # en la unidad
TEMPORARY = "temporary"      # :memory:, se pierde al salir
DEGRADED = "degraded"        # era persistente y falló una escritura: ya no escribe
UNAVAILABLE = "unavailable"  # sin sqlite3


@dataclass
class StoreStatus:
    mode: str
    path: Path | None = None
    reason: str = ""
    schema_version: int | None = None
    sqlite_version: str | None = None

    @property
    def writable(self) -> bool:
        return self.mode in (PERSISTENT, TEMPORARY)

    def describe(self) -> str:
        if self.mode == PERSISTENT:
            return f"persistente en {self.path}"
        if self.mode == TEMPORARY:
            return f"temporal en RAM (se pierde al salir): {self.reason}"
        if self.mode == DEGRADED:
            return f"degradada, ya no se guarda nada: {self.reason}"
        return f"no disponible: {self.reason}"


class StoreRejected(Exception):
    """La base rechazó una escritura por una restricción (CHECK, FK, trigger).

    No es un problema de la unidad sino del dato: quien llama decide qué hacer.
    """


def clip_untrusted(text: str | None, limit: int) -> str | None:
    if not text:
        return None
    clean = redact_text(sanitize_text(text))
    if len(clean) > limit:
        clean = clean[:limit] + "\n[... recortado ...]"
    return clean or None


def _sha256(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def manifest_sha256(tool: Tool) -> str:
    return _sha256(json.dumps(tool.manifest, sort_keys=True, ensure_ascii=False))


def environment_fingerprint(context: dict, host_id: str) -> str:
    """Mismo equipo + misma distro/versión/kernel = mismo entorno."""
    parts = [host_id, context["adapter"], context["os"].get("id"), context["os"].get("version_id"),
             context["kernel"]["release"], context["kernel"]["machine"]]
    return _sha256(json.dumps(parts, ensure_ascii=False))


def _check_writable(directory: Path) -> None:
    """Crea y borra un archivo propio. Detecta montajes de solo lectura antes de que
    SQLite intente escribir un journal."""
    probe = directory / f".miia-write-test-{secrets.token_hex(4)}"
    fd = os.open(probe, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, b"ok")
        os.fsync(fd)
    finally:
        os.close(fd)
        os.unlink(probe)


def _configure(conn: "sqlite3.Connection", *, on_disk: bool) -> None:
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = ON")  # por conexión, viene apagado
    if on_disk:
        mode = conn.execute("PRAGMA journal_mode = DELETE").fetchone()[0]
        if str(mode).lower() != "delete":
            raise sqlite3.OperationalError(f"no se pudo fijar journal_mode=DELETE (quedó {mode})")
        conn.execute("PRAGMA synchronous = EXTRA")


class Store:
    """Acceso a la base. Crear con `open_store` u `open_temporary`."""

    def __init__(self, conn: "sqlite3.Connection | None", status: StoreStatus, locks: "SessionLocks | None" = None):
        self._conn = conn
        self.locks = locks
        self.status = status
        self._warning: str | None = None
        if status.mode != PERSISTENT and status.reason:
            self._warning = f"memoria persistente {status.describe()}"

    # --- estado ---------------------------------------------------------------------
    @property
    def conn(self) -> "sqlite3.Connection | None":
        """Conexión para los módulos de memoria (solo lectura salvo vía `transaction`)."""
        return self._conn if self.status.writable else None

    def pop_warning(self) -> str | None:
        """Aviso pendiente para mostrar al usuario (una sola vez)."""
        warning, self._warning = self._warning, None
        return warning

    def _degrade(self, reason: str) -> None:
        if self.status.mode == DEGRADED:
            return
        self.status.mode = DEGRADED
        self.status.reason = reason
        self._warning = ("se perdió el acceso a la base de datos; lo que sigue de esta sesión "
                         f"no se guarda en la memoria (el informe sí): {reason}")

    def transaction(self, fn) -> Any:
        """Corre `fn(conn)` en una transacción corta (`BEGIN IMMEDIATE`).

        - Restricciones violadas → `StoreRejected` (el dato era inválido).
        - Error de E/S, unidad desconectada, base bloqueada → modo degradado y `None`.
        """
        if not self.status.writable or self._conn is None:
            return None
        conn = self._conn
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                value = fn(conn)
                conn.execute("COMMIT")
                return value
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        except sqlite3.IntegrityError as exc:
            raise StoreRejected(str(exc)) from exc
        except (sqlite3.ProgrammingError, sqlite3.InterfaceError):
            raise  # bug de MIIA, no de la unidad
        except (sqlite3.Error, OSError) as exc:
            self._degrade(f"{type(exc).__name__}: {exc}")
            return None

    def read(self, fn, default: Any = None) -> Any:
        """Corre la consulta `fn(conn)` y devuelve `default` si no hay base o si la unidad
        falla (desconectada, E/S, imagen dañada): en ese caso el almacén queda degradado."""
        if not self.status.writable or self._conn is None:
            return default
        try:
            return fn(self._conn)
        except (sqlite3.ProgrammingError, sqlite3.InterfaceError):
            raise  # bug de MIIA, no de la unidad
        except (sqlite3.Error, OSError) as exc:
            self._degrade(f"{type(exc).__name__}: {exc}")
            return default

    def close(self) -> None:
        if self.locks is not None:
            self.locks.release_all()
        if self._conn is not None:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
            self._conn = None

    # --- eventos ----------------------------------------------------------------------
    @staticmethod
    def _insert_event(conn, level: str, kind: str, session_id: str | None, detail: dict) -> None:
        conn.execute("INSERT INTO system_events (ts, session_id, level, kind, detail_json) VALUES (?, ?, ?, ?, ?)",
                     (utc_now(), session_id, level, kind,
                      json.dumps(redact(detail), ensure_ascii=False, sort_keys=True)))

    def event(self, level: str, kind: str, session_id: str | None = None, **detail: Any) -> None:
        self.transaction(lambda c: self._insert_event(c, level, kind, session_id, detail))

    # --- sesiones ---------------------------------------------------------------------
    @staticmethod
    def _upsert_tool(conn, tool: Tool, now: str) -> str:
        digest = manifest_sha256(tool)
        m = tool.manifest
        conn.execute(
            "INSERT INTO tools (id, domain, risk, privilege, manifest_sha256, first_seen, last_seen) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET domain = excluded.domain, "
            "risk = excluded.risk, privilege = excluded.privilege, "
            "manifest_sha256 = excluded.manifest_sha256, last_seen = excluded.last_seen",
            (tool.id, m["domain"], m["risk"], m["privilege"], digest, now, now))
        return digest

    def begin_session(self, session_id: str, context: dict, host_id: str, miia_version: str,
                      tools: list[tuple[Tool, Availability]]) -> int | None:
        """Registra el entorno (o lo actualiza), las herramientas disponibles y abre la
        sesión. Las sesiones que quedaron abiertas sin dueño (corte, apagado) pasan a
        `interrupted`; las de otra MIIA que sigue abierta, no (session_lock).
        Devuelve el id del entorno."""
        if self.locks is not None:
            self.locks.acquire(session_id)

        def work(conn):
            now = utc_now()
            fingerprint = environment_fingerprint(context, host_id)
            ctx_json = json.dumps(redact(context), ensure_ascii=False, sort_keys=True)
            live = context["boot"].get("live")
            conn.execute(
                "INSERT INTO environments (fingerprint, host_id, adapter, os_id, os_name, os_version, "
                "kernel_release, machine, live, first_seen, last_seen, context_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (fingerprint) DO UPDATE SET "
                "last_seen = excluded.last_seen, context_json = excluded.context_json, live = excluded.live",
                (fingerprint, host_id, context["adapter"], context["os"].get("id"), context["os"].get("name"),
                 context["os"].get("version_id"), context["kernel"]["release"], context["kernel"]["machine"],
                 None if live is None else int(bool(live)), now, now, ctx_json))
            env_id = conn.execute("SELECT id FROM environments WHERE fingerprint = ?", (fingerprint,)).fetchone()[0]
            interrupted = 0
            for (open_id,) in conn.execute("SELECT id FROM sessions WHERE status = 'open'").fetchall():
                alive = self.locks.is_alive(open_id) if self.locks is not None else None
                if alive:
                    continue
                interrupted += conn.execute("UPDATE sessions SET status = 'interrupted' WHERE id = ?",
                                            (open_id,)).rowcount
                if self.locks is not None:
                    self.locks.forget(open_id)
            conn.execute("INSERT INTO sessions (id, environment_id, miia_version, started_at) VALUES (?, ?, ?, ?)",
                         (session_id, env_id, miia_version, now))
            for tool, av in tools:
                self._upsert_tool(conn, tool, now)
                conn.execute(
                    "INSERT INTO environment_tools (environment_id, tool_id, status, missing, checked_at) "
                    "VALUES (?, ?, ?, ?, ?) ON CONFLICT (environment_id, tool_id) DO UPDATE SET "
                    "status = excluded.status, missing = excluded.missing, checked_at = excluded.checked_at",
                    (env_id, tool.id, av.status, " ".join(av.missing), now))
            if interrupted:
                self._insert_event(conn, "warning", "sessions_interrupted", session_id, {"count": interrupted})
            return env_id
        return self.transaction(work)

    def record_model(self, session_id: str, name: str, file_name: str, sha256: str, profile: str,
                     quantization: str | None, license_: str | None) -> int | None:
        """Registra el modelo (una fila por hash) y lo asocia a la sesión. La memoria no
        depende del modelo: esto solo deja constancia de cuál se usó."""
        def work(conn):
            conn.execute(
                "INSERT INTO models (name, file_name, sha256, profile, quantization, license, first_used) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (sha256) DO NOTHING",
                (name, file_name, sha256, profile, quantization, license_, utc_now()))
            model_id = conn.execute("SELECT id FROM models WHERE sha256 = ?", (sha256,)).fetchone()[0]
            conn.execute("UPDATE sessions SET model_id = ? WHERE id = ?", (model_id, session_id))
            return model_id
        return self.transaction(work)

    def end_session(self, session_id: str) -> None:
        self.transaction(lambda c: c.execute(
            "UPDATE sessions SET status = 'closed', ended_at = ? WHERE id = ?", (utc_now(), session_id)))
        if self.locks is not None:
            self.locks.release(session_id)

    def record_execution(self, session_id: str, intent: dict, request: str | None, tool: Tool,
                         result: dict) -> int | None:
        """Guarda un paso (ejecutado o no). Devuelve el id de la ejecución."""
        sensitive = bool(tool.manifest["output"].get("sensitive"))
        summary = summarize(tool, result)
        summary_json = json.dumps(redact(dict(summary)), ensure_ascii=False, sort_keys=True) if summary else None
        # Una herramienta sensible (seriales, WWN) solo deja su resumen en la memoria.
        output = None if sensitive else clip_untrusted(result["stdout"], MAX_OUTPUT_CHARS)

        def work(conn):
            digest = self._upsert_tool(conn, tool, utc_now())
            cur = conn.execute(
                "INSERT INTO executions (session_id, plan_id, step, tool_id, manifest_sha256, intent, "
                "intent_source, request, status, exit_code, elevated, truncated, argv_json, started_at, "
                "duration_ms, stdout_sha256, output_excerpt, stderr_excerpt, summary_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (session_id, result["plan_id"], result["step"], tool.id, digest, intent["intent"],
                 intent["source"], clip_untrusted(request, MAX_REQUEST_CHARS), result["status"], result["exit_code"],
                 int(result["elevated"]), int(result["truncated"]),
                 json.dumps(redact(result["argv"]), ensure_ascii=False), result["started_at"],
                 result["duration_ms"], result["stdout_sha256"], output,
                 clip_untrusted(result["stderr"], MAX_STDERR_CHARS), summary_json))
            return cur.lastrowid
        return self.transaction(work)

    # --- consultas --------------------------------------------------------------------
    def counts(self) -> dict[str, int]:
        conn = self.conn
        if conn is None:
            return {}
        out = {}
        for table in ("environments", "sessions", "executions", "diagnostics", "solutions", "knowledge"):
            out[table] = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # nombres fijos
        return out

    def recent_sessions(self, limit: int = 10) -> list[dict]:
        conn = self.conn
        if conn is None:
            return []
        rows = conn.execute(
            "SELECT s.id, s.started_at, s.status, e.os_name, e.adapter, "
            "(SELECT count(*) FROM executions x WHERE x.session_id = s.id), e.host_id "
            "FROM sessions s JOIN environments e ON e.id = s.environment_id "
            "ORDER BY s.started_at DESC, s.rowid DESC LIMIT ?", (int(limit),)).fetchall()
        keys = ("id", "started_at", "status", "os_name", "adapter", "executions", "host_id")
        return [dict(zip(keys, row)) for row in rows]

    def delete_session(self, session_id: str) -> bool:
        """Borra una sesión y todo lo que cuelga de ella (ejecuciones, diagnósticos,
        soluciones, feedback).

        Si en esa sesión el usuario había verificado una solución de otra sesión, ese
        feedback desaparece: la solución vuelve a `executed` y su conocimiento deja de
        ser `validated`. El conocimiento cuya solución se borró se conserva sin vínculo.
        """
        def work(conn):
            deleted = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,)).rowcount
            if deleted:
                now = utc_now()
                conn.execute(
                    "UPDATE solutions SET state = 'executed', updated_at = ? WHERE state = 'verified' AND NOT EXISTS "
                    "(SELECT 1 FROM feedback f WHERE f.solution_id = solutions.id AND f.verdict = 'worked')", (now,))
                conn.execute(
                    "UPDATE knowledge SET trust = 'unvalidated', updated_at = ? WHERE trust = 'validated' AND "
                    "solution_id IN (SELECT id FROM solutions WHERE state <> 'verified')", (now,))
            return deleted
        return bool(self.transaction(work))

    def backup(self, label: str = "manual") -> Path | None:
        """Copia consistente con la API online de SQLite en `db/backups/`."""
        if self.status.mode != PERSISTENT or self._conn is None or self.status.path is None:
            return None
        try:
            return _backup(self._conn, self.status.path.parent / "backups", label)
        except (sqlite3.Error, OSError) as exc:
            self._warning = f"no se pudo hacer el backup: {exc}"
            return None


def _backup(conn: "sqlite3.Connection", directory: Path, label: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    safe_label = "".join(ch for ch in label if ch.isalnum() or ch in "-_")[:32] or "backup"
    target = directory / f"miia-{stamp}-v{version}-{safe_label}-{secrets.token_hex(2)}.sqlite3"
    dest = sqlite3.connect(target)
    try:
        conn.backup(dest)
    finally:
        dest.close()
    return target


def open_temporary(reason: str) -> Store:
    """Base en RAM con el mismo esquema: la sesión funciona igual pero nada sobrevive."""
    if sqlite3 is None:
        return Store(None, StoreStatus(UNAVAILABLE, reason="este Python no trae el módulo sqlite3"))
    from miia.database.database_migrations import migrate, schema_version
    conn = sqlite3.connect(":memory:", isolation_level=None)
    _configure(conn, on_disk=False)
    migrate(conn)
    return Store(conn, StoreStatus(TEMPORARY, reason=reason, schema_version=schema_version(conn),
                                   sqlite_version=sqlite3.sqlite_version))


def open_store(data_dir: Path, *, excluded: tuple[str, ...] = (), temporary_reason: str | None = None) -> Store:
    """Abre (o crea) la base de la unidad. Nunca lanza por problemas de la unidad:
    ante cualquier duda devuelve un almacén temporal con el motivo."""
    if sqlite3 is None:
        return Store(None, StoreStatus(UNAVAILABLE, reason="este Python no trae el módulo sqlite3"))
    if temporary_reason:
        return open_temporary(temporary_reason)
    from miia.database.database_migrations import LATEST_VERSION, MigrationError, migrate, schema_version

    db_dir = data_dir / "db"
    path = db_dir / DB_NAME
    if is_excluded(str(path), excluded):
        return open_temporary(f"la ruta {path} está excluida por la configuración")
    try:
        db_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        _check_writable(db_dir)
    except OSError as exc:
        return open_temporary(f"no se puede escribir en {db_dir} ({exc})")

    existed = path.is_file() and path.stat().st_size > 0
    conn = None
    try:
        conn = sqlite3.connect(path, isolation_level=None, timeout=BUSY_TIMEOUT_MS / 1000)
        _configure(conn, on_disk=True)
        if existed:
            check = conn.execute("PRAGMA quick_check").fetchall()
            if [tuple(r) for r in check] != [("ok",)]:
                conn.close()
                detail = "; ".join(str(r[0]) for r in check[:3])
                return open_temporary(f"la base {path} no pasó quick_check ({detail}); no se modificó. "
                                      "Revisala o restaurá un backup de db/backups")
        version = schema_version(conn)
        if version > LATEST_VERSION:
            conn.close()
            return open_temporary(f"la base usa el esquema v{version}, de una versión más nueva de MIIA; "
                                  "no se escribe para no dañarla")
        backup_path = None
        if existed and version < LATEST_VERSION:
            backup_path = _backup(conn, db_dir / "backups", f"pre-v{LATEST_VERSION}")
        applied = migrate(conn)
    except (sqlite3.Error, OSError, MigrationError) as exc:
        if conn is not None:
            conn.close()
        return open_temporary(f"no se pudo abrir {path} ({type(exc).__name__}: {exc}); no se modificó")

    store = Store(conn, StoreStatus(PERSISTENT, path=path, schema_version=schema_version(conn),
                                    sqlite_version=sqlite3.sqlite_version), locks=SessionLocks(db_dir / "locks"))
    if applied:
        store.event("info", "migration", versions=applied,
                    backup=backup_path.name if backup_path else None)
    return store
