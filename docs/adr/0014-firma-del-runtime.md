**English** · [Español](0014-firma-del-runtime.es.md)

# ADR 0014: Runtime signature

## Context

The 2026-12-10 audit (§7.1) flagged someone modifying the USB drive as the biggest open risk: the scripts run as root. Martín asked for it to be implemented.

## Decision

- **Signature.** `deploy/build_bundle.py` signs the runtime with Ed25519 (`miia/core/ed25519.py`): pure Python following RFC 8032, verified with its test vectors. It writes into `runtime/`:
  - `MANIFEST.json`: the sha256 of every file;
  - `MANIFEST.sig`: the manifest's signature;
  - `firma.pub`: the public key.
- **Private key.** It is created with `deploy/signing_key.py nueva` and lives on the development PC (`~/.miia-firma/miia-firma.key`): it never goes to the drive or the repo, and the script refuses to create it inside the repo. Current fingerprint: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`.
- **At startup** (`miia/core/integrity.py`), MIIA verifies the signature and every file (changed, missing and added), and shows the fingerprint so it can be compared with one written down outside the USB drive.
  - On the drive (`MIIA/runtime` next to `miia.sh`) the signature is mandatory: an unsigned runtime counts as modified.
  - If verification fails, the policy only allows R0/R1 without privileges.
- **At execution.** With the signature verified, each tool is copied to a private directory in RAM, checking every file against the manifest, and that copy is what runs. If the file on the drive changed after startup, it does not run.

## Consequences

- **Limit:** anyone who can write to the drive can also replace the key, the verifier and `miia.sh`. Only comparing the fingerprint with one written down outside the USB drive protects against that. Corruption, partial changes and changes between startup and execution are detected.
- **Outside the signature:**
  - `config/miia.toml` (edited by the user) and `miia.sh` are left out.
  - Binaries and models are covered indirectly: their sha256 are in the signed catalog and are verified on load.
- **Updates:** they cannot be published without the key. If it is lost, a new one is created and the fingerprint changes.
- **`desktop_install`:** finds the USB packages through the script's path. The RAM copy links `MIIA/packages` so it keeps working.
