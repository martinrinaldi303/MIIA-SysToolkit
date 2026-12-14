**English** · [Español](0013-instalar-entornos-graficos.es.md)

# ADR 0013: Installing desktop environments

## Context

Martín asked (2026-12-10) for MIIA to be able to install the different Linux desktop environments, "like Arch": the Arch live image boots without a desktop. He chose to have it work both for the live session and for an installed Linux, with packages coming from the Internet or from the USB drive. Until then, no tool depended on the Internet or installed packages.

## Decision

Tool `system.desktop_install` (R3, root), intent `system.desktop_install`.

- **Desktops:** XFCE, KDE Plasma, GNOME, MATE and LXQt.
- **Packages per family:**
  - Arch (pacman): `xfce4 xfce4-goodies`, `plasma-meta`, `gnome`, `mate mate-extra`, `lxqt`, plus Xorg, `xorg-xinit` and the display manager.
  - Kali: `kali-desktop-*`; for LXQt, `task-lxqt-desktop`, because Kali has no metapackage of its own.
  - Debian: `task-*-desktop`.
  - Ubuntu and Mint: `xubuntu-desktop`, `kubuntu-desktop`, `ubuntu-desktop`, `ubuntu-mate-desktop`, `lubuntu-desktop`.
  - Fedora (dnf): the environment groups `@*-desktop-environment` and `@workstation-product-environment`.
  - The Kali, Debian and Ubuntu names were verified on their official pages; the Arch and Fedora ones not yet (their sites blocked automated lookups).
- **Target:**
  - `live` installs into the session, in RAM, and is lost on reboot. On the Arch live image the `cowspace` is enlarged if needed, and only XFCE, MATE and LXQt are offered: it runs as root without a display manager and is opened with `startx`.
  - `disco` (disk) installs inside a Linux mounted under `/mnt`, `/media` or `/run/media`, with `chroot` and the live system's `/dev`, `/proc`, `/sys` and `/run`. Afterwards it enables the display manager and `graphical.target`.
- **Source:**
  - `internet` uses the official repositories: it is the first tool that needs the network, and it says so.
  - `usb` uses the packages saved in `MIIA/packages/<distro>/<desktop>/`. Before installing it checks `SHA256SUMS`, and if anything does not match it does not install.
  - `auto` uses the USB drive if there are packages and the Internet otherwise.
- **`descargar` (download):** downloads the packages to the USB drive from a live system with Internet, first as `.partial` and renaming when finished. With pacman it downloads every dependency, using an empty database and a `repo-add` index; the `:` in file names is replaced by `_` because exFAT does not accept it. With apt and dnf it downloads only what that live system is missing.
- **Security:**
  - `os-release`, which may come from an untrusted disk, is read as text and validated: it is never executed.
  - The full output goes to `/tmp/miia-escritorio.*.log` and MIIA shows a summary.
  - It is not available on Tails (`supported_environments`).

## Consequences

- It is the first exception to "nothing depends on the Internet": it is used only if the user chooses it or if there are no packages on the USB drive.
- The local pacman repository is not signed (`SigLevel = Never`) and the local `.deb` and `.rpm` files are not verified with GPG either. Integrity depends on `SHA256SUMS`, which lives on the same USB drive: the same limitation as the runtime (audit §7, signing pending).
- Installing on the Arch live system without updating the whole system can clash with the ISO's older versions. `archlinux-keyring` is updated first and installation uses `--needed`.
- apt and dnf packages downloaded on a live system may not be enough for an installed system with fewer packages.
- KDE and GNOME on a live system need about 4.5 GB of free RAM.
- **Not yet tested on Linux:** the tests run the script with `--dry-run` (plan per distro and argument validation). Martín does the first real test on his computer.
