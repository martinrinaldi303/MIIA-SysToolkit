"""Recupera experiencias y conocimiento relacionados con un pedido nuevo.

Puntaje simple y explicable, calculado en Python sobre un conjunto acotado de
candidatos. No usa FTS5 ni embeddings: el volumen de una unidad personal es chico y no
está verificado que el SQLite de cada ISO traiga FTS5. Si la búsqueda por texto no
alcanza, en la Fase 4 se evalúan los embeddings locales (ver roadmap).

Lo recuperado es dato no confiable: quien lo muestre lo sanitiza, y en la Fase 4 se
entrega al modelo marcado como tal.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

MAX_CANDIDATES = 300
MIN_SCORE = 2.0
# Con otra intención, tiene que coincidir la mayor parte del pedido: «el sistema tiene malware»
# ofrecía cualquier experiencia que dijera «sistema» (2026-12-12, equipo real).
MIN_TEXT_OTHER_INTENT = 0.6

# Palabras demasiado comunes para distinguir pedidos (es/en), ya sin tildes.
_STOPWORDS = frozenset("""
que para con por una uno unos unas los las del como esta este esto eso hay tengo quiero necesito
revisar ver mirar hacer anda funciona problema algo tiene the and for with this that what need want
check please mas muy sin pero cuando donde porque
""".split())
_WORD_RE = re.compile(r"[a-z0-9]{3,}")

# Peso de cada señal en el puntaje (ver `score`).
W_INTENT = 3.0
W_TEXT = 4.0
W_SAME_OS = 1.0
W_SAME_HOST = 1.0
W_VERIFIED = 2.0
W_CONFIRMED = 1.0

_TRUST_ORDER = {"validated": 0, "reference": 1, "unvalidated": 2}


def tokens(text: str | None) -> frozenset[str]:
    if not text:
        return frozenset()
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return frozenset(w for w in _WORD_RE.findall(plain) if w not in _STOPWORDS)


def overlap(a: frozenset[str], b: frozenset[str]) -> float:
    """Proporción de las palabras del pedido que aparecen en el candidato (0..1)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a)


@dataclass
class Experience:
    diagnostic_id: int
    session_id: str
    created_at: str
    intent: str | None
    problem: str
    summary: str
    os_name: str | None
    adapter: str
    review: str  # confirmed | corrected | unreviewed (las rechazadas no se recuperan)
    correction: str | None
    solutions: list[dict] = field(default_factory=list)
    score: float = 0.0

    @property
    def verified_solutions(self) -> list[dict]:
        return [s for s in self.solutions if s["state"] == "verified"]


@dataclass
class KnowledgeHit:
    knowledge_id: int
    title: str
    body: str
    trust: str
    category: str | None
    score: float = 0.0


def _latest_review(conn, diagnostic_id: int) -> tuple[str, str | None]:
    row = conn.execute("SELECT verdict, comment FROM feedback WHERE diagnostic_id = ? "
                       "ORDER BY created_at DESC, id DESC LIMIT 1", (diagnostic_id,)).fetchone()
    if row is None:
        return "unreviewed", None
    verdict, comment = row
    return {"confirmed": "confirmed", "rejected": "rejected", "correction": "corrected"}[verdict], comment


def _solutions(conn, diagnostic_id: int) -> list[dict]:
    rows = conn.execute("SELECT id, description, state, source FROM solutions WHERE diagnostic_id = ? "
                        "ORDER BY id", (diagnostic_id,)).fetchall()
    return [dict(zip(("id", "description", "state", "source"), r)) for r in rows]


def load_experience(conn, diagnostic_id: int) -> Experience | None:
    row = conn.execute(
        "SELECT d.id, d.session_id, d.created_at, d.intent, d.problem, d.summary, e.os_name, e.adapter "
        "FROM diagnostics d JOIN sessions s ON s.id = d.session_id "
        "JOIN environments e ON e.id = s.environment_id WHERE d.id = ?", (int(diagnostic_id),)).fetchone()
    if row is None:
        return None
    review, correction = _latest_review(conn, row[0])
    return Experience(*row, review=review, correction=correction, solutions=_solutions(conn, row[0]))


def find_experiences(conn, *, intent: str | None, request: str | None, os_id: str | None = None,
                     host_id: str | None = None, exclude_session: str | None = None,
                     limit: int = 3) -> list[Experience]:
    """Experiencias de sesiones anteriores ordenadas por relevancia.

    Señales: misma intención, palabras en común con el pedido, mismo sistema, mismo
    equipo, soluciones verificadas y confirmación del usuario. Las experiencias que el
    usuario rechazó no se recuperan. Hace falta al menos la intención o texto en común.
    """
    query = tokens(request)
    rows = conn.execute(
        "SELECT d.id, d.intent, d.problem, d.summary, e.os_id, e.host_id, "
        "EXISTS (SELECT 1 FROM solutions s WHERE s.diagnostic_id = d.id AND s.state = 'verified') "
        "FROM diagnostics d JOIN sessions s ON s.id = d.session_id "
        "JOIN environments e ON e.id = s.environment_id "
        "WHERE (? IS NULL OR d.session_id <> ?) ORDER BY d.created_at DESC, d.id DESC LIMIT ?",
        (exclude_session, exclude_session, MAX_CANDIDATES)).fetchall()
    scored = []
    for diag_id, d_intent, problem, summary, d_os, d_host, has_verified in rows:
        same_intent = intent is not None and d_intent == intent
        text = overlap(query, tokens(f"{problem} {summary}"))
        if not same_intent and (text == 0 or (intent is not None and text < MIN_TEXT_OTHER_INTENT)):
            continue
        review, _ = _latest_review(conn, diag_id)
        if review == "rejected":
            continue
        score = (W_INTENT * same_intent + W_TEXT * text + W_SAME_OS * (os_id is not None and d_os == os_id)
                 + W_SAME_HOST * (host_id is not None and d_host == host_id)
                 + W_VERIFIED * bool(has_verified) + W_CONFIRMED * (review == "confirmed"))
        if score >= MIN_SCORE:
            scored.append((score, diag_id))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    out = []
    for score, diag_id in scored[:limit]:
        exp = load_experience(conn, diag_id)
        if exp is not None:
            exp.score = round(score, 2)
            out.append(exp)
    return out


def find_knowledge(conn, *, intent: str | None, request: str | None, limit: int = 3) -> list[KnowledgeHit]:
    """Conocimiento relacionado. Primero lo validado, después referencias y notas."""
    query = tokens(request)
    rows = conn.execute("SELECT id, title, body, trust, category FROM knowledge "
                        "ORDER BY updated_at DESC, id DESC LIMIT ?", (MAX_CANDIDATES,)).fetchall()
    hits = []
    for kid, title, body, trust, category in rows:
        same_intent = intent is not None and category == intent
        text = overlap(query, tokens(f"{title} {body}"))
        score = W_INTENT * same_intent + W_TEXT * text
        if score >= MIN_SCORE:
            hits.append(KnowledgeHit(kid, title, body, trust, category, round(score, 2)))
    hits.sort(key=lambda h: (_TRUST_ORDER[h.trust], -h.score, -h.knowledge_id))
    return hits[:limit]


def search(conn, text: str, limit: int = 10) -> tuple[list[Experience], list[KnowledgeHit]]:
    """Búsqueda libre por texto (comando `/memoria buscar`), en todas las sesiones."""
    return (find_experiences(conn, intent=None, request=text, limit=limit),
            find_knowledge(conn, intent=None, request=text, limit=limit))
