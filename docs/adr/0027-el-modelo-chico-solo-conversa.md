**English** · [Español](0027-el-modelo-chico-solo-conversa.es.md)

# ADR 0027: The small model only chats

Status: **Accepted** (Martín, 2026-12-12). It changes the second case of point 1 of [ADR 0025](0025-reglas-primero-con-el-modelo-chico.md): what the AI does when the rules find no task. The rest still applies.

## Context

Martín tried MIIA on his PC with the Lite profile model (Qwen2.5-1.5B). The tasks the rules recognize went well. What they did not recognize reached the model along with the 50 intents, and the model picked one instead of chatting:

| Request | What the model did |
|---|---|
| «para que sirve linux» ("what is Linux for") | `administration.failed_services` |
| «que comando de lixuz uso para resetear la compu» ("which lixuz command do I use to reset the computer") | `administration.failed_services` |
| «que harwared tiene esta compu» ("what harwared does this computer have") | `hardware.inventory` (acceptable) |

Besides, those choices stayed in memory as experiences and came back to the model as context for the next similar request.

## Decision

1. **With a Lite profile model, the AI does not choose tasks.** What the rules do not recognize gets a text answer. The model receives neither the intent list nor the memories, and the answer's JSON Schema only has `reply`: it cannot ask for a task even if it wanted to.
2. After each answer, MIIA adds how to ask for a check («ask me in other words or look at /intenciones»).
3. **The rules tolerate typos,** because the AI no longer resolves them. Only if the request matches nothing as written:
   - each word of 5 letters or more is compared with the keywords: same first letter and one change of difference (two from 8 letters);
   - a plural does not count as a typo, and a word resembling «formateá» (format) or «borrá» (delete) cancels the correction;
   - MIIA shows what it understood: «I understood "hardware" where you wrote "harwared"».
4. **Shutting down or restarting in other words** («resetear la compu», «apagá el equipo») is the same as `/reiniciar` and `/apagar`, and also asks for confirmation. Only when the message says nothing else. If it is a question («¿cómo reseteo la compu?», "how do I reset the computer?"), MIIA explains how to leave.
5. With Medium and Advanced, the model still chooses the task. Points 3 and 4 apply whenever the rules or the fixed small talk interpret, with or without AI.

## Consequences

- A request the rules do not understand gets text and not a check, even if there was a tool for it («mi compu hace un ruido raro», "my computer makes a strange noise"). With the Lite model, the catalog keywords become the only door to tasks.
- A general question that names something in the catalog («¿qué es una partición?», "what is a partition?") still runs the check, as ADR 0025 already said.
- The small model makes mistakes when explaining and sometimes writes a command in the text, although it is told not to. None of that runs, and MIIA says so in every answer (ADR 0012).
- The AI is ready sooner: the instructions are much shorter.
- `--eval-intents llm` still measures the model choosing tasks, to know whether a new small model deserves to leave `RULES_FIRST`.
- Tested with the real model on Arch (VM), see `compatibility-matrix.md`. Tests: `tests/test_llm.py` (`RulesFirst`, `Backend`), `tests/test_intent_parser.py`, `tests/test_audit_fixes.py` (`SmallTalk`) and `tests/test_handoff.py`.
