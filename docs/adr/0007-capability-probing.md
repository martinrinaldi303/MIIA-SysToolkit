**English** · [Español](0007-capability-probing.es.md)

# ADR 0007: Capabilities by probing; adapters only contribute heuristics

## Context
The same distro varies by edition (Ubuntu does not ship smartmontools; Kali does not ship lshw). The requirement is not to infer capabilities from the name.

## Decision
- `EnvironmentContext.capabilities.binaries` is built with `shutil.which` over the union of the dependencies declared in the manifests.
- Adapters are chosen by evidence (`/etc/os-release`, `/proc/cmdline` with `boot=casper`, `boot=live`, `archisobasedir`, `rd.live.image`, the presence of `/dev/mapper/ventoy`) and contribute only what cannot be probed generically: how to detect live mode, where to mount Ventoy, the package manager and the documented limitations.
- A `generic` fallback adapter always exists.
- Each adapter's heuristics are tested with real fixtures (os-release and cmdline captured from each ISO).

## Consequences
- A new ISO works with `generic` without writing code.
- Fixtures have to be captured by booting each ISO (Phase 4).
