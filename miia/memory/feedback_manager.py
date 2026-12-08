"""Feedback del usuario sobre diagnósticos y soluciones.

Es el único camino para que algo gane confianza: una solución pasa a `verified` solo
cuando el usuario dice que funcionó, y en ese mismo momento se consolida como
conocimiento `validated`. La base lo hace cumplir con un trigger, así que ni un bug
ni la IA pueden saltearlo.
"""

from __future__ import annotations

from miia.core.audit import utc_now
from miia.database.database_manager import Store, clip_untrusted
from miia.memory.knowledge_manager import promote_in

MAX_COMMENT_CHARS = 2000
MAX_SOLUTION_CHARS = 2000
DIAGNOSTIC_VERDICTS = frozenset({"confirmed", "rejected", "correction"})


class FeedbackError(Exception):
    pass


def _user_text(text: str | None, limit: int) -> str | None:
    clean = clip_untrusted(text, limit)
    return clean.strip() or None if clean else None


def _exists(conn, table: str, row_id: int) -> bool:
    return conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (int(row_id),)).fetchone() is not None


def review_diagnostic(store: Store, session_id: str, diagnostic_id: int, verdict: str,
                      comment: str | None = None) -> int | None:
    """El usuario confirma, rechaza o corrige un diagnóstico (con texto si corrige)."""
    if verdict not in DIAGNOSTIC_VERDICTS:
        raise FeedbackError(f"veredicto inválido: {verdict}")
    text = _user_text(comment, MAX_COMMENT_CHARS)
    if verdict == "correction" and not text:
        raise FeedbackError("una corrección necesita el texto de lo que estaba mal")

    def work(conn):
        if not _exists(conn, "diagnostics", diagnostic_id):
            raise FeedbackError(f"no existe la experiencia #{diagnostic_id}")
        return conn.execute(
            "INSERT INTO feedback (session_id, diagnostic_id, verdict, comment, created_at) VALUES (?, ?, ?, ?, ?)",
            (session_id, int(diagnostic_id), verdict, text, utc_now())).lastrowid
    return store.transaction(work)


def add_solution(store: Store, diagnostic_id: int, description: str, *, source: str = "user",
                 executed: bool = False) -> int | None:
    """Anota una solución para una experiencia. Nace `recommended` o `executed`, nunca
    `verified`: eso solo lo da `report_solution` con el feedback del usuario."""
    text = _user_text(description, MAX_SOLUTION_CHARS)
    if not text:
        raise FeedbackError("la solución necesita una descripción")
    state = "executed" if executed else "recommended"

    def work(conn):
        if not _exists(conn, "diagnostics", diagnostic_id):
            raise FeedbackError(f"no existe la experiencia #{diagnostic_id}")
        now = utc_now()
        return conn.execute(
            "INSERT INTO solutions (diagnostic_id, description, source, state, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)", (int(diagnostic_id), text, source, state, now, now)).lastrowid
    return store.transaction(work)


def report_solution(store: Store, session_id: str, solution_id: int, worked: bool,
                    comment: str | None = None) -> int | None:
    """El usuario informa si la solución funcionó.

    - Funcionó → feedback `worked`, solución `verified` y conocimiento `validated`, todo
      en una transacción. Devuelve el id del conocimiento.
    - No funcionó → feedback `did_not_work` y solución `rejected`. Devuelve None.
    """
    text = _user_text(comment, MAX_COMMENT_CHARS)

    def work(conn):
        if not _exists(conn, "solutions", solution_id):
            raise FeedbackError(f"no existe la solución #{solution_id}")
        now = utc_now()
        conn.execute(
            "INSERT INTO feedback (session_id, solution_id, verdict, comment, created_at) VALUES (?, ?, ?, ?, ?)",
            (session_id, int(solution_id), "worked" if worked else "did_not_work", text, now))
        conn.execute("UPDATE solutions SET state = ?, updated_at = ? WHERE id = ?",
                     ("verified" if worked else "rejected", now, int(solution_id)))
        if worked:
            return promote_in(conn, int(solution_id))
        # Si antes se había verificado y ahora falló, el conocimiento derivado deja de
        # ser validado: no se sigue ofreciendo como verdad comprobada.
        conn.execute("UPDATE knowledge SET trust = 'unvalidated', updated_at = ? "
                     "WHERE solution_id = ? AND trust = 'validated'", (now, int(solution_id)))
        return None
    return store.transaction(work)
