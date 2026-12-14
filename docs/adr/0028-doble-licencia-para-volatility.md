**English** · [Español](0028-doble-licencia-para-volatility.es.md)

# ADR 0028: Dual license for the tool that uses Volatility

Status: **Accepted** (Martín, 2026-12-13).

## Context

The drive carries Volatility 3 (ADR 0023). Its license, the Volatility Software License 1.0, is not the GPL. It counts as an addition «any software designed to execute the software and parse its results», and asks for it to be published under that same license.

`forensics.memory_info` runs Volatility and filters its output, and `miia-run-vol` is its launcher. MIIA is under the GPLv3.

## Decision

1. `tools/forensics/memory_info/` (`run.sh` and `tool.json`) and the `miia-run-vol` launcher are offered under the GPLv3 **or** the Volatility Software License 1.0, at the recipient's choice.
2. The notice and the full text go in `tools/forensics/memory_info/LICENCIA.txt`, inside the signed runtime.
3. The rest of MIIA stays under the GPLv3 only.

Removing Volatility from the package was rejected: the tool would only work on distros that ship it.

## Consequences

- Whoever contributes changes to those files has to accept both licenses.
- `run.sh` loads `tools/_lib/common.sh`, which stays under GPLv3. It does not read Volatility results: it holds general functions shared by every tool.
- If another tool starts reading Volatility results, the same applies to it.
- The code has to be published on a freely accessible site: this is met when the repository is public, and it has to happen before or together with the first release.
- This is a technical reading of the license, not legal advice.
