**English** · [Español](0003-tool-manifests.es.md)

# ADR 0003: Tools as a manifest + a script invoked through its interpreter

## Context
Each tool needs documentation, dependencies, a risk level and an output format (a user requirement). The Ventoy partition is exFAT: it has no execute bit and may be mounted `noexec`.

## Decision
- Each tool is a `tools/<domain>/<name>/` directory with a `tool.json` (`schemas/tool-manifest.schema.json`) and a script.
- The manifest declares the id, the intents it serves, a description (ES/EN), typed parameters, dependencies (binaries on the PATH), privilege, risk, timeout, output format and an argv template.
- The executor builds `[interpreter, script, "--", *args]` from the template. It never concatenates strings or uses a shell.
- Exit code contract: 0 ok, 1 error, 2 invalid arguments, 3 missing dependency, 4 insufficient privileges, 5 not supported.

## Consequences
- Adding a tool does not require touching the core.
- The registry can check at runtime which tools can run (`shutil.which` on the dependencies).
- Scripts can be tested in isolation with fixtures.
