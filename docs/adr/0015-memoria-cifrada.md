**English** · [Español](0015-memoria-cifrada.es.md)

# ADR 0015: Memory encrypted with LUKS

## Context

Persistent memory (ADR 0009) stores on the USB drive which computers were checked and what was found. If the USB drive is lost, that is readable. Python's standard library has no encryption (audit §7.2). Martín chose a 1 GB container and migrating the current memory.

## Decision

- **Container.** `MIIA/data.luks`: a 1 GB file with LUKS2 and ext4 inside. `cryptsetup` creates and opens it (`miia/database/encrypted.py`), and it is mounted on `/run/miia-data` with `nodev,nosuid,noexec`.
- **Password.** `cryptsetup` asks for it in the terminal: MIIA never reads or stores it.
- **First time on Linux.** If there is no container, MIIA offers to create one, defaulting to no.
  - If Martín accepts: it writes the file (exFAT does not support sparse files), runs `luksFormat --verify-passphrase`, creates ext4, copies `data/` inside (without the session locks) and leaves the original folder as `data.sin-cifrar/`. MIIA does not delete it.
  - If he says no, it leaves `data/.sin-cifrado` and does not ask again.
- **With a container:** it opens it at startup. If the password is wrong or `cryptsetup` or root are missing, it uses temporary memory in RAM and never the unencrypted folder.
- **On exit:** it unmounts and closes the container. If another MIIA is using it, unmounting fails and it stays open for that one.
- **Not offered:** on Tails, with a configured `data_dir`, outside the drive, while another MIIA is using the memory, or if `cryptsetup`, `mkfs.ext4` or `mount` are missing.

## Consequences

- If the password is forgotten, the memory cannot be recovered.
- Root (or password-less `sudo`, as on live systems) and `cryptsetup` in the distro are required. Without them, memory is temporary for as long as the container exists.
- **Unencrypted copy:** `data.sin-cifrar/` stays readable until Martín deletes it. Deleting a file on exFAT does not overwrite it, so the data could be recovered from the USB drive.
- **Not yet tested on Linux:** the tests use fake commands and test the orchestration (order, recovery from errors, nothing is lost).
