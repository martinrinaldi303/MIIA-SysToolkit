**English** · [Español](vm-testing.es.md)

# Testing in VirtualBox

How MIIA was tested in virtual machines on 2026-12-07 and 2026-12-08, so it can be repeated. The results are in `compatibility-matrix.md`. This document holds the **method**: the steps, the problems that came up and the complete scripts, which used to live in a temporary folder.

## Non-negotiable rules

- **The USB drive is Windows disk 1** ("USB Disk 2.0", USB bus, MBR, ~116 GB, `D:` labeled `Ventoy`). **Disk 0 is the system NVMe and is never touched.** Before any step that uses the raw disk, it is checked again (the script does it and stops if anything does not match).
- The USB drive is attached to the VM in **immutable** mode: what the VM writes goes to a differencing disk (`Snapshots\{...}.vmdk`) and is discarded on power-off. Verified: after the test, `D:\MIIA\data` did not exist.
- Nothing is written to `D:` from Windows while the VM is running, not even to update `D:\MIIA`. New code reaches the VM over HTTP: `ventoy.sh` downloads it and replaces `MIIA/runtime`, but that write stays in the differencing disk.
- If Windows offers to "scan and fix" the drive, decline.
- The `miia-ventoy` VM belongs to the user: it is **not deleted** unless they ask for it.
- VMs run without a window (`--type headless`) to save RAM, unless the user has to interact.

## Results server

On the host, an HTTP server listening **only on 127.0.0.1** (it does not open the firewall). With NAT, the VM sees it at `10.0.2.2`. `GET` serves `www/` and `PUT /results/<name>` saves results.

Problems that came up:
- **VirtualBox 7 blocks access to the host's `localhost` in new VMs.** Without `--nat-localhostreachable1 on`, `curl` fails with "Could not connect" in 2 ms. VMs created with earlier versions have it enabled. It is changed with the VM powered off.
- If the scripts are edited from Windows, they have to keep **LF** line endings: with CRLF, `sh` fails with "Syntax error: word unexpected (expecting "do")".

## Typing into a VM without a window

- `VBoxManage controlvm <vm> keyboardputstring '...'` types with a US keyboard layout. From the user's Spanish keyboard the `:` does not come out on the Arch console, so it is better to type the commands with this command.
- **The first character may be lost.** It happened with `curl`, which zsh received as `url`. That is why commands go with two leading spaces: `'  curl ...'`.
- Special keys with `keyboardputscancode`: Enter `1c 9c`, Esc `01 81`, space `39 b9`, down arrow `e0 50 e0 d0`, up arrow `e0 48 e0 c8`, End `e0 4f e0 cf`, F5 `3f bf`, Ctrl+C `1d 2e ae 9d`, Ctrl+Alt+T (open a terminal on Kali) `1d 38 14 94 b8 9d`, Ctrl+Alt+F3 (text console) `1d 38 3d bd b8 9d`, Win+R (Windows PE) `e0 5b 13 93 e0 db`.
- Screen: `VBoxManage controlvm <vm> screenshotpng file.png`.
- On Kali, if the terminal loses focus, what is typed does not arrive. Open another one with Ctrl+Alt+T.

## 1. ISO booted directly, without Ventoy (Phase 2)

The boot order is temporarily changed (`modifyvm <vm> --boot1 dvd --boot2 disk`), the bundle is downloaded over HTTP into `/tmp` and the tests, `--detect`, `--list-tools` and a scripted TUI session are run. At the end the order is restored. VMs used: `archilinu` and `kalilinux`.

## 2. Memory shared across ISOs (Phase 3)

See also `usage.md`. Summary:

1. A 2 GiB VDI partitioned **like the drive**: MBR with an exFAT partition 1 labeled `MIIAUSB`. udisks does not mount an exFAT on the whole disk.
2. It is attached through a **USB storage controller** (`storagectl <vm> --name USB --add usb`). On SATA it is not listed as removable, and udisks asks for a password (the Fedora live system has no `sudo -n`).
3. One ISO at a time, each saving to and retrieving from the same database. Fedora automounts the partition, so that mount has to be reused.
4. Unplugging in the middle of a session: `storageattach <vm> --storagectl USB --port 0 --device 0 --medium none`. To reconnect, do **not** use `--hotpluggable`: with the VM running it gives `VBOX_E_INVALID_VM_STATE`. If VirtualBox leaves the medium locked (`VBOX_E_OBJECT_IN_USE`), it is only released when the VM is powered off.
5. Cleanup: remove the USB controller, restore the boot order and `closemedium disk <vdi> --delete`. If it says "still attached", retry a few seconds later.

Results: Arch, Kali and Fedora 44 shared the database. **Ubuntu 26.04 desktop did not boot** in the `u` VM (8 GB, 2 vCPU, VMSVGA): CPU lockups (`soft lockup`, `rcu_preempt ... starved`) in `snap-update-ns`. Raising the VRAM to 128 MB did not change it.

## 3. Real Ventoy USB drive (2026-12-08)

### Creating the VM (once, as administrator)

Reading the raw disk requires administrator permissions. The user runs `usb-vm.ps1` (below) in an **administrator PowerShell**. The script:

1. Checks that disk 1 is the USB drive.
2. Creates `%USERPROFILE%\VirtualBox VMs\miia-ventoy\usb-raw.vmdk` pointing to `\\.\PhysicalDrive1`.
3. Creates the `miia-ventoy` VM (4 GB, 2 vCPU, NAT with `localhost` reachable) with the disk **immutable**. VirtualBox 7.2.8 accepts it.
4. Starts it.

There is no need to run it again if the VM already exists. If it is run anyway, it fails with `VERR_ACCESS_DENIED` and creates nothing.

### Starting it

**The VirtualBox service (`VBoxSVC`) has to be running elevated**, or the VM closes right away ("The VM session was closed before any attempt to power it on") because it cannot open the raw disk. `VBoxSVC` is started by the VirtualBox window or by any non-elevated `VBoxManage`, so:

1. Close every VirtualBox window, and do not run any non-elevated `VBoxManage`.
2. In the administrator PowerShell:

```powershell
Get-Process VirtualBox, VBoxSVC -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 5; & "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm miia-ventoy --type headless
```

Once it is running, it can be handled from a non-elevated `VBoxManage`: keyboard, screenshots, power-off.

On 2026-12-10 it started from a non-elevated `VBoxManage`, with a non-elevated `VBoxSVC`, and opened the raw disk (`\\.\PhysicalDrive1`) without error. It is not known what changed. If it closes right away again, use the procedure above. On 2026-12-11, after updating Ventoy, a non-elevated start gave `VERR_ACCESS_DENIED` on `usb-raw.vmdk`, and with the procedure above it started.

**Do not use `controlvm reset` on this VM.** On 2026-12-10, when resetting it, the VirtualBox process crashed (access violation in `VBoxVMM.DLL`, while the virtual BIOS was reading the disk). It was left *aborted* without damage and started again. To restart it: `poweroff` and then `startvm`.

If the VM disappears from the list but its files remain, it is registered again with `VBoxManage registervm "$env:USERPROFILE\VirtualBox VMs\miia-ventoy\miia-ventoy.vbox"`.

### In the Ventoy menu (1.1.17, BIOS)

Order of the list: archlinux, clonezilla, Fedora, gparted, HBCD, kali, linuxmint, Rocky, tails, TrixiePup (and further down ubuntu and Win11). Move down with the arrow, Enter, then "Boot in normal mode" + Enter. Kali needs one more Enter in its menu ("Live system (amd64)").

- **Arch**: copies the image to RAM (about 40 s) and lands at `root@archiso ~ #`.
- **Kali**: reaches the XFCE desktop, with a "Ventoy" icon that mounts nothing. A terminal opens with Ctrl+Alt+T.
- **Mint 22.3**: reaches the Cinnamon desktop in about 2 minutes. Terminal with Ctrl+Alt+T. The "MIIA SysToolkit" icon is in the menu (Super key and type `miia`).
- **Clonezilla**: language, keyboard and `Enter_shell`. No `miia`, because `ventoy.json` does not include it. The partition is `/dev/dm-1`: `sudo mount -o uid=$(id -u),gid=$(id -g) /dev/dm-1 /mnt/v`. The network is brought up with `sudo dhclient <card>`.
- **GParted**: "Don't touch keymap", language 33 and mode 2 (root console). The network is already up.
- **Fedora 45**: with Ventoy 1.1.17 it **did not boot**: it stayed on the loading screen, Esc showed dracut waiting for `/dev/ventoy`, and after 4-5 minutes it dropped to emergency mode. With Ventoy 1.1.19 (USB drive updated on 2026-12-11) it reaches GNOME in about 2 minutes. Esc or Tab+Enter close the welcome screen; the terminal opens with the Super key and typing `terminal`. `liveuser` cannot mount with `udisksctl --no-user-interaction`.
- **Testing a change on the Ventoy partition without writing to the USB drive** (for example, another `miia_injection.tar.gz`): boot Arch (root), mount the `VentoyPart` dm, copy the file and reboot **from inside** with `reboot`. The immutable mode's differencing disk survives a guest reboot, but not powering off the VM. On 2026-12-11, `reboot` and `systemctl reboot` from the guest did not crash VirtualBox, unlike `controlvm reset`.

Then, in the VM:

```
  curl -fsS http://10.0.2.2:8765/ventoy.sh | sh -s <name>
```

The log arrives as `results/<name>.log`.

### How the data partition appears (Ventoy 1.1.17)

| ISO | What there is | How it is mounted |
|---|---|---|
| Arch | `/dev/mapper/ventoy` (the ISO) and `/dev/mapper/sda1` (the whole partition). There is no `VentoyPart`. | `mount /dev/mapper/sda1`. `mount /dev/sda1` gives "Can't open blockdev". |
| Kali | The same two mappings (`dm-0` = `ventoy`, `dm-1` = `sda1`), but **without links in `/dev/mapper`**. As a regular user, `blkid` does not show `dm-1`. | `sudo blkid -t LABEL=Ventoy -o device` returns `/dev/dm-1`, which is mounted with `sudo mount -o uid=$(id -u),gid=$(id -g) /dev/dm-1 /mnt/ventoy`. Without `uid`/`gid`, the exFAT is owned by root and MIIA cannot write: it switches to temporary memory in RAM, which is correct. |

On Kali, `--detect` gave `ventoy: false`. It was fixed in `context_detector`: now it reads the mappings from `/sys/class/block/dm-*/dm/name` and accepts a dm covering the whole `LABEL=Ventoy` partition (the ISO's mapping is smaller and does not count). Tests in `tests/test_context_detector.py` (`VentoyDeviceMapper`).

Read-only diagnosis, to see who holds the partition: `curl -fsS http://10.0.2.2:8765/diag.sh | sh -s <name>`. It lists the holders of `sda1`, `dmsetup ls` and `dmsetup table`, `/proc/mounts`, `blkid` and `losetup`.

### When finished

- Power off: `VBoxManage controlvm miia-ventoy poweroff`.
- To update `D:\MIIA` with the new code: **with the VM powered off** and with the user's approval, `python deploy/build_bundle.py D:\MIIA`.
- To delete the VM, only if the user asks:
  1. Detach the raw disk (`storageattach ... --medium none`).
  2. Delete the differencing disk (`closemedium disk <child uuid> --delete`).
  3. Close the raw VMDK **without** `--delete`.
  4. `unregistervm miia-ventoy --delete`.
  5. Delete `usb-raw.vmdk` by hand.

  `usb-vm.ps1 -Limpiar` does that.

### Local AI (Phase 4, 2026-12-08/09)

- **Do not write to `D:` with the VM running**, because the VM would see the exFAT half-written. The order is: VM powered off → copy (`build_bundle.py`, `stage_llama.py`, models) → `Write-VolumeCache -DriveLetter D` → start.
- **RAM:** with 4 GB Arch leaves 2469 MB available (it copies the image to RAM), not even enough for the Lite profile.
  - Medium needs `modifyvm miia-ventoy --memory 7168 --cpus 4`, with the VM powered off.
  - If VirtualBox is open as administrator, the change fails with "already locked": do it from that same administrator PowerShell.
- **Kali turns the screen off** after a few minutes. The screenshot is black, but the test keeps going: it can be seen with `metrics query miia-ventoy Guest/CPU/Load/User`. Shift does not wake it up.
- **Script:** `curl -fsS http://10.0.2.2:8765/ia.sh | sh -s <name>`.
  - It checks glibc and the libraries, the binary's `ldd` and `--version`, and `--eval-intents llm`/`rules` with timings.
  - It tests `/ia` in the TUI and checks that no processes or temporary folders are left.
  - It takes about 15 minutes per distro in this VM without AVX.

### Test disks in RAM (2026-12-09)

To test tools that read or write disks without touching any real one: `sudo modprobe scsi_debug dev_size_mb=64` creates `/dev/sdb` in the VM's RAM (the USB drive is `sda`).

**Careful:** with `num_tgts=2`, the two disks **share** the same memory (`scsi_debug`'s default behavior). Writing to one changes the other. For a source and a destination, use a single disk with two partitions. The first test gave a "different" hash because of this, not because of the tool. When mounting, the kernel warns `couldn't mount as ext3/ext2`: it is normal, it then mounts as ext4. Scripts used: `t5.sh`, `t6.sh` (Kali) and `t7.sh` (GRUB on Arch), in the scratchpad's `usbtest/www/`.

### Checking `ventoy.json` with Ventoy itself

In the menu: F5 (*Tools*) → *Check plugin json configuration (ventoy.json)* → *Check injection plugin configuration*. It lists each entry: `[OK]` if the image or folder exists, and `[*]` if it is a wildcard. Space moves to the next page and Enter exits. That is how ADR 0021 was verified on 2026-12-10.

### Pending

Fedora 45 via Ventoy: with Ventoy 1.1.17 it does not boot (see section 5). Real hardware (SMART, sensors, NVMe) is also missing, as is a test that really writes to the drive (without immutable mode), with the user's approval.

## 4. The tools on several ISOs (2026-12-10)

A test of the 36 tools, each ISO booted directly from the virtual optical drive, without the USB drive. On the host:

1. From the root of the repo, `python -I <test folder>/mkrepo.py <test folder>/www/miia-repo.tar.gz` packages the repo, including uncommitted changes.
2. `server.py` serves it, together with `www/herramientas.sh`.

In the VM: `curl -fsS http://10.0.2.2:8765/herramientas.sh | bash -s <name>`. Ubuntu 26.10 and GParted do not ship `curl`. In that case:

```sh
python3 -c "import urllib.request as u; print(u.urlopen('http://10.0.2.2:8765/herramientas.sh').read().decode())" | bash -s <name>
```

The script runs the tools the way MIIA does: `bash run.sh -- args`, with a clean environment and `sudo -n` if available. If `sudo` asks for a password, it runs as the user. It builds these cases in the VM's RAM:

- a `scsi_debug` disk with four partitions: a fake Linux with `os-release` as an absolute link and `/boot` on another partition, a FAT, a partition taken by device-mapper and mounted, and an ext4 with a pending journal;
- a loop disk as a separate destination;
- two fake Windows installations, one hibernated and one not;
- a `dummy` card for the static IP.

Each case has an `ESPERADO:` (expected) line next to it. The result is uploaded as `results/herr-<name>.log`.

Per ISO:

- **Fedora 45:** in the boot menu, Esc skips the media check. GNOME crashes in VirtualBox: switch to the text console with Ctrl+Alt+F3 and log in as `liveuser`, without a password. `sudo` asks for a password.
- **Ubuntu 26.10:** Ctrl+Alt+F3, user `ubuntu` without a password, `sudo -n` works.
- **Mint:** terminal with Ctrl+Alt+T.
- **Puppy:** in the VM the desktop closes and a root console remains.
- **Clonezilla:** choose the console (`Enter_shell`). It does not bring up the network on its own: `sudo dhclient`.
- **Rocky 10.3:** does not boot in this VM (it requires x86-64-v3 and the VM has no AVX).
- **Hiren's (Windows PE):** asks for 4 GB of RAM. `cmd` opens with Win+R. It does not ship `curl` or `where`:
  - to see whether a program exists: `for %c in (python.exe curl.exe) do @echo %c = [%~$PATH:c]`;
  - to upload a file, PowerShell with `Invoke-WebRequest -Method Put`.

## 5. Portable programs and new tools via Ventoy (2026-12-10)

A test of the 18 portable programs (ADR 0023) and the 14 new tools, with the real USB drive in `miia-ventoy` (immutable mode). The runtime and the programs arrive over HTTP, so there is no need to write to `D:`. On the host:

1. Build the programs folder: `python deploy/stage_portable.py --files <folder with the .deb and GitHub files> --dest <empty folder>`. The downloads are verified with `deploy/resolve_portable.py` (see ADR 0023).
2. Package it as `www/portable.tar.gz`, with `portable/linux-x86_64/` at the root of the tar, and the repo as `www/miia-repo.tar.gz` (`mkrepo.py`).
3. `server.py` serves `portable.sh`, `portable_run.py` and the two tars.

In the VM (also on distros without `curl`):

```sh
python3 -c "import urllib.request as u; print(u.urlopen('http://10.0.2.2:8765/portable.sh').read().decode())" | bash -s <name>
```

`portable.sh` builds in RAM a `scsi_debug` disk (ext4, FAT and ext4 with files), a loop destination, YARA rules (one with `:` in its name), a fake firmware, a dump with the Linux banner and, if the distro ships GDB, a core of `sleep`. Then it runs `portable_run.py`, which does two things:

- **A.** Copies and verifies the 18 programs even if the distro has them, and starts each one.
- **B.** Runs the tools through MIIA's path: `RuntimeGuard` copies only the missing programs, and the executor elevates with `sudo -n`.

It also prints the computer's anonymous id, to compare across distros. The `ESPERADO:` lines mark the negative cases that must appear. The log arrives as `results/port-<name>.log`, with a summary of marks at the end.

The `mount: /mnt/tl: wrong fs type` warning on Clonezilla and GParted comes from the test setup, not from MIIA: the timeline still runs, but with a single entry (`lost+found`), because the test files could not be copied.

## 6. A drive made with the installer (2026-12-12)

It checks that a freshly installed USB stick boots on BIOS and UEFI, without writing anything to it.

1. Identify the USB stick by **model, serial and size**, never by letter or number: with two plugged in, the letters get mixed up.
2. With administrator permissions, create a new VM (not `miia-ventoy`) with the disk as a raw VMDK in immutable mode, as in section 3. First wait a few seconds for the non-elevated `VBoxSVC` to close, or the VM does not start.
3. Boot with `--firmware bios`; then power it off and repeat with `--firmware efi64`. Ventoy shows the mode at the bottom left.
4. When finished: power off, detach the disk (`--medium none`), `unregistervm --delete` and delete the descriptor by hand. The differencing disk stays in `Snapshots`: delete the VM's folder too.

Without `--nat-localhostreachable1 on`, the VM does not reach the host's server. A short script can be sent with `keyboardputstring`, in base64 and in 180-character lines, comparing the SHA-256 at the end.

### The wizard on Linux, with an empty virtual disk (2026-12-12)

It needs neither administrator rights nor real disks.

1. A new VM with a desktop ISO (Mint, Fedora), `--usb-xhci on`, `--mouse usbtablet` and `--nat-localhostreachable1 on`.
2. An empty 8 GB VDI on a USB controller: `storagectl <vm> --name USB --add usb --controller USB` and `storageattach --storagectl USB`. The distro sees it as a USB disk (`TRAN usb`).
3. Serve the package zip with `python -I -m http.server --bind 127.0.0.1`, download it in the VM, extract it and open `instalar.sh` with a double click.
4. When finished, mount the drive read-only and compare the files with the package's.

Ventoy takes a few minutes: the emulated USB is slow and writes 512 bytes at a time. To boot from the created drive, move the VDI to the SATA controller, because VirtualBox's BIOS does not boot from USB.

The Windows windows are walked through without writing anything with `python\pythonw.exe -I -B instalar.py --ventanas --simular`.

## Scripts

The scripts are reproduced exactly as they were used, with their comments and messages in Spanish.

### `server.py` (host)

```python
"""Servidor de prueba: solo 127.0.0.1. GET sirve www/; PUT /results/<nombre> guarda resultados."""
import http.server
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "www")
RESULTS = os.path.join(ROOT, "results")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def do_PUT(self):
        m = re.fullmatch(r"/results/([A-Za-z0-9._-]{1,64})", self.path)
        length = int(self.headers.get("Content-Length", "0"))
        if not m or length > 20_000_000:
            self.send_error(400)
            return
        with open(os.path.join(RESULTS, m.group(1)), "wb") as fh:
            fh.write(self.rfile.read(length))
        self.send_response(201)
        self.end_headers()


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
```

### `mkrepo.py` (host)

```python
"""Arma www/miia-repo.tar.gz con los archivos del repo (sin models/, data/ ni CLAUDE.md).
Se corre desde la raíz del repo: python -I mkrepo.py <salida.tar.gz>"""
import subprocess
import sys
import tarfile
from pathlib import Path

files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True,
                       check=True).stdout.splitlines()
n = 0
with tarfile.open(sys.argv[1], "w:gz") as tar:
    for f in files:
        if f.startswith(("models/", "data/", "CLAUDE.md")) or not Path(f).is_file():
            continue
        info = tar.gettarinfo(f, arcname=f)
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mode = 0o644
        with open(f, "rb") as fh:
            tar.addfile(info, fh)
        n += 1
print("paquete del repo:", n, "archivos")
```

### `www/herramientas.sh` (inside the VM)

```bash
#!/usr/bin/env bash
# Revisión de las herramientas de MIIA (2026-12-10) dentro de una ISO arrancada directo
# (VM con la ISO en la lectora, sin el USB). Corre cada herramienta como lo hace MIIA
# (bash run.sh -- args, entorno limpio) y sube la salida al host. Los discos de prueba son
# de RAM (scsi_debug): no se toca ningún disco real. Uso:  curl -fsS http://10.0.2.2:8765/herramientas.sh | bash -s arch
H=http://10.0.2.2:8765
NAME=${1:-iso}
LOG=/tmp/herr-$NAME.log
exec 3>&1 4>&2 >"$LOG" 2>&1
S=""
if [ "$(id -u)" -ne 0 ]; then
    if sudo -n true 2>/dev/null; then S="sudo -n"; else echo "SIN ROOT: sudo pide contraseña; se corre como usuario (como MIIA)"; fi
fi
cd /tmp || exit 1
# Sin curl (GParted, Clonezilla): python3, que MIIA necesita igual.
fetch() { if command -v curl >/dev/null 2>&1; then curl -fsS "$1" -o "$2"; else
    python3 -c 'import sys, urllib.request; open(sys.argv[2], "wb").write(urllib.request.urlopen(sys.argv[1]).read())' "$1" "$2"; fi; }
upload() { if command -v curl >/dev/null 2>&1; then curl -fsS -T "$1" "$2" >/dev/null; else
    python3 -c 'import sys, urllib.request; urllib.request.urlopen(urllib.request.Request(sys.argv[2], data=open(sys.argv[1], "rb").read(), method="PUT"))' "$1" "$2"; fi; }
fetch "$H/miia-repo.tar.gz" miia-repo.tar.gz && rm -rf /tmp/mt && mkdir /tmp/mt && tar -C /tmp/mt -xzf miia-repo.tar.gz
M=/tmp/mt
T=$M/tools
SAFE=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
run() {  # run <herramienta> [args...]
    local t="$1"; shift
    echo; echo "######## $t $*"
    $S env -i PATH=$SAFE LANG=C.UTF-8 LC_ALL=C.UTF-8 timeout 900 bash "$T/$t/run.sh" -- "$@"
    echo "######## código: $?"
}
runpy() {
    local t="$1"; shift
    echo; echo "######## $t $*"
    $S env -i PATH=$SAFE LANG=C.UTF-8 timeout 900 python3 -I "$T/$t/run.py" -- "$@"
    echo "######## código: $?"
}

echo "== sistema =="; uname -a; grep PRETTY /etc/os-release; id
echo "== unittest en Linux =="
(cd $M && python3 -m unittest discover -s tests -t . 2>&1 | tail -4)
echo "== --list-tools =="
(cd $M && python3 run_miia.py --list-tools 2>&1 | grep -v ' available ')

echo; echo "================ 1. Herramientas sin parámetros ================"
for t in storage/block_devices storage/disk_usage administration/failed_services hardware/battery hardware/pci_usb \
         hardware/sensors networking/dns_config networking/interface_diagnostic networking/latency \
         networking/serial_console security/listening_ports security/firewall_status system/cpu_memory \
         system/hardware_report networking/wifi_diagnostic networking/wifi_scan system/health_check; do
    run "$t"
done
echo "== argumento de más (tiene que dar 2) =="; run system/health_check --evil

echo; echo "================ 2. Discos de prueba en RAM ================"
$S modprobe scsi_debug dev_size_mb=320 || echo "SIN scsi_debug"
sleep 3
D="$(lsblk -dnpo NAME,MODEL | awk '$2=="scsi_debug"{print $1; exit}')"
echo "disco de prueba: ${D:-ninguno}"
if [ -n "$D" ]; then
    if command -v sfdisk >/dev/null 2>&1; then
        printf 'label: gpt\nsize=64M, type=L\nsize=48M, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7\nsize=64M, type=L\nsize=64M, type=L\n' | $S sfdisk -q "$D"
    else  # Puppy no trae sfdisk
        $S parted -s "$D" mklabel gpt mkpart linux ext4 1MiB 65MiB mkpart windows fat32 65MiB 113MiB \
            mkpart p3 ext4 113MiB 177MiB mkpart p4 ext4 177MiB 241MiB set 2 msftdata on
    fi
    $S partx -u "$D" 2>/dev/null; sleep 2
    P1=${D}1 P2=${D}2 P3=${D}3 P4=${D}4
    $S mkfs.ext4 -q -F -L linux "$P1"; $S mkfs.vfat -n WINDOWS "$P2" >/dev/null; $S mkfs.ext4 -q -F "$P3"; $S mkfs.ext4 -q -F "$P4"
    $S udevadm settle; lsblk -o NAME,SIZE,FSTYPE,LABEL,PARTTYPE "$D"
    echo "== rol de las particiones (lo que lee MIIA de udev) =="
    for p in "$P1" "$P2"; do n=${p#/dev/}; grep -h ID_PART_ENTRY_TYPE "/run/udev/data/b$(cat /sys/class/block/$n/dev)"; done

    # Linux falso en P1: os-release como enlace ABSOLUTO, /boot en otra partición, su SUID en /bin.
    $S mkdir -p /mnt/arma; $S mount "$P1" /mnt/arma
    $S mkdir -p /mnt/arma/etc /mnt/arma/usr/lib /mnt/arma/boot /mnt/arma/bin /mnt/arma/home/bob /mnt/arma/usr/local/bin
    printf 'PRETTY_NAME="Debian de prueba MIIA"\n' | $S tee /mnt/arma/usr/lib/os-release >/dev/null
    $S ln -sf /usr/lib/os-release /mnt/arma/etc/os-release
    printf 'root:x:0:0:root:/root:/bin/bash\nbob:x:1000:1000::/home/bob:/bin/bash\n' | $S tee /mnt/arma/etc/passwd >/dev/null
    printf 'sudo:x:27:bob\n' | $S tee /mnt/arma/etc/group >/dev/null
    printf 'UUID=1234 / ext4 defaults 0 1\nUUID=5678 /boot ext4 defaults 0 2\n' | $S tee /mnt/arma/etc/fstab >/dev/null
    $S cp /bin/true /mnt/arma/bin/su; $S chmod 4755 /mnt/arma/bin/su
    $S cp /bin/true /mnt/arma/usr/local/bin/evil; $S chmod 4755 /mnt/arma/usr/local/bin/evil
    $S umount /mnt/arma

    echo; echo "== montar P1 en lectura y revisar el Linux =="
    run storage/mount --device "$P1" --mode lectura
    run forensics/linux_triage --root "/mnt/miia/${P1#/dev/}" --days 7
    echo "ESPERADO: 'Debian de prueba MIIA' (no el live); /bin/su NO, /usr/local/bin/evil tampoco (está en /usr); sin SUID listados"
    run recovery/grub_repair --disk "$D" --root "/mnt/miia/${P1#/dev/}" --mode bios
    echo "ESPERADO: código 5, '/boot en otra partición'"
    run storage/space_report --root "/mnt/miia/${P1#/dev/}"
    run storage/mount --device "$P1" --mode lectura
    echo "ESPERADO: 'ya está montada'"
    # Disco de destino aparte: un loop sobre un archivo en RAM (otro disco para MIIA).
    $S truncate -s 200M /tmp/destino.img; LOOP="$($S losetup -f --show /tmp/destino.img)"
    $S mkfs.ext4 -q -F -L destino "$LOOP"; $S mkdir -p /mnt/destino; $S mount "$LOOP" /mnt/destino
    $S mkdir -p /mnt/destino/photorec; echo "destino: $LOOP en /mnt/destino"
    run recovery/backup_files --source "/mnt/miia/${P1#/dev/}/etc" --destination /tmp
    echo "ESPERADO: código 2, destino en RAM"
    run recovery/backup_files --source "/mnt/miia/${P1#/dev/}/etc" --destination /mnt/destino
    echo "ESPERADO: copia de etc con passwd, group, fstab"; ls -R /mnt/destino | head -20
    run storage/unmount --mountpoint "/mnt/miia/${P1#/dev/}"

    echo; echo "== P3 tomada por device-mapper y montada (como la unidad Ventoy) =="
    $S dmsetup create miiaprueba --table "0 $($S blockdev --getsz "$P3") linear $P3 0"
    $S mkdir -p /mnt/dmprueba; $S mount /dev/mapper/miiaprueba /mnt/dmprueba
    run storage/fs_check --device "$P3"
    echo "ESPERADO: código 5, 'está montado (en /mnt/dmprueba'"
    run storage/fs_repair --device "$P3"
    echo "ESPERADO: código 5, sin reparar"
    run storage/mount --device "$P3"
    echo "ESPERADO: código 5 (device-mapper)"
    run forensics/disk_hash --device "$P3" --algorithm md5
    echo "ESPERADO: AVISO montado con escritura (/mnt/dmprueba)"
    $S umount /mnt/dmprueba; $S dmsetup remove miiaprueba

    echo; echo "== P4 ext4 con el journal pendiente =="
    $S debugfs -w -R "feature needs_recovery" "$P4"
    run storage/fs_check --device "$P4"
    echo "ESPERADO: NO CONCLUYENTE"
    echo "== P3 ext4 limpio =="
    run storage/fs_check --device "$P3"
    echo "ESPERADO: sin errores detectados"
    echo "== P2 vfat =="
    run storage/fs_check --device "$P2"
    echo "== copia forense, PhotoRec =="
    runpy forensics/disk_image --device "$P2" --destination /mnt/destino --name prueba
    echo "ESPERADO: imagen de 48 MB con hash igual al del disco"; ls -la /mnt/destino; $S sha256sum "$P2"
    $S mount -o rw "$P1" /mnt/arma
    runpy forensics/disk_image --device "$P2" --destination /mnt/arma --name mismo
    echo "ESPERADO: código 2, mismo disco"; $S umount /mnt/arma
    run recovery/deleted_files --device "$P2" --destination /mnt/destino/photorec --area libre
    echo "ESPERADO: PhotoRec corre (0 archivos en un FAT vacío)"
    $S umount /mnt/destino; $S losetup -d "$LOOP"

    echo; echo "== disco entero =="
    run storage/smart_health --device "$D"
    run storage/surface_scan --device "$D" --mode rapida
    run forensics/timeline --device "$P3" --days 30
fi

echo; echo "================ 3. Windows falso (en RAM, no en disco) ================"
for w in hib nohib; do
    W=/mnt/win-$w
    $S mkdir -p "$W/Windows/System32/config" "$W/Windows/Prefetch" "$W/Users/Ana/Desktop"
    $S touch "$W/Windows/Prefetch/CHROME.EXE-11111111.pf" "$W/Users/Ana/NTUSER.DAT" "$W/pagefile.sys"
    if [ "$w" = hib ]; then printf 'HIBR' | $S tee "$W/hiberfil.sys" >/dev/null; else $S head -c 4096 /dev/zero | $S tee "$W/hiberfil.sys" >/dev/null; fi
    run forensics/windows_triage --root "$W" --days 7
done
echo "ESPERADO: win-hib dice HIBERNADO; win-nohib dice 'no quedó hibernado'; ninguno menciona pagefile"

echo; echo "================ 4. Red y sistema con parámetros ================"
$S ip link add miia0 type dummy 2>/dev/null
run networking/ip_config --interface miia0 --mode agregar --address 192.168.77.5/24
run networking/ip_config --interface miia0 --mode quitar --address 192.168.77.5/24
$S ip link del miia0 2>/dev/null
NET="$(ip -4 route | awk '/proto kernel/ && $1 ~ /^(10|192\.168)\./ {print $1; exit}')"
[ -z "$NET" ] || run networking/lan_scan --network "$NET" --mode descubrir
run networking/switch_neighbors --seconds 35
echo "(desktop_install no se corre: instalaría un escritorio de verdad; solo se prueba la carpeta de pacman abajo)"

if command -v pacman >/dev/null 2>&1; then
    echo; echo "== pacman 7 con DownloadUser: la carpeta temporal tiene que poder recorrerla alpm =="
    grep -n DownloadUser /etc/pacman.conf
    st="$($S mktemp -d /tmp/miia-pacman.XXXXXX)"; $S mkdir -p "$st/db" "$st/pkg"; $S chmod 755 "$st" "$st/db" "$st/pkg"
    $S pacman -Syw --noconfirm --dbpath "$st/db" --cachedir "$st/pkg" nano && ls "$st/pkg"
    echo "######## pacman con 755: código $?"
    $S rm -rf "$st"
fi

echo; echo "================ 5. Resumen de marcas ================"
grep -nE '\[ATENCIÓN\]|\[AVISO\]|HAY ERRORES|AVISO:' "$LOG" | grep -v ESPERADO
echo "FIN"
exec 1>&3 2>&4
upload "$LOG" "$H/results/herr-$NAME.log" && echo "Listo: herr-$NAME.log enviado" || echo "no se pudo subir el resultado: está en $LOG"
```

### `usb-vm.ps1` (host, administrator PowerShell)

```powershell
# Prueba de MIIA arrancando el USB Ventoy real en VirtualBox.
# Correr en una PowerShell de ADMINISTRADOR. Escrituras de la VM: van a un disco diferencial
# (modo inmutable) y nunca al USB. Si algo no coincide, se detiene sin crear nada.
param([switch]$Limpiar)
$ErrorActionPreference = 'Stop'
$VB  = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$VM  = 'miia-ventoy'
$Dir = "$env:USERPROFILE\VirtualBox VMs\miia-ventoy"
$Vmdk = "$Dir\usb-raw.vmdk"

if ($Limpiar) {
    & $VB controlvm $VM poweroff 2>$null
    Start-Sleep 3
    # Primero se desconecta el disco crudo, así --delete nunca alcanza al VMDK.
    & $VB storageattach $VM --storagectl SATA --port 0 --device 0 --medium none 2>$null
    & $VB closemedium disk $Vmdk 2>$null   # sin --delete: el descriptor se borra a mano
    & $VB unregistervm $VM --delete 2>$null
    if (Test-Path $Vmdk) { Remove-Item -LiteralPath $Vmdk -Force }
    if (Test-Path $Dir) { Remove-Item -LiteralPath $Dir -Recurse -Force }
    Write-Host 'Limpio: VM miia-ventoy y descriptor VMDK eliminados (el USB no se toca).'
    return
}

# 1. Verificar que el disco 1 es el USB y no el del sistema
$d = Get-Disk -Number 1
$ok = $d.FriendlyName -eq 'USB Disk 2.0' -and $d.BusType -eq 'USB' -and -not $d.IsSystem -and -not $d.IsBoot `
      -and $d.PartitionStyle -eq 'MBR' -and [math]::Round($d.Size/1GB) -in 115..118
$vol = Get-Partition -DiskNumber 1 -PartitionNumber 1 | Get-Volume
if (-not $ok -or $vol.FileSystemLabel -ne 'Ventoy') {
    Write-Host 'FRENO: el disco 1 no es el USB Ventoy esperado. No se creó nada.' -ForegroundColor Red
    $d | Format-List Number, FriendlyName, BusType, PartitionStyle, Size, IsSystem, IsBoot
    return
}
Write-Host "OK: disco 1 = $($d.FriendlyName), $($d.BusType), $([math]::Round($d.Size/1GB,1)) GB, D: $($vol.FileSystemLabel)" -ForegroundColor Green

# 2. VMDK crudo del disco 1
New-Item -ItemType Directory -Force $Dir | Out-Null
& $VB createmedium disk --filename $Vmdk --format VMDK --variant RawDisk --property 'RawDrive=\\.\PhysicalDrive1'
if ($LASTEXITCODE) { throw 'no se pudo crear el VMDK crudo' }

# 3. VM nueva con el disco en modo inmutable
& $VB createvm --name $VM --ostype Linux_64 --basefolder "$env:USERPROFILE\VirtualBox VMs" --register
& $VB modifyvm $VM --memory 4096 --cpus 2 --vram 32 --graphicscontroller vmsvga --nic1 nat --nat-localhostreachable1 on --boot1 disk --boot2 none --audio-enabled off
& $VB storagectl $VM --name SATA --add sata --controller IntelAhci
& $VB storageattach $VM --storagectl SATA --port 0 --device 0 --type hdd --medium $Vmdk --mtype immutable
if ($LASTEXITCODE) {
    Write-Host 'FRENO: VirtualBox no aceptó el modo inmutable en el disco crudo. No se arranca la VM.' -ForegroundColor Red
    Write-Host 'Para deshacer: correr este script con -Limpiar'
    return
}
& $VB showvminfo $VM --machinereadable | Select-String 'SATA-0-0|SATA-ImageUUID'
$mt = & $VB showmediuminfo disk $Vmdk | Select-String 'Type:'
Write-Host "Tipo del disco: $mt"

# 4. Arrancar con ventana (hace falta para elegir la ISO en el menú de Ventoy)
& $VB startvm $VM --type gui
Write-Host ''
Write-Host 'En el menú de Ventoy elegí archlinux-2026.08.01. Cuando aparezca "root@archiso ~ #", escribí:' -ForegroundColor Cyan
Write-Host '    curl -fsS http://10.0.2.2:8765/ventoy.sh | sh -s arch' -ForegroundColor Cyan
Write-Host 'Al terminar: apagá la VM y corré este script con -Limpiar.'
```

### `www/ventoy.sh` (inside the VM)

```sh
#!/bin/sh
# Corre dentro de la ISO arrancada desde Ventoy (VM con el USB real en modo inmutable).
# Ubica la partición de Ventoy como lo haría el usuario, corre MIIA y sube los resultados.
H=http://10.0.2.2:8765
NAME=${1:-ventoy}
LOG=/tmp/miia-$NAME.log
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo -n"
put() { curl -fsS -T "$1" "$H/results/$2" >/dev/null || echo "no se pudo subir $2"; }

main() {
    set -x
    uname -a; cat /etc/os-release | head -3; id
    python3 -c 'import sys, sqlite3; print("python", sys.version.split()[0], "sqlite", sqlite3.sqlite_version)'
    lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS
    ls -l /dev/mapper/ 2>&1
    findmnt -rn -S LABEL=Ventoy -o TARGET,SOURCE,OPTIONS
    M=$(findmnt -rn -S LABEL=Ventoy -o TARGET | head -1)
    if [ -z "$M" ] && [ -b /dev/mapper/VentoyPart ]; then
        $SUDO mkdir -p /mnt/ventoy && $SUDO mount /dev/mapper/VentoyPart /mnt/ventoy && M=/mnt/ventoy
    fi
    if [ -z "$M" ]; then
        DEV=$(blkid -L Ventoy 2>/dev/null)
        echo "sin montaje ni VentoyPart; partición por etiqueta: $DEV"
        [ -n "$DEV" ] && $SUDO mkdir -p /mnt/ventoy && $SUDO mount "$DEV" /mnt/ventoy && M=/mnt/ventoy
    fi
    if [ -z "$M" ]; then
        # Ventoy 1.1.17 en Arch: la partición queda tomada por un dm con su mismo nombre.
        for d in $($SUDO blkid -t LABEL=Ventoy -o device); do
            case "$d" in /dev/mapper/*|/dev/dm-*) ;; *) continue ;; esac
            echo "probando $d"
            $SUDO mount -o uid=$(id -u),gid=$(id -g) "$d" /mnt/ventoy && { M=/mnt/ventoy; break; }
        done
    fi
    [ -n "$M" ] || { echo "NO SE PUDO MONTAR LA PARTICIÓN DE VENTOY"; return 1; }
    findmnt -rn -T "$M"
    ls "$M"
    if curl -fsS "$H/miia.tar.gz" -o /tmp/miia.tar.gz; then
        rm -rf "$M/MIIA/runtime"; tar -C "$M" --no-same-owner -xzf /tmp/miia.tar.gz && echo "runtime actualizado desde el host"
    fi
    sh "$M/MIIA/miia.sh" --detect
    sh "$M/MIIA/miia.sh" --list-tools
    set +x
    printf '/persistencia\n/memoria\n/salir\nn\n' | sh "$M/MIIA/miia.sh" --no-color
    set -x
    ls -la "$M/MIIA/data/db" 2>&1
    $SUDO umount /mnt/ventoy 2>/dev/null
    true
}

main > "$LOG" 2>&1
echo "FIN $NAME" >> "$LOG"
put "$LOG" "$NAME.log"
echo "Listo: resultados enviados ($NAME.log)"
```

### `www/diag.sh` (inside the VM, read-only)

```sh
#!/bin/sh
# Diagnóstico: quién tiene tomada la partición de Ventoy. Solo lectura.
H=http://10.0.2.2:8765
OUT=/tmp/diag-$1.txt
{
    set -x
    ls /sys/class/block/sda1/holders/
    for h in /sys/class/block/sda1/holders/*; do [ -e "$h" ] && cat "$h/dm/name" "$h/size"; done
    sudo -n dmsetup ls
    sudo -n dmsetup table
    ls -l /dev/mapper/ /dev/dm-* 2>&1
    grep -vE ' (proc|sysfs|cgroup2?|tmpfs|devpts|securityfs|pstore|bpf|debugfs|tracefs|configfs|mqueue|hugetlbfs|fusectl|efivarfs|autofs|binfmt_misc) ' /proc/mounts
    sudo -n blkid
    sudo -n losetup -a
    cat /proc/cmdline
    udisksctl info -b /dev/sda1 2>&1 | grep -iE "HintIgnore|HintSystem|MountPoints|IdLabel|IdType"
    ls /dev/disk/by-label/
} > "$OUT" 2>&1
curl -fsS -T "$OUT" "$H/results/diag-$1.txt" >/dev/null && echo "diagnóstico enviado"
```

`www/miia.tar.gz` is built with `python deploy/build_bundle.py <tmp>/MIIA` and `tar -czf www/miia.tar.gz MIIA` (on Windows, `tar --force-local`).

### `www/ia.sh` (inside the VM, Phase 4)

```sh
#!/bin/sh
# Fase 4 dentro de la ISO arrancada desde Ventoy: bibliotecas, tiempos y evaluación con el modelo.
# El USB está en modo inmutable: lo que se escriba va al disco diferencial, nunca a la unidad.
H=http://10.0.2.2:8765
NAME=${1:-ia}
LOG=/tmp/miia-$NAME.log
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo -n"
put() { curl -fsS -T "$1" "$H/results/$2" >/dev/null || echo "no se pudo subir $2"; }

mount_ventoy() {
    M=$(findmnt -rn -S LABEL=Ventoy -o TARGET | head -1)
    [ -n "$M" ] && return 0
    $SUDO mkdir -p /mnt/ventoy
    for d in $($SUDO blkid -t LABEL=Ventoy -o device); do
        $SUDO mount -o uid=$(id -u),gid=$(id -g) "$d" /mnt/ventoy 2>/dev/null && { M=/mnt/ventoy; return 0; }
    done
    return 1
}

main() {
    set -x
    uname -a; head -3 /etc/os-release; id; nproc; free -m
    grep -o -m1 'avx[0-9a-z_]*' /proc/cpuinfo | sort -u | tr '\n' ' '; echo
    ldd --version | head -1
    for l in libgomp.so.1 libssl.so.3 libcrypto.so.3 libstdc++.so.6 libgcc_s.so.1; do
        ldconfig -p 2>/dev/null | grep -q "$l" && echo "lib ok: $l" || echo "lib FALTA: $l"
    done
    strings /usr/lib/x86_64-linux-gnu/libstdc++.so.6 /usr/lib/libstdc++.so.6 /usr/lib64/libstdc++.so.6 2>/dev/null | grep -c 'GLIBCXX_3.4.30'
    mount_ventoy || { echo "NO SE PUDO MONTAR LA PARTICIÓN DE VENTOY"; return 1; }
    ls -la "$M/MIIA" "$M/MIIA/models" "$M/MIIA/bin/linux-x86_64" | head -40
    # El binario tal cual (sin MIIA): ¿resuelve todas las bibliotecas y arranca?
    rm -rf /tmp/lb; cp -r "$M/MIIA/bin/linux-x86_64" /tmp/lb; chmod 700 /tmp/lb/llama-server
    LD_LIBRARY_PATH=/tmp/lb ldd /tmp/lb/llama-server | grep -E 'not found|=>' | head -30
    timeout 30 /tmp/lb/llama-server --version 2>&1 | tail -5
    rm -rf /tmp/lb
    sh "$M/MIIA/miia.sh" --detect | grep -A4 '"hardware"'
    # Verificación de hashes + carga + 32 frases.
    s=$(date +%s); sh "$M/MIIA/miia.sh" --eval-intents llm; echo "eval llm: $(( $(date +%s) - s )) s"
    s=$(date +%s); sh "$M/MIIA/miia.sh" --eval-intents rules | tail -1; echo "eval rules: $(( $(date +%s) - s )) s"
    set +x
    # La TUI de punta a punta: estado, arranque, un pedido real (se cancela el paso con privilegios), salida.
    s=$(date +%s)
    printf '/ia\n/ia iniciar\nrevisá la salud del disco /dev/sda\nn\nn\n/ia\n/salir\nn\n' | sh "$M/MIIA/miia.sh" --no-color
    echo "tui: $(( $(date +%s) - s )) s"
    set -x
    pgrep -a llama-server || echo "sin llama-server huérfano"
    ls -la /tmp | grep miia-llama || echo "sin carpetas temporales de llama"
}

main > "$LOG" 2>&1
echo "FIN $NAME" >> "$LOG"
put "$LOG" "$NAME.log"
echo "Listo: resultados enviados ($NAME.log)"
```

### `www/capture.sh` (inside the VM, Phase 5)

Captures a real root for the tests. The host serves `miia5.tar.gz`, the bundle built with `build_bundle.py` and packaged as `MIIA/`. MIIA runs from `/tmp` and does not touch disks. It is used with the direct-ISO VMs (`f`, `archilinu`, `kalilinux`, `u`).

```sh
#!/bin/sh
# Fase 5: captura una raíz real para los tests de adaptadores. Solo lectura del sistema;
# MIIA corre desde /tmp (bundle bajado del host) y nada se escribe en discos.
H=http://10.0.2.2:8765
NAME=${1:-iso}
LOG=/tmp/miia-$NAME.log
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo -n"
put() { curl -fsS -T "$1" "$H/results/$2" >/dev/null || echo "no se pudo subir $2"; }

main() {
    set -x
    uname -a; cat /etc/os-release; id; cat /proc/cmdline
    command -v python3 && python3 -c 'import sys, sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version)'
    $SUDO true && echo "sudo -n: sí" || echo "sudo -n: no"
    findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS | grep -Ev ' (proc|sysfs|cgroup2?|devpts|mqueue|debugfs|tracefs|securityfs|pstore|bpf|configfs|fusectl|hugetlbfs|efivarfs|binfmt_misc|autofs) ' | head -40
    lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS
    ls -la /run/initramfs 2>&1 | head; ls /run/initramfs/live 2>&1 | head
    ls -d /etc/amnesia /live /lib/live /run/live /casper /rofs /initrd 2>&1
    for c in udisksctl dmsetup blkid smartctl nvme lshw lspci lsusb dmidecode sensors ip ethtool nft iptables ufw firewall-cmd nmap ss systemctl journalctl dnf apt pacman rpm; do
        printf '%s: %s\n' "$c" "$(command -v $c || echo -)"; done
    curl -fsS "$H/miia5.tar.gz" -o /tmp/miia5.tar.gz && rm -rf /tmp/miia5 && mkdir -p /tmp/miia5 && tar -C /tmp/miia5 -xzf /tmp/miia5.tar.gz
    M=/tmp/miia5/MIIA
    sh $M/miia.sh --detect
    sh $M/miia.sh --list-tools
    rm -rf /tmp/fx-$NAME; sh $M/miia.sh --capture-fixture /tmp/fx-$NAME
    tar -C /tmp -czf /tmp/fx-$NAME.tar.gz fx-$NAME && put /tmp/fx-$NAME.tar.gz fx-$NAME.tar.gz
}

main > "$LOG" 2>&1
echo "FIN $NAME" >> "$LOG"
put "$LOG" "$NAME.log"
echo "Listo: resultados enviados ($NAME.log)"
```

### `www/portable.sh` (inside the VM, portable programs)

```bash
#!/usr/bin/env bash
# Prueba de los programas portables (ADR 0023) y las 14 herramientas nuevas en una ISO.
# Discos de prueba en RAM (scsi_debug y un loop): no se toca ningún disco real.
# Uso:  curl -fsS http://10.0.2.2:8765/portable.sh | bash -s <nombre>
H=http://10.0.2.2:8765
NAME=${1:-iso}
LOG=/tmp/port-$NAME.log
exec 3>&1 4>&2 >"$LOG" 2>&1
S=""
if [ "$(id -u)" -ne 0 ]; then
    if sudo -n true 2>/dev/null; then S="sudo -n"; else echo "SIN ROOT: sudo pide contraseña"; fi
fi
cd /tmp || exit 1
fetch() { if command -v curl >/dev/null 2>&1; then curl -fsS "$1" -o "$2"; else
    python3 -c 'import sys, urllib.request; open(sys.argv[2], "wb").write(urllib.request.urlopen(sys.argv[1]).read())' "$1" "$2"; fi; }
upload() { if command -v curl >/dev/null 2>&1; then curl -fsS -T "$1" "$2" >/dev/null; else
    python3 -c 'import sys, urllib.request; urllib.request.urlopen(urllib.request.Request(sys.argv[2], data=open(sys.argv[1], "rb").read(), method="PUT"))' "$1" "$2"; fi; }
t0=$(date +%s)
rm -rf /tmp/mi; mkdir -p /tmp/mi/runtime
fetch "$H/miia-repo.tar.gz" /tmp/mi/repo.tar.gz && tar -C /tmp/mi/runtime -xzf /tmp/mi/repo.tar.gz
fetch "$H/portable.tar.gz" /tmp/mi/portable.tar.gz && tar -C /tmp/mi -xzf /tmp/mi/portable.tar.gz
fetch "$H/portable_run.py" /tmp/mi/portable_run.py
rm -f /tmp/mi/*.tar.gz
echo "== descarga y extracción: $(( $(date +%s) - t0 )) s; $(du -sh /tmp/mi/portable | cut -f1) de programas"
echo "== sistema =="; uname -r; grep PRETTY /etc/os-release; id; python3 --version
command -v ldd >/dev/null && ldd --version 2>&1 | head -n 1

echo "== disco de prueba (scsi_debug) y destino (loop en RAM) =="
D=""
if $S modprobe scsi_debug dev_size_mb=200 2>/dev/null; then
    sleep 3
    D="$(lsblk -dnpo NAME,MODEL | awk '$2=="scsi_debug"{print $1; exit}')"
fi
if [ -n "$D" ]; then
    if command -v sfdisk >/dev/null 2>&1; then
        printf 'label: gpt\nsize=48M, type=L\nsize=48M, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7\nsize=64M, type=L\n' | $S sfdisk -q "$D"
    else
        $S parted -s "$D" mklabel gpt mkpart a ext4 1MiB 49MiB mkpart b fat32 49MiB 97MiB mkpart c ext4 97MiB 161MiB
    fi
    $S partx -u "$D" 2>/dev/null; sleep 2
    $S mkfs.ext4 -q -F "${D}1"; $S mkfs.vfat -n PRUEBA "${D}2" >/dev/null; $S mkfs.ext4 -q -F -L tl "${D}3"
    $S mkdir -p /mnt/tl; $S mount "${D}3" /mnt/tl
    printf 'hola\n' | $S tee /mnt/tl/nuevo.txt >/dev/null; $S mkdir -p /mnt/tl/docs; $S cp /etc/os-release /mnt/tl/docs/
    $S umount /mnt/tl
    $S udevadm settle 2>/dev/null; lsblk -o NAME,SIZE,FSTYPE "$D"
else
    echo "SIN scsi_debug: se saltean las herramientas de discos"
fi
$S truncate -s 400M /tmp/destino.img; LOOP="$($S losetup -f --show /tmp/destino.img)"
$S mkfs.ext4 -q -F -L destino "$LOOP"; $S mkdir -p /mnt/destino; $S mount "$LOOP" /mnt/destino
$S mkdir -p /mnt/destino/reglas /mnt/destino/objetivo /mnt/destino/photorec
printf 'rule MiiaPrueba { strings: $a = "MIIA-PRUEBA-YARA" condition: $a }\n' | $S tee /mnt/destino/reglas/prueba.yar >/dev/null
printf 'rule Otra { condition: false }\n' | $S tee "/mnt/destino/reglas/con:dos.yar" >/dev/null
printf 'texto con MIIA-PRUEBA-YARA adentro\n' | $S tee /mnt/destino/objetivo/sospechoso.txt >/dev/null
printf 'nada\n' | $S tee /mnt/destino/objetivo/limpio.txt >/dev/null
$S cp /bin/ls /mnt/destino/objetivo/ls; $S cp "$(command -v sleep)" /mnt/destino/objetivo/sleep
{ gzip -c /etc/os-release; cat /bin/ls; head -c 65536 /dev/urandom; } | $S tee /mnt/destino/fw.bin >/dev/null
{ head -c 16777216 /dev/zero; printf 'Linux version 6.1.0-miia (prueba@miia) (gcc (Debian 12.2.0-14) 12.2.0) #1 SMP PREEMPT_DYNAMIC Debian 6.1.0\n'; head -c 4194304 /dev/zero; } | $S tee /mnt/destino/mem.raw >/dev/null
if command -v gcore >/dev/null 2>&1; then
    sleep 600 & SP=$!
    $S gcore -o /mnt/destino/core "$SP" >/dev/null 2>&1; kill "$SP" 2>/dev/null
fi
$S chmod -R a+rX /mnt/destino
ls -la /mnt/destino /mnt/destino/reglas
IF="$(ip -o route show default 2>/dev/null | awk '{print $5; exit}')"
echo "interfaz: ${IF:-?}"

python3 -I /tmp/mi/portable_run.py /tmp/mi/runtime "${D:--}" "${IF:-lo}" 2>&1 || true
echo; echo "== lo que escribieron las herramientas =="; ls -la /mnt/destino /mnt/destino/photorec 2>/dev/null | head -40

$S umount /mnt/destino; $S losetup -d "$LOOP"; $S rm -f /tmp/destino.img
[ -z "$D" ] || $S modprobe -r scsi_debug 2>/dev/null
echo "FIN ($(( $(date +%s) - t0 )) s)"
exec 1>&3 2>&4
{ echo; echo "== Resumen de marcas =="; grep -nE '\[ATENCIÓN\]|\[AVISO\]| MAL |estado=(error|missing|insuff|unsupp|invalid)|Traceback' "$LOG"; } > "$LOG.resumen"
cat "$LOG.resumen" >> "$LOG"
upload "$LOG" "$H/results/port-$NAME.log" && echo "Listo: port-$NAME.log enviado" || echo "no se pudo subir: está en $LOG"
```

### `www/portable_run.py` (inside the VM, downloaded by `portable.sh`)

```python
"""Prueba de los programas portables y las herramientas nuevas (ADR 0023) dentro de una ISO.

python3 -I portable_run.py <runtime> <disco_prueba|-> <interfaz>
Corre como el usuario del live: las herramientas de root se elevan con sudo -n como en MIIA.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

RT = Path(sys.argv[1])
DISK = sys.argv[2] if sys.argv[2] != "-" else None
IFACE = sys.argv[3]
sys.path.insert(0, str(RT))

from miia.__main__ import _portable_pack  # noqa: E402
from miia.core import integrity, portable  # noqa: E402
from miia.core.context_detector import detect, host_fingerprint  # noqa: E402
from miia.core.executor import Interpreters, execute  # noqa: E402
from miia.core.probe import Probe  # noqa: E402
from miia.core.tool_registry import load_registry  # noqa: E402

probe = Probe("/")
reg = load_registry()
det = detect(probe, reg.required_binaries(), bundle=str(RT))
ctx = det.context
pack = _portable_pack(ctx, probe)
print("python", sys.version.split()[0], "| glibc", portable.glibc_version(), "| adaptador", ctx["adapter"],
      "|", ctx["os"]["name"])
print("id del equipo (huella anónima):", host_fingerprint(probe), "| placas:",
      " ".join(sorted(n for n in os.listdir("/sys/class/net") if n != "lo" and not os.path.exists(f"/sys/devices/virtual/net/{n}"))))
print("la distro no tiene y usa los de la unidad:", ", ".join(ctx["capabilities"]["portable"]) or "ninguno")
missing = sorted(n for n, p in ctx["capabilities"]["binaries"].items() if not p and n not in ctx["capabilities"]["portable"])
print("faltan igual:", ", ".join(missing) or "nada")

print("\n================ A. Cada programa de la unidad, forzado (aunque la distro lo tenga) ================")
catalog = portable.load_catalog()
root = portable.pack_root(RT.parent)
VERSION = {"ddrescue": ["--version"], "ewfacquire": ["-V"], "ewfverify": ["-V"], "ewfinfo": ["-V"],
           "smartctl": ["--version"], "photorec": ["/version"], "fls": ["-V"], "mactime": ["-V"],
           "mtr": ["--version"], "mtr-packet": ["--version"], "iperf3": ["--version"], "yara": ["--version"],
           "lshw": ["-short", "-quiet"], "tcpdump": ["--version"], "nvme": ["version"], "rizin": ["-v"],
           "binwalk": ["--help"], "vol": ["--help"]}
forced = portable.Pack(catalog, root, frozenset(catalog.programs), probe.which)
with tempfile.TemporaryDirectory() as tmp:
    t0 = time.monotonic()
    forced.stage(sorted(catalog.programs), Path(tmp) / "portable")
    print(f"copia verificada de los {len(catalog.programs)} programas a RAM: {time.monotonic() - t0:.1f} s")
    bad = 0
    for name in sorted(catalog.programs):
        launcher = Path(tmp) / "portable" / "path" / name
        try:
            p = subprocess.run([str(launcher)] + VERSION.get(name, ["--version"]), capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=60)
            out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
            broken = any(s in out for s in ("error while loading shared libraries", "GLIBC_", "GLIBCXX_",
                                             "No such file", "not found", "Traceback", "ModuleNotFoundError"))
            # lshw -version y mtr-packet no imprimen nada: alcanza con que arranquen sin error de carga.
            ok = not broken and (bool(out) or p.returncode == 0)
        except (OSError, subprocess.TimeoutExpired) as exc:
            out, ok = str(exc), False
        bad += not ok
        print(f"  {'OK ' if ok else 'MAL'} {name:11} {out.splitlines()[0][:90] if out else '(sin salida)'}")
        if not ok:
            print("      " + out[:400].replace("\n", "\n      "))
    print(f"programas que no arrancan: {bad}")

print("\n================ B. Herramientas por el camino de MIIA (RuntimeGuard + ejecutor) ================")
files = {}
for path in RT.rglob("*"):
    if path.is_file() and "__pycache__" not in path.parts:
        files[path.relative_to(RT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
guard = integrity.RuntimeGuard(RT, files, RT.parent, pack)
interp = Interpreters(bash=probe.which("bash"), sudo=probe.which("sudo"))
sudo_ok = os.getuid() == 0 or (interp.sudo and subprocess.run([interp.sudo, "-n", "true"]).returncode == 0)


def run(tid, values, show=3500):
    tool = reg.tools[tid]
    av = reg.availability(tool, ctx)
    print(f"\n######## {tid} {values}  [{av.status}{' ' + ' '.join(av.missing) if av.missing else ''}]")
    if av.status != "available":
        return None
    elevate = tool.manifest["privilege"] == "root" and os.getuid() != 0
    if elevate and not sudo_ok:
        print("  (salteada: sin sudo -n)")
        return None
    t0 = time.monotonic()
    res = execute(tool, values, plan_id="prueba", step=1, elevate=elevate, interpreters=interp,
                  default_max_bytes=65536, guard=guard)
    print(f"  estado={res['status']} código={res['exit_code']} {time.monotonic() - t0:.1f} s")
    if res["stdout"].strip():
        print("  " + res["stdout"][:show].rstrip().replace("\n", "\n  "))
    if res["stderr"].strip():
        print("  stderr: " + res["stderr"][:800].rstrip().replace("\n", "\n  "))
    return res


run("hardware.inventory", {}, show=1500)
run("networking.link_settings", {"interface": IFACE})
run("networking.route_trace", {"target": "10.0.2.2"})
server = threading.Thread(target=run, args=("networking.throughput", {"mode": "servidor", "seconds": "10"}))
server.start()
time.sleep(4)
run("networking.throughput", {"mode": "cliente", "host": "127.0.0.1", "seconds": "5"})
server.join(timeout=120)
if os.path.isdir("/mnt/destino"):
    pinger = subprocess.Popen(["ping", "-c", "25", "-i", "0.4", "10.0.2.2"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    run("networking.packet_capture", {"interface": IFACE, "seconds": "10", "destination": "/mnt/destino"})
    pinger.wait()
    run("security.yara_scan", {"rules": "/mnt/destino/reglas", "target": "/mnt/destino/objetivo"})
    run("forensics.binary_info", {"file": "/mnt/destino/objetivo/ls"}, show=2500)
    run("forensics.firmware_scan", {"file": "/mnt/destino/fw.bin"})
    run("forensics.memory_info", {"dump": "/mnt/destino/mem.raw"})
    core = sorted(Path("/mnt/destino").glob("core.*"))
    if core:
        run("forensics.core_backtrace", {"program": "/mnt/destino/objetivo/sleep", "core": str(core[0])})
    else:
        print("\n######## forensics.core_backtrace: sin gdb/gcore en esta distro, no hay core de prueba")
if DISK:
    p2, p3 = DISK + "2", DISK + "3"
    run("recovery.rescue_image", {"device": p2, "destination": "/mnt/destino", "name": "rescate"})
    run("recovery.rescue_image", {"device": p2, "destination": "/mnt/destino", "name": "rescate"}, show=600)
    run("recovery.rescue_image", {"device": p3, "destination": "/mnt/destino", "name": "rescate"}, show=600)
    print("ESPERADO: la 2.ª continúa; la 3.ª se niega (otro disco)")
    run("forensics.ewf_image", {"device": p2, "destination": "/mnt/destino", "name": "caso01"})
    run("forensics.ewf_verify", {"image": "/mnt/destino/caso01.E01"})
    run("storage.nvme_health", {"device": DISK})
    print("ESPERADO: código 2, no es NVMe")
    run("storage.smart_health", {"device": DISK}, show=800)
    run("forensics.timeline", {"device": p3, "days": "30"}, show=1200)
    run("recovery.deleted_files", {"device": p2, "destination": "/mnt/destino/photorec", "area": "libre"}, show=1200)
nvme = sorted(p for p in os.listdir("/sys/class/block") if p.startswith("nvme") and "p" not in p[5:])
if nvme:
    run("storage.nvme_health", {"device": "/dev/" + nvme[0]})
print("\nFIN driver")
```

### `www/captura.sh` (inside the VM, via Ventoy, 2026-12-11)

Captures a real root for the adapter tests on an ISO booted via Ventoy (the old version, `capture.sh`, was for the direct-ISO VMs and used `curl`). It downloads and uploads with `python3`, so it works on Ubuntu 26.10 and GParted, which do not ship `curl`. It uses the repo package (`mkrepo.py`). It uploads `results/cap-<name>.log` and `results/fx-<name>.tar.gz`, which is extracted into `tests/fixtures/roots/`.

```sh
#!/bin/sh
# Captura una raíz real para los tests de adaptadores, en una ISO arrancada vía Ventoy.
# Solo lee el sistema: MIIA corre desde /tmp (paquete del repo bajado del host) y no toca discos.
# Uso: python3 -c "import urllib.request as u;print(u.urlopen('http://10.0.2.2:8765/captura.sh').read().decode())" | sh -s <nombre>
H=http://10.0.2.2:8765
NAME=${1:-iso}
LOG=/tmp/cap-$NAME.log
fetch() { python3 -c 'import sys, urllib.request; open(sys.argv[2], "wb").write(urllib.request.urlopen(sys.argv[1]).read())' "$1" "$2"; }
put() { python3 -c 'import sys, urllib.request; urllib.request.urlopen(urllib.request.Request(sys.argv[2], data=open(sys.argv[1], "rb").read(), method="PUT"))' "$1" "$H/results/$2" || echo "no se pudo subir $2"; }

main() {
    uname -a; cat /etc/os-release; id; cat /proc/cmdline
    python3 -c 'import sys, sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version)'
    sudo -n true 2>/dev/null && echo "sudo -n: sí" || echo "sudo -n: no"
    findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS 2>/dev/null | grep -Ev ' (proc|sysfs|cgroup2?|devpts|mqueue|debugfs|tracefs|securityfs|pstore|bpf|configfs|fusectl|hugetlbfs|efivarfs|binfmt_misc|autofs) ' | head -40
    lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS 2>/dev/null || lsblk
    ls -la /run/initramfs /run/live /run/casper 2>&1 | head -30
    ls -d /etc/amnesia /live /lib/live /run/live /casper /rofs /cdrom /media/cdrom /initrd /run/archiso 2>&1
    ls /run 2>&1 | head -60
    rm -rf /tmp/cap; mkdir -p /tmp/cap/runtime
    fetch "$H/miia-repo.tar.gz" /tmp/cap/repo.tar.gz && tar -C /tmp/cap/runtime -xzf /tmp/cap/repo.tar.gz
    cd /tmp/cap/runtime || return
    python3 -I run_miia.py --detect
    rm -rf "/tmp/fx-$NAME"; python3 -I run_miia.py --capture-fixture "/tmp/fx-$NAME"
    tar -C /tmp -czf "/tmp/fx-$NAME.tar.gz" "fx-$NAME" && put "/tmp/fx-$NAME.tar.gz" "fx-$NAME.tar.gz"
    cd /tmp || return
}

main > "$LOG" 2>&1
echo "FIN $NAME" >> "$LOG"
put "$LOG" "cap-$NAME.log"
echo "Listo: resultados enviados (cap-$NAME.log)"
```
