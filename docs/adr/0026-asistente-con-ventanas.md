**English** · [Español](0026-asistente-con-ventanas.es.md)

# ADR 0026: A windowed wizard for the installer

Status: **Accepted** (Martín's request, 2026-12-12). It changes points 3 and 6 of [ADR 0024](0024-instalador-con-ventoy.md): the confirmation to erase and the text interface. The rest still applies.

## Context

After using the installer in text mode, Martín asked for a graphical wizard, on Windows and on Linux with a desktop: choose the disk, the folder and the ISOs with clicks, press «Next» and type nothing.

## Decision

1. **Same rules, another face.** The steps are in `flow.Engine`; the text mode (`flow.Installer`) and the wizard (`wizard.Wizard`) only change how questions are asked. Only USB disks are offered, everything is downloaded before erasing and the disk is read again right before.

2. **Pages and drawing, kept apart.** `wizard.py` builds each page and decides what comes next. The windows only draw it and return what was chosen, in another process and with one JSON line per message (`window.py`). The engine accepts only options it offered: an invented disk number, a disabled option or an unconfirmed erase are rejected.

3. **Windows: PowerShell with Windows Forms** (`ventanas.ps1`), which already ship with the system. Embeddable Python does not ship `tkinter`, and adding it meant more binaries in the package. `Instalar-MIIA.cmd` asks for administrator permission and opens the wizard without a console.

4. **Linux: GTK 3 with `python3-gi`** (`gtk_ui.py`), which Ubuntu, Mint and Kali ship on their ISO. The windows run as the user, because Wayland does not allow opening them as root, and the engine runs separately: `sudo` if it asks for no password, as in live sessions, and otherwise `pkexec`.

5. **Erasing is confirmed without typing.** Before, the disk name had to be typed. The wizard shows in red what the disk holds; the user has to tick «I understand: everything on … will be erased» with its name, and only then is the «Erase and install» button enabled. Enter does not confirm on that page. The text mode still asks for the name.

6. **Nothing is touched until confirmed.** Every question comes first, the user can go back, and the disk list refreshes by itself when one is plugged in. While Ventoy partitions, it cannot be cancelled; in every other step, it can.

7. **The text mode stays** for computers without a desktop (`--texto`) and as plan B: if the windows do not open, the installer continues in a console.

## Consequences

- There are two drawings (PowerShell and GTK) of the same pages. A new page is written once in `wizard.py`; a new type of control has to be added to both.
- ISOs located on the disk about to be erased are rejected: they would be lost before being copied.
- On a Windows with script policies blocked by the organization, the windows do not open and the console is used.
- Tests: `tests/test_installer_window.py` walks through the wizard with a simulated window and a fake disk. The drawing is tested by hand: see `docs/vm-testing.md`, section 6.
