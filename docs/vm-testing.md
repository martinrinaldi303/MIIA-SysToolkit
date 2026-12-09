# Pruebas en VirtualBox

Cómo se probó MIIA en máquinas virtuales el 2026-12-07 y el 2026-12-08, para poder repetirlo. Los resultados están en `compatibility-matrix.md`. Acá va el **método**: los pasos, los problemas que aparecieron y los scripts completos, que antes vivían en una carpeta temporal.

## Reglas que no se negocian

- **El USB es el disco 1 de Windows** ("USB Disk 2.0", bus USB, MBR, ~116 GB, `D:` con etiqueta `Ventoy`). **El disco 0 es el NVMe del sistema y no se toca nunca.** Antes de cualquier paso que use el disco crudo, se vuelve a verificar (el script lo hace y frena si algo no coincide).
- El USB se conecta a la VM en modo **inmutable**: lo que escribe la VM va a un disco diferencial (`Snapshots\{...}.vmdk`) y se descarta al apagar. Verificado: después de la prueba, `D:\MIIA\data` no existía.
- No se escribe en `D:` desde Windows mientras la VM esté encendida, ni siquiera para actualizar `D:\MIIA`. El código nuevo se le pasa a la VM por HTTP: `ventoy.sh` lo descarga y reemplaza `MIIA/runtime`, pero esa escritura queda en el diferencial.
- Si Windows ofrece "examinar y reparar" la unidad, se rechaza.
- La VM `miia-ventoy` es del usuario: **no se borra** salvo que lo pida.
- Las VM corren sin ventana (`--type headless`) para no consumir RAM, salvo que el usuario tenga que interactuar.

## Servidor de resultados

En el host, un servidor HTTP escuchando **solo en 127.0.0.1** (no abre el firewall). Con NAT, la VM lo ve en `10.0.2.2`. `GET` sirve `www/` y `PUT /results/<nombre>` guarda resultados.

Problemas que aparecieron:
- **VirtualBox 7 bloquea en las VM nuevas el acceso al `localhost` del host.** Sin `--nat-localhostreachable1 on`, `curl` falla con "Could not connect" en 2 ms. Las VM creadas con versiones anteriores lo tienen activado. Se cambia con la VM apagada.
- Si los scripts se editan desde Windows, hay que dejarlos con saltos de línea **LF**: con CRLF, `sh` falla con "Syntax error: word unexpected (expecting "do")".

## Escribir en la VM sin ventana

- `VBoxManage controlvm <vm> keyboardputstring '...'` escribe con distribución de teclado de EE. UU. Desde el teclado español del usuario no sale el `:` en la consola de Arch, así que conviene escribir los comandos con esta orden.
- **Se puede perder el primer carácter.** Pasó con `curl`, que zsh recibió como `url`. Por eso los comandos van con dos espacios adelante: `'  curl ...'`.
- Teclas especiales con `keyboardputscancode`: Enter `1c 9c`, flecha abajo `e0 50 e0 d0`, Ctrl+C `1d 2e ae 9d`, Ctrl+Alt+T (abrir terminal en Kali) `1d 38 14 94 b8 9d`.
- Pantalla: `VBoxManage controlvm <vm> screenshotpng archivo.png`.
- En Kali, si la terminal pierde el foco, lo que se escribe no llega. Hay que abrir otra con Ctrl+Alt+T.

## 1. ISO arrancada directo, sin Ventoy (Fase 2)

Se cambia temporalmente el orden de arranque (`modifyvm <vm> --boot1 dvd --boot2 disk`), se baja el bundle por HTTP a `/tmp` y se corren los tests, `--detect`, `--list-tools` y una sesión guionada de la TUI. Al terminar se restaura el orden. VM usadas: `archilinu` y `kalilinux`.

## 2. Memoria compartida entre ISO (Fase 3)

Ver también `usage.md`. Resumen:

1. VDI de 2 GiB particionado **como la unidad**: MBR con partición 1 exFAT y etiqueta `MIIAUSB`. Un exFAT en el disco entero no lo monta udisks.
2. Se conecta con un **controlador de almacenamiento USB** (`storagectl <vm> --name USB --add usb`). Por SATA no figura como removible, y udisks pide contraseña (Fedora live no tiene `sudo -n`).
3. Una ISO por vez, cada una guardando y recuperando de la misma base. Fedora automonta la partición, así que hay que reusar ese montaje.
4. Desenchufar a mitad de sesión: `storageattach <vm> --storagectl USB --port 0 --device 0 --medium none`. Para reconectar, **no** usar `--hotpluggable`: con la VM encendida da `VBOX_E_INVALID_VM_STATE`. Si VirtualBox deja el medio bloqueado (`VBOX_E_OBJECT_IN_USE`), recién se libera al apagar la VM.
5. Limpieza: quitar el controlador USB, restaurar el orden de arranque y `closemedium disk <vdi> --delete`. Si dice "still attached", reintentar unos segundos después.

Resultados: Arch, Kali y Fedora 44 compartieron la base. **Ubuntu 26.04 desktop no arrancó** en la VM `u` (8 GB, 2 vCPU, VMSVGA): bloqueos de CPU (`soft lockup`, `rcu_preempt ... starved`) en `snap-update-ns`. Subir la VRAM a 128 MB no lo cambió.

## 3. USB Ventoy real (2026-12-08)

### Crear la VM (una vez, como administrador)

Leer el disco crudo requiere permisos de administrador. El usuario corre `usb-vm.ps1` (abajo) en una **PowerShell de administrador**. El script:

1. Verifica que el disco 1 es el USB.
2. Crea `C:\Users\martin\VirtualBox VMs\miia-ventoy\usb-raw.vmdk` apuntando a `\\.\PhysicalDrive1`.
3. Crea la VM `miia-ventoy` (4 GB, 2 vCPU, NAT con `localhost` accesible) con el disco **inmutable**. VirtualBox 7.2.8 lo acepta.
4. La arranca.

No hay que volver a correrlo si la VM ya existe. Si se corre igual, falla con `VERR_ACCESS_DENIED` y no crea nada.

### Arrancarla

**El servicio de VirtualBox (`VBoxSVC`) tiene que estar corriendo elevado**, o la VM se cierra enseguida ("The VM session was closed before any attempt to power it on") porque no puede abrir el disco crudo. `VBoxSVC` lo levanta la ventana de VirtualBox o cualquier `VBoxManage` sin elevar, así que:

1. Cerrar todas las ventanas de VirtualBox, y no correr ningún `VBoxManage` sin elevar.
2. En la PowerShell de administrador:

```powershell
Get-Process VirtualBox, VBoxSVC -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 5; & "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm miia-ventoy --type headless
```

Una vez encendida, se la puede manejar desde un `VBoxManage` sin elevar: teclado, capturas, apagado.

Si la VM desaparece de la lista pero sus archivos siguen, se registra de nuevo con `VBoxManage registervm "C:\Users\martin\VirtualBox VMs\miia-ventoy\miia-ventoy.vbox"`.

### En el menú de Ventoy (1.1.17, BIOS)

Orden de la lista: archlinux, clonezilla, Fedora, gparted, HBCD, kali, linuxmint, Rocky, tails, TrixiePup (y más abajo ubuntu y Win11). Se baja con la flecha, Enter, y después "Boot in normal mode" + Enter. Para Kali hay un Enter más en su menú ("Live system (amd64)").

- **Arch**: copia la imagen a RAM (unos 40 s) y queda en `root@archiso ~ #`.
- **Kali**: llega al escritorio XFCE, con un ícono "Ventoy" que no monta nada. Se abre una terminal con Ctrl+Alt+T.

Después, en la VM:

```
  curl -fsS http://10.0.2.2:8765/ventoy.sh | sh -s <nombre>
```

El log llega como `results/<nombre>.log`.

### Cómo aparece la partición de datos (Ventoy 1.1.17)

| ISO | Qué hay | Cómo se monta |
|---|---|---|
| Arch | `/dev/mapper/ventoy` (la ISO) y `/dev/mapper/sda1` (la partición entera). No hay `VentoyPart`. | `mount /dev/mapper/sda1`. `mount /dev/sda1` da "Can't open blockdev". |
| Kali | Los mismos dos mapeos (`dm-0` = `ventoy`, `dm-1` = `sda1`), pero **sin enlaces en `/dev/mapper`**. Como usuario, `blkid` no muestra `dm-1`. | `sudo blkid -t LABEL=Ventoy -o device` devuelve `/dev/dm-1`, que se monta con `sudo mount -o uid=$(id -u),gid=$(id -g) /dev/dm-1 /mnt/ventoy`. Sin `uid`/`gid`, el exFAT queda de root y MIIA no puede escribir: pasa a memoria temporal en RAM, que es lo correcto. |

En Kali, `--detect` daba `ventoy: false`. Se corrigió en `context_detector`: ahora lee los mapeos de `/sys/class/block/dm-*/dm/name` y acepta un dm que cubra la partición `LABEL=Ventoy` entera (el mapeo de la ISO es más chico y no cuenta). Tests en `tests/test_context_detector.py` (`VentoyDeviceMapper`).

Diagnóstico de solo lectura, para ver quién tiene tomada la partición: `curl -fsS http://10.0.2.2:8765/diag.sh | sh -s <nombre>`. Lista los holders de `sda1`, `dmsetup ls` y `dmsetup table`, `/proc/mounts`, `blkid` y `losetup`.

### Al terminar

- Apagar: `VBoxManage controlvm miia-ventoy poweroff`.
- Para actualizar `D:\MIIA` con el código nuevo: **con la VM apagada** y con aprobación del usuario, `python deploy/build_bundle.py D:\MIIA`.
- Para borrar la VM, solo si el usuario lo pide:
  1. Desconectar el disco crudo (`storageattach ... --medium none`).
  2. Borrar el diferencial (`closemedium disk <uuid del hijo> --delete`).
  3. Cerrar el VMDK crudo **sin** `--delete`.
  4. `unregistervm miia-ventoy --delete`.
  5. Borrar `usb-raw.vmdk` a mano.

  `usb-vm.ps1 -Limpiar` hace eso.

### IA local (Fase 4, 2026-12-08/09)

- **No escribir en `D:` con la VM arrancada**, porque la VM vería el exFAT a medio escribir. El orden es: VM apagada → copiar (`build_bundle.py`, `stage_llama.py`, modelos) → `Write-VolumeCache -DriveLetter D` → arrancar.
- **RAM:** con 4 GB Arch deja 2469 MB disponibles (copia la imagen a RAM) y no alcanza ni el perfil Lite.
  - Para el Medium hace falta `modifyvm miia-ventoy --memory 7168 --cpus 4`, con la VM apagada.
  - Si VirtualBox está abierto como administrador, el cambio falla con "already locked": se hace desde esa misma PowerShell de administrador.
- **Kali apaga la pantalla** a los pocos minutos. La captura queda negra, pero la prueba sigue: se ve con `metrics query miia-ventoy Guest/CPU/Load/User`. Shift no la despierta.
- **Script:** `curl -fsS http://10.0.2.2:8765/ia.sh | sh -s <nombre>`.
  - Revisa glibc y las bibliotecas, `ldd` y `--version` del binario, y `--eval-intents llm`/`rules` con tiempos.
  - Prueba `/ia` en la TUI y comprueba que no queden procesos ni carpetas temporales.
  - Tarda unos 15 minutos por distro en esta VM sin AVX.

### Discos de prueba en RAM (2026-12-09)

Para probar herramientas que leen o escriben discos sin tocar ninguno real: `sudo modprobe scsi_debug dev_size_mb=64` crea `/dev/sdb` en la RAM de la VM (el USB es `sda`).

**Cuidado:** con `num_tgts=2`, los dos discos **comparten** la misma memoria (comportamiento por defecto de `scsi_debug`). Escribir en uno cambia el otro. Para tener origen y destino, usar un solo disco con dos particiones. La primera prueba dio un hash "distinto" por esto, no por la herramienta. Al montar, el kernel avisa `couldn't mount as ext3/ext2`: es normal, después monta como ext4. Scripts usados: `t5.sh`, `t6.sh` (Kali) y `t7.sh` (GRUB en Arch), en `usbtest/www/` del scratchpad.

### Pendiente

Fedora, Ubuntu, Clonezilla y Mint vía Ventoy; hardware real (SMART, sensores); y una prueba que escriba de verdad en la unidad (sin inmutable), con aprobación del usuario.

## Scripts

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

### `usb-vm.ps1` (host, PowerShell de administrador)

```powershell
# Prueba de MIIA arrancando el USB Ventoy real en VirtualBox.
# Correr en una PowerShell de ADMINISTRADOR. Escrituras de la VM: van a un disco diferencial
# (modo inmutable) y nunca al USB. Si algo no coincide, se detiene sin crear nada.
param([switch]$Limpiar)
$ErrorActionPreference = 'Stop'
$VB  = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$VM  = 'miia-ventoy'
$Dir = 'C:\Users\martin\VirtualBox VMs\miia-ventoy'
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
& $VB createvm --name $VM --ostype Linux_64 --basefolder 'C:\Users\martin\VirtualBox VMs' --register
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

### `www/ventoy.sh` (dentro de la VM)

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

### `www/diag.sh` (dentro de la VM, solo lectura)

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

`www/miia.tar.gz` se arma con `python deploy/build_bundle.py <tmp>/MIIA` y `tar -czf www/miia.tar.gz MIIA` (en Windows, `tar --force-local`).

### `www/ia.sh` (dentro de la VM, Fase 4)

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

### `www/capture.sh` (dentro de la VM, Fase 5)

Captura una raíz real para los tests. El host sirve `miia5.tar.gz`, el bundle armado con `build_bundle.py` y empaquetado como `MIIA/`. MIIA corre desde `/tmp` y no toca discos. Se usa con las VMs de ISO directa (`f`, `archilinu`, `kalilinux`, `u`).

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
