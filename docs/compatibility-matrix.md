# Matriz de compatibilidad verificada

Fuente: manifiestos de paquetes leídos de las ISO de la unidad `D:` (etiqueta `Ventoy`), montadas en solo lectura el **2026-12-07**.
Archivos leídos: `arch/pkglist.x86_64.txt`, `live/filesystem.packages` (Debian live-build) y `casper/*.manifest(.full)` (Ubuntu/Mint).

- `-` = el paquete **no** figura en el manifiesto de la ISO.
- `?` = no verificable sin leer el squashfs: no tomar como compatible.

## Entornos Linux con manifiesto

| Herramienta / paquete | Arch 2026.08.01 | Clonezilla 3.3.3-15 | GParted 1.8.1-3 | Kali 2026.3 | Mint 22.3 MATE | Ubuntu 26.04 |
|---|---|---|---|---|---|---|
| python3 | 3.14.6 | 3.14.6 | 3.13.9 | 3.14.7 | **3.12.3** | 3.14.3 |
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

## Consecuencias de diseño

1. **Python mínimo: 3.12** (Mint 22.3 es la versión más vieja verificada). Usar solo la stdlib y nada que exija 3.13 o posterior.
2. Python está en las 6 ISO verificadas, incluidas Clonezilla y GParted, así que el núcleo puede correr en todas ellas sin modo degradado.
3. smartmontools, nmap, testdisk y ddrescue **no** están en Ubuntu ni en Mint. Cada herramienta debe declarar dependencias y MIIA debe informar cuando faltan, nunca simular el resultado.
4. La lista de herramientas de cada entorno se obtiene **sondeando el `PATH` en tiempo de ejecución**. Esta tabla sirve para planificar, no reemplaza la detección.
