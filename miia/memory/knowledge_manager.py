"""Memoria semántica: conocimiento técnico consolidado (tabla `knowledge`).

Tres niveles de confianza, que la base hace cumplir (CHECK + trigger):
- `validated`: solo nace de una solución que el usuario verificó (`promote_in`).
- `reference`: documentación que el usuario importó a mano. Se muestra como referencia,
  no como verdad comprobada.
- `unvalidated`: notas sueltas del usuario.
Nada generado por la IA ni leído de una terminal entra acá por sí solo.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from miia.core.audit import utc_now
from miia.core.paths import is_excluded
from miia.core.textsafe import sanitize_text
from miia.database.database_manager import Store, clip_untrusted

MAX_TITLE_CHARS = 200
MAX_BODY_CHARS = 20000
MAX_DOCUMENT_BYTES = 256 * 1024
DOCUMENT_SUFFIXES = frozenset({".txt", ".md", ".log", ".conf", ".cfg", ".ini"})


class KnowledgeError(Exception):
    pass


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _insert(conn, title: str, body: str, category: str | None, origin: str, trust: str,
            solution_id: int | None) -> int | None:
    """Inserta y devuelve el id. Si ya existe el mismo contenido devuelve el id existente."""
    now = utc_now()
    digest = _sha(body)
    conn.execute(
        "INSERT INTO knowledge (title, body, category, origin, trust, solution_id, content_sha256, "
        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (content_sha256) DO NOTHING",
        (title, body, category, origin, trust, solution_id, digest, now, now))
    row = conn.execute("SELECT id FROM knowledge WHERE content_sha256 = ?", (digest,)).fetchone()
    return row[0] if row else None


def promote_in(conn, solution_id: int) -> int | None:
    """Consolida una solución verificada como conocimiento `validated`.

    Se llama dentro de la misma transacción que la verifica: o quedan las dos cosas o
    ninguna. El trigger de la base rechaza la promoción si la solución no está verificada.
    """
    row = conn.execute(
        "SELECT s.description, d.problem, d.summary, d.intent, e.os_name, e.adapter "
        "FROM solutions s JOIN diagnostics d ON d.id = s.diagnostic_id "
        "JOIN sessions x ON x.id = d.session_id JOIN environments e ON e.id = x.environment_id "
        "WHERE s.id = ?", (solution_id,)).fetchone()
    if row is None:
        return None
    description, problem, summary, intent, os_name, adapter = row
    body = (f"Problema: {problem}\n"
            f"Lo observado:\n{summary}\n"
            f"Solución verificada por el usuario: {description}\n"
            f"Entorno: {os_name or 'desconocido'} (adaptador {adapter})")
    kid = _insert(conn, problem[:MAX_TITLE_CHARS], body, intent, "verified_solution", "validated", solution_id)
    # Si ya existía (verificada, después rechazada y verificada otra vez), vuelve a validarse.
    conn.execute("UPDATE knowledge SET trust = 'validated', updated_at = ? "
                 "WHERE id = ? AND origin = 'verified_solution' AND trust <> 'validated'", (utc_now(), kid))
    return kid


def add_note(store: Store, title: str, body: str, category: str | None = None) -> int | None:
    title_c = (clip_untrusted(title, MAX_TITLE_CHARS) or "").strip()
    body_c = (clip_untrusted(body, MAX_BODY_CHARS) or "").strip()
    if not title_c or not body_c:
        raise KnowledgeError("la nota necesita título y texto")
    return store.transaction(lambda c: _insert(c, title_c, body_c, category, "user_note", "unvalidated", None))


def import_document(store: Store, path: str, excluded: tuple[str, ...], category: str | None = None) -> int | None:
    """Importa un documento de texto elegido por el usuario como `reference`.

    Respeta las rutas excluidas (claves, `.ssh`, secreto) también después de
    resolver enlaces, y solo acepta texto UTF-8 de tamaño acotado.
    """
    if is_excluded(path, excluded):
        raise KnowledgeError("esa ruta está excluida por la configuración")
    try:
        real = Path(os.path.realpath(path))
    except OSError as exc:
        raise KnowledgeError(f"ruta inválida: {exc}") from exc
    if is_excluded(str(real), excluded):
        raise KnowledgeError("esa ruta apunta a una ubicación excluida por la configuración")
    if real.suffix.lower() not in DOCUMENT_SUFFIXES:
        raise KnowledgeError("solo se importan documentos de texto: " + ", ".join(sorted(DOCUMENT_SUFFIXES)))
    try:
        if not real.is_file():
            raise KnowledgeError("no es un archivo")
        if real.stat().st_size > MAX_DOCUMENT_BYTES:
            raise KnowledgeError(f"el archivo supera {MAX_DOCUMENT_BYTES // 1024} KiB")
        raw = real.read_bytes()
    except OSError as exc:
        raise KnowledgeError(f"no se pudo leer: {exc}") from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise KnowledgeError("el archivo no es texto UTF-8") from exc
    body = sanitize_text(text).strip()
    if not body:
        raise KnowledgeError("el archivo está vacío")
    title = sanitize_text(real.name)[:MAX_TITLE_CHARS]
    return store.transaction(lambda c: _insert(c, title, body[:MAX_BODY_CHARS], category,
                                               "user_document", "reference", None))


def list_knowledge(store: Store, limit: int = 20) -> list[dict]:
    keys = ("id", "title", "trust", "origin", "category", "created_at")

    def query(conn):
        rows = conn.execute("SELECT id, title, trust, origin, category, created_at FROM knowledge "
                            "ORDER BY created_at DESC, id DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(zip(keys, r)) for r in rows]
    return store.read(query, [])


def get_knowledge(store: Store, knowledge_id: int) -> dict | None:
    keys = ("id", "title", "body", "trust", "origin", "category", "created_at")

    def query(conn):
        row = conn.execute("SELECT id, title, body, trust, origin, category, created_at FROM knowledge "
                           "WHERE id = ?", (int(knowledge_id),)).fetchone()
        return dict(zip(keys, row)) if row else None
    return store.read(query)


def delete_knowledge(store: Store, knowledge_id: int) -> bool:
    return bool(store.transaction(
        lambda c: c.execute("DELETE FROM knowledge WHERE id = ?", (int(knowledge_id),)).rowcount))
