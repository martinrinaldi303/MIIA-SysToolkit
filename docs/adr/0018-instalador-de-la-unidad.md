**English** · [Español](0018-instalador-de-la-unidad.es.md)

# ADR 0018: Drive installer

Status: **Proposed**. The Windows packaging is still to be decided (see "Open decisions").

## Context

Today, preparing a USB drive with MIIA takes several manual steps: installing Ventoy, copying the bundle with `deploy/build_bundle.py`, writing `ventoy.json` and the injection, building `llama-server` with `deploy/stage_llama.py` and downloading the models. Only Martín can do it, with the repo and his key.

Martín proposed (2026-12-10) an installer "like Ventoy's" that leaves the drive ready to use with whatever ISOs the user wants. It is what turns MIIA into something another person can use.

## Decision

1. **Ventoy is not reimplemented.** Partitioning the USB drive and installing a boot loader for BIOS, UEFI and Secure Boot is the riskiest part of the project, and Ventoy already solves it. Ventoy is GPLv3: it is not bundled inside MIIA. MIIA's installer works **on top of a USB drive with Ventoy**.
   - If the USB drive does not have Ventoy, the installer says so and points the user to Ventoy's official installer (`Ventoy2Disk`), which the user runs.
   - Automating it with Ventoy's command-line mode is left until it is verified in its official documentation.

2. **Choosing the USB drive.** It is the most dangerous part and follows the same rules used in development with disk 1:
   - it lists only removable disks and **never offers the system disk**: the one with `C:\` on Windows or `/` on Linux;
   - it shows each one's model, size and partitions;
   - it requires the data partition to be labeled `Ventoy`;
   - it asks for a strong confirmation: typing the disk model, not just answering "yes";
   - it does not format, partition or delete anything that is not MIIA's.

3. **What it installs:**
   - The signed `MIIA/` (ADR 0014), from a release package, not from the repo. The installer verifies the signature before copying and shows the fingerprint. The fingerprint is also published in the README and on the GitHub releases page: that way the user compares it against a source that is not on the USB drive, which is what was missing for the signature to really protect.
   - `llama-server` (Vulkan asset, ADR 0016) and a model of choice: Lite (~1 GB), Medium (~2.4 GB) or Advanced (~5 GB). They are downloaded from the official sources, with resume, and verified against the sha256 in the signed catalog.
   - The `miia_injection.tar.gz` injection and the `ventoy.json` entries. **If a `ventoy.json` already exists, the entries are merged; the user's configuration is not overwritten.**

4. **"Whatever ISO the user wants".**
   - The installer can copy any ISO, but reports for each one what `docs/compatibility-matrix.md` says: tested with MIIA, with Python 3.12 but untested, or unsupported (Windows, HBCD, Tails with its limits).
   - Since Ventoy's injection is declared per image, adding ISOs requires running the installer again in update mode, which regenerates the entries. If Ventoy allows declaring it per folder (`parent`), one entry would be enough; that is checked in its documentation before implementing.

5. **Update mode.** If the USB drive already has MIIA, it replaces only the runtime, atomically, like `build_bundle.py`. It does not touch the ISOs, the memory (`data/`) or models that already match the catalog.

6. **Internet only while installing.** The installer downloads the release, `llama-server` and the models. MIIA still does not depend on the Internet when in use. With a complete package downloaded separately, the installer works without a network.

## Open decisions

- **How it runs on Windows**, where most users do not have Python:
  - **A. Official embeddable Python** (python.org zip, ~10 MB) next to the installer. It reuses the `deploy/` code and stays standard-library only. This is the recommended option.
  - **B. PowerShell script.** It needs nothing extra, but duplicates the logic in another language.
  - **C. Packaged executable** (PyInstaller or similar). It adds a build dependency and antivirus software often flags it.
- **Interface:** text (like MIIA) or a simple `tkinter` window. `tkinter` is part of the standard library, but it is not always installed on Linux.
- **Release signing key:** the one on Martín's PC or a separate one just for releases.

## Consequences

- It becomes part of Phase 6 ("Ventoy and SSD"), not something after Phase 8: it is what makes the project usable by others.
- A release step is needed (`deploy/make_release.py`): a signed package with the runtime, the injection, the `ventoy.json` template and the catalog.
- **Tests:**
  - with fake disk lists: the system disk never appears and without the `Ventoy` label nothing is installed;
  - `ventoy.json` merging;
  - package signature verification;
  - update mode without touching data.
- The real test is done with the USB drive in the immutable VM (as in `docs/vm-testing.md`) and then on a test drive that is not the everyday one.
