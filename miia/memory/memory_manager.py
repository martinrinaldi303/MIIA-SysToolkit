"""Fachada de la memoria. La usan la sesión y la interfaz; nadie más toca las tablas.

Cuatro capas (pedido, sección 10):
- **De sesión**: lo que pasó en esta ejecución de MIIA. Vive en RAM (`Session.entries`)
  y alimenta el informe.
- **Episódica**: experiencias de sesiones anteriores (`diagnostics` + `executions`),
  en cualquier distro y con cualquier modelo.
- **Semántica**: conocimiento consolidado (`knowledge`), con su nivel de confianza.
- **Contexto del entorno**: lo detectado ahora (`EnvironmentContext`), y su historia
  en `environments`.

Guardar o recuperar no modifica ningún modelo: esto es memoria, no entrenamiento.
"""

from __future__ import annotations

from miia.database.database_manager import Store, StoreRejected
from miia.memory import experience_collector, feedback_manager, knowledge_manager, retrieval_engine
from miia.memory.experience_collector import Step
from miia.memory.feedback_manager import FeedbackError
from miia.memory.knowledge_manager import KnowledgeError
from miia.memory.retrieval_engine import Experience, KnowledgeHit

# Errores causados por el dato o el pedido del usuario: la interfaz los muestra tal cual.
USER_ERRORS = (StoreRejected, FeedbackError, KnowledgeError)

__all__ = ["MemoryManager", "Step", "Experience", "KnowledgeHit", "USER_ERRORS"]


class MemoryManager:
    def __init__(self, store: Store, excluded: tuple[str, ...] = ()):
        self.store = store
        self.excluded = excluded

    @property
    def available(self) -> bool:
        return self.store.conn is not None

    # --- episódica ------------------------------------------------------------------
    def remember(self, session_id: str, intent: dict, request: str | None, intent_summary: str | None,
                 steps: list[Step]) -> int | None:
        return experience_collector.collect(self.store, session_id, intent, request, intent_summary, steps)

    # Las lecturas pasan por `store.read`: si la unidad se desconecta o la base no se
    # puede leer, el almacén queda degradado y se devuelve "sin resultados".
    def recall(self, *, intent: str | None, request: str | None, context: dict, host_id: str | None,
               session_id: str | None, limit: int = 3) -> tuple[list[Experience], list[KnowledgeHit]]:
        def query(conn):
            experiences = retrieval_engine.find_experiences(
                conn, intent=intent, request=request, os_id=context["os"].get("id"), host_id=host_id,
                exclude_session=session_id, limit=limit)
            knowledge = retrieval_engine.find_knowledge(conn, intent=intent, request=request, limit=limit)
            return experiences, knowledge
        return self.store.read(query, ([], []))

    def recent_experiences(self, limit: int = 10) -> list[Experience]:
        def query(conn):
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM diagnostics ORDER BY created_at DESC, id DESC LIMIT ?", (int(limit),))]
            return [e for e in (retrieval_engine.load_experience(conn, i) for i in ids) if e is not None]
        return self.store.read(query, [])

    def experience(self, diagnostic_id: int) -> tuple[Experience | None, list[dict]]:
        """La experiencia y su evidencia (pasos que la sustentan)."""
        def query(conn):
            exp = retrieval_engine.load_experience(conn, diagnostic_id)
            if exp is None:
                return None, []
            rows = conn.execute(
                "SELECT x.id, x.tool_id, x.status, x.started_at, x.summary_json FROM diagnostic_evidence de "
                "JOIN executions x ON x.id = de.execution_id WHERE de.diagnostic_id = ? ORDER BY x.step",
                (int(diagnostic_id),)).fetchall()
            keys = ("execution_id", "tool_id", "status", "started_at", "summary_json")
            return exp, [dict(zip(keys, r)) for r in rows]
        return self.store.read(query, (None, []))

    def search(self, text: str, limit: int = 10) -> tuple[list[Experience], list[KnowledgeHit]]:
        return self.store.read(lambda conn: retrieval_engine.search(conn, text, limit), ([], []))

    def delete_session(self, session_id: str) -> bool:
        return self.store.delete_session(session_id)

    # --- feedback -------------------------------------------------------------------
    def review(self, session_id: str, diagnostic_id: int, verdict: str, comment: str | None = None) -> int | None:
        return feedback_manager.review_diagnostic(self.store, session_id, diagnostic_id, verdict, comment)

    def add_solution(self, diagnostic_id: int, description: str, *, executed: bool) -> int | None:
        return feedback_manager.add_solution(self.store, diagnostic_id, description, source="user", executed=executed)

    def report_solution(self, session_id: str, solution_id: int, worked: bool, comment: str | None = None):
        return feedback_manager.report_solution(self.store, session_id, solution_id, worked, comment)

    # --- semántica ------------------------------------------------------------------
    def add_note(self, title: str, body: str, category: str | None = None) -> int | None:
        return knowledge_manager.add_note(self.store, title, body, category)

    def import_document(self, path: str, category: str | None = None) -> int | None:
        return knowledge_manager.import_document(self.store, path, self.excluded, category)

    def knowledge(self, limit: int = 20) -> list[dict]:
        return knowledge_manager.list_knowledge(self.store, limit)

    def knowledge_item(self, knowledge_id: int) -> dict | None:
        return knowledge_manager.get_knowledge(self.store, knowledge_id)

    def delete_knowledge(self, knowledge_id: int) -> bool:
        return knowledge_manager.delete_knowledge(self.store, knowledge_id)
