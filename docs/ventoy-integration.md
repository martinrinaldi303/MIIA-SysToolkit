**English** · [Español](ventoy-integration.es.md)

# Ventoy integration

Source: Ventoy's official documentation (checked on 2026-12-07): `plugin_injection`, `plugin_persistence`, `plugin_control`, `plugin_entry`, `doc_linux_remount` and `doc_live_injection` on ventoy.net.

## What Ventoy does and does not do

- Ventoy **boots** the image. It does not run programs of its own inside the booted system.
- The image is mapped with device-mapper, so the data partition (exFAT, `D:` on Windows) may show up as "busy" inside the ISO.
- The configuration is read from `ventoy/ventoy.json` on partition 1. It is UTF-8, case-sensitive and does not allow comments. It has existed on the drive since 2026-12-09 and is built by `deploy/ventoy_config.py` (ADR 0021).

## Accessing the data partition from Linux

According to the documentation, since Ventoy 1.1.18 most desktops show it in the file manager. The tested list includes Fedora 44, Ubuntu 26.04 and Mint 22.3. When it does not show up, the launcher applies this sequence **in order, stopping at the first success**:

1. Look for an existing mount labeled `Ventoy` (`findmnt -rn -S LABEL=Ventoy`, or walk `/proc/mounts` looking for `MIIA/miia.sh`).
2. Mount the device-mapper device that has `LABEL=Ventoy` (`blkid -t LABEL=Ventoy -o device`), with `udisksctl mount -b` if there is a desktop session or with `mount` if running as root. Ventoy's documentation calls it `/dev/mapper/VentoyPart`, but **Ventoy 1.1.17 on Arch creates it as `/dev/mapper/sda1`** (verified on 2026-12-08), and in that case `/dev/sda1` gives "Can't open blockdev". On Kali (same version) the mapping exists as `/dev/dm-1`, but udev does not create the link in `/dev/mapper`, and as a regular user `blkid` does not list it: it has to be found with `sudo blkid -t LABEL=Ventoy -o device`. The name is not assumed: it is looked up by label. If mounted with `mount` (root), `uid=$(id -u),gid=$(id -g)` has to be passed, otherwise the exFAT is owned by root and MIIA cannot write.
3. If the node does not exist: `udevadm trigger` + `udevadm settle` and retry.
4. If it still does not exist: create the documented linear mapping (`dmsetup create VentoyPart` on the real partition). This step **requires confirmation**: it creates a device, although it does not write to the disk.

The launcher never formats, repairs or runs `fsck` on the partition.

## Integration mechanisms per environment

| Mechanism | How | Environments | Phase |
|---|---|---|---|
| **M1. Manual launch** | The user opens a terminal and runs `sh /path/to/Ventoy/MIIA/miia.sh`. | Any Linux with python3: the 6 verified ISOs. | MVP (2) |
| **M2. LiveInjection** | A `live_injection.tar.gz` file (official `ventoy/LiveInjection` tool, `sysroot/` → `/`) with a `miia` command and a `.desktop` shortcut. Declared per image in `ventoy.json` → `"injection"`. | Ubuntu, Mint, Fedora, Kali and Arch are on Ventoy's tested list, but with old versions: **every current ISO has to be tested**. | 5 |
| **M3. Persistence** | `.dat` files created with `CreatePersistentImg.sh` and declared in `"persistence"`. Labels: Ubuntu/Mint `casper-rw`; Kali and Clonezilla `persistence` with `-c persistence.conf`; Arch and Fedora `vtoycow` (Fedora with `selinux=0`). | Optional, to install missing dependencies just once. **Never on Tails.** | 5 |
| **M4. WinPE injection** | The `injection` plugin extracts a `.zip`/`.7z` into `X:` and runs `X:\VentoyAutoRun.bat`. | HBCD PE. Tested in a VM on 2026-12-13: it runs before the desktop and the embeddable Python works. Tools for Windows are still missing. | 4 |
| **M5. No integration** | The limitations are documented. | Win11 (installer) and Rocky boot (network installer). | n/a |

## M2 in practice: the `miia` command (2026-12-09)

It is built with `python deploy/build_injection.py live-injection-1.2.tar.gz --sha256 60127db8c122989341f5b3a2ef9047c119206ad5abb576ca9c12fd750f6a4b54 --dest miia_injection.tar.gz`. The script starts from LiveInjection's official v1.2 release (GPL-3.0, not stored in the repository), verifies the hash and leaves everything as is except for one change: it removes the `chmod -R 777` from `hook.sh`. That chmod, together with the `cp -a` over existing folders, could leave `/usr` and `/usr/local` writable by anyone. Permissions are fixed at packaging time: 755/644, owned by root. The package includes a `NOTICE` with the license and the change.

It injects two files:

- `/usr/local/bin/miia` (`deploy/live_injection/miia`): looks for a mounted drive with `MIIA/miia.sh`. If it does not find one, it mounts the partition labeled `Ventoy`, trying the `dm` devices first, because Ventoy takes `/dev/sda1` and the Kali desktop icon fails with `Can't open blockdev`. It mounts with `mount` if running as root, with `udisksctl` without a password or with `sudo`, and then runs `miia.sh`.
- `/usr/share/applications/miia.desktop`: the "MIIA SysToolkit" icon in the menu.

When copying, LiveInjection makes the live user the owner of the new files if there is only one in `/home`. It is its original behavior and it is left as is.

`ventoy.json` declares the injection per image. Since 2026-12-10 (ADR 0021) each Kali, Arch, Fedora Workstation, Mint and Ubuntu desktop ISO has three entries: the exact name, a wildcard that covers new versions and the `/MIIA-ISO` folder. They are built with `python deploy/ventoy_config.py <drive>` (adding `--escribir` to save). **Status:** tested on **Kali** via Ventoy (VM with the real USB drive, 2026-12-09):

- Both files appear owned by root, 755/644, and `/usr` stays at 755.
- The first version of the launcher failed: without root, `lsblk` only sees the `Ventoy` label on `/dev/sda1` (busy) and not on the `dm`. Now it looks in `/sys/class/block/dm-*` for the `dm` that takes the whole partition. With that, `miia` mounted `/dev/dm-1` with sudo and started MIIA from the drive.

With the final package on the drive (sha256 `5061e05c…`), `miia` worked booting from Ventoy:

- **Arch:** as root, it mounted the drive and started MIIA.
- **Kali:** it mounted `/dev/dm-1` with sudo and started MIIA.

- **Ubuntu 26.10** (2026-12-10): with the new `ventoy.json` entry, it mounted `/dev/dm-1` with sudo and started MIIA.

Mint 22.3 (2026-12-10) and Fedora 45 (2026-12-11, with Ventoy 1.1.19) also have `miia` and the menu icon. For Fedora, `build_injection.py` fixes LiveInjection v1.2's `distro/rhel7/hook.sh`, which copied its hook to `/lib/dracut/hooks`, a path dracut 111 no longer has. On Fedora, `udisksctl --no-user-interaction` lacks permission and the launcher mounts with `sudo`, which authorizes without asking because `liveuser` has no password. Clonezilla has no entry in `ventoy.json`. To turn the injection off, deleting `ventoy/ventoy.json` from the drive is enough. HBCD needs M4 (Windows PE). Tails, Puppy, GParted and Clonezilla stay out until tested.

## Per-image considerations

- **Tails:** do not mount the drive by default, do not write and do not use Ventoy persistence (Tails has its own). MIIA only runs if the user mounts the drive by hand. Reports in RAM.
- **Puppy (TrixiePup64):** runs as root. For confirmation purposes, the policy engine treats root the same as an unprivileged user.
- **Clonezilla:** text console. The TUI must depend neither on a desktop nor on mandatory ANSI colors.
- **GParted Live:** minimal desktop with a terminal and python3 3.13.

## ventoy.json on the drive

It is built by `deploy/ventoy_config.py` (ADR 0021). These are the entries for an Arch ISO; the folder entry appears only once:

```json
{
  "injection": [
    { "image": "/archlinux-2026.12.01-x86_64.iso", "archive": "/ventoy/miia_injection.tar.gz" },
    { "image": "/archlinux-****.**.**-x**_**.iso", "archive": "/ventoy/miia_injection.tar.gz" },
    { "parent": "/MIIA-ISO", "archive": "/ventoy/miia_injection.tar.gz" }
  ]
}
```

Persistence (M3) is not declared on the drive yet. Tested in a VM on 2026-12-13 with Arch (`vtoycow`) and Kali (`persistence`): Ventoy enables it without changing the kernel command line, so MIIA detects it through the mounts. When it is added, keep in mind that without `autosel` Ventoy asks the user on every boot whether to use persistence. According to the documentation, `autosel` without `timeout` chooses without asking (`0` = no persistence), so it is not used.
