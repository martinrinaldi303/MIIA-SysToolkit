"""Idioma de lo que se muestra (ADR 0031).

MIIA trabaja en español por dentro: textos, registros y base de datos. El inglés se aplica al
mostrar, con catálogos `español ⇒ english` en `miia/i18n/<idioma>/*.txt`. Cada `{}` es una parte
variable; en la traducción, `{}` la repite en orden y `{0}`, `{1}` permiten cambiarlo.

Así ningún texto traducido llega a la lógica, la política o los argumentos. Un texto sin
traducción se muestra en español: nunca se pierde información.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

LANGUAGES = {"es": "Español", "en": "English"}
DEFAULT = "es"
ARROW = " ⇒ "
YES = frozenset({"s", "si", "sí", "y", "yes"})     # se aceptan siempre, con cualquier idioma
MAX_LINE = 4000     # una línea más larga es un dato, no un mensaje
MAX_DEPTH = 5
FOLDER = Path(__file__).resolve().parent
SETTING = "idioma"  # archivo en MIIA/config de la unidad: lo escribe el instalador o /idioma

_current = DEFAULT
_LETTER = re.compile(r"[^\W\d_]")
_HOLE = re.compile(r"\{(\d*)\}")
# Lo que antecede a un mensaje y no se traduce: sangría, viñetas, numeración y marcas.
_LEAD = re.compile(r"(?:\s+|\[[+!?-]\] |- |• |→ |#+ |\*\*|\d{1,3}\. |MIIA: |\[MIIA\] |miia: |error: )")


class Catalog:
    def __init__(self, entries: dict[str, str], names: dict[str, str] | None = None, loose: bool = True):
        self.loose = loose      # ¿partir por comas una línea que no coincide entera? En una salida, no
        # Sin espacios al final: los de «Título: » los repone `line`.
        entries = {k.rstrip(): v.rstrip() for k, v in entries.items()}
        self.exact = {k: v for k, v in entries.items() if "{}" not in k} | (names or {})
        templates = []
        for k, v in entries.items():
            if "{}" in k:
                pieces = k.split("{}")
                templates.append((sum(len(p) for p in pieces), pieces, v))
        # Primero la más específica: «{} en {}» no le gana a «montado en {}».
        templates.sort(key=lambda t: -t[0])
        # Las que casi no tienen palabras, como «{} ({})», se prueban después de partir la línea.
        self.templates = [t for t in templates if len(_LETTER.findall("".join(t[1]))) >= 4]
        self.weak = [t for t in templates if t not in self.templates]

    def line(self, text: str, depth: int = 0) -> str:
        if not text or len(text) > MAX_LINE or not _LETTER.search(text):
            return text
        if text in self.exact:
            return self.exact[text]
        end = len(text.rstrip())
        if end < len(text):
            return self.line(text[:end], depth) + text[end:]
        if m := _LEAD.match(text):
            return m[0] + self.line(text[m.end():], depth)
        if depth < MAX_DEPTH:
            split = self.loose or depth
            for found in (self._match(text, self.templates, depth),
                          split and self._split(text, ("  ", " · ", "; "), depth),
                          self._match(text, self.weak, depth),
                          split and self._split(text, (", ",), depth)):
                if found:
                    return found
        return text

    def _match(self, text: str, templates: list, depth: int) -> str | None:
        for size, pieces, english in templates:
            if size < len(text) and (values := _holes(text, pieces)) is not None:
                return _fill(english, [self.line(v, depth + 1) for v in values])
        return None

    def _split(self, text: str, marks: tuple[str, ...], depth: int) -> str | None:
        for mark in marks:
            if mark in text:
                parts = text.split(mark)
                done = [self.line(p, depth + 1) for p in parts]
                if done != parts:
                    return mark.join(done)
        return None

    def text(self, text: str) -> str:
        if text in self.exact:
            return self.exact[text]
        return "\n".join(self.line(ln) for ln in text.split("\n"))


def _holes(text: str, pieces: list[str]) -> list[str] | None:
    """Las partes variables de `text` si cumple la plantilla. Busca de izquierda a derecha, sin
    expresiones regulares: el texto puede venir de una herramienta y no tiene que poder colgar a MIIA."""
    first, last = pieces[0], pieces[-1]
    if not text.startswith(first) or not text.endswith(last) or len(text) < len(first) + len(last):
        return None
    stop, at, values = len(text) - len(last), len(first), []
    for piece in pieces[1:-1]:
        if not piece:
            return None             # dos partes pegadas: no se puede saber dónde termina la primera
        found = text.find(piece, at, stop)
        if found < 0:
            return None
        values.append(text[at:found])
        at = found + len(piece)
    values.append(text[at:stop])
    return values


def _fill(template: str, values: list[str]) -> str:
    order = iter(range(len(values)))
    return _HOLE.sub(lambda m: values[int(m[1]) if m[1] else next(order)], template)


def parse(text: str) -> dict[str, str]:
    entries = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("# "):
            continue
        spanish, arrow, english = line.partition(ARROW)
        if not arrow or spanish in entries:
            raise ValueError(f"línea {n}: {'repetida' if arrow else 'falta la flecha'}: {line[:60]}")
        entries[spanish] = english
    return entries


@functools.cache
def catalog(language: str, *names: str) -> Catalog:
    entries: dict[str, str] = {}
    for name in names:
        entries |= parse((FOLDER / language / f"{name}.txt").read_text(encoding="utf-8"))
    return Catalog(entries, _summaries() if "core" in names else None, loose="tools" not in names)


def _summaries() -> dict[str, str]:
    """Los nombres de tareas y herramientas ya tienen los dos idiomas en sus archivos."""
    from miia.core.paths import TOOLS_DIR
    found = {}
    docs = json.loads((TOOLS_DIR / "intents.json").read_text(encoding="utf-8"))["intents"]
    docs += [json.loads(p.read_text(encoding="utf-8")) for p in sorted(TOOLS_DIR.glob("*/*/tool.json"))]
    for doc in docs:
        es, en = doc["summary"]["es"], doc["summary"]["en"]
        found |= {es: en, es.rstrip("."): en.rstrip(".")}
        found[es[0].lower() + es[1:].rstrip(".")] = en[0].lower() + en[1:].rstrip(".")
    return found


def language() -> str:
    return _current


def set_language(code: str) -> None:
    global _current
    if code not in LANGUAGES:
        raise ValueError(f"idioma desconocido: {code}")
    _current = code


def find_language(text: str) -> str | None:
    """«en», «English» o «inglés» → en."""
    word = text.strip().lower()
    names = {"es": ("es", "español", "espanol", "spanish", "castellano"), "en": ("en", "english", "ingles", "inglés")}
    return next((code for code, known in names.items() if word in known), None)


def tr(text: str) -> str:
    """Un mensaje de MIIA, en el idioma elegido."""
    return text if _current == DEFAULT else catalog(_current, "core").text(text)


def tr_output(text: str) -> str:
    """La salida de una herramienta. Usa solo su catálogo: lo que no es un mensaje (nombres de
    archivos, datos del equipo) queda tal cual."""
    return text if _current == DEFAULT else catalog(_current, "tools").text(text)


def tr_installer(text: str) -> str:
    return text if _current == DEFAULT else catalog(_current, "installer").text(text)


def load(config_dir: Path) -> str | None:
    try:
        return find_language((config_dir / SETTING).read_text(encoding="utf-8")[:20])
    except (OSError, UnicodeDecodeError):
        return None


def save(config_dir: Path, code: str) -> None:
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / SETTING).write_text(code + "\n", encoding="utf-8", newline="\n")
