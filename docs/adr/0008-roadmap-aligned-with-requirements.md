**English** · [Español](0008-roadmap-aligned-with-requirements.es.md)

# ADR 0008: The roadmap follows the phases of the original request

## Context
The original request (`docs/requirements.md`) defines eight phases. Persistent memory is Phase 3 and local AI is Phase 4. The Phase 1 roadmap used a different numbering: it left out persistent memory, moved AI up to Phase 3 and took SQLite out of the MVP. Because of that, when Phase 2 ended it was not clear which phase came next. The request also says persistence "must be a central component of the architecture, not a feature added at the end".

## Decision
- `docs/roadmap.md` uses the request's numbering:

  | Phase | Content | Before (Phase 1 roadmap) |
  |---|---|---|
  | 1 | Architecture | 1 |
  | 2 | MVP, **including SQLite and the session and execution log** | 2 (without SQLite) |
  | 3 | Persistent memory | did not exist |
  | 4 | Local AI, including RAG | 3 |
  | 5 | Adapters | 4 |
  | 6 | Ventoy and SSD | 5 |
  | 7 | Security and testing | 6 |
  | 8 | Learning evolution (LoRA, research only) | did not exist |

- The part Phase 2 was missing (SQLite database, session and execution log) is done first, at the start of Phase 3. Both phases share the database layer (ADR 0009).
- ADRs 0001-0007 are not rewritten. Where they say "Phase 3" (AI), "Phase 4" (adapters), "Phase 5" (Ventoy) or "Phase 6" (security), read 4, 5, 6 and 7. The rest of the documents and the code already use the new numbering.

## Consequences
- Local AI comes after memory. That way Phase 4's RAG rests on a database that already exists and is tested, and memory does not depend on the model.
- Phase 2's exit criterion gains something new: sessions and executions must be logged in SQLite on the real ISOs.
