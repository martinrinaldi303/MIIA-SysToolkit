**English** · [Español](0011-ia-explica-resultados.es.md)

# ADR 0011: The AI explains the results (`/explicar`)

## Context

Up to ADR 0010 the model only chose the intent. What helps a technician most is someone interpreting the output: a SMART report, a journal error, the result of `fsck`. That output is **untrusted data**: it may carry text crafted to trick the model (for example a file name or a log line with instructions).

## Decision

1. **On request.** The `/explicar` command explains the result of the last operation. With the AI active, MIIA offers it after each result; without the AI, it says how to turn it on. Nothing is explained automatically.
2. **The same text the user sees.** The model receives the summary or readable view of each step that ran (not cancelled or denied ones), sanitized with `sanitize_text`, without `<<<`/`>>>` so it cannot close the block, trimmed to the profile's context (about 2.5 characters per token, minus 1400 tokens for instructions and answer) and delimited between `<<<SALIDA` and `SALIDA>>>`. The original request goes between `<<<PEDIDO` and `PEDIDO>>>`. The prompt says that what is inside is data, not orders.
3. **Constrained answer** with `json_schema`: `{"explanation": string, "next": [id, …]}`, with no other fields. `next` only accepts ids of intents available in the environment and **never** those whose tools are R4. Python validates again, drops unknown or repeated ids, sanitizes the text and cuts it to 1500 characters.
4. **Nothing runs.** The explanation is shown with the label "AI explanation (may be wrong; runs nothing)". The next steps are shown as the intent's summary; the user decides whether to ask for them, and they go through the planner and the policy like any request.
5. **Logging.** The audit log records `explained` (tools and suggested next steps), not the text. If the model fails, `llm_error` is recorded and MIIA carries on.

## Consequences

- The explanation can be wrong: the model is small (1.5 to 8 B) and sees only part of the output if it is long.
- Hostile output can bias the explanation, but it cannot produce commands or actions: the format does not allow it and the next steps are catalog ids.
- Implementation: `miia/ai/explainer.py`, `AiView.explain` and `/explicar` in the TUI; tests in `tests/test_explainer.py` and `tests/test_llm.py` (`ExplainTui`).
