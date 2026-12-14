[English](README.md) · **Español**

# Fixtures de raíz del sistema

## Reales

- `archiso_vbox_real/`: capturada con `--capture-fixture` en archlinux-2026.08.01 live en VirtualBox 7.2.8
  (2026-12-07), arrancada directo desde la ISO (no vía Ventoy). `proc/mounts` se agregó a mano con las
  dos líneas relevantes de esa sesión (MIIA corriendo desde /tmp).
- `kali_vbox_real/`: capturada en kali-linux-2026.3-live-amd64 en VirtualBox 7.2.8 (2026-12-07), usuario
  `kali` (uid 1000), arrancada directo desde la ISO. `proc/mounts` agregado a mano igual que arriba.

- `fedora_vbox_real/`: capturada en Fedora 44 Workstation Live en VirtualBox 7.2.8 (2026-12-09), usuario
  `liveuser` (uid 1000), arrancada directo desde la ISO. Es la primera con `proc/mounts` capturado
  por `--capture-fixture` (antes se agregaba a mano).
- `ubuntu2610_ventoy_real/` (2026-12-11): Ubuntu 26.10 desktop arrancado **vía Ventoy 1.1.19** desde el
  USB real (VM `miia-ventoy`), usuario `ubuntu` (uid 1000). El cmdline no trae `boot=casper`; casper se
  reconoce por la squashfs en `/rofs`.
- `fedora45_ventoy_real/` (2026-12-11): Fedora Workstation Live 45 vía Ventoy 1.1.19, usuario `liveuser`.
  `/run/overlayfs` es un enlace a `/run/initramfs/overlay/overlayfs` (dentro del tmpfs de `/run`); la
  captura copia archivos y no enlaces, así que el test lo simula con el destino que mostró esa sesión.
- `clonezilla_ventoy_real/` (2026-12-11): Clonezilla live 3.3.3-15 vía Ventoy 1.1.19, consola
  (`Enter_shell`), usuario `user` (uid 1000).
- `puppy_ventoy_real/` (2026-12-11): TrixiePup64Wayland 2606 vía Ventoy 1.1.19, consola de root. Incluye
  `etc/rc.d/PUPSTATE` (`PUPMODE=5`), que la captura copia desde ese día.
- `tails_ventoy_real/` (2026-12-11): Tails 7.11 (`.img`) vía Ventoy 1.1.19, usuario `amnesia`, sin
  contraseña de administrador y sin conectar a Tor. El cmdline trae `boot=live` (y los parámetros que
  agrega Ventoy: `rdinit=/vtoy/vtoy`, `ventoyos=tails`).

## Sintéticas

**Sintéticos**: escritos a mano con los tokens que documenta cada proyecto (live-boot,
casper, archiso). No son capturas reales. En la Fase 5 se reemplazan por capturas
hechas en cada ISO con:

    sh /ruta/MIIA/miia.sh --capture-fixture /tmp/fixture-<iso>

Los directorios vacíos (`dev/mapper/ventoy`, `sys/class/block/sda`, `etc/amnesia`)
solo simulan que esa ruta existe.

- `inventory/` (2026-12-10): para `miia/core/inventory.py` (elegir con un número). Tiene un SSD
  SATA con Windows y Linux, un NVMe con EFI y datos, el USB Ventoy (con su partición tomada
  por `dm-1`), un lector de tarjetas vacío, carpetas montadas, placas de red y rutas.
  - En `/sys/block` hay carpetas en vez de enlaces simbólicos.
  - Los datos de udev se llaman `run/udev/data/b8_0` en lugar de `b8:0`, porque Windows no
    admite `:` en nombres de archivo. `tests/test_inventory.FixtureProbe` hace ese cambio.
  - `proc/net/route` está en el orden de un equipo little-endian.
