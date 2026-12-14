**English** · [Español](0024-instalador-con-ventoy.es.md)

# ADR 0024: The installer also installs Ventoy

Status: **Accepted** (Martín's decisions, 2026-12-11). [ADR 0026](0026-asistente-con-ventanas.md) changes points 3 and 6. It replaces point 1 and closes the "Open decisions" of [ADR 0018](0018-instalador-de-la-unidad.md). The rest of 0018 still applies.

## Context

ADR 0018 proposed an installer that works on a USB drive that already has Ventoy, leaving its installation to the user. Martín asked for anyone to be able to prepare a USB stick, an SSD or an external disk: the installer prepares the environment, installs Ventoy and everything MIIA needs, and the user adds whatever ISOs they want.

## Decision

1. **Ventoy is installed with its official tool, without reimplementing or redistributing it.**
   - The installer downloads the official GitHub release (1.1.19, the version MIIA was tested with) and checks its SHA-256, which is fixed in the signed code.
   - Windows: `Ventoy2Disk.exe VTOYCLI /I /PhyDrive:N /FS:EXFAT`. `/NOUSBCheck` is never used: that way Ventoy itself also refuses if the disk is not USB.
   - Linux: `Ventoy2Disk.sh -i` (or `-I` to start from scratch on a disk that already had Ventoy).
   - MBR by default, like Ventoy. GPT only if the disk is larger than 2 TB, which MBR cannot address.
   - Ventoy's exit codes are not documented as a contract. Success is confirmed by reading the disk again: the `Ventoy` and `VTOYEFI` partitions must be there.

2. **Which disks are offered: USB only.** USB sticks, SSDs and external disks. An internal disk is never offered, even if it is not the system disk. Nor are:
   - the system disk, even if it is on USB;
   - the disk the installer runs from;
   - a disk in use (LVM, LUKS, swap or the live session that booted from it);
   - read-only disks, disks with 4096-byte sectors (Ventoy does not support them) and disks smaller than 4 GB.

   The excluded ones are listed with the reason.

3. **Erasing requires a strong confirmation.** The disk's contents are shown and its model has to be typed. Right before erasing, the disks are read again: if the chosen one changed number, model, size or serial, it is cancelled.

4. **If the disk already has Ventoy, nothing is erased.** By default MIIA is installed or updated keeping the ISOs, the memory (`data/`), `config/miia.toml` and every other file. Updating Ventoy is a separate question, and starting from scratch is an explicit option.

5. **Windows: official embeddable Python** from python.org, inside the package. Linux: the distro's `python3` (3.12 or later, same as MIIA). A single logic and standard library only.

6. **Text interface,** like MIIA. Embeddable Python does not ship `tkinter`.

7. **Release package** (`deploy/make_release.py`): a zip with the installer, the signed runtime, `llama-server`, the portable programs and the injection. A signed manifest covers every file, and the installer verifies it before writing anything.
   - It is signed with the same key as the runtime (ADR 0014). The public key is fixed in the installer.
   - **Limit:** anyone who modifies the zip can also modify the installer. That is why the zip's SHA-256 has to be compared with the one published on the release page.

8. **Only what is missing is downloaded:** Ventoy and the chosen AI model, with resume and SHA-256. If the files are already in `descargas/`, next to the installer, it works without Internet. The AI is optional.

9. **ISOs.** The installer does not download ISOs. It shows what the matrix says about each one it finds on the drive and can copy whatever the user has. `ventoy.json` always carries the wildcards of the tested families, even if the disk is empty: an ISO added later gets the `miia` command without running the installer again.

10. **The boot partition (`VTOYEFI`) is protected from an accidental format** (2026-12-11: it happened with the real USB drive).
    - A disk is recognized as Ventoy's by the position and size of its partitions, the same way Ventoy does it, **not by the label**. If the boot partition was formatted, the disk is still Ventoy's and holds the user's files: repairing it is offered, not erasing it.
    - Updating Ventoy rewrites that partition, but on Windows it does not restore its `EF` type, and without it Windows shows it as if it were another USB stick. The installer restores it (`diskpart`, `set id=EF`; on Linux, `sfdisk --part-type`) and removes its drive letter.

## Out of scope

- **M3 (persistence):** later. MIIA's memory does not need it.
- **Windows PE:** after the installer, reusing the same embeddable Python.

## Consequences

- Administrator (Windows, with UAC) or root (Linux) rights are required.
- When a new Ventoy version is published, the version and both SHA-256 in `installer/ventoy.py` have to be changed and tested again.
- The package redistributes GPL programs from Debian: the license texts and `FUENTES.txt` (ADR 0023) go inside.
- **Tests:** with fake disk lists, with a local HTTP server for downloads and with a fake system for the complete flow. The real test is done in a VM with an empty virtual disk, never on disk 0 or on the everyday USB drive.
