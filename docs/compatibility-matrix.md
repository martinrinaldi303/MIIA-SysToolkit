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

## Entornos sin manifiesto legible desde Windows

| Imagen | Qué se sabe | Qué falta verificar |
|---|---|---|
| Fedora Workstation Live 44 | Solo `LiveOS/squashfs.img`. | python3, exFAT y herramientas: hay que arrancarla o leer el squashfs. |
| Rocky 10.2 **boot** | Es instalador de red (`images/install.img`), no un escritorio live. | Solo tendría utilidad en el modo rescue de Anaconda; queda fuera del MVP. |
| Tails 7.11 (`.img`) | Windows no puede montar `.img` crudas. | Todo. Además tiene restricciones propias (Tor, amnesia, sin root por defecto). |
| TrixiePup64 (Puppy) | Varios `.SFS` en la raíz; normalmente corre como **root**. | python3 y herramientas. |
| Hiren's BootCD PE x64 | WinPE (`sources/boot.wim`). | No es Linux. Faltan PowerShell y Python. |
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

Notas de esta prueba: en una VM nueva de VirtualBox 7, el NAT no deja llegar al `localhost` del host (`--nat-localhostreachable1 on` hace falta para el método de `usage.md`). Al escribir con `keyboardputstring` en una VM con ventana se puede perder el primer carácter: conviene empezar con un espacio.

**Sigue sin probarse:** hardware real (SMART, sensores), Kali, Fedora, Ubuntu y Clonezilla **vía Ventoy**, y la escritura real en la unidad (la prueba vía Ventoy usó un disco inmutable).

## Consecuencias de diseño

1. **Python mínimo: 3.12** (Mint 22.3 es la versión más vieja verificada). Usar solo la stdlib y nada que exija 3.13 o posterior.
2. Python está en las 6 ISO verificadas, incluidas Clonezilla y GParted, así que el núcleo puede correr en todas ellas sin modo degradado.
3. smartmontools, nmap, testdisk y ddrescue **no** están en Ubuntu ni en Mint. Cada herramienta debe declarar dependencias y MIIA debe informar cuando faltan, nunca simular el resultado.
4. La lista de herramientas de cada entorno se obtiene **sondeando el `PATH` en tiempo de ejecución**. Esta tabla sirve para planificar, no reemplaza la detección.
