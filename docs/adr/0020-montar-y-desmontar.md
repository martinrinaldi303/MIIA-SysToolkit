**English** · [Español](0020-montar-y-desmontar.es.md)

# ADR 0020: Mounting and unmounting partitions from MIIA

Status: **Accepted**. Not tested on the ISOs.

## Context

Since 2026-12-10, MIIA shows what it finds on the computer and the user picks it by number. Several tools ask for a mounted folder:

- checking Windows or Linux;
- the space report;
- the backup, PhotoRec and the forensic copy;
- installing a desktop on a disk;
- repairing GRUB.

On the Arch live system nothing mounts on its own, so the list came up empty and the user had to mount by hand in the terminal. Martín asked MIIA to solve this.

## Decision

1. **`storage.mount` (R3, root).** Mounts a partition chosen from the list on `/mnt/miia/<partition>`, always with `nosuid,nodev`.
   - **Read (the default):** `ro,noexec`, and it also does not replay the journal: ext3/ext4 with `noload`, XFS with `norecovery` and btrfs with `rescue=nologreplay`. `ro` alone is not enough: with a pending journal, the kernel writes to the disk anyway.
   - **Write:** for a backup destination or for installing inside a Linux. It has no `noexec`, because the chroot of `desktop_install` and `grub_repair` runs programs from the disk.
   - **NTFS:** the kernel's `ntfs3` first and, if it fails, `ntfs-3g`. With write mode and Windows hibernated or with Fast Startup, it fails and explains why.
   - **FAT, exFAT and NTFS:** mounted with the uid/gid of whoever is using MIIA (`SUDO_UID`), so they can be opened from the desktop.
   - **It refuses:**
     - swap, LUKS and BitLocker (MIIA does not open encrypted disks);
     - LVM, RAID and ZFS;
     - partitions taken by device-mapper, such as the Ventoy drive;
     - a target folder that is not empty.
   - **If it is already mounted,** it says where and does nothing.
   - It is R3 because it changes the system and, in write mode, allows writing to the disk. The confirmation is the usual one.

2. **`storage.unmount` (R3, root).**
   - Unmounts a mount point under `/mnt`, `/media` or `/run/media`, chosen from the list.
   - It never forces: no `umount -f` or `-l`. If the folder is in use, it says to close whatever is using it.
   - It refuses with MIIA's drive and if another partition is mounted inside.

3. **Mounting on the spot.** When a tool asks for a folder, the list ends with "→ mount a partition now".
   - If chosen, the session runs `storage.mount` (with its plan, confirmation and log) and asks for the folder again, which now appears in the list.
   - The mode is suggested by the manifest of the tool that needs it (`mount_mode`):
     - **read:** checking Windows or Linux, the space report and the source of a backup;
     - **write:** destinations, the root for installing a desktop and the one for GRUB.
   - The user sees it in the confirmation.
   - The action travels as a value that starts with NUL. Nobody can type it, and if it ever reached a tool, validation would reject it because of the control character.

4. **Destination on another disk.** Destinations that must be on another physical disk (forensic copy, PhotoRec, backup) declare `other_disk_than`. The list marks mounts on that disk with "SAME DISK AS …", following device-mapper. The tools still reject it at execution time, as before.

Code: `tools/storage/{mount,unmount}/`, `Session._options` and `Session._mount_for` in `miia/core/session.py`, and `source_disks` and `path_disks` in `miia/core/inventory.py`. Tests: `tests/test_session_questions.py`, `tests/test_inventory.py` and `test_mount_tools_stay_safe` in `tests/test_tools_static.py`.

## Rejected alternatives

- **Always mounting read-write:** with a hibernated Windows it can corrupt the disk, and in a forensic case it changes the evidence.
- **Mounting on `/mnt/<label>`:** the label is written by whoever formatted the disk (untrusted data) and can repeat. The partition name is unique and already validated.
- **Unmounting with `umount -l` if it is in use:** the disk stays in use behind the scenes and unplugging it may lose data.

## Consequences

- A hibernated Windows disk can be checked read-only, but not used as a destination until Windows is fully shut down.
- Not verified:
  - which ISOs ship `ntfs3` or `ntfs-3g`;
  - `rescue=nologreplay` on each live system's kernel;
  - the `udisks` mount that desktops do on their own: it still works and shows up in the list.
