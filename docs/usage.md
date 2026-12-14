**English** · [Español](usage.es.md)

# Usage and testing on the ISOs (Phase 2)

MIIA's commands are shown here with their Spanish names, as used inside the program; each one has an English equivalent (see the table in "Language" below). Example requests are quoted in Spanish with their translation, since both languages are understood.

## 1. Building the bundle on the drive

On Windows, from the root of the repo:

```powershell
python deploy/build_bundle.py D:\MIIA
```

It creates `D:\MIIA\miia.sh`, `D:\MIIA\runtime\` and `D:\MIIA\config\miia.example.toml`. It does not touch `ventoy.json`, the ISOs or other folders. Reports and the audit log are written later in `D:\MIIA\data\`.

## 2. Starting MIIA inside an ISO

1. Boot the ISO from Ventoy and open a terminal.
2. Find the Ventoy partition. On most desktops it shows up mounted in the file manager; in the terminal you find it with:
   ```sh
   findmnt -rn -S LABEL=Ventoy -o TARGET
   ```
   If it is not mounted or shows up as "busy", follow the sequence in `docs/ventoy-integration.md`: mount the `/dev/mapper/...` device returned by `blkid -t LABEL=Ventoy -o device` (on Arch with Ventoy 1.1.17 it is `/dev/mapper/sda1`; on Kali it is `/dev/dm-1`, and it only appears with `sudo blkid`). If you mount with `sudo mount`, add `-o uid=$(id -u),gid=$(id -g)`, or MIIA will not be able to write to the drive.
3. Run the launcher, always with `sh` (exFAT does not keep execute permissions):
   ```sh
   sh /path/to/mount/MIIA/miia.sh
   ```

Useful options: `--detect` (environment as JSON), `--list-tools`, `--capture-fixture DIR`, `--no-color`.

## 3. Checklist for the Phase 2 exit criterion

For each of **Kali 2026.3, Ubuntu 26.04 and Clonezilla 3.3.3**:

- [ ] `sh .../MIIA/miia.sh --detect` shows the expected adapter (`debian_live`, `casper`, `debian_live`) and `boot.ventoy: true`.
- [ ] `sh .../MIIA/miia.sh --list-tools` matches `docs/compatibility-matrix.md` (for example, `storage.smart_health` as `missing_deps` on Ubuntu).
- [ ] In the TUI: "quiero diagnosticar el almacenamiento" ("I want to diagnose the storage") → a plan with `storage.block_devices` (automatic) and `storage.smart_health` (asks for confirmation and the disk).
- [ ] Run every available tool from `/experto` and write down any status other than `ok`.
- [ ] `/informe` generates `.md` and `.json` in `MIIA/data/reports/`, and MAC addresses appear redacted.
- [ ] The banner says "Persistent memory: available" and `/persistencia` shows the current session with its steps. Write down the SQLite version in `compatibility-matrix.md`. If it says "temporary" or "unavailable", write down the reason it shows.
- [ ] After testing one ISO, boot another: `/persistencia` must list the previous session (another distro) as `closed`.
- [ ] Memory across distros (Phase 3): on the first ISO, ask "quiero diagnosticar el almacenamiento", then `/memoria solucion N` and `/memoria funciono S`. On the second ISO, make the same request: MIIA must offer the previous experience with the verified solution, and `/memoria conocimiento` must show it as `[validado]` (validated).
- [ ] Capture the real detection files to replace the synthetic fixtures:
  ```sh
  sh .../MIIA/miia.sh --capture-fixture /tmp/fixture-kali
  cp -r /tmp/fixture-kali .../MIIA/data/
  ```

Bring back the `.json` reports and the captures: they are used to tune the adapters and update the compatibility matrix.

## Testing in a VirtualBox VM (without touching the drive)

Method used on 2026-12-07 with the `archilinu` VM:

1. Boot the VM from the live ISO (temporarily changing the boot order with `VBoxManage modifyvm <vm> --boot1 dvd --boot2 disk`, and restoring it at the end).
2. On the host, serve the bundle and the repo with an HTTP server listening **only on 127.0.0.1**. With NAT, the VM reaches it at `10.0.2.2`, without opening the Windows firewall.
3. Type into the VM's console with `VBoxManage controlvm <vm> keyboardputstring "curl -fsS http://10.0.2.2:PORT/vmrun.sh | bash"`. The script runs the tests, `--detect`, `--list-tools`, a scripted TUI session and `--capture-fixture`, and uploads the results with `PUT` to the same server.
4. See the screen with `VBoxManage controlvm <vm> screenshotpng file.png`.

Everything runs in the live session's `/tmp` (RAM); the VM's disk is not mounted.

The complete procedure, including the test with the real Ventoy USB drive, its known problems and the scripts, is in `vm-testing.md`.

### Memory shared across ISOs (Phase 3, 2026-12-08)

To test that the database is shared across distros without touching `D:`:

1. Create a small VDI (2 GiB) and partition it **like the Ventoy drive**: MBR with an exFAT partition 1. udisks does not mount an exFAT taking the whole disk without a partition table.
2. Attach it to each VM through a **USB storage controller** (`VBoxManage storagectl <vm> --name USB --add usb`). On SATA, the disk is not listed as removable and udisks asks for a password to mount it, for example on the Fedora live system, which has no `sudo -n`.
3. Boot one ISO at a time: it mounts the partition (with `sudo`, or with `udisksctl` reusing the desktop's automount), runs MIIA and unmounts cleanly before moving on to the next.
4. Unplug in the middle of a session: `VBoxManage storageattach <vm> --storagectl USB --port 0 --device 0 --medium none`, and reattach it without `--hotpluggable`, because that option cannot be changed with the VM running.
5. When finished, remove the USB controller, restore the boot order and delete the VDI (`closemedium disk ... --delete`).

The VMs run without a window (`--type headless`) to save RAM. Ubuntu 26.04 desktop did not manage to boot like that on this host (CPU lockups in the guest), see `compatibility-matrix.md`.

## Local AI (Phase 4)

It is optional: without the binary or a model, MIIA uses rules, just like the MVP. The banner says whether it is available and, if not, why.

- `/ia`: shows the status.
- `/ia iniciar`: verifies the catalog hashes, which reads the whole model (slow over USB 2.0), and starts `llama-server` on 127.0.0.1.
- `/ia detener`: stops it. It always stops when leaving MIIA.

With the small model (Lite profile), the AI does not choose tasks: it chats and does `/explicar`. Tasks are chosen by the rules, which understand typos and show what they interpreted (ADR 0025 and 0027).

If the model answers something invalid, MIIA says so and uses the rules for that request. What the model returns goes through the same policy as the rules: never R4, and with arguments validated again.

To measure an interpreter without opening the TUI:

```sh
python3 -I run_miia.py --eval-intents rules   # baseline
python3 -I run_miia.py --eval-intents llm     # starts the model of the detected profile
```

The catalog already pins the official `b12977` binary, but there are no models yet.

The binary is built from the release, without touching the drive:

```sh
python deploy/stage_llama.py llama-b12977-bin-ubuntu-x64.tar.gz \
    --sha256 59087e9af2e630a53bc41949c297b69a34d8c2b5aa6b60e1aa1fe11804d0a76b \
    --release b12977 --dest <empty folder>
```

Then, with approval, it is copied to `MIIA/bin/linux-x86_64/`.

## Starting with the `miia` command (Ventoy LiveInjection)

If the drive has `D:\ventoy\ventoy.json` with the injection (see `ventoy-integration.md`), on Kali, Arch, Fedora and Mint it is enough to open a terminal and type:

```sh
miia
```

The launcher finds the drive, mounts it if needed and starts MIIA. On Kali it also works when the desktop's "Ventoy" icon fails. There is also a "MIIA SysToolkit" icon in the applications menu, not yet tested. To rebuild the package:

```sh
python deploy/build_injection.py live-injection-1.2.tar.gz --sha256 60127db8c122989341f5b3a2ef9047c119206ad5abb576ca9c12fd750f6a4b54 --dest miia_injection.tar.gz
```

When MIIA starts with the AI available, it asks whether to turn it on ([Y/n]). With Enter it verifies the model, loads it and warms it up, showing the progress. From the drive it takes a few minutes, and meanwhile you cannot type.

## Conversation (2026-12-10)

- You can greet, thank, or ask "what can you do?" and "what can't you do?": MIIA answers instantly, with or without AI. What it says it can do depends on the tools available on that computer.
- With the AI active you can also chat or ask general questions. The answer is text only: to check the computer, the AI chooses a task from the catalog and MIIA shows you the plan as always.
- If you open MIIA in two terminals, the second one tells you an AI is already loaded and how much RAM it uses, and by default does not load another one.

## Signature and GPU (2026-12-10)

- **Signature:** at startup, MIIA shows "Runtime signature: verified · fingerprint …". It must be `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`. If it does not match, or if it says "NOT VERIFIED", do not use that USB drive for anything that requires root.
- **GPU:** when the AI is turned on, MIIA says whether it runs "on CPU" or "on GPU: …". If the GPU fails, it falls back to the CPU on its own and says so.

## Installing a desktop environment (2026-12-10)

Type, for example, "instalá un escritorio" ("install a desktop") or "quiero xfce" ("I want xfce"). MIIA asks for the desktop (xfce, kde, gnome, mate or lxqt) and uses these defaults: on this live system, with the packages on the USB drive if they are there or, otherwise, from the Internet.

- **On the live system** it installs into RAM and is lost on reboot. On the Arch live system, when it finishes, leave MIIA and type `startx /usr/bin/startxfce4` (MATE: `mate-session`, LXQt: `startlxqt`).
- **On an installed Linux:** mount its root under `/mnt/...` and choose the `disco` (disk) target with that path. It is left installed with the display manager enabled.
- **To use it without Internet:** first, on a live system of the same distro with network, choose the `descargar` (download) action. The packages are stored in `MIIA/packages/` on the USB drive.

## Choosing tools, folders and files (2026-12-13)

- **`/experto`** shows the list of tools. `/experto 37` goes straight to number 37. Ctrl+C stops the one that is running.
- **When a file is requested** (firmware, executable, memory dump), choosing a folder opens it. You move forward with numbers, there is an option to go up and another to see more, and you can always type the path. Private folders (`.ssh`, keys) do not appear.
- **When a folder to save into is requested**, those on the same disk or mounted read-only appear flagged. If you choose one, MIIA says why it does not work and asks again.
- **MIIA's drive is protected:** it is not repaired, not mounted read-write and GRUB is not installed on it. If it does not boot, use the installer's repair from another PC.
- **YARA:** the drive carries no rules. `.yar` or `.yara` files have to be copied to a folder on the USB drive; without them, malware cannot be searched for.

## Language / Idioma (ADR 0031)

- It is chosen on the installer's first page. Inside MIIA: `/language es` or `/idioma en`. It is saved on the drive.
- Commands and requests in English work with either language: `/help`, `/expert`, `/report`, "check the disk health".
- En español: escribí `/idioma es`. Los comandos en español funcionan siempre.

| Español | English |
|---|---|
| `/ayuda` | `/help` |
| `/herramientas`, `/intenciones`, `/experto` | `/tools`, `/tasks`, `/expert` |
| `/entorno`, `/historial`, `/persistencia` | `/environment`, `/history`, `/persistence` |
| `/memoria`, `/ia`, `/explicar` | `/memory`, `/ai`, `/explain` |
| `/informe`, `/idioma` | `/report`, `/language` |
| `/apagar`, `/reiniciar`, `salir` | `/shutdown`, `/restart`, `exit` |

## Your own tools (ADR 0029)

You can add your own scripts (`.sh` or `.py`) and ask MIIA or the AI for them like any other tool. Each file starts with a few lines that say what it does:

```sh
#!/usr/bin/env bash
# miia-descripcion: Count files by type in a folder
# miia-palabras: count files, files by type
# miia-pide: carpeta donde Folder to check

find "$1" -type f | wc -l
```

The header keys and type names are fixed words in Spanish; the descriptions and words can be in any language.

| Line | What for | Required |
|---|---|---|
| `miia-descripcion` | What it does, in one line. The user and the AI see it. | Yes |
| `miia-palabras` | How you will ask for it, separated by commas. | Yes |
| `miia-root` | `si` (yes) for it to run as administrator. | No (`no`) |
| `miia-usa` | Programs it needs, separated by commas. | No |
| `miia-minutos` | How long it may take, from 1 to 720 minutes. | No (10) |
| `miia-pide` | One value per line: type, name and description. | No |

Types for `miia-pide`: `disco` (disk), `particion` (partition), `carpeta` (folder), `archivo` (file), `placa` (network card), `equipo` (host) and `texto` (text). MIIA asks for them and validates them before starting, and they reach the script in that order as `$1`, `$2`… The script cannot ask questions.

1. Copy the example from the installer's `ejemplos/` folder and adapt it.
2. Open the installer, choose "Install or update MIIA" and add it on the "Shall we add your own tools?" page.
3. In MIIA, ask for it in your own words or find it at the end of `/experto`.

To change it, edit the original and add it again: if it is modified on the drive, MIIA does not use it. To remove it, untick it on the same page. You can have up to 12.

**MIIA does not review what someone else's script does.** Add only your own or those of someone you trust. It always asks for authorization before using them. They are not used on Tails.

## Tools by area (2026-12-09)

`/intenciones` shows them grouped, with example phrases and whether they ask for authorization. Those that write (R3) always ask for a folder on **another** disk and never overwrite.

- **Network:**
  - which switch and port you are connected to (LLDP/CDP, it listens without sending anything);
  - serial console to configure a switch (MIIA tells you how to open it; you type the commands);
  - latency and packet loss;
  - Wi-Fi networks;
  - devices on the network (nmap, private networks ≥ /22 only).
- **Forensics:**
  - hash of a disk;
  - forensic copy with sha256 and verification (Python, without `dd`);
  - quick examination of a mounted Linux or Windows;
  - timeline with Sleuth Kit (Kali only).

  For evidence, mount the disk read-only: the tools warn if it is read-write.
- **Recovery:**
  - deleted files with PhotoRec;
  - backup of a folder with rsync (without `--delete`, without `.ssh` or keys);
  - reinstalling GRUB: R4, only from `/experto` and with `policy.allow_destructive`. It does not touch the NVRAM or an existing `BOOTX64.EFI`.
- **Disks:**
  - check a partition's file system without modifying anything (NTFS, ext4, FAT, exFAT, btrfs, XFS);
  - repair it only with the safe automatic corrections (R3: `ntfsfix -d`, `e2fsck -p`, `fsck.vfat -a`, `fsck.exfat -p`). It never repairs btrfs or XFS, never forces `e2fsck -y` and refuses if the partition is mounted. For NTFS, running `chkdsk /f` from Windows afterwards is recommended;
  - what takes up space on a mounted disk: large folders and files, temporary files, trash, caches. It only reports: MIIA does not delete.
- **Network:** set or remove a static IP (private only) or request DHCP on the card, for example to reach a switch's management interface (R3). It applies only to the live session; denied on Tails.
- **Hardware:** battery (health and cycles).

With the AI active, `/explicar` asks the model to explain the last result in plain language and suggest up to three next steps from the catalog. The explanation may be wrong and never runs anything (ADR 0011).

The paths these tools ask for must be under `/mnt`, `/media` or `/run/media`.

## Known limitations of the MVP

- Memory records facts (`observed`) and what the user confirms. Without AI there are no `proposed` diagnoses or suggested solutions: the user records solutions with `/memoria solucion`.
- "Using as a reference" a previous experience, for now, only shows it. In Phase 4 it is passed to the model as untrusted context.

- Without local AI: conversation uses keywords (`/intenciones` shows which). The AI arrives in Phase 4.
- Read-only tools only (R0/R1). Nothing modifies the system or the disks.
- Rocky boot and HBCD PE are not supported (see `compatibility-matrix.md`).
