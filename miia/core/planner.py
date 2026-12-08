"""Planner: Intent → Plan (`schemas/plan.schema.json`).

Determinista: usa solo el catálogo de intenciones y las herramientas disponibles en
este entorno. No valida valores de argumentos (eso pasa justo antes de ejecutar,
porque un paso puede depender de lo que mostró el anterior, p. ej. elegir un disco
después de listar los discos). Sí rechaza argumentos que ninguna herramienta del
plan declara.
"""

from __future__ import annotations

import secrets

from miia.core.config import Config
from miia.core.policy_engine import decide
from miia.core.tool_registry import Registry


class PlanError(Exception):
    pass


def _new_plan_id() -> str:
    return secrets.token_hex(6)


def _build(intent_id: str, tool_ids: list[str], args: dict, source: str,
           registry: Registry, context: dict, config: Config) -> dict:
    steps, unavailable = [], []
    known_params: set[str] = set()
    for tool_id in tool_ids:
        tool = registry.tools[tool_id]
        avail = registry.availability(tool, context)
        params = {p["name"] for p in tool.parameters}
        known_params |= params
        if avail.status != "available":
            entry = {"tool_id": tool_id, "reason": avail.reason}
            if avail.missing:
                entry["missing"] = list(avail.missing)
            unavailable.append(entry)
            continue
        step_args = {k: v for k, v in args.items() if k in params}
        decision = decide(tool.manifest, context, config, source)
        steps.append({"step": len(steps) + 1, "tool_id": tool_id, "args": step_args,
                      "decision": decision.as_dict()})
    unknown = sorted(set(args) - known_params)
    # Las reglas extraen candidatos del texto (p. ej. un /dev/sdX mencionado al pasar):
    # si no aplican, se descartan. Para llm y manual, un argumento desconocido es un error.
    if unknown and source != "rules":
        raise PlanError("argumentos que ninguna herramienta del plan acepta: " + ", ".join(unknown))
    return {"plan_id": _new_plan_id(), "intent": intent_id, "steps": steps, "unavailable": unavailable}


def plan_for_intent(intent: dict, registry: Registry, context: dict, config: Config) -> dict:
    intent_id = intent["intent"]
    if intent_id in ("clarify", "none"):
        raise PlanError("la intención no es ejecutable")
    entry = registry.intents.get(intent_id)
    if entry is None:
        raise PlanError(f"intención desconocida: {intent_id}")
    return _build(intent_id, entry["tools"], intent["args"], intent["source"], registry, context, config)


def plan_for_tool(tool_id: str, args: dict, registry: Registry, context: dict, config: Config) -> dict:
    """Modo experto: el usuario elige una herramienta concreta (origen 'manual')."""
    if tool_id not in registry.tools:
        raise PlanError(f"herramienta desconocida: {tool_id}")
    return _build(tool_id, [tool_id], args, "manual", registry, context, config)
