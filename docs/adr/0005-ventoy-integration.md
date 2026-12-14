**English** · [Español](0005-ventoy-integration.es.md)

# ADR 0005: Manual launch first; injection and persistence later

## Context
Ventoy does not run anything inside the ISOs. For Linux it offers LiveInjection (officially tested on old versions of each distro) and persistence; for WinPE, injection with `VentoyAutoRun.bat`. The data partition may be "busy" (device-mapper).

## Decision
- MVP: the user runs `sh <mount point>/MIIA/miia.sh`. It works on every Linux ISO with python3 and does not touch `ventoy.json`.
- Phase 5: per-image LiveInjection, **only after testing it on the real ISO**, and optional persistence chosen by hand in the menu.
- The launcher follows the official remount sequence (`/dev/mapper/VentoyPart`, udevadm, dmsetup) and never writes to the partition table.

## Consequences
- In the MVP the user has to open a terminal. This is accepted in exchange for not depending on unverified mechanisms.
- `ventoy.json` is versioned as a template in `deploy/`, and written to the drive only with the user's approval.
