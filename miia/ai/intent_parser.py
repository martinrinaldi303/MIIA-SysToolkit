"""Texto → Intent (`schemas/intent.schema.json`). ADR 0002.

Backends del MVP:
- `RulesBackend`: palabras clave del catálogo (tools/intents.json), sin IA.
- `manual_intent`: el usuario elige la intención o la herramienta (modo experto).
El backend `llm` llega en la Fase 3 y devuelve exactamente el mismo contrato.

Los argumentos extraídos del texto (p. ej. `/dev/sda`) son solo candidatos: el planner
descarta los que ninguna herramienta acepta y el núcleo los valida antes de ejecutar.
"""

from __future__ import annotations

import re
import unicodedata

_DEVICE_RE = re.compile(r"/dev/[a-z0-9]{2,16}")


def normalize(text: str) -> list[str]:
    """Minúsculas, sin tildes y separado en palabras [a-z0-9]."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    ascii_text = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", ascii_text)


def _word_matches(pattern: str, tokens: list[str]) -> bool:
    if pattern.endswith("*"):
        prefix = pattern[:-1]
        return any(t.startswith(prefix) for t in tokens)
    return pattern in tokens


def keyword_score(keyword: str, tokens: list[str]) -> int:
    """Cantidad de palabras de la frase si TODAS aparecen en el texto; si no, 0."""
    words = keyword.split()
    return len(words) if all(_word_matches(w, tokens) for w in words) else 0


class RulesBackend:
    def __init__(self, intents: dict[str, dict]):
        self.intents = intents

    def scores(self, text: str) -> dict[str, int]:
        tokens = normalize(text)
        result = {}
        for intent_id, entry in self.intents.items():
            score = sum(keyword_score(k, tokens) for k in entry["keywords"])
            if score:
                result[intent_id] = score
        return result

    def parse(self, text: str) -> dict:
        args = {}
        device = _DEVICE_RE.search(text)
        if device:
            args["device"] = device.group(0)

        scores = self.scores(text)
        if not scores:
            return {"intent": "none", "args": {}, "source": "rules", "confidence": 0.0,
                    "rationale": "ninguna palabra clave coincide con el catálogo"}
        best = max(scores.values())
        top = sorted(i for i, s in scores.items() if s == best)
        if len(top) > 1:
            options = "; ".join(f"{i} ({self.intents[i]['summary']['es']})" for i in top)
            return {"intent": "clarify", "args": {}, "source": "rules", "confidence": 0.0,
                    "question": f"¿Cuál de estas opciones necesitás? {options}"[:300],
                    "rationale": "empate entre intenciones"}
        total = sum(scores.values())
        return {"intent": top[0], "args": args, "source": "rules",
                "confidence": round(best / total, 2),
                "rationale": f"coincidencia de palabras clave (puntaje {best})"}


def manual_intent(intent_id: str, args: dict | None = None) -> dict:
    return {"intent": intent_id, "args": dict(args or {}), "source": "manual", "confidence": 1.0}
