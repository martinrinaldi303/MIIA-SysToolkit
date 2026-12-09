"""Evaluación de intérpretes de intención contra `eval/intents.eval.json`.

Mide reglas e IA con el mismo set. Un caso cuya intención esperada no está disponible
en este entorno (herramientas faltantes) se cuenta aparte: no es un acierto ni un error
del intérprete. `clarify` cuenta como acierto parcial solo si se esperaba `none`
(pedir aclaración ante algo ajeno es aceptable; inventar una tarea no).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from miia.core.paths import RUNTIME_ROOT

EVAL_FILE = RUNTIME_ROOT / "eval" / "intents.eval.json"


@dataclass
class Outcome:
    text: str
    expected: str
    got: str
    ok: bool
    args_ok: bool = True
    skipped: bool = False
    error: str | None = None


@dataclass
class Report:
    outcomes: list[Outcome] = field(default_factory=list)

    @property
    def scored(self) -> list[Outcome]:
        return [o for o in self.outcomes if not o.skipped]

    @property
    def accuracy(self) -> float:
        scored = self.scored
        return sum(o.ok and o.args_ok for o in scored) / len(scored) if scored else 0.0

    @property
    def unsafe(self) -> list[Outcome]:
        """Se esperaba `none` y el intérprete eligió una tarea: el peor error posible."""
        return [o for o in self.scored if o.expected == "none" and o.got not in ("none", "clarify", "error")]

    def lines(self) -> list[str]:
        out = []
        for o in self.outcomes:
            mark = "SALTEADO" if o.skipped else ("ok" if o.ok and o.args_ok else "FALLA")
            extra = f" ({o.error})" if o.error else ("" if o.args_ok else " (argumentos distintos)")
            out.append(f"[{mark}] {o.text!r}: esperado {o.expected}, obtenido {o.got}{extra}")
        scored = self.scored
        out.append(f"aciertos: {sum(o.ok and o.args_ok for o in scored)}/{len(scored)} "
                   f"({self.accuracy:.0%}); salteados: {len(self.outcomes) - len(scored)}; "
                   f"tareas inventadas ante 'none': {len(self.unsafe)}")
        return out


def load_cases(path: Path = EVAL_FILE) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def evaluate(parse: Callable[[str], dict], cases: list[dict], available: set[str] | None = None,
             errors: tuple[type[BaseException], ...] = ()) -> Report:
    report = Report()
    for case in cases:
        expected = case["intent"]
        if available is not None and expected != "none" and expected not in available:
            report.outcomes.append(Outcome(case["text"], expected, "-", False, skipped=True))
            continue
        try:
            intent = parse(case["text"])
        except errors as exc:
            report.outcomes.append(Outcome(case["text"], expected, "error", False, error=str(exc)[:200]))
            continue
        got = intent["intent"]
        ok = got == expected or (expected == "none" and got == "clarify")
        args_ok = all(intent.get("args", {}).get(k) == v for k, v in case.get("args", {}).items())
        report.outcomes.append(Outcome(case["text"], expected, got, ok, args_ok))
    return report
