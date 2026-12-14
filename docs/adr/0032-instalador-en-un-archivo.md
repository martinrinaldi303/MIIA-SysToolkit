**English** · [Español](0032-instalador-en-un-archivo.es.md)

# ADR 0032: The installer in a single file

- Status: accepted
- Date: 2026-12-14
- Completes ADR 0024 and 0030

## Context

The page offered a zip: it had to be fully extracted and the right file opened. Martín asked for the installer alone to be downloaded.

## Decision

`deploy/make_single.py` builds, from the release's signed zip and without changing it:

- **`Instalar-MIIA-<version>.exe`**: asks for administrator permission, extracts into a new folder under `Windows\\Temp` that only administrators can access, opens the wizard and deletes the folder when done.
- **`instalar-miia-<version>.sh`**: a script with the zip appended at the end. It extracts into a temporary folder of the user and deletes it when done.

The wizard verifies the package signature, as before. If there is a `descargas` folder next to it, it is used to install without Internet.

## Consequences

- The page and the release offer one file per system, plus the third-party sources. The zip is not published separately: the `.sh` also opens as a zip.
- The `.exe` has no Microsoft-trusted signature and carries everything inside: SmartScreen or an antivirus may warn more than with the small launcher.
- The `.exe` does not come out byte-for-byte identical when rebuilt: what is reproducible is the zip it carries.
- Without a `descargas` folder, the AI model is downloaded again on every installation.
