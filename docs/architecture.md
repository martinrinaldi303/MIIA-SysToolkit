**English** · [Español](architecture.es.md)

# MIIA SysToolkit architecture

Status: **Phase 1, final proposal**. Date: 2026-12-07.
Justified decisions: `docs/adr/`. Verified ISO data: `docs/compatibility-matrix.md`. Ventoy integration: `docs/ventoy-integration.md`.

## 1. Condensed requirements

| Requirement | Technical consequence |
|---|---|
| Works offline from the Ventoy drive | Core with Python's standard library only (≥ 3.12), no pip and no network. The model and llama.cpp live on the drive. |
| Multi-distro | A common core, plus adapters that **probe** capabilities instead of assuming them from the distro name. |
| The AI does not run commands | The model only produces intent JSON, with grammar-constrained decoding. The core validates, plans and runs registered scripts. |
| Usable without AI | The whole flow starts from an intent. The intent can come from the LLM, from keyword rules or from manual selection (expert mode). |
| Security first | Tool allowlist, typed argument validation, risk levels, confirmation inside MIIA (not delegated to sudo), append-only audit log. |
| Heterogeneous hardware | Lite/Medium/Advanced profiles chosen by **available** RAM, CPU instructions and GPU. The AI is optional. |

## 2. Overview

```
           User (free text | expert mode)
                         │
                 ┌───────▼────────┐
                 │  interface/tui │  terminal REPL (stdlib, no curses)
                 └───────┬────────┘
                         │ text / selection
             ┌───────────▼────────────┐
             │   ai/intent_parser     │  backends: llm | rules | manual
             │   → Intent (JSON)      │
             └───────────┬────────────┘
                         │ Intent validated by schema
             ┌───────────▼────────────┐      ┌──────────────────────┐
             │   core/planner         │◄─────┤ core/tool_registry   │ tool.json manifests
             │   → Plan (steps)       │      │  (filtered by        │
             └───────────┬────────────┘      │   capabilities)      │
                         │                   └──────────▲───────────┘
             ┌───────────▼────────────┐                 │
             │   core/policy_engine   │      ┌──────────┴───────────┐
             │   → Decision per step  │◄─────┤ core/context_detector│ + adapters/*
             └───────────┬────────────┘      │  → EnvironmentContext│
                         │ allow / confirm / confirm_strong / deny
                ┌────────▼─────────┐
                │ UI confirmation  │
                └────────┬─────────┘
             ┌───────────▼────────────┐
             │   core/executor        │  subprocess(argv), no shell, timeout,
             │   → ExecutionResult    │  clean environment, bounded output
             └───────────┬────────────┘
                         │ (UNTRUSTED data)
         ┌───────────────┼──────────────────┐
         ▼               ▼                  ▼
   core/audit       core/reporting     ai/ (optional) summary and
   (JSONL)          (JSON + Markdown)   interpretation of results
```

`core/session` orchestrates the whole flow and is the only path to the `executor`: the interface only provides the interactions (confirm, ask for a parameter, show a result) and cannot bypass the policy.

`ai/model_manager` sits on the side: it detects the hardware profile, picks the GGUF, starts and stops `llama-server` on `127.0.0.1` and hands a client to the `intent_parser`. If it fails, the system carries on with the `rules` and `manual` backends.

## 3. Components and responsibilities

| Module | Responsibility | Never does |
|---|---|---|
| `core/context_detector` | Builds an `EnvironmentContext`: os-release, kernel, architecture, live or installed, persistence, Ventoy, privileges, hardware, package manager and available binaries. Delegates to the matching adapter. | Infer tools from the distro name. |
| `adapters/` | One class per family (debian-live, casper, archiso, fedora-live, tails, puppy, clonezilla/gparted, later winpe). Provides detection heuristics, Ventoy mount paths, the package manager and known limitations. | Run tools. |
| `core/tool_registry` | Loads `tools/**/tool.json`, validates them against `schemas/tool-manifest.schema.json` and marks each tool as `available`, `missing_deps` or `unsupported`. | Load manifests outside the bundle's `tools/` directory. |
| `ai/intent_parser` | Text → `Intent` (`schemas/intent.schema.json`). Backends: `llm` (constrained output), `rules` (Spanish and English keywords), `manual`. | Produce commands or paths to scripts. |
| `core/planner` | `Intent` → `Plan`: an ordered list of `{tool_id, args}` steps. Uses only available tools and explains what is missing. | Invent tools that do not exist. |
| `core/policy_engine` | Decides per step according to the tool's risk, the configuration, the environment (Tails, root, live) and the intent's source (`llm`, `rules`, `manual`). | Allow R4 risk for an intent originating from the LLM. |
| `core/executor` | Builds the `argv` from the manifest and the already validated arguments, runs it with `subprocess.run` (list, `shell=False`), with a timeout, minimal environment, truncated output and elevation only if approved. | `shell=True`, `eval`, interpolating model text. |
| `core/audit` | Append-only JSONL per session with intent, plan, decision, argv, exit code, duration and output hash. | Store secrets or the full output unredacted. |
| `core/reporting` | Session report in JSON (machine) and Markdown (human), with optional redaction of MAC addresses, serial numbers and host name. | Write outside the allowed data directory. |
| `ai/model_manager` | Chooses the profile, validates the GGUF (size and hash from the catalog), manages `llama-server`'s life cycle. | Download models at runtime without the user asking. |
| `interface/tui` | Conversation, expert mode, tool list, follow-up, history, reports and confirmations. | Run anything without going through the policy engine. |

## 4. Contracts between modules

The contracts are **JSON Schema** (`schemas/`), validated at runtime by a minimal standard-library validator (`miia/core/schema.py`). The same schemas generate llama.cpp's grammar in Phase 4, so the model, the tests and the core share a single source of truth.

| Contract | Producer → consumer | File |
|---|---|---|
| `ToolManifest` | tool author → registry, planner, policy, executor | `schemas/tool-manifest.schema.json` |
| `EnvironmentContext` | context_detector → planner, policy, registry, reporting | `schemas/environment.schema.json` |
| `Intent` | intent_parser → planner | `schemas/intent.schema.json` |
| `Plan` + `Decision` | planner → policy → tui/executor | `schemas/plan.schema.json` |
| `ExecutionResult` | executor → audit, reporting, AI | `schemas/execution-result.schema.json` |
| `IntentCatalog` | tool authors → registry, intent_parser (rules and, in Phase 4, the LLM grammar) | `schemas/intent-catalog.schema.json` (`tools/intents.json`) |
| `SessionReport` | reporting → user / support | `schemas/report.schema.json` |

### Script ↔ executor contract

- Scripts are **always invoked through their interpreter**: `bash <script> -- <args...>` or `python3 -I <script> ...`. This makes the execute bit unnecessary on the exFAT partition (where it does not exist) and avoids depending on the shebang.
- Positional arguments and flags are defined in the manifest. The script validates them again (defense in depth).
- Output: `stdout` carries the result (JSON if the manifest declares `output.format: json`, text otherwise) and `stderr` carries the diagnostics.
- Exit codes: `0` ok, `1` execution error, `2` invalid arguments, `3` missing dependency, `4` insufficient privileges, `5` not supported in this environment.
- Mandatory `set -euo pipefail` header. `eval` and `source` of variable paths are forbidden; variables are always quoted.

## 5. Security model

### Risk levels (declared by each manifest)

| Level | Meaning | Examples | Default policy |
|---|---|---|---|
| R0 | Read without privileges | `uname`, `lsblk`, `ip addr` | run (reported) |
| R1 | Read that requires root or accesses sensitive data | `smartctl -a`, `dmidecode`, full journal | confirm |
| R2 | Active and intrusive on the network or the system | `nmap` on a network, mass `ping` | confirm and validate the target (private ranges only by default) |
| R3 | Changes the system reversibly | restarting a service, installing a package in a live session | confirm with details of the change |
| R4 | Destructive or irreversible on data | partitioning, formatting, `dd`, deleting, writing to disks | **disabled by default** (`config: allow_destructive=false`); when explicitly enabled it requires a strong confirmation: typing the device identifier and its serial number. **Never** offered to the LLM. |

### Cross-cutting rules

- R4 tools are excluded from the LLM's grammar: they can only be reached through expert mode.
- The confirmation is MIIA's. On live ISOs, `sudo` asks for no password (Ubuntu's and Kali's live user) and Puppy runs as root, so having privileges does **not** mean being authorized.
- Elevation happens per step with `sudo -n`, only for already approved manifests with `privilege: root`. The core runs without root.
- Argument validation is typed: `enum`, `integer` with a range, `block_device` (must exist in `lsblk` and be of type disk or part), `path` (normalized and inside allowed roots, with no symlinks pointing outside), `ipv4_cidr` (RFC1918 and prefix ≥ /22 by default), `ipv4_interface` (a private address of the computer with its mask, not normalized to the network), `hostname` (strict regex), `string` with a mandatory pattern.
- Command output, logs and files read are **untrusted** data. If they are passed to the LLM to summarize, they are delimited and truncated, and no intent derived from that output runs without a new confirmation.
- `.ssh` folders and `id_*`, `*.pem` or `*.key` files are excluded from reads, scans and reports (exclusion list in the configuration).

## 5.1 Persistence (ADR 0009)

`miia/database/` stores a single database for every distro in `MIIA/data/db/miia.sqlite3`, independent of the AI model. `database_migrations` versions the schema with `user_version`. `database_manager.Store` opens the database defensively (write test, `quick_check`, backup before migrating) and, if something fails, carries on in temporary memory. The session writes through `Session._store_call`, which never interrupts an operation.

| Table | Contents |
|---|---|
| `environments` | a distro booted on a computer (anonymous `host_id`) and its redacted context |
| `sessions` | `open` → `closed`, or `interrupted` if it was not closed (power cut, shutdown) |
| `tools`, `environment_tools` | current manifest (hash) and which tools were actually present in each environment |
| `executions` | each step, run or not, with sanitized, redacted and bounded output (only the summary if sensitive) |
| `diagnostics`, `diagnostic_evidence` | `observed` (tool or user) vs. `proposed` (rules or LLM), with the executions that support them |
| `solutions`, `feedback` | `recommended` → `executed` → `verified`/`rejected`; `verified` requires `worked` feedback from the user (trigger) |
| `knowledge` | `validated` (only from verified solutions), `reference` (user documents), `unvalidated` (notes) |
| `models`, `system_events` | models used (Phase 4); migrations, backups, interrupted sessions |

The Phase 3 memory modules (`memory_manager`, `experience_collector`, `feedback_manager`, `knowledge_manager`, `retrieval_engine`) rest on this store.

## 6. Layout on the drive (runtime) vs. repository (source)

The repository is source code. A generated **bundle** is deployed to the drive (Phase 6):

```
D:\                                  (partition 1, exFAT, label "Ventoy")
├── *.iso / *.img                    images that already exist (not moved)
├── ventoy\ventoy.json               plugins: injection / persistence (Phase 6)
└── MIIA\
    ├── miia.sh                      POSIX sh launcher: finds python3 and starts `python3 -I -m miia`
    ├── runtime\miia\                Python package (copied from the repo)
    ├── runtime\tools\               manifests + Bash scripts
    ├── bin\linux-x86_64\            llama-server (Phase 4)
    ├── models\                      *.gguf + catalog.json (hashes, profile, license)
    ├── config\miia.toml             user configuration (tomllib, stdlib)
    ├── persistence\                 Ventoy .dat files (optional, Phase 6)
    └── data\                        db\miia.sqlite3 (+ db\backups\), reports\, logs\
```

On Tails, `data\` is **not** written by default: reports are kept in RAM (`/tmp`) and exporting them to the drive requires explicit confirmation.

## 7. Repository structure

```
MIIA-SysToolkit/
├── miia/                    Python package (stdlib only, ≥ 3.12)
│   ├── __main__.py          entry point: python3 -m miia
│   ├── core/                schema, context_detector, tool_registry, planner,
│   │                        policy_engine, executor, audit, reporting, config
│   ├── ai/                  intent_parser, model_manager, llm_client, grammar
│   ├── adapters/            base.py, linux/ (debian_live, casper, archiso, fedora,
│   │                        tails, puppy), recovery/ (clonezilla, gparted),
│   │                        windows/ (winpe, Phase 5)
│   └── interface/           tui.py
├── tools/                   one directory per tool: tool.json + run.sh
│   ├── hardware/ storage/ networking/ security/ administration/ recovery/
├── schemas/                 JSON Schema contracts
├── launcher/                miia.sh and, later, live-injection/
├── deploy/                  bundle building and the ventoy.json template
├── config/                  defaults (miia.default.toml, models.catalog.json)
├── tests/                   unittest (stdlib) + fixtures (os-release, real outputs)
└── docs/                    architecture, ADRs, compatibility, Ventoy, roadmap
```

Changes from the original proposal and why:

- `models/`, `reports/` and `logs/` leave the repo because they are runtime data on the drive (GBs of models do not go into git).
- `security/` becomes `core/policy_engine` + `core/audit`. A separate directory would invite bypassing the policy.
- Scripts live next to their manifest (`tools/<domain>/<tool>/`) so that documentation, risk and code travel together.
- `schemas/`, `launcher/` and `deploy/` are added.

## 8. Identified risks and limitations

| # | Risk | Impact | Mitigation |
|---|---|---|---|
| 1 | **The drive is USB 2.0** (~30-40 MB/s in practice), not an SSD | Loading a 2-5 GB GGUF takes 1-3 min | Profiles by size; mmap; optional and deferred AI (the model starts only if the user asks); show progress. Recommendation: move to a USB 3 SSD. |
| 2 | The Ventoy partition may be "busy" inside the ISO | MIIA does not find its runtime | Sequence documented by Ventoy: `/dev/mapper/VentoyPart`, `udevadm trigger`, `dmsetup create` (see `ventoy-integration.md`). |
| 3 | exFAT has no permission bits; the mount may be `noexec` | Scripts cannot be run directly | Always invoked through the interpreter. `llama-server` is copied to tmpfs before running. |
| 4 | Some ISO may lack exFAT support | The drive cannot be mounted | Verified on the 6 readable ISOs. Fedora, Tails and Puppy are pending a real test. |
| 5 | Missing tools (smartctl on Ubuntu/Mint, nmap on Ubuntu/Mint) | Incomplete diagnosis | Visible `missing_deps`. Optional: persistence or vendored binaries with hashes (decided in Phase 5). |
| 6 | Small models choose the wrong intent | Wrong plan | Grammar restricted to the available intents; the plan is always shown and confirmed; fallback to rules; tests with real phrases. |
| 7 | Prompt injection from command output or logs | The AI proposes harmful actions | Output is untrusted data; R4 kept away from the LLM; every derived action is reconfirmed. |
| 8 | Live sessions with password-less sudo or root (Puppy) | A mistake becomes destructive | Confirmation inside MIIA, independent of system privileges. |
| 9 | Tails: amnesia, Tor and a non-root user | Writing to the drive breaks the privacy expectation | Tails adapter: no writing by default, no network, no elevation unless the user set the admin password. |
| 10 | llama.cpp's glibc compatibility | The binary does not start on ISOs with an older glibc | Build on the oldest base (Ubuntu 24.04, glibc 2.39) with runtime CPU selection (Phase 4, check on each ISO). |
| 11 | WinPE (HBCD) runs neither Linux nor Bash | No native MIIA | Limited assistance mode (Phase 5). Documented as a limitation; support is not faked. |
| 12 | Private SSH key on the drive | Exposure if an ISO reads it | Exclusion in the configuration and a recommendation to move or encrypt it. |
| 13 | Unknown installed Ventoy version | Automounting the partition requires ≥ 1.1.18 | Check the version in Phase 6 (Ventoy2Disk or the F-key menu). |

## 9. MVP (Phase 2): what is in and what is out

**In:**
- `context_detector` with the `debian_live` (Kali, Clonezilla, GParted), `casper` (Ubuntu, Mint) and `archiso` adapters and a `generic` fallback adapter.
- `tool_registry`, `planner`, `policy_engine`, `executor`, `audit` and `reporting`, complete according to the contracts.
- `intent_parser` with the `rules` and `manual` backends (no LLM yet).
- TUI with rule-based conversation, expert mode, tool list, history and report.
- About 10 R0/R1 tools: `system.hardware_report`, `system.cpu_memory`, `hardware.pci_usb`, `hardware.sensors`, `storage.block_devices`, `storage.disk_usage`, `storage.health_check` (SMART), `network.interface_diagnostic`, `network.dns_check`, `security.firewall_status`, `administration.failed_services`.
- Manual `miia.sh` launcher.

**Out:** LLM, R2-R4, persistence, LiveInjection, WinPE, Tails, Fedora and Puppy (generic detection only).

**Acceptance criterion:** `python -m unittest` passes on the host, and MIIA starts by hand from the drive on real Kali, Ubuntu and Clonezilla, producing a schema-valid report.
