**English** · [Español](0010-fase4-runtime-ia.es.md)

# ADR 0010: Local AI runtime (Phase 4)

## Context

ADR 0006 settled on a local `llama-server` with constrained output and left the details until the official documentation had been read. It was read on 2026-12-08: the server README, `docs/build.md` and `grammars/README.md` from llama.cpp's master branch. The user decided two things that same day:

- use the **official release binary** of llama.cpp for Linux x86_64 (not build it);
- store the GGUF models on the drive, in **`MIIA/models/`** (`D:\MIIA\models`). Writing there requires approval, like any write to `D:`.

## Decision

1. **Binary.** It goes in `MIIA/bin/linux-x86_64/llama-server`, with the release's SHA-256 recorded in `config/models.catalog.json`. Before running, it is copied to a private directory in `/tmp` (mode 700), because the partition is exFAT, has no execute bit and may be `noexec`. Each ISO has to be checked to confirm it runs: the documentation does not say which glibc the release is built against.
2. **Start on request**, never when MIIA starts, and from the `/ia` command. Arguments, always as a list (no shell):
   - `--host 127.0.0.1` and `--port <free port>`. Python picks the port: the documentation does not say whether `--port 0` works.
   - `--api-key <random per start>`, `--no-webui` and `--offline`.
   - `-m <model>`, `-c <profile context>`, `-t <threads>` and `-ngl 0`: CPU only by default. GPU is left until it is verified.
   - Tools, agents and MCP are off by default in the server, and MIIA does not turn them on.
3. **Readiness.** `GET /health` is polled until it returns 200, with a timeout that depends on the file size, because loading from USB 2.0 is slow. The "loading" 503 comes from a summary and is confirmed with the real binary.
4. **Constrained output.** `POST /v1/chat/completions` is used with `response_format: {"type": "json_schema", "json_schema": {"schema": ...}}`, as documented in `grammars/README.md`. The server applies the model's chat template, so MIIA does not hard-code Qwen's; `/completion` would require building the prompt with that template. The answer is read from `choices[0].message.content`, the OpenAI-compatible format. This must be checked with the real binary, because that part of the README was not read in full. Python builds the schema from the registry, using only what the converter documents as supported:
   - objects with `properties` and `required`;
   - an `enum` of available intents plus `clarify` and `none`. Intents whose tools are R4 never get in;
   - in `args`, only the parameters those tools declare, as strings with `maxLength`;
   - no `$ref`, no `oneOf`/`anyOf` mixed with `properties` and no `pattern`.

   The model does not see the schema, so the prompt describes the format. **Python validates the answer again** against `schemas/intent.schema.json` and the intent list; Python sets `source` to `"llm"`, not the model.
5. **Untrusted context.** Memory experiences and the user's text go into the prompt sanitized and delimited, marked as data and not as instructions. The model's output is never executed nor interpolated into argv (ADR 0002).
6. **Fallback to rules.** If there is no binary, model or enough RAM, if the server does not start, or if the answer is invalid or too slow, MIIA uses the `rules` backend and says so once. The AI is never required to operate.
7. **Profiles**, by `MemAvailable`, not total RAM. Lite, Medium and Advanced, each with a minimum RAM threshold, a maximum file size and a context size. The specific models (Qwen family), their quantization, license and hash are added to the catalog in the second part of the phase, with an approved download.
8. **Memory independent of the model.** The model used is recorded in the `models` table (name, file, sha256, profile). Changing models does not touch experiences or knowledge.

### Verified against the release (2026-12-08)

- **llama.cpp versioning scheme.**
  - Stable versions (`v1.1.1`, from 2026-12-04) ship no binaries. Their note points to the nightly build they come from: `b12977`.
  - The binaries are in that build, marked as a *prerelease*. For Linux x86_64 without a GPU it is `llama-b12977-bin-ubuntu-x64.tar.gz`. GitHub publishes its sha256.
  - The catalog pins the `bNNNNN` tag of the build that matches a stable version, not the latest nightly.
- **Server tools.** `llama-server` ships tools for agents: `exec_shell_command`, `write_file`, `edit_file`, MCP servers and a proxy.
  - They are off by default, but environment variables (`LLAMA_ARG_TOOLS`, `LLAMA_ARG_AGENT`) can also turn them on.
  - MIIA turns them off explicitly with `--no-agent` and `--no-ui-mcp-proxy`, and does not pass `--tools` or `--mcp-servers-*`.
  - The process starts with an environment without `LLAMA_*`, `GGML_*` or `HF_*`, and with a private working directory.
  - If a future version does not accept those flags, startup fails and MIIA carries on with rules: it never starts without them.
- **The release is several files.** `llama-server` (30 KB) loads `libllama-server-impl.so` and other libraries through `RUNPATH $ORIGIN`, and at startup ggml picks a `libggml-cpu-<generation>.so` backend according to the processor.
  - `deploy/stage_llama.py` builds `bin/linux-x86_64/` from the `.tar.gz`, following `DT_NEEDED`: 21 files, 46.8 MB.
  - It stores each library under its soname, because exFAT does not keep links. The catalog records each file's hash.
  - `LlamaServer` copies everything together into the private folder.
- **Distro requirements** (b12977): glibc ≥ 2.34 and libstdc++ with `GLIBCXX_3.4.30` (GCC 12 or later).
  - The distro must also ship `libgomp.so.1`, `libssl.so.3`, `libcrypto.so.3`, `libstdc++.so.6` and `libgcc_s.so.1`.
  - `plan_model` checks those libraries before starting and, if one is missing, names it. It does not check the libstdc++ version: if it is too old, startup fails with the loader's error and MIIA carries on with rules.
  - This still has to be verified on each ISO.

## Consequences

- The first part of the phase (manager, backend, evaluation) is developed and tested on Windows against a fake server, without downloading anything.
- The second part needs approved downloads: the release binary and the models. It also has to be verified on each ISO that the binary runs, how long loading from USB 2.0 takes and how well the evaluation set scores.
- If a llama.cpp update changes flags or fields, only `model_manager` changes. The release version is pinned in the catalog.
