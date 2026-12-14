[English](vm-testing.md) · **Español**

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
- Teclas especiales con `keyboardputscancode`: Enter `1c 9c`, Esc `01 81`, espacio `39 b9`, flecha abajo `e0 50 e0 d0`, flecha arriba `e0 48 e0 c8`, Fin `e0 4f e0 cf`, F5 `3f bf`, Ctrl+C `1d 2e ae 9d`, Ctrl+Alt+T (abrir terminal en Kali) `1d 38 14 94 b8 9d`, Ctrl+Alt+F3 (consola de texto) `1d 38 3d bd b8 9d`, Win+R (Windows PE) `e0 5b 13 93 e0 db`.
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
2. Crea `%USERPROFILE%\VirtualBox VMs\miia-ventoy\usb-raw.vmdk` apuntando a `\\.\PhysicalDrive1`.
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

El 2026-12-10 arrancó desde un `VBoxManage` sin elevar, con `VBoxSVC` sin elevar, y abrió el disco crudo (`\\.\PhysicalDrive1`) sin error. No se sabe qué cambió. Si vuelve a cerrarse enseguida, usar el procedimiento de arriba. El 2026-12-11, después de actualizar Ventoy, sin elevar dio `VERR_ACCESS_DENIED` sobre `usb-raw.vmdk`, y con el procedimiento de arriba arrancó.

**No usar `controlvm reset` en esta VM.** El 2026-12-10, al reiniciarla, el proceso de VirtualBox se cayó (violación de acceso en `VBoxVMM.DLL`, mientras la BIOS virtual leía el disco). Quedó en *aborted* sin daño y volvió a arrancar. Para reiniciarla: `poweroff` y después `startvm`.

Si la VM desaparece de la lista pero sus archivos siguen, se registra de nuevo con `VBoxManage registervm "$env:USERPROFILE\VirtualBox VMs\miia-ventoy\miia-ventoy.vbox"`.

### En el menú de Ventoy (1.1.17, BIOS)

Orden de la lista: archlinux, clonezilla, Fedora, gparted, HBCD, kali, linuxmint, Rocky, tails, TrixiePup (y más abajo ubuntu y Win11). Se baja con la flecha, Enter, y después "Boot in normal mode" + Enter. Para Kali hay un Enter más en su menú ("Live system (amd64)").

- **Arch**: copia la imagen a RAM (unos 40 s) y queda en `root@archiso ~ #`.
- **Kali**: llega al escritorio XFCE, con un ícono "Ventoy" que no monta nada. Se abre una terminal con Ctrl+Alt+T.
- **Mint 22.3**: llega al escritorio Cinnamon en unos 2 minutos. Terminal con Ctrl+Alt+T. El ícono "MIIA SysToolkit" está en el menú (tecla Super y escribir `miia`).
- **Clonezilla**: idioma, teclado y `Enter_shell`. Sin `miia`, porque `ventoy.json` no lo incluye. La partición es `/dev/dm-1`: `sudo mount -o uid=$(id -u),gid=$(id -g) /dev/dm-1 /mnt/v`. La red se levanta con `sudo dhclient <placa>`.
- **GParted**: "Don't touch keymap", idioma 33 y modo 2 (consola de root). La red ya está.
- **Fedora 45**: con Ventoy 1.1.17 **no arrancaba**: quedaba en la pantalla de carga, con Esc se veía dracut esperando `/dev/ventoy`, y a los 4-5 minutos caía en emergencia. Con Ventoy 1.1.19 (USB actualizado el 2026-12-11) llega a GNOME en unos 2 minutos. Esc o Tab+Enter cierran la bienvenida; la terminal se abre con la tecla Super y escribiendo `terminal`. `liveuser` no puede montar con `udisksctl --no-user-interaction`.
- **Probar un cambio en la partición de Ventoy sin escribir el USB** (por ejemplo, otro `miia_injection.tar.gz`): se arranca Arch (root), se monta el dm `VentoyPart`, se copia el archivo y se reinicia **desde adentro** con `reboot`. El disco diferencial del modo inmutable sobrevive a un reinicio del sistema invitado, pero no a apagar la VM. El 2026-12-11, `reboot` y `systemctl reboot` desde el invitado no hicieron caer VirtualBox, a diferencia de `controlvm reset`.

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

### Verificar `ventoy.json` con el propio Ventoy

En el menú: F5 (*Tools*) → *Check plugin json configuration (ventoy.json)* → *Check injection plugin configuration*. Lista cada entrada: `[OK]` si la imagen o la carpeta existe, y `[*]` si es un comodín. Con espacio se pasa de página y con Enter se sale. Así se verificó el ADR 0021 el 2026-12-10.

### Pendiente

Fedora 45 vía Ventoy: con Ventoy 1.1.17 no arranca (ver la sección 5). También falta el hardware real (SMART, sensores, NVMe) y una prueba que escriba de verdad en la unidad (sin el modo inmutable), con aprobación del usuario.

## 4. Las herramientas en varias ISO (2026-12-10)

Prueba de las 36 herramientas, cada ISO arrancada directo desde la lectora virtual, sin el USB. En el host:

1. Desde la raíz del repo, `python -I <carpeta de prueba>/mkrepo.py <carpeta de prueba>/www/miia-repo.tar.gz` empaqueta el repo, incluidos los cambios sin commitear.
2. `server.py` lo sirve, junto con `www/herramientas.sh`.

En la VM: `curl -fsS http://10.0.2.2:8765/herramientas.sh | bash -s <nombre>`. Ubuntu 26.10 y GParted no traen `curl`. En ese caso:

```sh
python3 -c "import urllib.request as u; print(u.urlopen('http://10.0.2.2:8765/herramientas.sh').read().decode())" | bash -s <nombre>
```

El script corre las herramientas como MIIA: `bash run.sh -- args`, con el entorno limpio y `sudo -n` si hay. Si `sudo` pide contraseña, corre como el usuario. Arma estos casos en la RAM de la VM:

- un disco `scsi_debug` con cuatro particiones: un Linux falso con `os-release` como enlace absoluto y `/boot` en otra partición, un FAT, una partición tomada por device-mapper y montada, y un ext4 con el journal pendiente;
- un disco loop como destino aparte;
- dos Windows falsos, uno hibernado y otro no;
- una placa `dummy` para la IP fija.

Cada caso lleva una línea `ESPERADO:` al lado. El resultado sube como `results/herr-<nombre>.log`.

Por ISO:

- **Fedora 45:** en el menú de arranque, Esc saltea la verificación del medio. GNOME se cae en VirtualBox: pasar a la consola de texto con Ctrl+Alt+F3 y entrar como `liveuser`, sin contraseña. `sudo` pide contraseña.
- **Ubuntu 26.10:** Ctrl+Alt+F3, usuario `ubuntu` sin contraseña, `sudo -n` anda.
- **Mint:** terminal con Ctrl+Alt+T.
- **Puppy:** en la VM el escritorio se cierra y queda una consola de root.
- **Clonezilla:** elegir la consola (`Enter_shell`). No levanta la red sola: `sudo dhclient`.
- **Rocky 10.3:** no arranca en esta VM (exige x86-64-v3 y la VM no tiene AVX).
- **Hiren's (Windows PE):** pide 4 GB de RAM. Se abre `cmd` con Win+R. No trae `curl` ni `where`:
  - para ver si existe un programa: `for %c in (python.exe curl.exe) do @echo %c = [%~$PATH:c]`;
  - para subir un archivo, PowerShell con `Invoke-WebRequest -Method Put`.

## 5. Programas portables y herramientas nuevas vía Ventoy (2026-12-10)

Prueba de los 18 programas portables (ADR 0023) y las 14 herramientas nuevas, con el USB real en `miia-ventoy` (modo inmutable). El runtime y los programas llegan por HTTP, así que no hace falta escribir en `D:`. En el host:

1. Armar la carpeta de programas: `python deploy/stage_portable.py --files <carpeta con los .deb y los archivos de GitHub> --dest <carpeta vacía>`. Las descargas se verifican con `deploy/resolve_portable.py` (ver el ADR 0023).
2. Empaquetarla como `www/portable.tar.gz`, con `portable/linux-x86_64/` en la raíz del tar, y el repo como `www/miia-repo.tar.gz` (`mkrepo.py`).
3. `server.py` sirve `portable.sh`, `portable_run.py` y los dos tar.

En la VM (también en las distros sin `curl`):

```sh
python3 -c "import urllib.request as u; print(u.urlopen('http://10.0.2.2:8765/portable.sh').read().decode())" | bash -s <nombre>
```

`portable.sh` arma en RAM un disco `scsi_debug` (ext4, FAT y ext4 con archivos), un destino loop, reglas YARA (una con `:` en el nombre), un firmware falso, un volcado con el banner de Linux y, si la distro trae GDB, un core de `sleep`. Después corre `portable_run.py`, que hace dos cosas:

- **A.** Copia y verifica los 18 programas aunque la distro los tenga, y arranca cada uno.
- **B.** Corre las herramientas por el camino de MIIA: `RuntimeGuard` copia solo los programas que faltan, y el ejecutor eleva con `sudo -n`.

También imprime el id anónimo del equipo, para comparar entre distros. Las líneas `ESPERADO:` marcan las negativas que tienen que salir. El log llega como `results/port-<nombre>.log`, con un resumen de marcas al final.

El aviso `mount: /mnt/tl: wrong fs type` de Clonezilla y GParted es del armado de la prueba, no de MIIA: la línea de tiempo corre igual, pero con una sola entrada (`lost+found`), porque no se pudieron copiar los archivos de prueba.

## 6. Una unidad hecha con el instalador (2026-12-12)

Comprueba que un pendrive recién instalado arranque en BIOS y en UEFI, sin escribirle nada.

1. Identificar el pendrive por **modelo, serie y tamaño**, nunca por la letra ni el número: con dos conectados, las letras se cruzan.
2. Con permisos de administrador, crear una VM nueva (no `miia-ventoy`) con el disco como VMDK crudo en modo inmutable, igual que en la sección 3. Antes hay que esperar unos segundos a que se cierre el `VBoxSVC` sin permisos, o la VM no arranca.
3. Arrancar con `--firmware bios`; después, apagarla y repetir con `--firmware efi64`. Ventoy muestra el modo abajo a la izquierda.
4. Al terminar: apagar, desconectar el disco (`--medium none`), `unregistervm --delete` y borrar a mano el descriptor. El diferencial queda en `Snapshots`: borrar también la carpeta de la VM.

Sin `--nat-localhostreachable1 on`, la VM no llega al servidor del host. Un script corto se puede mandar con `keyboardputstring`, en base64 y en renglones de 180 caracteres, comparando el SHA-256 al final.

### El asistente en Linux, con un disco virtual vacío (2026-12-12)

No necesita administrador ni discos reales.

1. VM nueva con la ISO de un escritorio (Mint, Fedora), `--usb-xhci on`, `--mouse usbtablet` y `--nat-localhostreachable1 on`.
2. Un VDI vacío de 8 GB en un controlador USB: `storagectl <vm> --name USB --add usb --controller USB` y `storageattach --storagectl USB`. La distro lo ve como un disco USB (`TRAN usb`).
3. Servir el zip del paquete con `python -I -m http.server --bind 127.0.0.1`, bajarlo en la VM, descomprimirlo y abrir `instalar.sh` con doble clic.
4. Al terminar, montar la unidad en solo lectura y comparar los archivos con los del paquete.

Ventoy tarda unos minutos: el USB emulado es lento y escribe de a 512 bytes. Para arrancar desde la unidad creada, pasar el VDI al controlador SATA, porque el BIOS de VirtualBox no arranca desde USB.

Las ventanas de Windows se recorren sin escribir nada con `python\pythonw.exe -I -B instalar.py --ventanas --simular`.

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

### `www/herramientas.sh` (dentro de la VM)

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

### `usb-vm.ps1` (host, PowerShell de administrador)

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

### `www/portable.sh` (dentro de la VM, programas portables)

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

### `www/portable_run.py` (dentro de la VM, lo baja `portable.sh`)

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

### `www/captura.sh` (dentro de la VM, vía Ventoy, 2026-12-11)

Captura una raíz real para los tests de adaptadores en una ISO arrancada vía Ventoy (la versión vieja, `capture.sh`, era para las VMs de ISO directa y usaba `curl`). Baja y sube con `python3`, así que sirve en Ubuntu 26.10 y GParted, que no traen `curl`. Usa el paquete del repo (`mkrepo.py`). Sube `results/cap-<nombre>.log` y `results/fx-<nombre>.tar.gz`, que se descomprime en `tests/fixtures/roots/`.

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
