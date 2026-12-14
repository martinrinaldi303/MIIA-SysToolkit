**English** · [Español](0001-python-stdlib-bash.es.md)

# ADR 0001: Python core with the standard library only (≥ 3.12) + tools in Bash

## Context
Live ISOs have no pip and no Internet, and they cannot be modified. python3 was verified on Arch (3.14.6), Clonezilla (3.14.6), GParted (3.13.9), Kali (3.14.7), Mint (3.12.3) and Ubuntu (3.14.3). See `docs/compatibility-matrix.md`.

## Decision
- Core, AI, policy, reports and TUI in Python **using only the standard library**, with **3.12** as the minimum version (the verified floor). Configuration uses `tomllib`.
- System diagnostics are written in Bash when they wrap system utilities. When parsing is complex, Python with `-I` is used.
- C++ is out. It will only be reconsidered if a measurement shows a bottleneck.
- Tests use `unittest` (standard library), not pytest.

## Consequences
- There are no external dependencies, so there is no vendoring and no conflict with the ISO's Python.
- A minimal JSON Schema validator (`miia/core/schema.py`) has to be written instead of using `jsonschema`.
- The TUI uses neither curses (missing or limited in some builds) nor `rich`: it is a REPL with optional ANSI.
