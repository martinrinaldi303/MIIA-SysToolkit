**English** · [Español](0012-charla-y-conversacion-libre.es.md)

# ADR 0012: Small talk and free conversation

## Context

In the first test on a real computer (2026-12-10), "gracias" ("thanks") was interpreted as a request and MIIA answered "I did not find a matching task". Martín asked for MIIA to be able to talk freely, to say what it can and cannot do, and to answer with some normality. The ADR 0002 invariant still holds: the model never produces commands that get executed.

## Decision

1. **Small talk without the model** (`miia/interface/smalltalk.py`). Greetings, thanks, goodbyes, "what can you do?" and "what can't you do?" are recognized before interpreting the request and answered instantly, with or without AI.
   - Only short messages (up to 7 words) made solely of small-talk words are recognized. "Thanks, now check the disk" is still a request.
   - "What can you do" is built from the intents **available in this environment**, grouped by area: it does not promise missing tools.
   - "What can't you do" is a fixed list of limits: no invented commands, no deleting or formatting, R4 only from `/experto`, no Internet, changes only to the live session, the AI can be wrong.
2. **Free conversation with the AI.** The model's answer schema adds the `chat` intent with a `reply` field (text, up to 800 characters). The prompt tells it to use `chat` for conversation or general questions that do not require looking at the computer, to answer briefly in Rioplatense Spanish, and to choose a catalog intent if something needs to be checked.
   - `chat` takes no arguments and does not go through the planner: nothing runs.
   - Python sanitizes and trims `reply`; a `chat` without text is an invalid answer and falls back to rules.
   - The answer is shown with the note "AI answer: may be wrong; runs nothing". The audit log records the `chat` event, not the text.
   - `intent.schema.json` accepts `chat` and `reply`.

## Consequences

- The AI may write something in `reply` that looks like a command. It is text to read and it does not run; the prompt asks it not to, but a small model may not comply. This is documented as a limitation.
- Without the AI, free conversation does not exist: only fixed small talk and the rules.
- Tests: `tests/test_audit_fixes.py` (`SmallTalk`, `Chat`) and `tests/test_llm.py` (`TalkTui`).
