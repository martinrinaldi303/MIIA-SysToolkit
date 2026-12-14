**English** · [Español](pendientes.es.md)

# To-do list

List as of the end of 2026-12-14, in the suggested order. What is done is in the [logbook](bitacora.md).

## 1. Test on real hardware

- [ ] Network tools: 19 (IP), 27 (throughput, needs another computer) and 48 (desktop). 20 and 24 worked.
- [ ] Find out why the USB drive disconnected: repeat a large copy on another USB port, or use another disk.
- [ ] NVMe health (42): it should offer only the NVMe and show the conclusion.
- [ ] Choosing a file by browsing into folders: 2, 7, 8 and 10.
- [ ] 31 (recover deleted files) to the end, with a separate destination disk. 32 (GRUB), only in a VM.
- [ ] `/explicar` with the AI active: on the notebook it did not finish within 5 minutes. Measure integrated GPU against CPU.
- [x] Check the 2026-12-14 fixes on hardware: `/experto` and Ctrl+C, on a notebook with Kali.
- [x] Open `Instalar-MIIA.exe` and accept the permission prompt: it finished fine on Windows (2026-12-14).
- [ ] Update the 8 GB USB drive with the new installer and chat with the Lite AI.

## 2. For publishing

- [x] Version: 0.1.0, beta (2026-12-14).
- [x] Check CI in GitHub's Actions tab: green up to `1572aaf` (2026-12-14).
- [x] Make the repo public (2026-12-14).
- [x] Turn on *Private vulnerability reporting* (2026-12-14).
- [x] Download the sources again (206 files, 258 MB): identical to `deploy/licenses/FUENTES.sha256` (2026-12-14).
- [x] Release [`v0.1.0`](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases/tag/v0.1.0) published as a beta, with the sources and SHA-256 (2026-12-14).
- [x] Download page at [toolkit.miiaia.com](https://toolkit.miiaia.com/) (2026-12-14).
- [ ] With each new version, update `web/index.html` (link, size and SHA-256) and upload `web/` again to Cloudflare Pages, project `miia-systoolkit`: it is uploaded by hand.
- [ ] Have someone outside the project install it.

## 2b. English and single-file installer

- [x] Open `Instalar-MIIA-<version>.exe` on Windows: it installed fine in English (2026-12-14). Still to check that it deletes its temporary folder on close.
- [x] Install in English on a USB drive and use MIIA on real hardware (notebook with Arch, 2026-12-14).
- [ ] See the AI answering in English: the notebook did not have enough RAM.
- [x] Published: release [`v0.1.1`](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases/tag/v0.1.1) (beta) and the page in both languages (2026-12-14).
- [ ] Test 0.1.1 on a USB drive: that «y» shows the previous experiences and that the root warning appears in English.

## 3. Small fixes

- [ ] The installer should warn that Rocky **boot** is a network installer, where MIIA does not run.
- [ ] MIIA icon in the distros' menu (today it uses a terminal's).
- [ ] `ai/evaluation.py` miscounts some small talk; afterwards, measure the Lite model.
- [ ] Decide whether «¿qué es una partición?» ("what is a partition?") should chat instead of checking the disk.
- [ ] Test Fedora from the icon with a root step, and `miia` on Clonezilla.

## 4. User tools

Done on 2026-12-13 ([ADR 0029](adr/0029-herramientas-propias.md)). Still to do:

- [x] Use `buscar_archivos.sh` on a computer: it worked on Arch, and the next update kept it (2026-12-14).
- [ ] Test the page in the Linux window.
- [ ] Optional official packages (for example, YARA rules), signed by MIIA. Not started.

## 5. Later

- [ ] Windows wizard installing from scratch on a real disk; wizard on Ubuntu and Kali.
- [ ] Secure Boot, SSDs, external disks and disks larger than 2 TB.
- [ ] Tails with an administrator password (Martín sets it).
- [ ] Persistence as an installer option: in the VM it works on Arch and Kali, but today it has to be set up by hand. Fedora, Ubuntu and Mint are pending.
- [ ] Windows PE: adapter and tools for Windows (steps 3, 5 and 6 of the [roadmap](roadmap.md)). Python and the injection already work.
- [ ] Phase 7 (security) and Phase 8 (learning): see the [roadmap](roadmap.md).
