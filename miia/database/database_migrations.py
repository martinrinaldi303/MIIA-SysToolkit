"""Migraciones del esquema SQLite (ADR 0009).

La versión del esquema vive en `PRAGMA user_version`. Cada migración corre en su
propia transacción junto con el cambio de versión: si algo falla, se hace rollback
y la base queda en la versión anterior, nunca a medias.

Reglas para agregar una migración:
- Nunca editar una migración ya publicada: se agrega una nueva al final de MIGRATIONS.
- Sin `STRICT` ni funciones JSON1 en restricciones: las ISO pueden traer un SQLite
  más viejo que el del host de desarrollo (sin verificar todavía en cada una).
- Las invariantes de confianza (observado vs. propuesto, verificado solo con feedback)
  van como CHECK o trigger, para que valgan aunque haya un bug en el código.
"""

from __future__ import annotations

import sqlite3

_V1 = """
-- Un entorno es una distro arrancada en un equipo: el mismo equipo con Kali y con Arch
-- son dos entornos del mismo host_id. context_json es el EnvironmentContext redactado.
CREATE TABLE environments (
    id              INTEGER PRIMARY KEY,
    fingerprint     TEXT NOT NULL UNIQUE CHECK (length(fingerprint) = 64),
    host_id         TEXT NOT NULL,
    adapter         TEXT NOT NULL,
    os_id           TEXT,
    os_name         TEXT,
    os_version      TEXT,
    kernel_release  TEXT NOT NULL,
    machine         TEXT NOT NULL,
    live            INTEGER CHECK (live IN (0, 1)),
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    context_json    TEXT NOT NULL
);
CREATE INDEX environments_host ON environments (host_id);

-- Modelos GGUF usados (Fase 4). La memoria no depende de ellos: una sesión sin modelo
-- tiene model_id NULL y cambiar de modelo no invalida nada.
CREATE TABLE models (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    file_name     TEXT NOT NULL,
    sha256        TEXT NOT NULL UNIQUE CHECK (length(sha256) = 64),
    profile       TEXT CHECK (profile IN ('lite', 'medium', 'advanced')),
    quantization  TEXT,
    license       TEXT,
    first_used    TEXT NOT NULL
);

CREATE TABLE sessions (
    id              TEXT PRIMARY KEY CHECK (length(id) BETWEEN 8 AND 64),
    environment_id  INTEGER NOT NULL REFERENCES environments (id),
    model_id        INTEGER REFERENCES models (id),
    miia_version    TEXT NOT NULL,
    started_at      TEXT NOT NULL,
    ended_at        TEXT,
    status          TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'closed', 'interrupted')),
    CHECK ((status = 'closed') = (ended_at IS NOT NULL))
);
CREATE INDEX sessions_environment ON sessions (environment_id, started_at);
CREATE INDEX sessions_status ON sessions (status);

-- Última versión vista de cada manifiesto. El historial exacto queda en executions
-- (tool_id + manifest_sha256 del momento).
CREATE TABLE tools (
    id               TEXT PRIMARY KEY,
    domain           TEXT NOT NULL,
    risk             TEXT NOT NULL CHECK (risk IN ('R0', 'R1', 'R2', 'R3', 'R4')),
    privilege        TEXT NOT NULL,
    manifest_sha256  TEXT NOT NULL CHECK (length(manifest_sha256) = 64),
    first_seen       TEXT NOT NULL,
    last_seen        TEXT NOT NULL
);

-- Qué herramientas había realmente en cada entorno (sondeo, ADR 0007).
CREATE TABLE environment_tools (
    environment_id  INTEGER NOT NULL REFERENCES environments (id) ON DELETE CASCADE,
    tool_id         TEXT NOT NULL REFERENCES tools (id) ON DELETE CASCADE,
    status          TEXT NOT NULL CHECK (status IN ('available', 'missing_deps', 'unsupported')),
    missing         TEXT NOT NULL DEFAULT '',
    checked_at      TEXT NOT NULL,
    PRIMARY KEY (environment_id, tool_id)
) WITHOUT ROWID;

-- Un paso de un plan, ejecutado o no (denegado/cancelado también se registra).
-- Salidas: siempre sanitizadas, redactadas y acotadas. Para herramientas con
-- output.sensitive solo se guarda summary_json (campos del manifiesto).
CREATE TABLE executions (
    id               INTEGER PRIMARY KEY,
    session_id       TEXT NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    plan_id          TEXT NOT NULL,
    step             INTEGER NOT NULL CHECK (step >= 1),
    tool_id          TEXT NOT NULL REFERENCES tools (id),
    manifest_sha256  TEXT NOT NULL CHECK (length(manifest_sha256) = 64),
    intent           TEXT NOT NULL,
    intent_source    TEXT NOT NULL CHECK (intent_source IN ('llm', 'rules', 'manual')),
    request          TEXT,
    status           TEXT NOT NULL CHECK (status IN ('ok', 'error', 'invalid_args', 'missing_dependency',
                         'insufficient_privilege', 'unsupported', 'timeout', 'denied', 'cancelled')),
    exit_code        INTEGER,
    elevated         INTEGER NOT NULL CHECK (elevated IN (0, 1)),
    truncated        INTEGER NOT NULL CHECK (truncated IN (0, 1)),
    argv_json        TEXT NOT NULL,
    started_at       TEXT NOT NULL,
    duration_ms      INTEGER NOT NULL CHECK (duration_ms >= 0),
    stdout_sha256    TEXT NOT NULL CHECK (length(stdout_sha256) = 64),
    output_excerpt   TEXT,
    stderr_excerpt   TEXT,
    summary_json     TEXT,
    UNIQUE (session_id, plan_id, step)
);
CREATE INDEX executions_tool ON executions (tool_id, started_at);
CREATE INDEX executions_intent ON executions (intent, started_at);

-- observed: lo que mostraron las herramientas o dijo el usuario. proposed: una
-- interpretación (reglas o LLM). El LLM nunca produce un diagnóstico "observado".
CREATE TABLE diagnostics (
    id          INTEGER PRIMARY KEY,
    session_id  TEXT NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    intent      TEXT,
    problem     TEXT NOT NULL,
    summary     TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('observed', 'proposed')),
    source      TEXT NOT NULL CHECK (source IN ('user', 'rules', 'llm', 'tool')),
    created_at  TEXT NOT NULL,
    CHECK (kind = 'proposed' OR source IN ('tool', 'user'))
);
CREATE INDEX diagnostics_session ON diagnostics (session_id);
CREATE INDEX diagnostics_intent ON diagnostics (intent, created_at);

CREATE TABLE diagnostic_evidence (
    diagnostic_id  INTEGER NOT NULL REFERENCES diagnostics (id) ON DELETE CASCADE,
    execution_id   INTEGER NOT NULL REFERENCES executions (id) ON DELETE CASCADE,
    PRIMARY KEY (diagnostic_id, execution_id)
) WITHOUT ROWID;
CREATE INDEX diagnostic_evidence_execution ON diagnostic_evidence (execution_id);

-- recommended → executed → verified | rejected. verified exige feedback 'worked'
-- (trigger más abajo): ni la IA ni una salida de terminal pueden verificar.
CREATE TABLE solutions (
    id             INTEGER PRIMARY KEY,
    diagnostic_id  INTEGER NOT NULL REFERENCES diagnostics (id) ON DELETE CASCADE,
    description    TEXT NOT NULL,
    source         TEXT NOT NULL CHECK (source IN ('user', 'rules', 'llm', 'knowledge')),
    state          TEXT NOT NULL DEFAULT 'recommended'
                   CHECK (state IN ('recommended', 'executed', 'verified', 'rejected')),
    execution_id   INTEGER REFERENCES executions (id) ON DELETE SET NULL,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE INDEX solutions_diagnostic ON solutions (diagnostic_id);
CREATE INDEX solutions_state ON solutions (state);

-- Siempre del usuario (solo la interfaz lo escribe). Apunta a un diagnóstico o a una
-- solución, nunca a los dos.
CREATE TABLE feedback (
    id             INTEGER PRIMARY KEY,
    session_id     TEXT NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    diagnostic_id  INTEGER REFERENCES diagnostics (id) ON DELETE CASCADE,
    solution_id    INTEGER REFERENCES solutions (id) ON DELETE CASCADE,
    verdict        TEXT NOT NULL
                   CHECK (verdict IN ('confirmed', 'rejected', 'worked', 'did_not_work', 'correction')),
    comment        TEXT,
    created_at     TEXT NOT NULL,
    CHECK ((diagnostic_id IS NULL) <> (solution_id IS NULL)),
    CHECK (verdict <> 'correction' OR (comment IS NOT NULL AND length(comment) > 0))
);
CREATE INDEX feedback_diagnostic ON feedback (diagnostic_id);
CREATE INDEX feedback_solution ON feedback (solution_id);

CREATE TRIGGER solutions_verified_requires_feedback
BEFORE UPDATE OF state ON solutions
WHEN NEW.state = 'verified' AND NOT EXISTS (
    SELECT 1 FROM feedback WHERE solution_id = NEW.id AND verdict = 'worked')
BEGIN
    SELECT RAISE(ABORT, 'una solución solo se verifica con feedback del usuario');
END;

CREATE TRIGGER solutions_no_insert_verified
BEFORE INSERT ON solutions
WHEN NEW.state = 'verified'
BEGIN
    SELECT RAISE(ABORT, 'una solución solo se verifica con feedback del usuario');
END;

-- Memoria semántica. validated: solo desde soluciones verificadas. reference:
-- documentación importada por el usuario. unvalidated: notas.
CREATE TABLE knowledge (
    id              INTEGER PRIMARY KEY,
    title           TEXT NOT NULL,
    body            TEXT NOT NULL,
    category        TEXT,
    origin          TEXT NOT NULL CHECK (origin IN ('verified_solution', 'user_document', 'user_note')),
    trust           TEXT NOT NULL CHECK (trust IN ('validated', 'reference', 'unvalidated')),
    solution_id     INTEGER REFERENCES solutions (id) ON DELETE SET NULL,
    content_sha256  TEXT NOT NULL UNIQUE CHECK (length(content_sha256) = 64),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    CHECK (trust <> 'validated' OR origin = 'verified_solution')
);
CREATE INDEX knowledge_category ON knowledge (category);

CREATE TRIGGER knowledge_validated_requires_verified
BEFORE INSERT ON knowledge
WHEN NEW.trust = 'validated' AND NOT EXISTS (
    SELECT 1 FROM solutions WHERE id = NEW.solution_id AND state = 'verified')
BEGIN
    SELECT RAISE(ABORT, 'solo una solución verificada puede ser conocimiento validado');
END;

-- Eventos del almacén y del sistema: migraciones, backups, recuperaciones, cortes.
CREATE TABLE system_events (
    id           INTEGER PRIMARY KEY,
    ts           TEXT NOT NULL,
    session_id   TEXT REFERENCES sessions (id) ON DELETE SET NULL,
    level        TEXT NOT NULL CHECK (level IN ('info', 'warning', 'error')),
    kind         TEXT NOT NULL,
    detail_json  TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX system_events_ts ON system_events (ts);
"""

# (versión, descripción, SQL). La versión N deja user_version = N.
MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "esquema inicial: entornos, sesiones, herramientas, ejecuciones, diagnósticos, "
        "soluciones, feedback, conocimiento, modelos y eventos", _V1),
)

LATEST_VERSION = MIGRATIONS[-1][0]


class MigrationError(Exception):
    pass


def schema_version(conn: sqlite3.Connection) -> int:
    return int(conn.execute("PRAGMA user_version").fetchone()[0])


def _statements(sql: str) -> list[str]:
    """Separa el SQL en sentencias completas (respeta los BEGIN...END de los triggers)."""
    out, buf = [], ""
    for line in sql.splitlines(keepends=True):
        if not buf and (not line.strip() or line.lstrip().startswith("--")):
            continue
        buf += line
        if sqlite3.complete_statement(buf):
            out.append(buf.strip())
            buf = ""
    if buf.strip():
        raise MigrationError("SQL de migración incompleto")
    return out


def migrate(conn: sqlite3.Connection) -> list[int]:
    """Aplica las migraciones pendientes. Requiere una conexión en modo autocommit
    (`isolation_level=None`). Devuelve las versiones aplicadas."""
    current = schema_version(conn)
    if current > LATEST_VERSION:
        raise MigrationError(f"la base tiene el esquema v{current}, más nuevo que el que conoce "
                             f"esta versión de MIIA (v{LATEST_VERSION})")
    applied = []
    for version, _desc, sql in MIGRATIONS:
        if version <= current:
            continue
        conn.execute("BEGIN IMMEDIATE")
        try:
            for stmt in _statements(sql):
                conn.execute(stmt)
            # PRAGMA user_version escribe la cabecera dentro de la misma transacción.
            conn.execute(f"PRAGMA user_version = {int(version)}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        applied.append(version)
    return applied
