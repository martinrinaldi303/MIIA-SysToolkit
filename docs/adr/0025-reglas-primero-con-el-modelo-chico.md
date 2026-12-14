**English** · [Español](0025-reglas-primero-con-el-modelo-chico.es.md)

# ADR 0025: With the small model, the rules choose the task

Status: **Accepted** (Martín, 2026-12-12). It changes part of [ADR 0010](0010-fase4-runtime-ia.md): that the model always interprets when the AI is active.

## Context

While testing a drive made with the installer (Arch via Ventoy, VM), the Lite profile model (Qwen2.5-1.5B) picked the wrong task for simple requests:

| Request | Lite model | Rules |
|---|---|---|
| «cuanta memoria ram libre tiene este equipo?» ("how much free RAM does this computer have?") | `administration.failed_services` | `system.performance` |
| «no tengo internet» ("I have no Internet") | none | `network.interface_diagnostic` |
| «revisa el estado smart del disco» ("check the disk's SMART status") | `storage.health_check` | `storage.health_check` |

The catalog has 50 intents, and the request to the model grows with each one (about 3400 tokens). On the evaluation set, the rules get 137 out of 138 right. That set was used to tune the keywords, so the number is optimistic, but for common requests the rules answer instantly and better than the Lite model.

## Decision

1. If the **model in use** belongs to the Lite profile, the request goes through the rules first:
   - if they find a task, or a tie that needs clarifying, that is used and the model is not consulted;
   - if they find nothing, the model answers (chat or task), as before.
2. What counts is the model, not the RAM: a computer with plenty of memory and only the Lite model installed also uses the Lite model.
3. Nothing changes with the Medium and Advanced models: the model interprets and, if it fails, the rules do.
4. `/explicar` does not change: it uses the active model, whichever it is.
5. When the AI is turned on, MIIA says that the rules choose the task.

## Consequences

- Common requests come out instantly even with the AI active, also on slow computers.
- A general question that names something in the catalog («¿qué es SMART?», "what is SMART?") runs the check instead of chatting. R0 tools only read, and from R1 upwards MIIA asks for confirmation.
- `--eval-intents llm` still measures the model alone. **Pending:** running it with the Lite model and the 138 phrases. If a new small model does better than the rules, it is removed from `RULES_FIRST` (`miia/interface/ai_view.py`).
- Tests: `RulesFirst` in `tests/test_llm.py`.
