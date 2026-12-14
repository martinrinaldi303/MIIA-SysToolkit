**English** · [Español](0006-llama-server-local.es.md)

# ADR 0006: llama.cpp as a local `llama-server` with constrained output

## Context
Offline inference is needed on CPUs of different generations, with an optional GPU, from Python without dependencies. The drive is USB 2.0, so loading models is slow.

## Decision
- The llama.cpp `llama-server` binary ships in `MIIA/bin/linux-x86_64/`. It is copied to tmpfs before running (exFAT/noexec) and listens **only on 127.0.0.1** on an ephemeral port.
- Python talks to it over HTTP with `urllib` (standard library) and asks for output constrained by a grammar or a JSON Schema derived from `schemas/intent.schema.json`.
- Built with runtime CPU variant selection and glibc ≤ 2.39 (Mint 22.3 / Ubuntu 24.04 are the oldest base). **The exact build options and API are checked against the official llama.cpp documentation in Phase 3.**
- Profiles by available RAM (`MemAvailable`, not total): Lite, Medium and Advanced, with file size and context limits. The specific models (Qwen family) are chosen in Phase 3, with their license and hash in `config/models.catalog.json`.
- The model starts on request, not when MIIA starts.

## Consequences
- Without the binary, a model or enough RAM, MIIA carries on with `rules` and `manual`.
- One binary per architecture has to be maintained (only x86_64 for now).
