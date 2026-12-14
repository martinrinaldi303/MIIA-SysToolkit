**English** · [Español](0029-herramientas-propias.es.md)

# ADR 0029: The user's own tools

Status: **Accepted** (Martín, 2026-12-13: «that the user can add their own tools and call them from the model»).

## Context

Until now MIIA only ran the tools in the signed runtime (ADR 0014). Martín wants everyone to be able to add their own from the installer, and the AI to be able to choose them like the rest.

Someone else's script can do anything, and some need root. MIIA cannot check what it does: neither text analysis nor the AI is enough to guarantee it.

## Decision

1. **One file per tool**, `.sh` or `.py`, with a `# miia-…` comment header that says what it does, which words ask for it and what data it needs. Format and example in `usage.md`. There is no manifest to write: MIIA builds it in memory.
2. **They are added with the installer**, on a wizard page or in text mode. The installer reads the file but does not run it, rejects one with a malformed header and converts line endings to LF.
3. **They are kept apart from the signed runtime**, in `MIIA/herramientas-propias/`, with an `indice.json` that stores each one's SHA-256. At startup, MIIA uses only the ones listed there that have not changed. It reads them once and runs that copy, from RAM.
4. **They always ask for authorization.** They are treated as R3 regardless of what the file says, and the question makes clear that MIIA did not review them. If the runtime fails the signature check, they are not used.
5. **The AI can choose them**, under the same rules as the others: it returns the id and, at most, values the user typed. It does not see the code or write commands. With the Lite model the rules choose them, through the header's words (ADR 0025).
6. **They are not used on Tails:** an arbitrary script could send traffic outside Tor.
7. **A broken user tool does not stop MIIA:** it warns and carries on without it. It never replaces one of the 50.

## Consequences

- **The index detects changes and interrupted copies, not an attacker:** anyone who can write to the drive can also change the index. It is the same limit as ADR 0014, and what remains is the authorization for each run.
- Whoever adds a tool is responsible for what it does. The installer says so on the page.
- Orders to delete or format are still rejected before choosing a task: a user tool that cleans something has to be requested in other words or from `/experto`.
- The description and the words go into the model's prompt: their length and characters are limited. The worst a malicious text can achieve is the model proposing another task, which still asks for authorization.
- Up to 12 tools, so as not to fill the model's context.
