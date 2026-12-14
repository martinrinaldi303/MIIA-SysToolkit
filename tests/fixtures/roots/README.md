**English** · [Español](README.es.md)

# System root fixtures

## Real

- `archiso_vbox_real/`: captured with `--capture-fixture` on the archlinux-2026.08.01 live image in VirtualBox 7.2.8
  (2026-12-07), booted directly from the ISO (not via Ventoy). `proc/mounts` was added by hand with the
  two relevant lines of that session (MIIA running from /tmp).
- `kali_vbox_real/`: captured on kali-linux-2026.3-live-amd64 in VirtualBox 7.2.8 (2026-12-07), user
  `kali` (uid 1000), booted directly from the ISO. `proc/mounts` added by hand as above.

- `fedora_vbox_real/`: captured on Fedora 44 Workstation Live in VirtualBox 7.2.8 (2026-12-09), user
  `liveuser` (uid 1000), booted directly from the ISO. It is the first one with `proc/mounts` captured
  by `--capture-fixture` (before, it was added by hand).
- `ubuntu2610_ventoy_real/` (2026-12-11): Ubuntu 26.10 desktop booted **via Ventoy 1.1.19** from the
  real USB drive (VM `miia-ventoy`), user `ubuntu` (uid 1000). The cmdline has no `boot=casper`; casper is
  recognized by the squashfs on `/rofs`.
- `fedora45_ventoy_real/` (2026-12-11): Fedora Workstation Live 45 via Ventoy 1.1.19, user `liveuser`.
  `/run/overlayfs` is a link to `/run/initramfs/overlay/overlayfs` (inside the `/run` tmpfs); the
  capture copies files and not links, so the test simulates it with the target that session showed.
- `clonezilla_ventoy_real/` (2026-12-11): Clonezilla live 3.3.3-15 via Ventoy 1.1.19, console
  (`Enter_shell`), user `user` (uid 1000).
- `puppy_ventoy_real/` (2026-12-11): TrixiePup64Wayland 2606 via Ventoy 1.1.19, root console. It includes
  `etc/rc.d/PUPSTATE` (`PUPMODE=5`), which the capture copies since that day.
- `tails_ventoy_real/` (2026-12-11): Tails 7.11 (`.img`) via Ventoy 1.1.19, user `amnesia`, without an
  administrator password and not connected to Tor. The cmdline has `boot=live` (and the parameters
  Ventoy adds: `rdinit=/vtoy/vtoy`, `ventoyos=tails`).

## Synthetic

**Synthetic**: written by hand with the tokens each project documents (live-boot,
casper, archiso). They are not real captures. In Phase 5 they are replaced by captures
made on each ISO with:

    sh /path/MIIA/miia.sh --capture-fixture /tmp/fixture-<iso>

The empty directories (`dev/mapper/ventoy`, `sys/class/block/sda`, `etc/amnesia`)
only simulate that the path exists.

- `inventory/` (2026-12-10): for `miia/core/inventory.py` (choosing by number). It has a SATA
  SSD with Windows and Linux, an NVMe with EFI and data, the Ventoy USB drive (with its partition taken
  by `dm-1`), an empty card reader, mounted folders, network cards and routes.
  - In `/sys/block` there are folders instead of symbolic links.
  - The udev data files are named `run/udev/data/b8_0` instead of `b8:0`, because Windows does not
    allow `:` in file names. `tests/test_inventory.FixtureProbe` does that conversion.
  - `proc/net/route` is in the byte order of a little-endian computer.
