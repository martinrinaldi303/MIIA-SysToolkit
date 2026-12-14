**English** · [Español](0019-abrir-el-escritorio-al-salir.es.md)

# ADR 0019: Opening the newly installed desktop when leaving MIIA

Status: **Accepted**. Not tested on the ISOs: it still has to be verified on Arch and Kali.

## Context

Martín tried MIIA on Kali and Arch (2026-12-10). On Arch he could not leave MIIA and had to turn the computer off with the power button. He asked for an `/exit` and, after installing a desktop with `system.desktop_install` (ADR 0013), for the environment to restart so that it appears.

`/salir`, `/exit` and Ctrl+D already closed MIIA, but only `/salir` was listed in the help. `exit` or `salir` without a slash were taken as a request ("I did not find a task"). That is the most likely cause, although it is not confirmed. On the Arch live system, the installation result also said "leave MIIA and type `startx …`".

Making it appear is something the tool cannot do:

- **Without a display manager** (Arch live: root on the console), `startx` has to be run. It needs the terminal, and the tool runs with its output captured by the executor.
- **With a display manager** (Kali: lightdm), it has to be restarted. That closes the graphical session, including the terminal where MIIA runs, in the middle of execution.

## Decision

1. **Exit with or without a slash.** `salir`, `exit`, `quit`, `/salir`, `/exit`, `/quit` and `/q` close MIIA (so does Ctrl+D). The greeting and `/ayuda` say so. When leaving on a text console, MIIA reminds the user that the computer is turned off with `poweroff`.

2. **The tool makes the new desktop the default session.** When installing on the live system with an enabled display manager (`/etc/systemd/system/display-manager.service`):
   - **lightdm:** writes `/etc/lightdm/lightdm.conf.d/90-miia-escritorio.conf` with `user-session` and `autologin-session`;
   - **sddm:** writes `/etc/sddm.conf.d/90-miia-escritorio.conf` with `[Autologin] Session=`;
   - **gdm and others:** touches nothing, and the result says to choose the desktop when logging in.

   The session is looked up in `/usr/share/xsessions` and `/usr/share/wayland-sessions`, the X11 one first (`plasmax11`, `gnome-xorg`). It is a separate file in the live system's RAM: it is lost on reboot.

3. **MIIA offers to open it and does so after closing.** If the last operation successfully installed a desktop on the live system, MIIA asks "Do it now? [Y/n]". If the answer is yes:
   - it finishes as usual: offers to save the report, stops the AI and closes the database;
   - then it replaces its process (`os.execve`, with a fixed `PATH`) with one of these commands:
     - **display manager enabled and with the file from point 2:** `systemctl restart display-manager.service`, with `sudo` if MIIA is not running as root (if sudo asks for a password, it asks in that terminal). On a desktop it warns first that the session will close with all its windows;
     - **no display manager and on a text console:** `startx /usr/bin/<session>` (`startxfce4`, `mate-session` or `startlxqt`, the ones the tool installs on Arch);
     - **any other case:** it offers nothing, and what the tool's result says applies.

4. **Nothing comes from untrusted data.**
   - The desktop is the enum value MIIA validated and placed in the result's `argv` (`installed_desktop`), not the tool's output.
   - The paths of `systemctl`, `startx` and the session come from `Probe.which` with the fixed `PATH`.
   - If the runtime signature is not verified (ADR 0014) it is not offered, because it may run as root.
   - It is recorded in the audit log as a `handoff` event, with the `argv`.

Code: `miia/core/handoff.py`, `App.offer_desktop` in `miia/interface/tui.py` and the end of `miia/__main__.py`. Tests: `tests/test_handoff.py`.

## Rejected alternatives

- **Restarting the display manager from the tool** (`systemctl --no-block restart`, or `systemd-run` with a delay): the session is cut while MIIA waits for the result. The step's record is lost and saving the report is not offered.
- **Having the tool run `startx`:** the executor captures the output and has a timeout. X would be left without a terminal and MIIA blocked until the desktop is closed.
- **Having the `miia.sh` launcher read what to open at the end:** it would have to interpret data written by MIIA. With `execve` from MIIA, the command comes from a fixed list in the code.

## Consequences

- `system.desktop_install` now asks for the target (`live` or `disco`); before it was `live` without asking and there was no way to choose `disco` from the TUI.
- Not verified:
  - that Kali's lightdm enters the new desktop with `autologin-session` instead of the user's remembered session;
  - that `startx` as root opens XFCE on the Arch live system;
  - the behavior with sddm.

  Until it is tested on the ISOs, the feature is listed as experimental in `docs/estado.md`.
- If the restart does not enter the new desktop, the old path remains: log out and choose it on the login screen.
