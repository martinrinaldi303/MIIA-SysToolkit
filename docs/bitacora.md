**English** · [Español](bitacora.es.md)

# Logbook

A record of what was done, by date, with what was tested, what was found and what was left pending. The technical details are in the linked documents; this keeps the thread. Quoted requests are kept in the original Spanish, with a translation where needed.

## 2026-12-14: second round on real hardware, and fixes

Martín tested with the 128 GB USB drive (Arch 7.3.6, Qwen3-8B), freshly updated. Reviewed with his 16 photos, the audit log and the drive's database (intact). 585 tests. Package rebuilt, sha256 `0b780243…0b6718a`.

**Worked fine:** examining a powered-off Windows (12), devices on the network (20), route to 8.8.8.8 (24), mounting partitions and the AI (ready in 275 s). `buscar_archivos.sh`, 42, 48 and `/explicar` were not run.

### Failures found and fixed

1. **`/experto` showed the list only the first time.** Now it always appears; `/experto 27` goes straight to it. «Mostrame las herramientas» ("show me the tools") also shows it.
2. **The USB drive disconnected from USB** (`error -110`) while PhotoRec was saving to it, and MIIA reported «ok, 0 files». There were 17,011 saved. Now it is an error that explains it, and the list warns that another disk is better for saving a lot.
3. **Ctrl+C closed MIIA** instead of stopping the tool. Now it stops the tool and returns. If it is modifying something, it warns and it has to be repeated.
4. **Mounting a partition in the middle of a question** returned to the same list, and it was mounted again and again. Now the one just mounted is used; if a file is needed, it opens.
5. **A command typed into a question** (`/experto`) was taken as a path. Now it cancels and is handled.
6. **Setting an IP (19)** accepted «8.8.8.8» as a card, an IP without a mask and a gateway on another network. Now they are rejected when typed.
7. **Devices on the network (20)** offered a «network» of a single host, with «-1 addresses».
8. **Throughput (27):** the IP for the other computer appeared only after the 5 minutes were over. Now it shows while waiting (`output.live` in the manifest). It also says when the other computer does not have iperf3.

### Found while testing the fixes in the VM

- **With `sudo`, stopping a tool left it alive** (also when the timeout expired): `sudo` ignores the signal or dies alone. Now the whole group is stopped with the same authorization.
- **With a full destination, PhotoRec loops forever.** MIIA watches the space, stops it before the last 20 MB and says so.

### How it was tested

In `miia-ventoy`, with the immutable disk (Arch 2026.12.01): the 585 tests; Ctrl+C as a user and with `sudo`; PhotoRec with a healthy, a full and a disconnected destination (`scsi_debug`), and the interface with a real keyboard.

### The USB drive

After the disconnection, Windows asked to check it. The check found no problems, and MIIA's 1184 files and the three models match the originals. The ISOs were not compared. `recuperado-20261214-011740/` (2.2 GB) was left, with files recovered from the Windows disk.

It was then updated with the new package and verified: runtime identical to the installer's, valid signature, models intact, and the database and user tool unchanged.

### Test on a notebook with a Celeron N3350 and 4 GB (Kali, 128 GB USB drive)

First test on a computer with a battery, Wi-Fi and so little RAM. Reviewed with Martín's photos.

**Worked fine:** startup and signature, `/experto` always with the list, Ctrl+C stops the tool without closing MIIA, general check (battery included), Wi-Fi (RTL8xxxu, USB), inventory and quick surface test of the USB drive (3 min, no unreadable sectors). The Lite model started with 2.7 GB free.

**Fixed failures:**

- **The wizard could delete user tools:** going back and choosing another disk, the first disk's list replaced the second's. Now, in addition, the confirmation says which ones are removed. The USB drive came back without `buscar_archivos.sh`. Read afterwards: the installer left the index empty in the 00:52 update. It cannot be known whether it was this failure or because it was left unticked. It also happened with a single USB drive: choose «Start from scratch», go back and choose «Update». With the real window and a simulated disk, the direct update keeps the tick.
- **SMART on an eMMC:** it ended in an error and showed the whole JSON. Now it says those memories do not report SMART.
- **Wi-Fi:** an unrelated error appeared as a driver error, because «b43» appeared inside a memory address.
- **`/IA INICIAR`:** commands are no longer case-sensitive.
- **`/explicar` with Lite:** it did not finish within 5 minutes. The message now says so clearly. It ran on the integrated GPU (Intel HD 500, Vulkan), not on the CPU: still to measure whether the CPU is faster on such a computer.

**USB drive read read-only:** database intact, runtime identical to the previous package. There is a `FOUND.000` folder with 40 fragments from a Windows repair; several come from the PhotoRec report, which was cut off when the drive disconnected on 2026-12-13. Windows logged another read or write retry on the disk.

**Second round, already fixed (Arch 2026.12.01, same notebook):** SMART on the eMMC gives a short explanation, Wi-Fi without the unrelated error, `buscar_archivos.sh` found the ISOs on the USB drive and the full surface test of the eMMC (61.9 GB) took 5 min, with no unreadable sectors. The update kept the user tool. Uppercase commands: tests only.

### Website (draft) and public repo

- The repo became public. CI is green up to `1572aaf`, and `Instalar-MIIA.exe` finished fine with a normal start.
- Draft of the page in `web/`: HTML and CSS, with no scripts, fonts or third-party requests. It says what MIIA does and does not do. The distro table comes from the README.
- The USB drive image is an original render made for the page, with MIIA's logo.
- Viewed in the browser on desktop, tablet and phone. Not published.
- The button downloads the zip straight from the `v0.1.0` release, which does not exist yet.
- Ready to publish: third-party sources downloaded and verified (206 files) and package rebuilt with the sources notice in `LEEME.txt`, sha256 `885a647d…5176019c`. 591 tests.

### Beta 0.1.0 published

- Release `v0.1.0` on GitHub, as a pre-release. Both zips were downloaded from the page's links and are identical to the originals.
- Page at `https://toolkit.miiaia.com/`, on Cloudflare Pages (direct upload of `web/`). The GitHub Pages workflow was removed; it was not needed.
- Cloudflare adds its own anti-bot script to the page: `web/` has no scripts, but the published page does have that one.

### English and single-file installer

- **English** (ADR 0031): about 1500 texts in three catalogs, commands and requests in English, AI, installer and page. MIIA keeps working in Spanish internally. 612 tests; `tests/test_i18n.py` fails if a new message has no translation.
- **Tested on Arch** (temporary VM, direct ISO): a whole session in English. It found what the tests did not see: a template that was too general («{} en {}») and translated halfway, and untranslated titles. Fixed and tested again: only file names and disk labels stay in Spanish.
- **Single-file installer** (ADR 0032), requested by Martín: the page no longer gives a zip.
- **`.exe` tested by Martín** on the 125 GB USB drive, in English: it installed fine, kept the user tool and saved the language. Failure found: the last page came out empty if it arrived with the window minimized (the text ended up with zero width). Reproduced and fixed.
- **English on the notebook** (Arch, Celeron, 4 GB): startup, `/help` and the user tool fine. Fixed failures: the memory questions only accepted «s» and not «y», and the launcher's root warning appeared in Spanish.
- **Page:** a simple list of distros, a new title, an English version at `/en/` and step by step in `pagina-web.md`. When the CSS changed, Chrome used the old one: now it carries `?v=`.

### Beta 0.1.1 published

- Release `v0.1.1` (pre-release): `.exe`, `.sh` and third-party sources. Downloaded from the public links: identical to the originals.
- Page updated at `toolkit.miiaia.com` and `toolkit.miiaia.com/en/`, with a direct download of each installer.

## 2026-12-13 (night): user tools, Tails, persistence and Windows PE

Martín asked for every user to be able to add their tools from the installer and for the AI to be able to call them ([ADR 0029](adr/0029-herramientas-propias.md)), and for the three pending environments to be tested. 571 tests. Installer rebuilt, sha256 `9d20347f…c54e31`.

### User tools

- A `.sh` or `.py` file with a header (format in [usage.md](usage.md)), in `MIIA/herramientas-propias/`. A new page in the wizard and a new step in text mode. The package carries an example in `ejemplos/`.
- **Windows:** the page and the file picker, walked through with clicks in the real window, in simulation (without writing). Copying to the drive is tested only with tests.
- **Arch via Ventoy with Qwen3-4B:** the AI chose the two test tools with phrases that are not among their words («contame cuantos modulos del nucleo hay cargados», "tell me how many kernel modules are loaded"; «quiero contar los archivos por tipo», "I want to count the files by type"). MIIA warned that it had not reviewed them, asked for the folder and the authorization, and ran one as root and another on the drive.
- **Finding:** «que es un modulo del kernel?» ("what is a kernel module?") also chose the tool instead of chatting. It did not run because it was not authorized. It is the same open issue as «¿qué es una partición?».

- **128 GB USB drive:** Martín updated it with the wizard and added `buscar_archivos.sh`, a test script. Reviewed read-only: runtime identical to the package, valid signature and the tool registered. Still to use it on the computer.

### Installer icon

`Instalar-MIIA.exe` replaces the `.cmd`, which remains as `Instalar-alternativo.cmd` ([ADR 0030](adr/0030-lanzador-con-icono.md)). 572 tests. Package rebuilt, sha256 `62bbf79b…e945ea`; the runtime is the same one the USB drive has. Tested: the icon and the warning when files are missing. Still to open the wizard with it and accept the permission.

### The three tests, in `miia-ventoy` (immutable mode; the USB drive did not change)

- **Tails 7.11:** without an administrator password and without connecting to Tor, with MIIA downloaded into `/tmp`. Signature verified, 33 of 51 tools available, memory and reports in RAM. Latency (active network) and the user tool, denied.
  - It takes about 5 minutes to show the welcome screen.
  - Not tested: with an administrator password and from the mounted drive.
- **Persistence (M3):** Arch 2026.12.01 (`vtoycow`) and Kali 2026.3 (`persistence`), with 512 MB `.dat` files created from Arch. Ventoy asks on every boot, with persistence already selected. Files left in `/etc` and in the user's folder remained after rebooting.
  - **Bug found and fixed:** MIIA said «Persistence: no», because it looked at the kernel command line and Ventoy does not change it. Now it looks at where the write layer of `/` is. Checked on both.
- **Windows PE (Hiren's):** the M4 injection extracts into `X:` and runs `VentoyAutoRun.bat` on its own, before the desktop. The 3.14.11 embeddable Python runs with every module tested (`ssl`, `sqlite3`, `ctypes`…), as SYSTEM. MIIA opens, verifies the signature and connects the database (on `X:`, RAM).
  - **Not usable yet for working there:** the tools are for Linux. The adapter and the tools for Windows are missing.
  - Minor bug: `forensics.disk_image` is listed as available, because it is written in Python.

## 2026-12-13: the 50 tools, one by one, on real hardware

Martín went through the `/experto` list on his PC (Arch, kernel 7.3.6, BIOS boot, 128 GB USB drive, Qwen3-8B). Reviewed with his 52 photos; the drive's audit log matches, and the database is intact. His opinion: overall, very good.

- **Finished fine (28):** 1, 4, 13 to 18, 21, 22, 25, 26, 28, 34, 35, 37 to 47, 49 and 50. Number 45 read the whole NVMe (1024 GB in 12 min 48 s, with no unreadable blocks).
- **Did not apply, and MIIA said so (8):** 3 (missing `gdb`), 5, 6 and 33 (same disk or mounted disk), 9 (not a Linux), 11 (partition without a file system), 29 (no Wi-Fi) and 36 (no YARA rules).
- **Failed without network (4):** 19, 24 (also with «1» as the destination), 27 and 48.
- **Not completed (7):** 2, 7, 8 and 10 (they ask for a file), 20 (no network), 23 and 30.
- **Not run (3):** 12, 31 and 32.

### The computer without network

- The card had a link but no IPv4 **before** using tool 19, the first one that can change the network. Requesting DHCP got no address and the link was at 10 Mb/s.
- Hours later, on Windows, the same card negotiates 1 Gb/s and has an IP.
- Martín thinks he closed the router port. It is consistent with what is seen, but the photos do not prove it. No MIIA tool configures the router.
- The network tools remain untested with a working network.

### Failures found

1. Asking for a file (2, 7, 8 and 10) offers only folders, and choosing one always gives an error: folders need to be browsable.
2. `storage.mount` with `mode=escritura` (write) on a partition already mounted read-only answers «ok, no need to mount it again», and it stays read-only.
3. `storage.fs_repair` and `storage.mount` in write mode accept the `VTOYEFI` of MIIA's own drive. There was no visible damage (`fsck` found no errors), but it should not be offered.
4. A destination flagged «SAME DISK: choose another» can be chosen anyway, and is only rejected after asking for the name and the authorization.
5. Without network, the messages do not help: 19 does not mention the 10 Mb/s link, 27 asks whether the other computer is waiting, and 48 tries to download packages and shows each mirror's errors.
6. `network.dns_config` repeats the interface list and does not say there are no DNS servers.
7. «Como activo la ia» ("how do I turn on the AI") is not recognized.
8. `/experto` reprints the 50 tools every time.
9. Minor: 42 offers a USB disk and shows an `nvme` warning in English; 1 shows `[33B blob data]` lines.

10. In the log: the packet capture (23) failed because the destination was mounted read-only, and the message did not say so.

Three from the previous list came up again: `/explicar` after cancelling, disks as JSON and YARA rules.

### Fixed

- **MIIA's drive, protected** (`miia_on_own_drive` in `common.sh`): it is not repaired, not mounted read-write and GRUB is not installed on it. The GRUB case came up during the review: `recovery.grub_repair` accepted it and would have erased its boot.
- **Mounting:** if the partition is read-only and write is requested, it is remounted (only what MIIA mounted, without forcing) or it ends with an error.
- **Destinations:** the same disk and what is mounted read-only are rejected when chosen, and the question is asked again (`inventory.destination_problem`).
- **Files:** choosing a folder opens it. It is browsed with numbers, with the same roots and exclusions.
- **Without network:** 19, 24, 27 and 48 state the likely cause, and 48 does not try to download anything. `dns_config` says if there are no servers. A destination like «1» is rejected.
- **Screen:** disks as a tree, the report's conclusion always visible, and `/experto` lists only once (`/experto 37` goes straight there).
- **Small talk and memory:** «cómo activo la ia» and «me das los comandos» ("give me the commands") are understood; «qué podés hacer para ver si tengo virus» ("what can you do to see whether I have a virus") is no longer small talk; experiences from another intent need more similarity.
- **`/explicar`:** says if the last operation was cancelled, explains a tool's rejections, and the model is told that «ok» only means the program ran (the latter not tested with the model).
- **Minor:** 42 offers only NVMe and filters the English warning; 1 shows the full message; the firewall warns if there are no rules; YARA says the drive carries no rules.

Tested in the `miia-ventoy` VM (Arch 2026.12.01 from the real USB drive, immutable disk) with the signed runtime: 544 tests and each protection, with the USB drive's boot partition and a fake `scsi_debug` disk. The lack of network was simulated with `unshare -n` and replacement programs. Not tested: NVMe health and DHCP on real hardware, and the network tools with a working network.

The same day the 128 GB USB drive was updated with that runtime: signature and copy verified; data, models and ISOs unchanged, and the boot partition with its correct values.

### Licenses and README

- The package's licenses were reviewed (`licencias.md`). Three things are missing before publishing: the sources of the GPL programs in the same release, the notices of what nvme-cli and Rizin (static) carry inside, and a decision on Volatility 3, whose license reaches the tool that reads its results. Martín chose the dual license for that tool (ADR 0028).
- `deploy/stage_sources.py` lists and downloads the exact sources. Tested by listing against snapshot.debian.org (58 sources, 211 MB); downloaded the same day (206 files, 258 MB), verified and then deleted from disk. The hashes were kept in `deploy/licenses/FUENTES.sha256`.
- nvme-cli and Rizin carry libraries whose source goes separately (json-c, libarchive, zlib, glibc and musl). `deploy/stage_notices.py` builds the notices, which are already in the package. Installer rebuilt. The list of what comes next, in `pendientes.md`.
- README rewritten: it was still at Phase 5 and did not mention the installer.
- Only `main` remains on GitHub. The deleted branch had two commits of the encrypted memory, withdrawn by ADR 0017.

## 2026-12-12: the installer, tested on a real USB stick

Martín chose the recommended options: official embeddable Python on Windows, USB disks only, M3 later and Windows PE after the installer (ADR 0024).

- **Installer** (`installer/`): chooses the disk, downloads and verifies what is missing, installs Ventoy, copies MIIA and shows the status of the ISOs.
  - `disks.py`: offers only USB disks and says why it rejects the others. Right before erasing, it reads the disks again.
  - `ventoy.py`: Ventoy 1.1.19 pinned, with its official tool. The result is confirmed by reading the disk.
  - `download.py`: https only, with resume and SHA-256.
  - `package.py`: the package has a signed manifest that covers every file.
  - `setup_drive.py`: copies under a temporary name with a hash, and the runtime changes all at once. It does not touch the memory, the configuration or the ISOs.
- **Package** (`deploy/make_release.py`): 77.6 MB, reproducible. It includes neither Ventoy nor models.
- **`ventoy.json` always with wildcards:** also on a drive without ISOs, so whatever is copied later gets `miia`.
- **`E:` was not another USB stick.** Windows showed the Ventoy USB drive's boot partition as a separate drive and it was formatted by mistake (it became exFAT, type `7`). The USB drive was stuck at `grub>`.
  - It was repaired with the installer's functions: all 1342 files identical, and Ventoy's menu appeared again in the VM.
  - Three changes came out of it: recognizing Ventoy by the partition layout and not by the label (otherwise erasing the disk would have been offered), offering the repair, and restoring the `EF` type, which Ventoy for Windows does not restore.
- **8 GB USB stick, end to end:** Martín installed it by hand with `Instalar-MIIA.cmd`. It boots on BIOS and UEFI (first test on UEFI) and MIIA works. When plugged in, that USB stick once appeared as «2307 PRAM», with 0 bytes: it is its own problem, and the installer now explains it.
- **Bug found in the AI:** the instructions for the model grew with the 50 intents and no longer fit the Lite profile (nor the Medium one, when there are memories). `llama-server` answered 400 and MIIA carried on with rules.
  - Context set to 6144 in Lite and Medium; `/explicar` reserves 2400 tokens (it needed about 1900, plus the request, and reserved 1400).
  - MIIA shows the reason `llama-server` gives, and two tests check that the whole catalog fits in each profile.
  - **Tested on Arch from the updated USB stick** (VM with 4 cores, no AVX): the AI becomes active in 213 s and `/explicar` answers. The Lite model chooses the wrong task for simple requests: for «cuanta memoria ram libre tiene este equipo?» it checked the failed services, and before, with «no tengo internet», it chose none. Still to measure with the evaluation set; the rules get 137 out of 138 right.
  - **With the Lite model, the rules now decide first** (ADR 0025, Martín's decision): the AI answers only what they do not recognize, and `/explicar`. Nothing changes with Medium and Advanced. Tests only: still to see it on a distro.
- **Update on an already installed drive:** Martín ran the installer again on the same USB stick, with the option that erases nothing. The new runtime was left (the previous one, in `runtime.old`), and the model and the ISO, unchanged.
- **Windowed wizard** (Martín's request, ADR 0026): the disk, the AI, the folder and the ISOs are chosen with clicks, without typing anything.
  - The installation steps were separated from the questions (`flow.Engine`). `wizard.py` builds the pages, and `ventanas.ps1` (Windows Forms) and `gtk_ui.py` (GTK 3) draw them.
  - Erasing no longer asks to type the disk name: a checkbox that names it has to be ticked to enable the button.
  - **First installation from Linux**, in a VM with an empty 8 GB virtual USB disk: Mint 22.3 (double click on `instalar.sh`, «Run») and Fedora 44 (Wayland, with `pkexec`). The four paths were tested: empty disk, updating MIIA, starting from scratch and also updating Ventoy. In all of them, the 1180 files ended up identical to the package's, and the copied ISOs too. The resulting drive boots on BIOS and UEFI.
  - While it works, the installer prevents the computer from suspending (`systemd-inhibit` on Linux, `SetThreadExecutionState` on Windows). It came from seeing Fedora turn the screen off in the middle of a copy.
  - Bug found while testing the Windows window: the ISO list announced a change when its page no longer existed. Fixed.
  - The status of a GParted or Puppy ISO said «tested» for any version. Now it names the one that was tested.

### Real hardware with the installer's USB stick (2026-12-12)

Martín booted his PC (Ryzen 5 5600GT, 16 GB) with the 8 GB USB stick: Arch 2026.08.01 via Ventoy 1.1.19 and the Lite AI on CPU.

- **First real write to the drive:** the report, the audit log and the database were saved, and the database passes `integrity_check`.
- **Rules first (ADR 0025):** memory, network and disk status were resolved by the rules, correctly. The NVMe's SMART, correct.
- **Bug found:** with what the rules do not recognize, the Lite model chose failed services instead of chatting («para que sirve linux», «que comando uso para resetear la compu»).
- **Forensic copy to the same disk, rejected:** the source was the NVMe and the destination, one of its partitions, mounted read-only.
- **Martín's opinion:** it worked quite well; it fails when you ask it about Linux.

### The small model only chats (2026-12-12, ADR 0027)

Martín approved the fix for that failure.

- **With Lite, the AI no longer sees the task list:** it can only return text. It does not receive the memories either, which kept repeating the wrong choice to it.
- **The rules tolerate typos** («harwared», «disko», «interent») and MIIA shows what it understood. It is only used if the request matches nothing: the evaluation set stays at 137 out of 138.
- **«Resetear la compu» or «apagá el equipo»** do the same as `/reiniciar` and `/apagar`, with confirmation.
- **Tested with the real model** in a VM with Arch, in three passes: no question ended in a task. Three changes came out of it: long answers end in a complete sentence, the instructions say the topic is computing («qué es un paquete», "what is a package", was answered as a parcel) and they no longer mention the Internet.
- **The Windows wizard's first write to a real disk:** Martín updated the 8 GB USB stick with the new package and added the Rocky 10.2 (boot) ISO.
  - Reviewed afterwards read-only: the runtime is identical to the package's and its signature is valid, the model has the right hash, both ISOs are identical to the originals and Ventoy is healthy.
  - The database, the audit log and the report from the previous test were unchanged. The previous runtime is in `runtime.old`.
- **Pending:** seeing it on real hardware. A question that names something in the catalog («¿qué es una partición?») still runs the check. `--eval-intents llm` counts a `chat` answer as an error when `none` was expected: it has to be fixed before measuring Lite.

### Its own icon for the installer (2026-12-12)

Martín asked for PowerShell's icon not to show in the window and the taskbar.

- **The icon** is an «M» made like a network, with the middle node lit. `deploy/make_icon.py` draws it (standard library only): `installer/miia.ico`, from 16 to 256 pixels, and `installer/miia.png`. It also appears in the side panel.
- **On the Windows taskbar the window's icon is not enough:** the button still showed PowerShell's. `installer/taskbar.py` gives it its own identity (`System.AppUserModel.ID`). The engine does it, because `ventanas.ps1` can only draw.
- **Seen** on Windows 11, opened from the package, and on Mint 22.3 (VM), both in simulation. Not tested on Wayland (Fedora, Ubuntu): there the desktop usually does not take the window's icon, and it would only show in the side panel.
- **Not possible:** giving `Instalar-MIIA.cmd` an icon in Explorer. Windows does not allow it for `.cmd` files.

### Real hardware with the 128 GB USB drive and the Advanced model (2026-12-12)

Martín tested on his PC: Arch with kernel 7.3.6 via Ventoy, Qwen3-8B on CPU and today's runtime. Reviewed with his photos and the drive's audit log. His opinion: overall, good.

- **Worked:** «para que sirve linux» was answered as small talk; «que comando uso para reiniciar la compu» explained how to leave; «harwaware» gave the computer report; SMART, disks, space, general check and firewall, fine. It mounted three NVMe partitions read-only, including the Windows one. The AI took 277 s to be ready (184 to verify the model).
- **Not tested:** the Lite model only chatting (ADR 0027): on this USB drive MIIA chose Advanced. Still to do, on the Kingston.
- **Failures to fix:**
  1. «Que podes hacer para ver si tengo virus» shows MIIA's introduction: it is enough for the phrase to contain «qué podés hacer».
  2. The malware search asks for a folder with YARA rules, but the drive carries none and MIIA does not explain where to get them. Without rules it is useless for finding viruses.
  3. `/explicar` after an error answers «there is no result to explain yet».
  4. `/explicar` said the firewall is «in ok status», when there are no rules and everything is allowed.
  5. The model passed `device: disco` and an error was shown before the list: `grounded` accepts the word because it is in the request.
  6. «Que equipo tiene este dispositivo» and «me das los comandos» ended in «I did not find a task», also with Advanced.
  7. Disks are shown as raw JSON.
  8. «El sistema tiene malware» offered previous experiences that were unrelated.
- **Pending:** testing the 50 tools one by one.

### Next steps (2026-12-12)

- Fix the failures from the real-hardware test and see the Lite model on the Kingston.
- Then, a simple website to download the installer from GitHub. Before publishing: review licenses, make the repo public and create the first release. The list is in `roadmap.md`, Phase 6.

## 2026-12-11: Fedora 45 via Ventoy and drive updated

- **Ventoy 1.1.19 on the USB drive.** With Ventoy 1.1.17, Fedora 45 did not boot (see the matrix). Martín updated the USB drive with Ventoy2Disk ("Update"). Before that, the official zip was verified against the SHA-256 published in the release.
  - The data partition was left intact: the ISOs, `ventoy.json` and `MIIA/` are still there.
  - From this version on, the partition appears as `/dev/mapper/VentoyPart` on Arch and Fedora; with 1.1.17 it was called `sda1`. MIIA detects it anyway, because it reads the dm devices from `/sys`.
  - Starting the VM again required an elevated `VBoxSVC` (procedure in `vm-testing.md`).
- **Fedora 45 boots via Ventoy 1.1.19**, but `miia` did not appear. The cause is that LiveInjection's `distro/rhel7/hook.sh` copies its hook to `/lib/dracut/hooks/pre-pivot`, a fixed path. Ventoy treats Fedora as `rhel7`, and dracut 111 keeps the hooks in `/var/lib/dracut/hooks`. LiveInjection v1.2 is the latest version and does not fix it.
  - `deploy/build_injection.py` patches it (second change, recorded in the NOTICE): the folder is chosen as in `distro/dracut/hook.sh` from the same release. Tests in `tests/test_build_injection.py`.
  - It was tested in the VM without writing to the USB drive. From Arch (root) the package was changed on the Ventoy partition, which goes to the immutable mode's differencing disk, and the guest was rebooted **from inside**. That way the differencing disk is not discarded; powering off the VM does discard it.
  - On Fedora, `miia` and the "MIIA SysToolkit" icon appear in GNOME. MIIA starts from the icon: `dracut_live` adapter, signature verified, database connected and persistent memory. Fedora 45 ships OpenSSL 4.0.3, so the AI uses the drive's OpenSSL 3.
- **Persistence misdetected on Fedora 45.** dracut 111 creates `/run/overlayfs` as a link to `/run/initramfs/overlay/overlayfs`, even if the overlay is in RAM. The adapter took any link as persistence. Now it only does if the target is not on `tmpfs` or `ramfs` (`adapters/base.fstype_at`), with tests.
- **`sudo` on Fedora 45.**
  - `liveuser` has no password (`passwd -S`: NP) and PAM accepts it empty (`nullok`). `sudoers` has no `NOPASSWD`. So `sudo` authorizes without asking, but that authorization only applies to the terminal where it was given.
  - MIIA's executor launches the tools in a new session, without a terminal, and there `sudo -n` fails with "a password is required". That is why, in the portable programs test on Fedora 45, every root tool gave an error.
  - The 18 programs start (glibc 2.44, Python 3.15), and the tools without root gave the expected results, including the stack of a core with GDB.
  - In the VM it was tested that, with its own process group in the same session (`process_group=0`), `sudo -n` works: uid 0, without hanging.
- **Drive updated (with Martín's approval, VM powered off):**
  - `ventoy/miia_injection.tar.gz` with the `rhel7` patch; the previous one was kept as `miia_injection.tar.gz.anterior`. It was built from the previous package, which came from the official v1.2 release: same entries, same launcher and a new NOTICE.
  - Signed `MIIA/runtime`: 162 files, the same fingerprint, signature verified on `D:`.
  - `MIIA/portable/linux-x86_64`: the catalog's 985 files, verified on `D:`. 352 `.pyc` files from tests on the host had slipped in and were removed.
- **Pending for the next working day (Martín's request):**
  1. `sudo` on Fedora:
     - the executor uses its own group without a new session when elevating;
     - `session._ensure_sudo` tries `sudo -n true` again before each root step (the authorization expires and the startup detection may be stale) and, if it fails, runs `sudo -v`, which on the Fedora live system authorizes without asking;
     - "a password is required" becomes `insufficient_privilege`;
     - then, repeat the portable programs test on Fedora 45.
  2. Rebuild the injection from the official release with `build_injection.py` and compare the SHA-256 with the drive's.
  3. Test Fedora 45 on the real PC: according to Ventoy's issue, it may fail with Secure Boot.

### Second part of 2026-12-11: sudo on Fedora and plan with Martín

Martín's request: fix `sudo` on Fedora, rebuild the injection, close the pending items of phases 5 and 6 in `miia-ventoy` (he started it as administrator) and, with everything confirmed, build the **installer**. The idea is that anyone can prepare a USB stick, an SSD or an external disk: the installer prepares the environment, installs Ventoy and everything MIIA needs, and the user adds whatever ISOs they want.

- **Done: `sudo` on Fedora.**
  - `core/executor`: when elevating, it launches the tool with its own process group in the same session (`process_group=0`, function `_popen_kwargs`) and no longer with `start_new_session`. That way `sudo` sees the terminal's authorization.
  - If `sudo -n` exits with "a password is required", the result is `insufficient_privilege` (`_status`) and not an `error`.
  - `core/session._ensure_sudo` tries `sudo -n true` again before each root step and, if it fails, runs `sudo -v`. If it cannot be tested (probing without commands), what was detected applies.
  - Tests in `tests/test_executor.py` (`SudoLaunchTests`) and `tests/test_session_tui.py`.
  - **Tested in the VM:** Fedora 45 via Ventoy 1.1.19, from the USB drive and with no tricks. `miia` is there; in a new terminal `sudo -n` fails, `sudo -v` authorizes without asking for a password, and with the new code every root tool gives the expected result (`port-fedora45-sudo.log`).
  - **Still to do:** copy the new runtime to `D:\MIIA`, with the VM powered off, and test the flow from the icon, with a root step in the TUI.
- **Done: injection rebuilt from the official release** (`live-injection-1.2.tar.gz`, 945,460 bytes, SHA-256 verified). It came out byte-for-byte identical to the one on `D:` (`45afe5c1…1f69`), so nothing had to be written.
- **Done: real capture of Fedora 45 via Ventoy** (`fx-fedora45-ventoy.tar.gz` in the test results). Still to move it to `tests/fixtures/roots/`.
- **Next, in this order:**
  1. Ubuntu 26.10 via Ventoy: capture with `captura.sh` (see `vm-testing.md`) and fix `CasperAdapter`, which only looks for `boot=casper` and that is why Ubuntu 26.10 goes through the generic one. Real fixture and tests.
  2. Real captures of Clonezilla and Puppy (TrixiePup) via Ventoy; test Tails.
  3. Clonezilla in `ventoy.json` (`deploy/ventoy_config.py`), writing to `D:` with the VM powered off. Test an ISO that matches only by wildcard and another only by folder, changing `ventoy.json` inside the VM (Arch as root and rebooting from inside: it does not touch the USB drive).
  4. Optional persistence (M3) and Windows PE (steps 2 to 6): check the scope with Martín before starting, because they are large. The "real write to the drive" already happened on Martín's PC: the database in `D:\MIIA\data` has Kali and Arch sessions from his computer.
  5. Installer (ADR 0018), with what Martín asked for. To test it, an empty virtual disk in a VM; never disk 0 or the USB drive `D:`.
  6. Document, run all the tests, update `D:` (VM powered off) and commit when Martín asks.

### Third part of 2026-12-11: casper, Puppy, Tails and `ventoy.json`

Everything in `miia-ventoy` (real USB drive, immutable mode), with reboots from inside the guest.

- **Ubuntu 26.10:** the cmdline is `BOOT_IMAGE=/casper/vmlinuz --- quiet splash`, without `boot=casper`, and that is why it went through the generic one. `CasperAdapter` now also recognizes it by the squashfs mounted on `/rofs` or by the kernel in `/casper/`. In the VM it became `casper`, live yes, persistence no. On reboot, casper waits for "Please remove the installation medium, then press ENTER" behind the logo (Esc shows it).
- **Clonezilla 3.3.3-15:** `debian_live`, as expected.
- **TrixiePup64 2606:** syslinux shows "Fatal! Inconsistent data read from (0xE0)…" several times while loading the initrd, but it boots anyway. It went through the generic one (live and persistence `null`).
  - New `puppy` adapter: it reads `PUPMODE` from `/etc/rc.d/PUPSTATE`. The meaning of each mode was checked in woof-CE's `init` and `rc.shutdown`. `--capture-fixture` now copies `PUPSTATE`.
  - In the VM: `PUPMODE=5`, live yes, persistence no. On shutdown, Puppy offers to save the session; "No" was chosen.
  - On Puppy, installing desktop environments is not offered (`desktop_install` does not include it).
- **Tails 7.11 (`.img`):** boots via Ventoy. On the welcome screen, Alt+S. It was not connected to Tor, and even so the local network (`10.0.2.2`) answers.
  - `tails` adapter (restrictive), live yes, persistence `null`, no `sudo`.
  - There is no `miia` (Tails is not in `ventoy.json`). Without an administrator password, the data partition cannot be mounted: `VentoyPart` is `dm-2`, without a link in `/dev/mapper`; udisks does not know `dm-2`, and with `sda1` it answers `NotAuthorized`.
  - It was not tested with an administrator password: Martín has to set it.
- **New real fixtures:** `ubuntu2610_ventoy_real`, `clonezilla_ventoy_real`, `puppy_ventoy_real`, `tails_ventoy_real` and `fedora45_ventoy_real`, with tests.
- **Clonezilla in `ventoy.json`:** `deploy/ventoy_config.py` adds the family, only the stable Debian-based one. It was tested inside the VM, from Arch as root, changing the differencing disk (not the USB drive):
  - Ventoy's F5 check gives everything `[OK]`/`[*]`;
  - Clonezilla, **by wildcard only**: `miia` and the icon appear, and MIIA starts from the drive (`debian_live`, signature verified, database connected, 49/50);
  - Kali moved to `/MIIA-ISO`, **by folder only**: `miia` appears.
  - The final `ventoy.json` still has to be written to `D:`, with the VM powered off and approval.
- **Installer:** before starting, Martín has to decide four things: how it runs on Windows, which disks it offers, M3 and Windows PE.

## 2026-12-10: first test on real hardware (no VM)

Martín booted Kali from the Ventoy USB drive on his PC and used MIIA directly. According to the user, it "works great" («anda de 10»). What can be seen in the photos of the screen:

- **Computer:** AMD Ryzen 5 5600GT (12 threads), 15848 MB of RAM (14266 MB available), kernel 7.1.5+kali-amd64, Acer monitor, 1 TB internal disk.
- **`miia` launcher:** it worked. It warned "/dev/dm-1 needs to be mounted; sudo may ask for the live user's password" and mounted the drive.
- **Banner:** Kali Rolling (`debian_live`), live yes, persistence no, Ventoy yes, 29/30 tools, database connected and persistent memory available.
- **AI:** with 14 GB available it chose the **Advanced (Qwen3-8B)** profile, for the first time on real hardware. It was turned on: the photos show step 1/3 and then `llama-server` running and "MIIA: thinking…".
- **Persistent memory:** it saved experience #6 on the drive.
- **`/explicar`:** MIIA offered it after the result.

**To review:**

- The process list shows **two `llama-server`** at once (9.5 GB and 4.8 GB of RSS) and two `qterminal`. Martín confirmed they were two MIIA instances open in two terminals, each with its own AI: not an orphaned server. MIIA should warn when another MIIA `llama-server` is already running, because two models together can exhaust the RAM.
- "gracias" ("thanks") was interpreted as a request ("I did not find a matching task"). Greetings and thanks could be answered without looking for a task.
- Still to record the AI's and `/explicar`'s startup times on this computer, and to test examining a Windows disk.

### Portable programs, 14 new tools and tests via Ventoy (2026-12-10)

- **Martín's request:** complete the catalog with the GitHub tools that had been mentioned and the reverse-engineering ones, before Phase 7. He chose verified official packages and replacing the heavy graphical programs with console equivalents.
- **Portable programs (ADR 0023).** The drive carries 18 programs in `MIIA/portable/linux-x86_64/` (122 MB, 985 files): ddrescue, ewfacquire, ewfverify, ewfinfo, smartctl, PhotoRec, `fls`, `mactime`, mtr, `mtr-packet`, iperf3, YARA, lshw, tcpdump, nvme-cli, Rizin, binwalk and Volatility 3.
  - Origin: 72 Debian 12 packages (binwalk and pefile, from Debian 13), with the chain verified: the `InRelease` signature with the keys published by ftp-master, the hash of `Packages.xz` and the hash of each `.deb`. nvme-cli, Rizin and Volatility 3 come from their official GitHub releases, with a hash.
  - `deploy/resolve_portable.py` builds the package list with its dependencies. `deploy/stage_portable.py` builds the folder, the licenses (`licenses/FUENTES.txt`) and `config/portable.catalog.json`, which goes inside the signed runtime.
  - When a tool runs, MIIA copies into the private RAM folder only the programs that tool declares and the distro lacks, with the hash verified, and adds them at the **end** of the `PATH`: if the distro has its own, that one is used. glibc 2.36 or later is required.
  - Left out:
    - Ghidra and Cutter: Rizin covers them.
    - Guymager: ewf-tools covers it.
    - Wireshark: tcpdump covers it, and the pcap is opened on another PC.
    - Plaso: the Sleuth Kit timeline covers it.
    - Lynis: it audits the running system, which is the live one.
    - GDB: it needs `libpython3.11`; the distro's is used.
    - Memtest86+: it is already in Arch's, GParted's and Clonezilla's boot menus.
- **14 new tools (50 in total, with 50 intents):**
  - rescue with ddrescue, E01 image and its verification;
  - NVMe health and hardware inventory;
  - route with mtr, throughput with iperf3, link settings with ethtool and packet capture;
  - YARA, binary information with Rizin, firmware with binwalk, memory dump with Volatility and a core's stack with GDB.

  There are 28 new phrases in `eval/intents.eval.json`, and the rules get all of them right.
- **File parameters:** `path_kind: "file"` in the manifest. If the user gives a folder or a file that does not exist, MIIA says so before running.
- **`/persistencia`** shows the computer's anonymous id and flags sessions from another computer. It is useful for the test on the real PC (`docs/prueba-pc-real.md`).
- **Tests via Ventoy in `miia-ventoy`** (results in the matrix): Ubuntu 26.10, Clonezilla, Mint 22.3 (with the menu icon), Arch, Kali and GParted. Fedora 45 does not boot via Ventoy 1.1.17, because of a dracut hook failure that Ventoy fixed in 1.1.18.
- **Fixed after the Ubuntu test:**
  - The capture showed "10.0.2 > 10.0.2": the last number was cut off ICMP addresses, which have no port.
  - Rizin reported PIE "no" on a PIE binary: the key is `pie`, not `pic`.
  - The iperf3 download did not connect: the server served a single test and now it waits for both.
  - The ddrescue rescue said "0 MB of 50 MB" with everything read: `common.sh` leaves `IFS` without the space, and the map separates with spaces.
  - The E01 image always warned "there were unreadable sectors", because the log carries the hashes. Now it only warns if the log records read errors (not tested with a disk with errors).
  - The E01 image manifest said the SHA-256 is stored inside, but EnCase 6 stores only the MD5.
- **Pending:**
  - copying the runtime and the programs to `D:\MIIA` (requires approval);
  - Fedora with Ventoy 1.1.18 or later;
  - the test on the real PC.

### Fallback OpenSSL 3 for the AI and closing of phases 5 and 6 (2026-12-10)

- **Problem.** On Ubuntu 26.10 the AI did not start. Ubuntu 26.10 ships OpenSSL 4, and two libraries of the official `llama-server` (built on Ubuntu 22.04) require `libssl.so.3` and `libcrypto.so.3`.
- **Solution (ADR 0022), chosen by Martín among three options.** The drive carries OpenSSL 3 from Debian 12's `libssl3` package (3.0.22-1~deb12u2, `bookworm-security`), and MIIA uses it only if the distro does not ship it.
  - The whole chain was verified: the `InRelease` signature, with the key whose fingerprint ftp-master.debian.org publishes; the hash of `Packages.xz`; and the hash of the `.deb`, which also matches packages.debian.org.
  - `deploy/stage_compat.py` extracts the two libraries, the copyright file and the Apache 2.0 license. The license text came from the Ubuntu live system, and its hash is the canonical one.
  - `llama-server` runs with `OPENSSL_CONF=/dev/null`.
- **Test on Ubuntu 26.10 via Ventoy** (VM with the immutable USB drive, new runtime served over HTTP):
  - the plan chose the fallback;
  - `/proc/<pid>/maps` shows `libssl.so.3` and `libcrypto.so.3` loaded from `llama-server`'s private folder;
  - Qwen3 4B answered in 6 s;
  - the TUI banner says "with libcrypto.so.3 and libssl.so.3 from the drive", and activation passed verification (1/3) and loading (2/3);
  - the warm-up (3/3) took more than 6 minutes. It is the known slowness of this VM without AVX (the limit is 600 s); on real hardware it took 62 s.
  - Martín saw the AI working on Ubuntu and then powered off the VM.
- **On the drive:** `bin/linux-x86_64/compat/`, with Martín's permission.
- **Phases 5 and 6:** Martín declared them closed. What was left undone is recorded in `roadmap.md`, in each phase's closing.
- **Martín deleted the old ISOs** from the drive: Ubuntu 26.04, Fedora 44, Mint MATE, Puppy 260801 and Rocky 10.2 boot. `ventoy.json` still has the exact names of the ones that are gone. They do no harm, but they are cleaned up by running `deploy/ventoy_config.py` again.
- 362 tests.

### New ISOs, the tools on 8 ISOs, Windows PE and wildcard injection (2026-12-10)

- **New ISOs on the drive.** They were downloaded from the official sites and the official checksum was verified by reading from the USB drive:
  - Arch 2026.12.01, Fedora Workstation 45-1.4, Mint 22.3 Cinnamon, Rocky 10.3 Workstation live and Ubuntu 26.10 (SHA256);
  - TrixiePup64 2606-261203 (MD5 from SourceForge, where the official Puppy site leads).

  They are downloaded to the PC first: the USB drive writes at ~4 MB/s. The old versions (Ubuntu 26.04, Fedora 44 and Mint MATE) are still on the drive, because the working environment does not allow deleting at the root of `D:`. Martín deletes them.
- **`D:\MIIA`** was left with what was fixed in the tool review: valid signature and the 130 files identical to the repo.
- **VM test of the 36 tools on 8 ISOs,** each booted directly: results in `compatibility-matrix.md`. There were no false positives in the deliberately prepared cases on any of them. Fixed:
  - **Forensic copy:** it refused to copy a partition if another one on the same disk was mounted read-write. Now only what is being copied counts: the same device, its disk or its partitions.
  - **Puppy:** its `ip` is BusyBox's.
    - The interface diagnosis now explains why it cannot and suggests alternatives, instead of showing BusyBox's help.
    - The static IP shows the status with `ip addr`.
    - Ports are read with `netstat` if there is no `ss`.
    - The executor uses the `C` locale if `C.UTF-8` does not exist, because bash warned on every tool.
  - **General check:**
    - in the first 15 minutes it does not warn about the load, because the average still includes the boot (it happened on Mint);
    - `geoclue`, `anacron`, `mcelog` and `zfs-load-module` do not count as a WARNING, because on a live system they almost always fail.
  - **Services with errors:** one line per message, because a `gnome-shell` core dump hid the rest.
  - **Texts:**
    - size in MB for disks smaller than 1 GB;
    - "mounted file systems: N";
    - the timeline says how many entries there are in the period;
    - the hash warning no longer has duplicated parentheses.
- **Rocky 10.3:** it does not boot in the VM, because it requires an x86-64-v3 processor. It would not boot on PCs older than ~2013 either.
- **Hiren's (Windows PE):** surveyed, see the matrix. It ships PowerShell 5.1 and no Python.
- **`ventoy.json` with wildcard and folder** (ADR 0021, `deploy/ventoy_config.py`). Martín asked what happens if it is not updated when an ISO is replaced: MIIA disappears from that distro without warning. Now the drive has:
  - the exact names of the tested ISOs;
  - 7 wildcards, which cover new versions;
  - the `/MIIA-ISO` folder.

  The previous one was kept as `ventoy/ventoy.json.anterior`.
- **VM with the real USB drive:**
  - **Running during the writes.** The VM had been on since 13:22, at the Ventoy menu, while the ISOs, the bundle and `ventoy.json` were being copied to `D:`. This session had not started it, but it did not check whether it was on before writing either. That goes against the rule in `vm-testing.md`.
  - **The drive was not at risk.** The disk is in immutable mode and the last thing written to `MIIA/data` is from the early morning, from the use on real hardware.
  - **Reset.** With `controlvm reset`, the VirtualBox process crashed (access violation in `VBoxVMM.DLL`). It started again without damage, and this time **without elevation**.
  - **`ventoy.json` validated by Ventoy itself** (F5): the 9 exact names and the folder give `[OK]` and the 7 wildcards appear as `[*]`.
  - **Ubuntu 26.10 via Ventoy.** The injection worked and `miia` mounted `/dev/dm-1` with sudo. MIIA started with the signature verified and memory available.
  - **The AI does not work on Ubuntu 26.10.** It ships OpenSSL 4.0.3 (`libssl.so.4`), and `llama-server` b12977 requires `libssl.so.3` and `libcrypto.so.3`. MIIA detects it and carries on with rules.
  - **No adapter.** Ubuntu goes through the generic adapter: "Live: ?" and "Persistence: ?", because a casper one is missing.
  - The VM was left powered off.
- 351 tests.
- **Pending:**
  - booting an ISO that matches only by wildcard or only by folder (an ISO has to be copied or renamed on the drive, with approval);
  - AI on distros with OpenSSL 4 (Ubuntu 26.10): solved the same day (ADR 0022);
  - a casper adapter (Ubuntu and Mint), so that it detects live and persistence;
  - updating `D:\MIIA` with what was fixed today in the VMs;
  - embeddable Python on Windows PE (download with approval);
  - deleting the old ISOs;
  - checking whether on a real Fedora `sudo` accepts `liveuser`'s empty password.

### Review of the 36 tools: false positives and paths (2026-12-10)

Martín asked for all the tools to be reviewed before continuing, so as never to see a false positive or a nonexistent path again. The 36 scripts and the common library were read.

- **Two serious failures, fixed:** checking and repairing file systems took as free a partition mounted through device-mapper, such as the Ventoy drive's `/dev/sda1`, which is mounted as `/dev/mapper/sda1`.
  - The check gave false errors.
  - The repair would have written over a file system in use.
  - Now `miia_device_busy` (in `common.sh`) looks up mounts by device number, going through device-mapper, and also checks swap and the devices device-mapper holds. Checking, repairing and hashing use it.
- **False warnings fixed:**
  - **File system check:**
    - an ext4 or XFS with an unapplied journal (not shut down properly) gave «THERE ARE ERRORS»; now it gives «INCONCLUSIVE»;
    - if only the free space counters differ, it is no longer an error;
    - a FAT with the «not unmounted properly» flag is no longer reported as damage.
  - **General check:**
    - it separates `[ATENCIÓN]` (attention: an almost certain problem) from `[AVISO]` (warning: may be normal);
    - it no longer counts as hardware errors `mce:` (boot messages), the NVMe shutdown timeout, errors from the optical drive, the floppy or loop devices, nor corrected errors;
    - SMART bits 32 and 64 (threshold exceeded, old errors) become WARNING, and it checks pending, uncorrectable and reallocated sectors, NVMe wear and the self-test;
    - the temperature is compared with each sensor's limit;
    - the battery no longer mixes energy with charge and uses the battery tool's thresholds;
    - the load uses the 5-minute average;
    - no network is no longer ATTENTION.
  - **Wi-Fi:** the firmware of the graphics card, Bluetooth or wired network (`rtl_nic`) was shown as Wi-Fi firmware. And if the card works, failed attempts by `iwlwifi` or `brcmfmac` with newer versions are normal.
  - **Windows examination:** it said «it may have been left hibernated» just from seeing `hiberfil.sys` or `pagefile.sys`, which almost always exist. Now it reads the `HIBR` signature.
  - **Linux examination:** with `os-release` as an absolute link it showed the live system's distribution, and listed `su` and `mount` from `/bin` (Debian 10) as suspicious SUID files.
  - **GRUB:** with `/boot` on another partition it said «it is not a system with GRUB». Now it detects it through `etc/fstab`.
- **Misrouted requests (rules):**
  - «revisá el sistema de archivos» ("check the file system") went to the repair (new intent `storage.fs_check`, read-only);
  - «revisá windows» found nothing;
  - «revisá el linux del disco» ("check the Linux on the disk") went to the disk summary;
  - «formateá el disco» ("format the disk") went to the disk summary. Now it is refused, with or without AI (`is_refused`); «recuperá archivos de un disco formateado» ("recover files from a formatted disk") still works.
  - The phrases the tools suggest («salud del disco», «prueba de superficie», etc.) were checked one by one.
  - Evaluation with rules: 110/110 (98/101 before).
- **Small:** the forensic copy gives a clear message if the disk is unplugged before starting.
- **Unchanged, reviewed:** disk listing, disk usage, SMART, space, mount, unmount, surface test, DNS, interfaces, latency, nmap, Wi-Fi networks, switch, serial console, static IP, ports, firewall, services, battery, PCI/USB, sensors, CPU and memory, hardware, timeline, backup, PhotoRec and desktop installation. They only show data or already validated what was needed.
- 334 tests. Still to run `herramientas.sh` in the Arch and Kali VMs (`scsi_debug` disks with device-mapper, pending journal and a fake Windows).

### Testing mounting and the diagnostics on real hardware (2026-12-10)

Martín tested on Arch, from the USB drive, with Qwen3-8B. Mounting on the spot (an EFI read-only), the quick surface test and the Wi-Fi diagnosis worked. Fixed:

- **The AI filled in values the user did not say:** `/mnt/windows` (the description's example), a source for the backup and `/dev/sda` (MIIA's drive) for the surface test. The prompt instruction was not enough. Now `llm_backend.grounded` drops every model argument that does not appear in the request (fixed options count by their root: «rápida», «descargá»), and the session asks for it with the list.
- **A folder that does not exist** no longer reaches the tool: the session asks for it again with the list («is the disk not mounted?»).
- **Downloading to the USB drive:**
  - pacman 7 downloads as the `alpm` user, which could not enter root's temporary folder (700): now it is 755.
  - Besides, the download went into the verified copy in RAM (`/tmp/miia-tool-*`), because the link to `packages/` was only created if it already existed. Now the copy carries `MIIA/unidad` with the real path.
- **Wi-Fi:** a systemd line (`SysFail`, `/sys/firmware/efi`) came out as a firmware error. Now only kernel messages count.
- **Partitions with their role:** the list says «EFI boot», «Windows data (C: or another drive)», «Windows recovery», «Linux», etc., according to the type in the table (udev's `ID_PART_ENTRY_TYPE`). Without that data nothing is shown.
- **«¿Cómo salgo?»** ("how do I get out?", Martín's request): it answers with exiting, `/apagar` and `/reiniciar`, without going through the model. «Chau» ("bye") also names `/apagar`.
- 331 tests; evaluation with rules unchanged (98/101). Still to test on Arch: downloading to the USB drive, «revisá windows» with the AI, and the roles on a real disk.

### Mounting disks, /apagar and new diagnostics (2026-12-10)

Martín asked for the three proposals that follow "choosing by number".

- **Mounting and unmounting** (ADR 0020).
  - `storage.mount` mounts on `/mnt/miia/<partition>`:
    - read-only by default, without replaying the journal (ext4 `noload`, XFS `norecovery`, btrfs `rescue=nologreplay`);
    - read-write for destinations;
    - NTFS with `ntfs3` and, if it fails, `ntfs-3g`.
  - `storage.unmount` never forces.
  - When a tool asks for a folder, the list ends with "→ mount a partition now". MIIA mounts (read-only or read-write according to the tool) and asks again.
- **Tidier choosing:**
  - **`/apagar` and `/reiniciar`** (also without a slash): MIIA closes properly and then shuts down or restarts. They use the same mechanism as ADR 0019 and answer no by default.
  - **Same disk:** the destinations of the forensic copy, PhotoRec and the backup flag mounts of the source disk with "SAME DISK AS …", also through device-mapper.
  - **Optional values that matter (`ask_if`):** they are asked with Enter = default value.
    - The gateway when setting a static IP suggests the current one.
    - Desktop installation asks for the action (install or **download to the USB drive**, which could not be chosen before), the target and the source, in that order.
  - Per-tool questions no longer have a limit of 4: only invalid answers are counted. With the old limit, `grub_repair` on UEFI was cut off before asking for the EFI partition.
- **New diagnostics:**
  - **`storage.surface_scan`** (R2): read-only `badblocks`. The quick one reads 32 chunks of 128 MB; the full one, the whole disk. It stops at 100 unreadable blocks. It is R2 because it loads the disk for minutes or hours.
  - **`networking.wifi_diagnostic`** (R1): card and driver, PCI cards without a driver, rfkill (key or software), missing firmware in `dmesg`, and NetworkManager or iwd. It ends with a plain-language diagnosis and changes nothing.
  - **`system.health_check`** (R1): load, memory, temperatures, SMART of each disk, space, services, network (without traffic), battery and kernel errors. It marks [OK], [ATENCIÓN] (attention) and [?], and ends with a summary. With the AI active, `/explicar` summarizes it.
- **Catalog:** 36 tools and 35 intents. Evaluation with rules gives 98/101: all the new phrases are right, and the 3 that fail are the old ones. "no monta el disco" ("the disk does not mount") was added to the repair so it is not confused with mounting.
- **Tests:** `test_session_questions.py` and new cases in `test_inventory`, `test_handoff`, `test_registry_planner` and `test_tools_static`. The latter forbids `badblocks -w/-n` and `umount -f/-l`. 325 pass.
- **To test on the ISOs:**
  - mounting an NTFS and an ext4 read-only, also with Windows hibernated;
  - mounting read-write and making a backup;
  - unmounting something in use;
  - the quick surface test on a real disk;
  - the Wi-Fi diagnosis on a notebook;
  - the general check on Kali and Arch;
  - `/apagar` on Arch (root) and on Kali (user `kali`, with sudo).

### Exiting without a slash, opening the desktop and choosing by number (2026-12-10)

Martín tried MIIA on Kali and Arch ("works great"). He found three things:

- **On Arch he could not leave MIIA** and turned the computer off with the button.
  - `/salir`, `/exit` and Ctrl+D already worked, but the help only showed `/salir`, and `exit` or `salir` without a slash were taken as a request. That is the most likely cause (not confirmed).
  - Now `salir`, `exit` and `quit` close MIIA with or without a slash, and the greeting says so.
  - When leaving on a text console, MIIA reminds the user that the computer is turned off with `poweroff`.
- **After installing a desktop, the environment should restart so it appears** (ADR 0019).
  - MIIA asks whether to open it now. If the answer is yes, it closes as usual (report, AI, database) and runs a fixed command:
    - on Arch, without a display manager: `startx /usr/bin/startxfce4`;
    - on Kali, with lightdm: it restarts the display manager. Before that, the tool makes the new desktop the default session (`lightdm.conf.d/90-miia-escritorio.conf`, in the live system's RAM).
  - With gdm it is not offered: the desktop has to be chosen when logging in.
- **Choosing by number instead of typing paths** ("scan the environment so you only have to choose"). It is built by `miia/core/inventory.py`, which reads `/sys`, `/proc` and `/run/udev` without running anything:
  - **disks and partitions:** SATA (SSD or hard disk), NVMe, USB, SD; model, size, file system, label and where it is mounted. MIIA's Ventoy drive appears flagged;
  - **mounted folders** under `/mnt`, `/media` and `/run/media`, with what they hold: Windows, `Linux: <name>` according to `os-release`, an EFI partition or MIIA's drive;
  - **network cards:** wired, Wi-Fi or virtual, status, network and gateway;
  - **networks to scan:** the connected private ones of /22 or smaller;
  - **enum options**, numbered. In `grub_repair` the mode the live system booted in (BIOS or UEFI) is flagged.

  The chosen value is validated the same as if it were typed by hand, and typing it still works.
- **Manifests:**
  - `suggest` says what to offer: `disk` (smart_health, grub_repair), `partition` (fs_check, fs_repair, timeline) or `interface` (ip_config, switch_neighbors);
  - `required_if` asks for a parameter depending on another choice: the IP in `ip_config` when adding or removing (before, it was not asked, and from the TUI "add" failed for lack of the IP), the EFI partition in `grub_repair` with UEFI, and the root in `desktop_install` with `disco`;
  - `desktop_install` now asks for the target (`live` or `disco`).
- **Tests:** `test_inventory.py` (synthetic root `tests/fixtures/roots/inventory/`), `test_handoff.py` and new cases in `test_arguments` and `test_registry_planner`. 303 pass.
- **To test on the ISOs:**
  - leaving with `exit` on Arch;
  - installing XFCE on the Arch live system and accepting to open it (`startx` as root);
  - installing a desktop on Kali and seeing whether lightdm enters the new one with `autologin-session`;
  - choosing a disk, partition, folder and network card on a computer with SATA, NVMe and USB disks.

### Preparing to make the repo public (2026-12-10)

Martín is going to make the repo public and asked not to upload anything that compromises the project.

- **Review of the current tree and the 13 commits:**
  - no keys, passwords or tokens, neither in the tree nor in the history;
  - the captures in `tests/fixtures/roots/` have no serial numbers, hostnames or public IPs;
  - the MAC addresses that appear are examples, and the keys in the tests are RFC 8032's public vectors.
- **Added:**
  - `LICENSE`: GPLv3, with the official text from gnu.org;
  - `SECURITY.md`: private vulnerability reporting, what counts as a vulnerability, known limitations and the signature fingerprint;
  - security and license sections in the README.
- **`CLAUDE.md` leaves the repo** and goes into `.gitignore`, because it had paths and names from the development environment. It is kept on the development PC.
- **The history is kept as proof of authorship.** The author's email and the `CLAUDE.md` of old commits remain visible; it has no sensitive data.
- **Pending:**
  - committing and pushing all this when Martín finishes the tests on his computer;
  - when making the repo public, enabling *Private vulnerability reporting* on GitHub.
- **Windows PE:** the compatibility plan went into the roadmap's Phase 5.

### Design of the drive installer (2026-12-10)

Martín proposed an installer "like Ventoy's" that leaves the drive ready to use with whatever ISO the user wants. It became ADR 0018 (proposed) and part of the roadmap's Phase 6:

- it works on top of Ventoy, without reimplementing it;
- it never offers the system disk and asks for a strong confirmation;
- it installs signed MIIA from a release and publishes the fingerprint outside the USB drive;
- it downloads `llama-server` and the model with verification;
- it merges `ventoy.json` without overwriting it;
- it reports the status of each ISO according to the matrix.

How it runs on Windows is still to be decided; the recommended option is the official embeddable Python.

### Test on real hardware, power cut and encryption withdrawn (2026-12-10)

- Martín started the test on his computer (Kali). While creating the encrypted memory there was a power cut.
- **State of the drive**, checked from Windows read-only:
  - `chkdsk D:` without `/f`: no problems or bad sectors;
  - the runtime signature and the 22 `llama-server` files match;
  - the `data/db/miia.sqlite3` database passes `integrity_check`, with no open sessions;
  - `data.luks.partial` (1 GB) was left half-created. The original memory was not touched: encryption is prepared before opening the database.
- Martín decided to **withdraw the encryption** (ADR 0017): it takes too long on a USB 2.0 drive and adds little. The code and its tests were deleted.

### Runtime signature, encrypted memory and GPU (2026-12-10)

Martín asked for the three pending decisions from the audit (§7) to be done.

- **Signature (ADR 0014):** Ed25519 in pure Python, verified with RFC 8032's vectors. `build_bundle.py` signs with the key in `~/.miia-firma/` (outside the repo and the USB drive). MIIA verifies everything at startup, shows the fingerprint and runs each tool from a verified copy in RAM. If the signature fails, it only allows reads without privileges. Fingerprint: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`.
- **Encryption (ADR 0015):** a 1 GB LUKS2 container, `MIIA/data.luks`, opened with `cryptsetup` (Martín types the password, MIIA does not see it). The first time it offers to create it and migrate the memory; the original copy is kept as `data.sin-cifrar/`.
- **GPU (ADR 0016):** `llama-b12977-bin-ubuntu-vulkan-x64.tar.gz` was downloaded with approval (sha256 identical to GitHub's). It is identical to the CPU one plus `libggml-vulkan.so`. MIIA uses the GPU if there is `libvulkan` and a real GPU (not llvmpipe), with `-ngl auto`, and falls back to the CPU if it fails.
- Tests: `test_integrity`, `test_encrypted`, `test_gpu`. 276 pass.
- **Not tested on Linux:** all three. Martín tests them on his computer.

### Installing desktop environments (2026-12-10)

Martín asked for a tool to install the different desktop environments, "as on Arch", which boots without a desktop. He chose to have it work on the live system and on an installed Linux, with packages from the Internet or from the USB drive (ADR 0013).

- `system.desktop_install` (R3): XFCE, KDE, GNOME, MATE and LXQt, on Arch, Kali, Debian, Ubuntu/Mint and Fedora.
- `--action descargar` saves the packages in `MIIA/packages/` to install without Internet; they are verified with `SHA256SUMS` before use.
- Kali, Debian and Ubuntu package names verified on their official pages. The Arch wiki and the Fedora documentation blocked automated lookups: those names remain to be verified.
- Tests: `tests/test_desktop_install.py` runs the script with `--dry-run`. Intent evaluation gives 84/87.
- It was not tested in a VM: the VMs have 4 GB and Martín tests it on his computer (16 GB).

### Corrective audit, small talk and duplicate AI warning (2026-12-10)

Martín asked for: MIIA to talk freely and say what it can and cannot do, to warn about a second AI, to use the GPU if there is one, and a corrective security audit before Phase 5. Full diagnosis, with evidence and priorities: `docs/auditoria-2026-12-10.md`. Status of each feature: `docs/estado.md`.

- **Small talk and free conversation** (ADR 0012): greetings, "thanks", "what can you do" and "what can't you do" are answered instantly without the model. With the AI active, the new `chat` intent answers in text (sanitized, up to 800 characters, it never runs anything).
- **Second AI:** before loading the model, MIIA looks in `/proc` for another MIIA `llama-server`; if there is one, it says how much RAM it uses and asks (by default it does not load another).
- **Security:**
  - `llama-server`'s key moves to `--api-key-file` (before, it was visible in `/proc/<pid>/cmdline`); the `b12977` binary has the option;
  - `llama-server` receives only an allowlist of environment variables (before, it inherited `LD_PRELOAD`, proxies, etc.);
  - the strong confirmation asks for the device from any `block_device` parameter (with `grub_repair` it asked for the tool's id) and every confirmation shows the device's model and size.
- **Tools:**
  - `fs_repair` and `deleted_files` no longer report success when the external tool fails;
  - `backup_files` requires another physical disk;
  - `disk_image` refuses with the source mounted read-write and writes `.img.partial` until verified;
  - `grub_repair` on UEFI requires `--efi` to be the FAT mount of a partition of `--disk`.
- **Privacy:** redaction covers serial numbers, WWN, EUI and UUID in text (not only in JSON), and it also applies to the audit log.
- **Stability:**
  - a lock per session (`db/locks`): opening a second MIIA no longer marks the first one as interrupted;
  - `build_bundle.py` deploys atomically (`runtime.new` → `runtime`, the previous one stays in `runtime.old`).
- **Quality:** CI in `.github/workflows/ci.yml` (unittest with Python 3.12 and 3.14, `bash -n`, ShellCheck). All 250 tests pass on Windows.
- **GPU:** the `llama-server` on the drive is the CPU-only build. Using the GPU requires the Vulkan asset of the same release (download pending approval). Kali and Mint ship `mesa-vulkan-drivers` and `libvulkan1`; Arch does not.
- **Test on Kali via Ventoy (VM):** the 250 tests passed on Linux, the key out of `/proc`, the environment allowlist, the other-AI warning, small talk, two MIIA instances at once with `flock` on exFAT, the backup to another disk, the forensic copy and `fs_repair`. Details in the audit ("Done on 2026-12-10").
- **Not tested:** `deleted_files` with PhotoRec failing, `grub_repair` on UEFI and the CI.

## 2026-12-08 / 09: Phase 4 (local AI), start of Phase 5 and the Ventoy launcher

### Local AI (Phase 4, ADR 0010)

- **Binary:** llama.cpp's official release is used instead of building it. The stable `v1.1.1` release ships no binaries and points to build `b12977`, which is the one used: `llama-b12977-bin-ubuntu-x64.tar.gz`, sha256 `59087e9a…0a76b`. `llama-server` needs 21 files (46.8 MB): they are put together by `deploy/stage_llama.py`, which reads the ELF dependencies and separates the system libraries. Requirements: glibc ≥ 2.34, `GLIBCXX_3.4.30`, libgomp and OpenSSL 3.
- **Models** (official Qwen ones, Apache-2.0, pinned by commit and hash in `config/models.catalog.json`):

  | Profile | Model | Size |
  |---|---|---|
  | Lite | Qwen2.5-1.5B-Instruct Q4_K_M | 1.12 GB |
  | Medium | Qwen3-4B Q4_K_M | 2.50 GB |
  | Advanced | Qwen3-8B Q4_K_M | 5.03 GB |

  All three are in `D:\MIIA\models` and their hashes are verified.
- **Server security:**
  - `llama-server`'s own tools (shell, files, MCP) are explicitly turned off: `--no-agent`, `--no-ui-mcp-proxy`.
  - It runs without `LLAMA_*`, `GGML_*` or `HF_*` variables, only on 127.0.0.1 and with a random key.
  - Since exFAT does not allow executing, it is copied to a private folder in `/tmp`.
- **Test in a VM** with the real USB drive via Ventoy (7 GB, 4 vCPU, no AVX): Qwen3-4B scored **31/32** on Arch and Kali, against the rules' 29/32. About 25 s per request.
- **Warm-up:** on Kali, the first request went over 120 s because it processed the whole system prompt. Now `/ia iniciar` sends a warm-up request with a 600 s margin before declaring the AI active. Tested on Kali: no interruptions.
- **Turning on the AI is easier:**
  - at startup, MIIA asks "Turn on the local AI? [Y/n]";
  - it shows progress in three steps (verify, load, warm up) with percentages and times;
  - it says "thinking…" while the model answers.

  On Kali it became active in 97 to 149 s.
- **The server is not left hanging:** before, closing the terminal window left an orphaned `llama-server` taking about 3 GB. Now MIIA ends properly with SIGHUP and SIGTERM, and the kernel kills the server if MIIA dies abruptly (`PR_SET_PDEATHSIG`). Tested on Kali with `kill -HUP` and `kill -9`.
- **The VM does not freeze:** `llama-server` uses one thread fewer than available and runs at low priority (`nice 10`). With every thread busy, the VM had *soft lockups* of up to 55 s and the keyboard lost keystrokes.

### Fixes found while using MIIA on Kali

- `hardware.pci_usb` no longer ends in an error if there is no USB bus: it shows "no USB devices detected".
- `network.interface_diagnostic` is shown readably (interface, status, IP, errors and default route) instead of `ip -j`'s raw JSON. The report still stores the full JSON (`miia/interface/presenters.py`).
- Pending: after `/experto`, a number typed at the main prompt is taken as a request.

### Phase 5: adapters

- **Fedora 44:** new `dracut_live` adapter, following `dracut.cmdline(7)`. It detects the live session by `root=live:` or `rd.live.image`. Persistence is decided like this:
  - `rd.overlay`, `none` and read-only: according to what each option indicates;
  - if `/run/overlayfs` is a link, there is persistence;
  - if the write layer is in RAM, there is not.

  Before, Fedora fell into `generic` with persistence `null`. Real fixture `fedora_vbox_real`.
- **GParted 1.8.1:** detected as `debian_live`, runs as root, with Python 3.13 and without `curl`, nft or iptables. Real fixture `gparted_vbox_real`. The capture script now uses `python3` when there is no `curl`.
- `--capture-fixture` now also saves `/proc/mounts`.
- **Clonezilla:** the capture was left halfway, in the `miia-cap` VM, created only for captures.

### `miia` launcher via Ventoy (Phase 6, M2)

- **Goal:** on every live system, typing `miia` in a terminal should be enough, without knowing where the drive is mounted. On Kali, the desktop's "Ventoy" icon cannot mount it (`Can't open blockdev`), because Ventoy takes `/dev/sda1` with device-mapper.
- **How:** with Ventoy's Injection Plugin and its official LiveInjection v1.2 add-on (GPL-3.0). `deploy/build_injection.py` builds the package from the official release, verifying its hash.
  - The original's `chmod -R 777` was removed, as it could leave `/usr` and `/usr/local` writable by anyone.
  - Permissions are fixed at 755/644, owned by root.
  - LiveInjection's code is not stored in the repository.
- **Launcher** (`deploy/live_injection/miia`):
  - looks for a mounted drive with `MIIA/miia.sh`;
  - if there is none, mounts the `Ventoy` partition, trying first the `dm` that takes it whole, looked up in `/sys/class/block/dm-*` (without root, `lsblk` does not see the label on the `dm`);
  - mounts with `mount`, `udisksctl` or `sudo`, in that order, and starts MIIA.
- **On the drive:** `D:\ventoy\ventoy.json` declares the injection for Kali, Arch, Fedora and Mint, with the package in `D:\ventoy\miia_injection.tar.gz`. Deleting `ventoy.json` disables it.
- **Tested from the real USB drive:** on Arch (root) and Kali (it mounted `/dev/dm-1` with sudo), MIIA started just by typing `miia`.

### Repository

- Commits in the user's name, without a co-author, pushed to `main`.
- References to a personal folder and key file that are not part of the project were removed from the repository. The generic key exclusion remains: `.ssh`, `id_*`, `*.pem`, `*.key`.
- The history was rewritten with `git filter-branch` so they do not appear in old commits either, and pushed with a *force push* (protected with `--force-with-lease`). The identifiers of every commit changed: a clone on another machine has to be downloaded again (`git fetch` + `git reset --hard origin/main`). The final code did not change, and authorship and dates were kept.

### New tools and an organized `/intenciones` (2026-12-09)

- **`/intenciones`:** grouped by area, without technical identifiers or wildcards, with example phrases and "asks for authorization" or "not available in this environment" notes. It wraps lines to the terminal's width.
- **14 new tools** (26 in total), with the new `forensics` domain in the schema and the time limit raised to 12 h (hashing a large disk over USB 2.0 takes hours):
  - **Network:**
    - `switch_neighbors` (R1, passive LLDP/CDP tcpdump);
    - `serial_console` (R0: lists adapters and how to open the console; MIIA does not configure switches);
    - `latency` (R2, ping to the router and the DNS);
    - `wifi_scan` (R2, iw);
    - `lan_scan` (R2, nmap, only RFC1918 ≥ /22).
  - **Forensics:**
    - `disk_hash` (R1);
    - `disk_image` (R3). Python standard library because `dd` is forbidden. It computes the sha256 while copying, fills unreadable sectors with zeros and records them, verifies the image, never overwrites and rejects a destination on the same physical disk (going through device-mapper) or in RAM.
    - `linux_triage` and `windows_triage` (R1, read-only examination of a mounted system);
    - `timeline` (R1, Sleuth Kit, Kali only).
  - **Recovery:**
    - `deleted_files` (R3, PhotoRec in `/cmd` mode, according to the official documentation);
    - `backup_files` (R3, rsync without `--delete`, excludes `.ssh` and keys);
    - `grub_repair` (R4: disabled by default, `/experto` only; on UEFI it uses `--removable` and does not replace an existing `BOOTX64.EFI`).
  - **Hardware:** `battery` (R0).
- **What each ISO ships:** before writing them, the ISOs' package manifests were read (copies on the host, mounted read-only). The new rows are in the matrix.
- **Evaluation set:** it went from 32 to 74 phrases.
  - Rules on the first run: 37/42 of the new phrases.
  - After broadening the keywords with general prefixes (`hacke*`, `escane* red`, `respald*`, `recupera*`, `salva* archivos`), not with the set's phrases: **71/74**. The 3 failures are the old ones.
  - The AI still has to be measured with the new set.
- **Tests:** all 215 pass.
  - The "no R2+ tools" test was replaced with a reviewed list of R2/R3/R4.
  - Static checks were added for tools in Python: no `subprocess`, `eval`, `exec`, deletions or `O_TRUNC`, and with `O_EXCL`.
- **Test on Kali via Ventoy** (real USB drive, test disks in RAM with `scsi_debug`):
  - **Worked:** the network tools available in the VM, both examinations, the hash, the forensic copy, PhotoRec (it recovered a deleted PNG) and the backup.
  - **It found two failures:**
    - with `set -euo pipefail`, a `grep` without matches cut the reports short. `miia_best_effort` was added for the tools that only read.
    - the hash seemed not to match, but it was that the two `scsi_debug` disks shared memory (see `vm-testing.md`).
- **GRUB test on Arch via Ventoy:** BIOS and UEFI install fine on a test disk, and the validations reject what they should.
- **Not tested:**
  - real Wi-Fi, managed switch and serial adapter (the VM does not have them);
  - a notebook's battery;
  - booting a real computer after repairing GRUB.

### The AI explains the results, and disk and network tools (2026-12-09)

- **`/explicar`** (ADR 0011, `miia/ai/explainer.py`): with the AI active, the model explains the last result in plain language and suggests up to three next steps.
  - The output reaches the model sanitized, trimmed to the profile's context and delimited as data (`<<<SALIDA … SALIDA>>>`); it cannot close the block.
  - The model answers with a schema that only has `explanation` and `next`; `next` only accepts ids of available intents, never R4. Python validates again and nothing runs.
  - With the AI active, MIIA offers it after each result.
- **New tools** (30 in total, 29 intents):
  - `storage.fs_check` (R1): checks NTFS, ext2/3/4, FAT, exFAT, btrfs and XFS without modifying anything. It refuses if the partition is mounted or if it is the whole disk. It warns when `e2fsck -n` finds minor differences even if it ends with code 0.
  - `storage.fs_repair` (R3): only safe automatic corrections (`ntfsfix -d`, `e2fsck -p`, `fsck.vfat -a`, `fsck.exfat -p`). It never repairs btrfs or XFS, never forces `e2fsck -y`.
  - `storage.space_report` (R1): largest folders and files, temporary files, trash, package caches. It only reports; MIIA does not delete.
  - `networking.ip_config` (R3): add or remove a private IP, with an optional gateway, or request DHCP (NetworkManager, dhcpcd or dhclient). Only for the live session; denied on Tails.
- **Core:** new parameter type `ipv4_interface` (the computer's IP with its mask, not normalized to the network). The network scripts' expressions now require exactly RFC1918 ranges (before, they accepted, for example, 172.32.x.x).
- **Evaluation set:** 83 phrases (+9: 2 in Spanish and 1 in English per new intent). Rules 80/83; the 3 failures are the usual ones. The keyword `pedi* dhcp` was needed: "la placa no tiene ip, pedí dhcp" ("the card has no IP, request DHCP") tied with the network diagnosis. The AI has not been measured with the new set yet: the morning's run clashed with a MIIA session open in the VM.
- **Tests:** all 230 pass (3 skipped on Windows). New: `tests/test_explainer.py` (delimited prompt, hostile output, budget per profile, answer validation), `ExplainTui` in `tests/test_llm.py` (full TUI with the fake server), `ipv4_interface` in `test_arguments`, network R3 on Tails in `test_policy`, and the reviewed R3 list in `test_registry_planner`.
- **Test on Kali via Ventoy** (test disk in RAM with `scsi_debug`):
  - **Worked:** `e2fsck` (checking and repairing counters), the refusal with the partition mounted or with the whole disk, `space_report`, `ip_config`'s validations (public IP, 172.32.x.x, `lo`, nonexistent interface).
  - **It found three failures, already fixed:**
    - `ntfsfix` does not accept `--` before the device and did nothing (the device is already validated, so `--` was removed from every `fsck`);
    - the gateway arrived without `/32` and was rejected;
    - `e2fsck -n` returns 0 with wrong free space counters; now it warns when the output says "Fix? no".
  - **Second test, with the fixes:** NTFS, ext4, FAT32 and exFAT are checked and repaired fine. `e2fsck` warns about the wrong counters, the repair fixes them and the next check is clean. `ip_config` adds the IP with a gateway, refuses to repeat it, removes it, rejects a public gateway and requests DHCP with NetworkManager. The new default route is **added** to DHCP's (metric 0 against 100, the new one wins) and disappears when the IP is removed.
  - **Not tested:** a truly "dirty" NTFS or one hibernated by Windows (it could not be simulated in the VM), btrfs and XFS (Kali does not ship the tools), and DHCP with `dhcpcd`/`dhclient`.
  - **`/explicar` with the real model** (Qwen3-4B, Medium profile, VM without AVX): 280 s the first explanation and 44 s the second. It explained `ntfsfix`'s error and the missing battery well, without inventing values. One of the suggestions (`forensics.timeline`) was beside the point.

- **Test notes:**
  - The first attempt of the second test failed because of the test script, not MIIA: `findmnt` returned the drive twice (two lines) and the path came out wrong. It was fixed with `head -1`.
  - The VM locks the screen after inactivity. Claude does not type the live system's password: the user unlocks it.
  - The test script saves the original default route and restores it at the end, because `ip_config` adds a default route.
  - Bash heredocs with Python inside keep breaking `\n` and `\r` (it happened three times). Scripts are written to a file or fixed with the editor.
- **Drive:** with the VM powered off and the user's approval, `D:\MIIA\runtime` and `miia.sh` were updated with the tested bundle (identical, compared with `diff -r`). The injection package did not change. USB cache flushed with `Write-VolumeCache`.
- **Repository:** commit `6bfba04` on `main`, in the user's name, pushed to GitHub.

### Pending

- **Test on real hardware (no VM), next:**
  - boot Kali or Arch from the USB drive, check that the `miia` launcher appears and that the AI starts (record the time of steps 1/3 to 3/3);
  - `/explicar` on a real SMART and on a disk examination: record the times and whether the explanation is correct;
  - `storage.fs_check` and `storage.fs_repair` with a real Windows disk, especially hibernated or with Fast Startup;
  - `storage.space_report` with a disk mounted under `/mnt`;
  - `networking.ip_config` with a real switch or router (static IP to reach the management interface, and back to DHCP);
  - a notebook's battery, real Wi-Fi and `switch_neighbors` if there is a switch with LLDP/CDP.
- **`miia` launcher:** test on Fedora (without `sudo -n`, it depends on `udisksctl`) and on Mint, and check that the icon appears in the menu.
- **Phase 5:** Clonezilla, Puppy, Tails, Mint and Ubuntu (`casper`), the R2 tools (network, nmap limited to RFC1918) and R3, and HBCD (WinPE, with `VentoyAutoRun.bat`).
- **AI:**
  - measure times on real hardware; the VM has no AVX;
  - test the Advanced profile, which needs 10 GB available;
  - set thresholds per profile.
- **`/explicar`:** measure quality and times on real hardware; test NTFS with a real Windows disk (hibernated, Fast Startup).
- **Evaluation set:** expand it to more than 100 phrases written by someone who has not seen the prompt.
