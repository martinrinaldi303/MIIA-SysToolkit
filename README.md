**English** · [Español](README.es.md)

# MIIA SysToolkit

A portable, **offline** technical assistant that runs from a USB drive with Ventoy. You boot a Linux distro, type `miia` and describe what you need: "check the disk", "I have no Internet", "I want to recover files". MIIA detects the computer, picks from its 50 tools, asks for your authorization, runs them and saves a report.

The AI is local and optional. Without it, MIIA works with rules. The program and the installer are available in Spanish and English (`/language en`).

**Download and overview: [toolkit.miiaia.com/en](https://toolkit.miiaia.com/en/)** · **Español: [toolkit.miiaia.com](https://toolkit.miiaia.com/)**

> **Status: version 0.1.1, beta.** It may fail. What is tested and what is not, in [docs/estado.md](docs/estado.md).

## What it does

You can also [add your own scripts](docs/usage.md) and ask for them just like the others.

50 tools for disks, networking, forensics, recovery, hardware, security, system and administration. For example:

- **Disks:** SMART and NVMe health, space, safe checking and repair, surface test.
- **Network:** diagnostics, latency, Wi-Fi, connected devices, packet capture, static IP or DHCP.
- **Recovery:** deleted files with PhotoRec, backups, copying disks with bad sectors.
- **Forensics:** copy and E01 image with verification, examining a powered-off Windows or Linux.

It remembers what was done in a database stored on the USB drive, shared by every distro.

## Where it was tested

Booting from Ventoy, as of 2026-12-13:

| Environment | In a VM | On real hardware | Notes |
|---|---|---|---|
| Arch (2026.08.01 and 2026.12.01) | Yes | Yes | The most tested, with and without AI. |
| Kali 2026.3 | Yes | Yes | With and without AI. |
| Fedora 45 Workstation | Yes | Pending | Needs Ventoy 1.1.19 or later. |
| Ubuntu 26.10 | Yes | Pending | |
| Linux Mint 22.3 | Yes | Pending | |
| Clonezilla 3.3.3 | Yes | Pending | From the console. The network is brought up by hand. |
| GParted Live 1.8.1 | Yes | Pending | No `miia` command: it opens with `miia.sh`. |
| Puppy (TrixiePup64 2606) | Yes | Pending | No `miia` command. It ships fewer programs. |
| Tails 7.11 | Partly | Pending | Tested without an administrator password. Active network tools and user tools are blocked. |
| Hiren's BootCD PE (Windows PE) | Not usable yet | — | MIIA opens, but its tools are for Linux. |
| Rocky 10.3 Workstation | Did not boot | Pending | Requires an x86-64-v3 processor, which the VM does not offer (direct ISO, without Ventoy). |
| Rocky **boot** | No | No | It is a network installer. |

- **Ventoy persistence:** tested in a VM with Arch and Kali. For now it is configured by hand.
- **Hardware:** x86-64. For the AI, the free RAM decides which model can be used.
- "Yes" means MIIA starts, detects the environment and runs tools there, not that all 50 were tested. The details are in the [compatibility matrix](docs/compatibility-matrix.md).

## Installing it on a USB drive

> **Installing Ventoy erases the whole chosen disk.** Only USB disks are offered and confirmation is always required. If the disk already has Ventoy, MIIA is installed or updated without erasing anything.

The installer has a windowed wizard for Windows and Linux. To install:

1. Download the installer for your system from [the website](https://toolkit.miiaia.com/en/) and compare its SHA-256 with the published one.
2. On Windows, open it and accept the permission prompt. On Linux, `sh instalar-miia-<version>.sh`.
3. Choose the disk, the AI model and the ISOs.
4. Boot the computer from the USB drive, pick a distro, open a terminal and type `miia`.

Signature fingerprint: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`. MIIA shows it at startup: if it does not match, do not use that drive.

## Security

- The model **never** generates commands: it proposes a task from a closed list and the core validates it ([ADR 0002](docs/adr/0002-structured-intents.md)).
- Every sensitive operation asks for authorization. Destructive ones are disabled by default and never offered to the AI ([ADR 0004](docs/adr/0004-risk-levels-policy.md)).
- The program is signed and verified at startup ([ADR 0014](docs/adr/0014-firma-del-runtime.md)).
- MIIA does not repair, mount read-write or install GRUB on its own drive.

To report a vulnerability, see [SECURITY.md](SECURITY.md). Do not open a public issue. The Windows installer is not signed yet: how to check it, in the [code signing policy](CODE-SIGNING.md).

## Development

Only the Python standard library (3.12 or later) and Bash, with no dependencies and no build step ([ADR 0001](docs/adr/0001-python-stdlib-bash.md)).

```sh
python -m unittest discover -s tests -t .
python run_miia.py --list-tools
```

## Documentation

Every document is available in English (`*.md`) and Spanish (`*.es.md`). Some file names keep their original Spanish wording.

- [Usage](docs/usage.md)
- [Status](docs/estado.md): implemented, experimental and planned.
- [ISO compatibility](docs/compatibility-matrix.md)
- [Architecture](docs/architecture.md)
- [Ventoy integration](docs/ventoy-integration.md)
- [VM testing](docs/vm-testing.md)
- [Decisions (ADR)](docs/adr/README.md)
- [Roadmap](docs/roadmap.md) and [original request](docs/requirements.md)
- [To-do list](docs/pendientes.md)
- [Logbook](docs/bitacora.md): what was done by date, findings and pending items.

## License

MIIA SysToolkit is free software under the [GNU General Public License version 3](LICENSE). The third-party programs that come with the package have their own licenses: see [docs/licencias.md](docs/licencias.md).
