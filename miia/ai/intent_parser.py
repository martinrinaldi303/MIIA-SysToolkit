"""Texto → Intent (`schemas/intent.schema.json`). ADR 0002.

Backends del MVP:
- `RulesBackend`: palabras clave del catálogo (tools/intents.json), sin IA.
- `manual_intent`: el usuario elige la intención o la herramienta (modo experto).
El backend `llm` llega en la Fase 4 y devuelve exactamente el mismo contrato.

Los argumentos extraídos del texto (p. ej. `/dev/sda`) son solo candidatos: el planner
descarta los que ninguna herramienta acepta y el núcleo los valida antes de ejecutar.
"""

from __future__ import annotations

import re
import unicodedata

from miia import i18n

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


# Pedidos que MIIA no hace (formatear, borrar): sin esto, "formateá el disco" caía en el
# resumen de discos por la palabra "disco". Solo la forma de orden: "recuperá archivos de
# un disco formateado", "los que borré" y "antes de formatear, un respaldo" siguen siendo
# pedidos válidos (por eso no van los infinitivos).
REFUSED_WORDS = frozenset({"formatea", "formateame", "formatealo", "formateala", "format", "wipe", "borra",
                           "borrame", "borralo", "borrala", "elimina", "eliminame", "delete", "erase", "reformat"})
REFUSED_REPLY = ("Eso no lo hago: MIIA no formatea discos ni borra datos. Si querés salvar lo que hay antes,\n"
                 "pedí «hacé un respaldo» o «copia forense». Lo que sí hago: preguntame «qué podés hacer».")


def is_refused(text: str) -> bool:
    return bool(REFUSED_WORDS & set(normalize(text)))


# Errores de tipeo (ADR 0027): «harwared» → «hardware». Con el modelo chico la IA ya no elige
# tareas, así que lo tienen que resolver las reglas. Las palabras cortas no se corrigen:
# a una letra de «red» hay demasiadas palabras comunes.
MIN_TYPO_LEN = 5


def _edits(a: str, b: str, limit: int) -> int:
    """Distancia de edición (agregar, quitar, cambiar o cruzar dos letras vecinas); `limit` + 1 si la supera."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before: list[int] = []
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        row = [i]
        for j, cb in enumerate(b, 1):
            cost = min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cost = min(cost, before[j - 2] + 1)
            row.append(cost)
        before, prev = prev, row
    return min(prev[-1], limit + 1)


def _typo_distance(token: str, word: str) -> int | None:
    """Cambios entre lo escrito y una palabra del catálogo, o None si no se parecen lo suficiente:
    misma inicial, y un cambio (dos si las dos tienen 8 letras o más)."""
    stem = word.rstrip("*")
    if min(len(token), len(stem)) < MIN_TYPO_LEN or token[0] != stem[0]:
        return None
    longer, shorter = max(token, stem, key=len), min(token, stem, key=len)
    if longer in (shorter + "s", shorter + "es"):
        return None    # singular y plural no son un error: «¿qué es un proceso?» no pide los procesos
    limit = 2 if min(len(token), len(stem)) >= 8 else 1
    written = {token} if word == stem else {token[:n] for n in (len(stem) - 1, len(stem), len(stem) + 1)}
    best = min(_edits(w, stem, limit) for w in written)
    return best if best <= limit else None


class RulesBackend:
    def __init__(self, intents: dict[str, dict], english: dict[str, list[str]] | None = None):
        self.intents = intents
        self.keywords = {i: e["keywords"] + [k for k in (english or {}).get(i, []) if k not in e["keywords"]]
                         for i, e in intents.items()}
        self._spanish = {w for e in intents.values() for k in e["keywords"] for w in k.split()}
        self._all = {w for ks in self.keywords.values() for k in ks for w in k.split()}

    @property
    def vocabulary(self) -> list[str]:
        """Palabras para corregir errores de tipeo. Las inglesas, solo con MIIA en inglés: en español
        convertirían en error palabras que están bien escritas."""
        return sorted(self._all if i18n.language() == "en" else self._spanish)

    def _corrections(self, text: str) -> dict[str, list[str]]:
        """Palabra escrita → palabras clave más parecidas (con su `*`). Solo si tal como está escrito no
        coincide nada: un pedido que ya se entiende no cambia."""
        tokens = normalize(text)
        if self._scores(tokens):
            return {}
        found: dict[str, list[str]] = {}
        for token in dict.fromkeys(tokens):
            if any(_typo_distance(token, w) == 1 for w in REFUSED_WORDS):
                return {}    # puede ser «formatea» mal escrito: no se adivina una tarea
            if any(_word_matches(w, [token]) for w in self.vocabulary):
                continue
            near = [(d, w) for w in self.vocabulary if (d := _typo_distance(token, w)) is not None]
            if near:
                best = min(near)[0]
                found[token] = sorted((w for d, w in near if d == best),
                                      key=lambda w: (w.endswith("*"), abs(len(w) - len(token)), w))
        return found

    def typos(self, text: str) -> dict[str, str]:
        """Lo que las reglas corrigieron y contó para elegir, para mostrárselo al usuario."""
        fixes = self._corrections(text)
        if not fixes:
            return {}
        tokens = self._fixed_tokens(text, fixes)
        scores = self._scores(tokens)
        best = max(scores.values(), default=0)
        used = {w for i, s in scores.items() if s == best for k in self.keywords[i]
                if keyword_score(k, tokens) for w in k.split()}
        shown = {token: next((w for w in words if w in used), None) for token, words in fixes.items()}
        return {token: w.rstrip("*") for token, w in shown.items() if w}

    @staticmethod
    def _fixed_tokens(text: str, fixes: dict[str, list[str]]) -> list[str]:
        return normalize(text) + [w.rstrip("*") for words in fixes.values() for w in words]

    def scores(self, text: str) -> dict[str, int]:
        return self._scores(self._fixed_tokens(text, self._corrections(text)))

    def _scores(self, tokens: list[str]) -> dict[str, int]:
        result = {}
        for intent_id, keywords in self.keywords.items():
            score = sum(keyword_score(k, tokens) for k in keywords)
            if score:
                result[intent_id] = score
        return result

    def parse(self, text: str) -> dict:
        args = {}
        device = _DEVICE_RE.search(text)
        if device:
            args["device"] = device.group(0)

        if is_refused(text):
            return {"intent": "none", "args": {}, "source": "rules", "confidence": 0.0,
                    "rationale": "MIIA no formatea, no borra ni elimina datos"}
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
