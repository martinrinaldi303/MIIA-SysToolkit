"""Convierte lo que pasó en una consulta en una experiencia **observada**.

Solo registra hechos: qué se pidió, qué herramientas corrieron, con qué resultado y
los campos de resumen de cada manifiesto. No interpreta nada. La interpretación es un
diagnóstico `proposed` (reglas o LLM, Fase 4) y nunca se mezcla con lo observado.
"""

from __future__ import annotations

from dataclasses import dataclass

from miia.core.audit import utc_now
from miia.core.textsafe import redact
from miia.core.tool_registry import Tool, summarize
from miia.database.database_manager import Store, clip_untrusted

# Pasos que no llegaron a ejecutarse: no aportan evidencia sobre el sistema.
NOT_RUN = frozenset({"denied", "cancelled"})
MAX_PROBLEM_CHARS = 500
MAX_SUMMARY_CHARS = 4000


@dataclass(frozen=True)
class Step:
    tool: Tool
    result: dict
    execution_id: int | None


def _value(value) -> str:
    return str(value) if not isinstance(value, bool) else ("sí" if value else "no")


def summarize_steps(steps: list[Step]) -> str:
    """Una línea por paso: `herramienta: estado · campo=valor ...`, redactada."""
    lines = []
    for step in steps:
        res = step.result
        parts = [f"{step.tool.id}: {res['status']}"]
        if res.get("exit_code") not in (None, 0):
            parts.append(f"código {res['exit_code']}")
        fields = redact(dict(summarize(step.tool, res)))
        parts += [f"{k}={_value(v)}" for k, v in fields.items()]
        if res.get("truncated"):
            parts.append("salida truncada")
        lines.append(" · ".join(parts))
    return "\n".join(lines)


def collect(store: Store, session_id: str, intent: dict, request: str | None, intent_summary: str | None,
            steps: list[Step]) -> int | None:
    """Registra la experiencia observada y su evidencia. Devuelve el id del diagnóstico,
    o None si ningún paso llegó a ejecutarse (o la base no está disponible)."""
    ran = [s for s in steps if s.result["status"] not in NOT_RUN]
    if not ran:
        return None
    problem = (clip_untrusted(request, MAX_PROBLEM_CHARS) or intent_summary or intent["intent"])
    summary = clip_untrusted(summarize_steps(ran), MAX_SUMMARY_CHARS) or "(sin datos)"

    def work(conn):
        diag_id = conn.execute(
            "INSERT INTO diagnostics (session_id, intent, problem, summary, kind, source, created_at) "
            "VALUES (?, ?, ?, ?, 'observed', 'tool', ?)",
            (session_id, intent["intent"], problem, summary, utc_now())).lastrowid
        for step in ran:
            if step.execution_id is not None:
                conn.execute("INSERT OR IGNORE INTO diagnostic_evidence (diagnostic_id, execution_id) VALUES (?, ?)",
                             (diag_id, step.execution_id))
        return diag_id
    return store.transaction(work)
