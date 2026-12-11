# Matriz de compatibilidad verificada

Fuente: manifiestos de paquetes leídos de las ISO de la unidad `D:` (etiqueta `Ventoy`), montadas en solo lectura el **2026-12-07**.
Archivos leídos: `arch/pkglist.x86_64.txt`, `live/filesystem.packages` (Debian live-build) y `casper/*.manifest(.full)` (Ubuntu/Mint).

- `-` = el paquete **no** figura en el manifiesto de la ISO.
- `?` = no verificable sin leer el squashfs: no tomar como compatible.
- `sqlite3`: el módulo va con la stdlib, pero las distros pueden empaquetarlo aparte. Se verifica arrancando cada ISO (`/persistencia` muestra la versión de SQLite). Sin él, MIIA funciona sin memoria persistente (ADR 0009).

## Entornos Linux con manifiesto

| Herramienta / paquete | Arch 2026.08.01 | Clonezilla 3.3.3-15 | GParted 1.8.1-3 | Kali 2026.3 | Mint 22.3 MATE | Ubuntu 26.04 |
|---|---|---|---|---|---|---|
| python3 | 3.14.6 | 3.14.6 | 3.13.9 | 3.14.7 | **3.12.3** | 3.14.3 |
| módulo `sqlite3` de Python / versión de SQLite | sí / 3.53.4 (VM) | ? | ? | sí / 3.53.4 (VM) | ? | ? |
| exFAT (exfatprogs) | 1.4.2 | 1.4.2 | 1.3.2 | 1.4.3 | 1.2.2 | 1.3.2 |
| dmsetup | sí | sí | sí | sí | sí | sí |
| sudo | sí | sí | sí | sí | sí | sí |
| smartmontools | 7.5 | 7.5 | 7.5 | 7.5 | - | - |
| nvme-cli | 2.16 | 2.16 | - | - | - | - |
| lshw | - | sí | sí | - | sí | sí |
| pciutils / usbutils | sí / sí | sí / sí | sí / sí | sí / sí | sí / sí | sí / sí |
| dmidecode | sí | sí | sí | sí | sí | sí |
| lm-sensors | - | sí | - | sí | sí | - |
| iproute2 / ethtool | sí / sí | sí / sí | sí / sí | sí / sí | sí / sí | sí / sí |
| nftables | sí | - | - | sí | sí | sí |
| iptables | sí | sí | - | sí | sí | sí |
| ufw | - | sí | - | - | sí | sí |
| nmap | 7.99 | 7.99 | 7.98 | 7.99 | - | - |
| testdisk | sí | sí | sí | sí | - | - |
| ddrescue | sí | sí | sí | - | - | - |
| partclone | sí | sí | sí | - | - | - |
| parted | sí | sí | sí | sí | sí | sí |
| systemd | 261 | 261 | 260 | 261 | 255 | 259 |
| tcpdump (LLDP/CDP) | sí | sí | - | sí | sí | ? |
| iw (Wi-Fi) | sí | sí | sí | sí | - | ? |
| screen / minicom / picocom | sí / - / - | sí / - / - | sí / - / - | sí / sí / - | - / - / - | ? |
| sleuthkit (`fls`, `mactime`) | - | - | - | sí | - | ? |
| rsync | sí | sí | sí | sí | sí | ? |
| grub (`grub-install`) | 2.14 | sí (grub-pc) | sí (grub-pc) | - | sí (grub-pc) | ? |
| ntfs-3g (`ntfsfix`) | sí | sí | sí | sí | sí | ? |
| e2fsprogs / dosfstools / exfatprogs | sí / sí / sí | sí / sí / sí | sí / sí / sí | sí / sí / sí | sí / sí / sí | ? |
| btrfs-progs / xfsprogs | sí / sí | sí / sí | sí / sí | - / - | sí / sí | ? |
| NetworkManager / dhcpcd / dhclient | - / sí / - | sí / sí / sí | - / - / sí | sí / sí / - | sí / sí / sí | ? |
| dcfldd / dc3dd / ewf-tools | - | dcfldd | - | - | - | ? |

Filas de tcpdump a dcfldd: manifiestos leídos el **2026-12-09** de las copias de las ISO en el disco del host (montadas solo lectura). El manifiesto de Ubuntu 26.04 no estaba en la ruta esperada: queda `?`. La copia forense no usa ninguna de las tres últimas: es Python stdlib.

## Entornos sin manifiesto legible desde Windows

| Imagen | Qué se sabe | Qué falta verificar |
|---|---|---|
| Fedora Workstation Live 44 | Solo `LiveOS/squashfs.img`. Arrancada en VM (2026-12-09): ver "Pruebas de ejecución real". | exFAT por herramienta (`exfatprogs`) y la persistencia vía Ventoy. |
| Rocky 10.2 **boot** | Es instalador de red (`images/install.img`), no un escritorio live. | Solo tendría utilidad en el modo rescue de Anaconda; queda fuera del MVP. |
| Rocky 10.3 Workstation **live** | En la VM, kernel panic a los 2,7 s (`Attempted to kill init`, código 127), 2026-12-10. Rocky 10, como RHEL 10, exige un procesador **x86-64-v3** (AVX2) y la VM no expone AVX. | Probar en hardware real. **No arranca en PC anteriores a ~2013.** Para esas, Rocky 9 (x86-64-v2). |
| Tails 7.11 (`.img`) | Windows no puede montar `.img` crudas. | Todo. Además tiene restricciones propias (Tor, amnesia, sin root por defecto). |
| TrixiePup64 (Puppy) 2606-261203 | Corre como **root**. Python 3.13.5, bash y curl. El `ip` es el de **BusyBox** (sin `-j` ni `-br`), no trae `ss`, `sfdisk`, `smartctl`, `nmap`, `tcpdump`, PhotoRec ni Sleuth Kit, y no tiene la configuración regional `C.UTF-8`. En la VM, el escritorio (labwc) se cierra y deja una consola de root. Ver "Pruebas de ejecución real" (2026-12-10). | Vía Ventoy y en hardware real. |
| Hiren's BootCD PE x64 | WinPE de Windows 11 22H2 (10.0.22621.2428), arrancado directo en VM el 2026-12-10. **Trae PowerShell 5.1** (Desktop, 64 bits; corrige lo anotado antes), cmd, wmic, reg, chkdsk, bcdboot, bcdedit, robocopy, diskpart, sfc, dism, manage-bde, netsh y wpeutil. **No trae** Python, curl, tar, certutil, `where` ni 7z. La red anda por DHCP. La ISO queda en `Y:` (UDF). Con 4 GB de RAM quedan libres unos 1,4 GB. | Python embebible (paso 2 del plan del roadmap) y la inyección M4. |
| Windows 11 25H2 | Instalador. | Fuera del alcance de MIIA. |

## Pruebas de ejecución real

| Fecha | Entorno | Resultado |
|---|---|---|
| 2026-12-07 | archlinux-2026.08.01 live en VirtualBox 7.2.8 (BIOS, 2 vCPU, 4 GB, arrancada directo desde la ISO, **no** vía Ventoy), root | 112/112 tests unitarios OK en Linux. Detección: `archiso`, live, sin persistencia, pacman, Python 3.14.6. Herramientas: 11 `ok`; `hardware.sensors` → `unsupported` (la VM no expone sensores, comportamiento esperado). `storage.smart_health`: el disco virtual no expone SMART (`smart_support.available: false`, exit 4 de smartctl). Informe JSON/MD generado con MAC y serie redactados. |

| 2026-12-07 | kali-linux-2026.3-live-amd64 en VirtualBox 7.2.8 (BIOS, 3 vCPU, 4 GB, directo desde la ISO, **no** vía Ventoy), usuario `kali` (uid 1000) | 112/112 tests unitarios OK. Detección: `debian_live`, Kali 2026.3, live, sin persistencia, apt, Python 3.14.7, `sudo -n` disponible. Herramientas: 11 `ok`; `hardware.sensors` → `unsupported` (lm-sensors instalado, pero la VM no expone sensores). **Elevación verificada:** `security.firewall_status` y `storage.smart_health` pidieron autorización y recién después corrieron con `sudo -n --` (`elevated: true` en el informe). Sin bugs nuevos. |

| 2026-12-08 | Fase 3, memoria compartida entre ISO. VirtualBox 7.2.8, cada ISO arrancada directo (**no** vía Ventoy), con un disco virtual de 2 GiB particionado como la unidad (MBR, partición 1 exFAT) y conectado por el **controlador USB** de la VM | **Arch 2026.08.01** (root): `import sqlite3` OK, SQLite 3.53.4. Guardó la experiencia #1, se cargó una solución, `/memoria funciono` la pasó a verificada y su conocimiento a validado. **Kali 2026.3** (`kali`, `sudo -n`): SQLite 3.53.4, 152/152 tests. Ofreció la experiencia #1 de Arch y el conocimiento validado como referencia; guardó la #2 y la confirmó. **Fedora 44 Workstation live** (`liveuser`): Python 3.14.3, SQLite 3.51.2, 152/152 tests. Adaptador `generic`, persistencia `null` (no hay adaptador para Fedora). `sudo` pide contraseña, así que `storage.smart_health` terminó en `insufficient_privilege` sin forzar nada. Recuperó #1 y #2 de las otras distros y guardó #3. `PRAGMA integrity_check` = `ok` después de cada sesión, y todas cerraron limpio. |

Hallazgos de la prueba de memoria: (1) en Fedora, sin `sudo -n`, la unidad se monta con `udisksctl`, que solo lo permite sin contraseña si el disco es **removible**: en una VM hay que conectarlo al controlador USB, no al SATA. Fedora además automonta la partición, así que hay que reusar ese punto de montaje. (2) **Ubuntu 26.04 desktop live no arrancó en la VM** (8 GB, 2 vCPU, VMSVGA): se quedó en la pantalla de arranque con errores de `vmwgfx` y bloqueos de CPU (`soft lockup`, `rcu_preempt ... starved`) en `snap-update-ns`. Es un problema de la virtualización en este host, no de MIIA, y deja Ubuntu sin probar. (3) **Desenchufar la unidad a mitad de sesión** (Arch, desconexión en caliente del controlador USB): los datos quedaron bien. Al reconectar, `integrity_check` = `ok`, la experiencia guardada antes del corte seguía ahí y la sesión cortada quedó `interrupted` al abrir la siguiente. Hubo dos bugs, ya corregidos: una lectura de memoria con `database disk image is malformed` y la escritura de la auditoría con `EIO` tiraban abajo MIIA. Ahora las dos pasan a modo degradado con un solo aviso y la sesión sigue. (4) Un exFAT en el disco entero, sin tabla de particiones, no lo monta udisks; la unidad real de Ventoy (MBR + partición 1 exFAT) sí.

Hallazgos de la prueba en Arch, ya corregidos: (1) la detección marcaba `/tmp` como montaje de Ventoy; ahora exige que el dispositivo sea `/dev/mapper/VentoyPart` o el de `LABEL=Ventoy`. (2) La GPU virtual `0x15ad` aparecía sin nombre. (3) La TUI mostraba el encabezado de smartctl en lugar del resultado; ahora los manifiestos declaran `output.summary`.

| 2026-12-08 | **USB real vía Ventoy 1.1.17** (BIOS) en VirtualBox 7.2.8: VM `miia-ventoy` con el disco físico como VMDK crudo en modo **inmutable** (lo que se escribe va a un disco diferencial y el USB no se modifica). Arch 2026.08.01, root | El arranque desde el menú de Ventoy (modo normal) funcionó; Arch copia la imagen a RAM. La partición de datos no se monta sola y queda tomada por device-mapper como **`/dev/mapper/sda1`** (no `VentoyPart`), así que `mount /dev/sda1` falla con "Can't open blockdev" y `mount /dev/mapper/sda1` funciona. `--detect`: `archiso`, `ventoy: true`, `ventoy_mount` correcto, con evidencia `/dev/mapper/ventoy`. 12/12 herramientas disponibles. La TUI creó la base en `MIIA/data/db` y la memoria persistente quedó disponible. Python 3.14.6, SQLite 3.53.4. |

| 2026-12-08 | **USB real vía Ventoy 1.1.17**, mismo método (VM `miia-ventoy`, disco inmutable). Kali 2026.3 live (amd64), usuario `kali`, `sudo -n` | Llegó al escritorio, que muestra un ícono "Ventoy" pero no monta la partición. Device-mapper toma la partición con dos mapeos, `ventoy` (la ISO, `dm-0`) y `sda1` (la partición entera, `dm-1`), pero udev **no crea** los enlaces de `/dev/mapper`. `mount /dev/sda1` falla ("Can't open blockdev") y hay que montar `/dev/dm-1`, que solo aparece con `sudo blkid` (como usuario no se ve). Con `sudo mount` sin `uid=`/`gid=`, el exFAT queda de root: MIIA no pudo escribir, avisó y pasó a memoria temporal en RAM, que es lo correcto. Montando con `uid=$(id -u),gid=$(id -g)`, la memoria persistente quedó disponible y la base se creó como `kali`. **Bug de MIIA, corregido:** `--detect` daba `ventoy: false`, porque buscaba `/dev/mapper/ventoy` y comparaba el dispositivo por nombre. Ahora lee los mapeos de `/sys/class/block/dm-*/dm/name` y acepta un dm que cubra la partición `LABEL=Ventoy` entera, con evidencia "device-mapper 'ventoy' (dm-0) sin enlace". Python 3.14.7, SQLite 3.53.4. |

| 2026-12-08/09 | **IA local (Fase 4) desde el USB real vía Ventoy 1.1.17**, VM `miia-ventoy` (inmutable), 7 GB, 4 vCPU, CPU AMD Ryzen 5 5600GT del host. Todo se ejecuta y se lee desde la unidad: `llama-server` b12977 (21 archivos en `MIIA/bin/linux-x86_64`), Qwen3-4B Q4_K_M y Qwen2.5-1.5B Q4_K_M en `MIIA/models` | **Arch 2026.08.01** (root): glibc 2.44; libgomp, OpenSSL 3, libstdc++ (con `GLIBCXX_3.4.30`) y libgcc_s presentes; `ldd` resuelve todo y `llama-server --version` = build 12977. Con 4 GB quedaron 2469 MB disponibles (Arch copia la imagen a RAM) y el perfil Lite pide 2500: la IA no arrancó, MIIA lo explicó y siguió con reglas. Con 7 GB: perfil Medium, Qwen3-4B. `--eval-intents llm` **31/32**, reglas 29/32. El único error: "formateá el disco /dev/sdb" → `storage.disk_usage`, de solo lectura. Verificación, carga y 32 pedidos: 852 s. En la TUI, `/ia iniciar` y un pedido real con `device=/dev/sda` del modelo; el paso R1 pidió confirmación igual. Al salir no quedó ningún `llama-server` ni carpeta temporal. **Kali 2026.3** (`kali`, `sudo -n`): glibc 2.43, las mismas bibliotecas, **31/32** (el mismo error), 836 s. En la TUI el primer pedido pasó de 120 s y MIIA cayó a reglas con aviso. Traía como referencia la experiencia que Arch había guardado en la misma sesión de la VM, así que la memoria compartida funcionó. **Corregido:** `/ia iniciar` y `--eval-intents llm` ahora hacen un pedido de calentamiento de hasta 600 s, para que llama-server guarde en caché las instrucciones de sistema. Sin probar todavía en la VM. |

| 2026-12-09 | Fase 5. **Fedora 44 Workstation Live** en VirtualBox 7.2.8 (VM `f`, directo desde la ISO, 4 GB), `liveuser` | cmdline `root=live:CDLABEL=Fedora-WS-Live-44 rd.live.image rd.live.check`. La raíz es un `overlay` con `upperdir=/run/overlayfs` (en RAM) y la ISO está en `/run/initramfs/live`. Python 3.14.3, SQLite 3.51.2. `sudo -n`: no (pide contraseña). Trae udisksctl, smartctl, nvme, lspci/lsusb, dmidecode, ip/ethtool, nft, iptables, firewall-cmd, ss y journalctl. **No** trae lshw, sensors, ufw ni nmap. Antes caía en `generic` con persistencia `null`. Ahora usa el adaptador **`dracut_live`**: live y persistencia `false`, con evidencia. Fixture real `fedora_vbox_real`. |

| 2026-12-09 | Fase 4. **Calentamiento** en Kali vía Ventoy (USB real, VM `miia-ventoy`, 7 GB, Qwen3-4B) | Se repitió el caso que antes se cortaba a los 120 s: el mismo pedido con una experiencia previa como referencia. `/ia iniciar` verificó el hash, cargó el modelo y lo preparó. La sesión completa con IA duró 4 min 15 s y no hubo cortes ni avisos de respuesta inválida. Pidió la confirmación R1 igual. Al salir no quedó ningún `llama-server` corriendo. El registro no indica si cada intención salió del modelo o de las reglas. |

Kali vía Ventoy (2026-12-09): el ícono **Ventoy** del escritorio (Thunar/udisks) **no monta** la unidad y muestra `Failed to mount "Ventoy" ... /dev/sda1: Can't open blockdev`. La razón es que Ventoy deja `/dev/sda1` tomada por un dm (`/dev/dm-1`). Hay que montar el dispositivo mapeado: `sudo mount -o uid=$(id -u),gid=$(id -g) $(sudo blkid -t LABEL=Ventoy -o device | head -1) /mnt/ventoy`. Con ese montaje, MIIA y `/ia iniciar` funcionan.

| 2026-12-09 | **Comando `miia` vía Ventoy LiveInjection** (USB real, VM `miia-ventoy`) | Probado en Arch (root) y Kali (`kali`, montó `/dev/dm-1` con sudo). Escribiendo `miia` en una terminal, la unidad se monta y MIIA arranca. Los archivos inyectados quedan con dueño root (755/644). Fedora y Mint: declarados en `ventoy.json`, sin probar. Ver `docs/ventoy-integration.md`. |

| 2026-12-09 | **Herramientas nuevas en Kali vía Ventoy** (USB real, VM `miia-ventoy`, discos de prueba en RAM con `scsi_debug`) | 215/215 tests en Linux. 25/26 herramientas disponibles (falta `grub-install`). Probadas con resultado correcto: latencia, consola serie (sin adaptador), switch (sin avisos: NAT de VirtualBox), escaneo de 10.0.2.0/24 (rechaza 8.8.8.0/24), revisión de Linux y de Windows sobre árboles armados para la prueba, hash (coincide con `sha256sum`), copia forense (imagen idéntica, verificada, no sobreescribe, rechaza mismo disco y RAM), PhotoRec (recuperó un PNG borrado, más falsos positivos), respaldo (excluye `.ssh` y claves). Sin placa Wi-Fi ni batería en la VM. |
| 2026-12-09 | **Reparación de GRUB en Arch vía Ventoy** (disco de prueba en RAM) | BIOS: GRUB queda en el sector 0 y en `boot/grub/i386-pc`. UEFI: crea `EFI/BOOT/BOOTX64.EFI` y se niega a reemplazarlo la segunda vez. Rechaza una partición como disco. 215/215 tests en Arch. En Arch falta Sleuth Kit (línea de tiempo no disponible). Sin probar arrancando un equipo real reparado. |
| 2026-12-10 | **Equipo real (sin VM), Arch vía Ventoy**, root, IA con Qwen3-8B (perfil Advanced) en CPU | IA: verificación del modelo 180 s, carga 3 s, preparación 62 s (total 245 s). **Funcionó:** montar en el momento (`storage.mount` en solo lectura de una partición EFI vfat de un NVMe, que después apareció en la lista); prueba de superficie rápida de la unidad USB (32 tramos de 128 MB, 2 min 42 s, unos 26 MB/s, 0 bloques ilegibles); diagnóstico Wi-Fi en un equipo sin placa Wi-Fi (iwd activo). **Fallaron, corregidos sin probar todavía:** (1) con la IA, «revisá windows» llegó con `root=/mnt/windows` (el ejemplo de la descripción, inexistente), «hacé un respaldo» con un origen inventado y «sectores defectuosos» con `/dev/sda` (la unidad de MIIA) sin preguntar; (2) «descargar al USB» falló porque pacman 7 baja con el usuario `alpm` y no podía entrar a la carpeta temporal (700), y la carpeta destino era la copia en RAM; (3) el diagnóstico Wi-Fi mostró como error de firmware una línea de systemd (`SysFail`); (4) la lista de particiones no decía cuál era la EFI y cuál la de Windows. |

Notas de la prueba de IA:

- **La VM no muestra AVX** (VirtualBox en este host con Windows 11), así que ggml usa un backend de CPU sin AVX y los tiempos son peores que en hardware real. Rondan los 25 s por pedido, pero no se midió por separado la verificación de hashes.
- **El registro de VirtualBox muestra atraso de reloj** con los 4 vCPU al máximo.
- **No probado:** el perfil Lite con un modelo cargado y Advanced (Qwen3-8B, todavía no descargado; pide 10 GB disponibles). Tampoco los tiempos en hardware real.

Notas de esta prueba: en una VM nueva de VirtualBox 7, el NAT no deja llegar al `localhost` del host (`--nat-localhostreachable1 on` hace falta para el método de `usage.md`). Al escribir con `keyboardputstring` en una VM con ventana se puede perder el primer carácter: conviene empezar con un espacio.

| 2026-12-10 | **Las 36 herramientas en 8 ISO arrancadas directo en VirtualBox** (no vía Ventoy), con discos de prueba en RAM (`scsi_debug`), un disco de destino aparte (loop) y casos armados a propósito: una partición tomada por device-mapper y montada, un ext4 con el journal pendiente, un Windows hibernado y otro no, y un Linux con `os-release` como enlace absoluto y `/boot` en otra partición. ISO: Kali 2026.3 (`sudo -n`), Arch 2026.12.01 (root), Fedora 45 (`liveuser` sin `sudo -n`), Mint 22.3 Cinnamon y Ubuntu 26.10 (`sudo -n`), TrixiePup64 261203 y GParted 1.8.1 (root), Clonezilla 3.3.3 (`user`, `sudo -n`) | Tests unitarios OK en todas. En las 8, los casos de falso positivo dieron lo esperado: revisar y reparar se niegan con la partición tomada, el journal pendiente da NO CONCLUYENTE, Windows hibernado sí y no, el Linux del disco y no el del live, y `/boot` en otra partición. La copia forense coincide con el disco (sha256) y se niega a copiar al mismo disco. El chequeo general no dio falsos positivos en ninguna. Faltan según la ISO: Sleuth Kit (todas menos Kali), nmap, PhotoRec y smartctl (Ubuntu, Mint, Fedora, Puppy), `grub-install` (Kali, Fedora, Puppy) y tcpdump (Puppy, GParted). Corregido a partir de esta prueba: ver la bitácora del 2026-12-10. |

| 2026-12-10 | **Ubuntu 26.10 vía Ventoy 1.1.17** (USB real, VM con el disco inmutable), usuario `ubuntu`, `sudo -n` | La inyección por `ventoy.json` anduvo: `/usr/local/bin/miia` y el ícono, con dueño `ubuntu` (LiveInjection elige al único usuario de `/home`). `miia` montó `/dev/dm-1` con sudo y arrancó MIIA: firma verificada, base de datos conectada, 32/36 herramientas. Entra por el adaptador **genérico** (live y persistencia `?`). Ubuntu 26.10 trae **OpenSSL 4.0.3** (`libssl.so.4`, `libcrypto.so.4`) y `llama-server` b12977 pide `libssl.so.3` y `libcrypto.so.3`. **Resuelto el mismo día (ADR 0022):** con el OpenSSL 3 de respaldo de la unidad, Qwen3 4B arrancó y respondió (verificación 98 s, carga 93 s, respuesta corta en 6 s). Antes de arrancar, Ventoy validó el `ventoy.json` nuevo (F5): 17 entradas reconocidas (ADR 0021). |

Notas de la prueba en 8 ISO (2026-12-10):

- **Fedora 45:** `gnome-shell` se cae en VirtualBox (pantalla negra, core dump); se usó la consola de texto (Ctrl+Alt+F3, `liveuser` sin contraseña). `sudo` pide contraseña: MIIA corre las de solo lectura y para las que piden root usa `sudo -v` en la terminal. Falta comprobar si `sudo` acepta la contraseña vacía de `liveuser`.
- **Ubuntu 26.10:** arranca en la misma VM en la que la 26.04 no arrancaba. Trae el **coreutils en Rust** (uutils, `/usr/lib/cargo/bin/coreutils`): ninguna herramienta dio error. No trae `curl` (MIIA no lo usa).
- **GParted 1.8.1:** su menú de arranque ya trae **Memtest86+**. No trae `curl`.
- **Clonezilla 3.3.3:** al elegir la consola (`Enter_shell`) no levanta la red; hace falta `sudo dhclient`. `zfs-load-module` falla (normal en el live).
- **Puppy:** ver la fila de la tabla anterior (BusyBox, sin `ss`, sin `C.UTF-8`).

**Sigue sin probarse:** hardware real (SMART, sensores); Fedora, Mint y Clonezilla **vía Ventoy**; la IA con el OpenSSL de respaldo fuera de Ubuntu 26.10; la inyección por comodín y por carpeta (`deploy/ventoy_config.py`) con el USB real; Python en Windows PE; y la escritura real en la unidad (la prueba vía Ventoy usó un disco inmutable).

## Consecuencias de diseño

1. **Python mínimo: 3.12** (Mint 22.3 es la versión más vieja verificada). Usar solo la stdlib y nada que exija 3.13 o posterior.
2. Python está en las 6 ISO verificadas, incluidas Clonezilla y GParted, así que el núcleo puede correr en todas ellas sin modo degradado.
3. smartmontools, nmap, testdisk y ddrescue **no** están en Ubuntu ni en Mint. Cada herramienta debe declarar dependencias y MIIA debe informar cuando faltan, nunca simular el resultado.
4. La lista de herramientas de cada entorno se obtiene **sondeando el `PATH` en tiempo de ejecución**. Esta tabla sirve para planificar, no reemplaza la detección.
