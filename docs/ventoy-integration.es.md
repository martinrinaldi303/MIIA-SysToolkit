[English](ventoy-integration.md) · **Español**

# Integración con Ventoy

Fuente: documentación oficial de Ventoy (consultada el 2026-12-07): `plugin_injection`, `plugin_persistence`, `plugin_control`, `plugin_entry`, `doc_linux_remount` y `doc_live_injection` en ventoy.net.

## Lo que Ventoy hace y lo que no

- Ventoy **arranca** la imagen. No ejecuta programas propios dentro del sistema arrancado.
- La imagen se mapea con device-mapper, así que la partición de datos (exFAT, `D:` en Windows) puede figurar como "busy" dentro de la ISO.
- La configuración se lee de `ventoy/ventoy.json` en la partición 1. Es UTF-8, sensible a mayúsculas y no admite comentarios. En la unidad existe desde el 2026-12-09 y lo arma `deploy/ventoy_config.py` (ADR 0021).

## Acceso a la partición de datos desde Linux

Según la documentación, desde Ventoy 1.1.18 la mayoría de los escritorios la muestran en el administrador de archivos. La lista de probados incluye Fedora 44, Ubuntu 26.04 y Mint 22.3. Cuando no aparece, el lanzador aplica esta secuencia **en orden y deteniéndose en el primer éxito**:

1. Buscar un montaje existente con etiqueta `Ventoy` (`findmnt -rn -S LABEL=Ventoy`, o recorrer `/proc/mounts` buscando `MIIA/miia.sh`).
2. Montar el dispositivo device-mapper que tenga `LABEL=Ventoy` (`blkid -t LABEL=Ventoy -o device`), con `udisksctl mount -b` si hay sesión de escritorio o con `mount` si es root. La documentación de Ventoy lo llama `/dev/mapper/VentoyPart`, pero **Ventoy 1.1.17 en Arch lo crea como `/dev/mapper/sda1`** (verificado el 2026-12-08), y en ese caso `/dev/sda1` da "Can't open blockdev". En Kali (misma versión) el mapeo existe como `/dev/dm-1`, pero udev no crea el enlace en `/dev/mapper`, y como usuario `blkid` no lo lista: hay que buscarlo con `sudo blkid -t LABEL=Ventoy -o device`. El nombre no se asume: se busca por etiqueta. Si se monta con `mount` (root), hay que pasar `uid=$(id -u),gid=$(id -g)`, porque si no el exFAT queda de root y MIIA no puede escribir.
3. Si el nodo no existe: `udevadm trigger` + `udevadm settle` y reintentar.
4. Si sigue sin existir: crear el mapeo lineal documentado (`dmsetup create VentoyPart` sobre la partición real). Este paso **requiere confirmación**: crea un dispositivo, aunque no escribe en el disco.

El lanzador nunca formatea, repara ni ejecuta `fsck` sobre la partición.

## Mecanismos de integración por entorno

| Mecanismo | Cómo | Entornos | Fase |
|---|---|---|---|
| **M1. Lanzamiento manual** | El usuario abre una terminal y ejecuta `sh /ruta/a/Ventoy/MIIA/miia.sh`. | Cualquier Linux con python3: las 6 ISO verificadas. | MVP (2) |
| **M2. LiveInjection** | Archivo `live_injection.tar.gz` (herramienta oficial `ventoy/LiveInjection`, `sysroot/` → `/`) con un comando `miia` y un acceso `.desktop`. Se declara en `ventoy.json` → `"injection"` por imagen. | Ubuntu, Mint, Fedora, Kali y Arch figuran en la lista de probados de Ventoy, pero con versiones viejas: **hay que probar cada ISO actual**. | 5 |
| **M3. Persistencia** | `.dat` creados con `CreatePersistentImg.sh` y declarados en `"persistence"`. Etiquetas: Ubuntu/Mint `casper-rw`; Kali y Clonezilla `persistence` con `-c persistence.conf`; Arch y Fedora `vtoycow` (Fedora con `selinux=0`). | Opcional, para instalar dependencias faltantes una sola vez. **Nunca en Tails.** | 5 |
| **M4. Inyección WinPE** | El plugin `injection` descomprime `.zip`/`.7z` en `X:` y ejecuta `X:\VentoyAutoRun.bat`. | HBCD PE. Probado en VM el 2026-12-13: corre antes del escritorio y el Python embebible funciona. Faltan las herramientas para Windows. | 4 |
| **M5. Sin integración** | Se documentan las limitaciones. | Win11 (instalador) y Rocky boot (instalador de red). | n/a |

## M2 en práctica: el comando `miia` (2026-12-09)

Se arma con `python deploy/build_injection.py live-injection-1.2.tar.gz --sha256 60127db8c122989341f5b3a2ef9047c119206ad5abb576ca9c12fd750f6a4b54 --dest miia_injection.tar.gz`. El script parte del release oficial v1.2 de LiveInjection (GPL-3.0, no se guarda en el repositorio), verifica el hash y deja todo igual salvo un cambio: quita el `chmod -R 777` de `hook.sh`. Ese chmod, junto con el `cp -a` sobre carpetas existentes, podía dejar `/usr` y `/usr/local` escribibles por cualquiera. Los permisos se fijan al empaquetar: 755/644, dueño root. El paquete incluye un `NOTICE` con la licencia y el cambio.

Inyecta dos archivos:

- `/usr/local/bin/miia` (`deploy/live_injection/miia`): busca una unidad montada con `MIIA/miia.sh`. Si no la encuentra, monta la partición con etiqueta `Ventoy` probando primero los dispositivos `dm`, porque Ventoy toma `/dev/sda1` y el ícono del escritorio de Kali falla con `Can't open blockdev`. Monta con `mount` si es root, con `udisksctl` sin contraseña o con `sudo`, y después ejecuta `miia.sh`.
- `/usr/share/applications/miia.desktop`: el ícono "MIIA SysToolkit" en el menú.

Al copiar, LiveInjection pone como dueño de los archivos nuevos al usuario live si hay uno solo en `/home`. Es su comportamiento original y se deja así.

`ventoy.json` declara la inyección por imagen. Desde el 2026-12-10 (ADR 0021) cada ISO de Kali, Arch, Fedora Workstation, Mint y Ubuntu desktop tiene tres entradas: el nombre exacto, un comodín que cubre las versiones nuevas y la carpeta `/MIIA-ISO`. Se arman con `python deploy/ventoy_config.py <unidad>` (agregando `--escribir` para guardar). **Estado:** probado en **Kali** vía Ventoy (VM con el USB real, 2026-12-09):

- Los dos archivos aparecen con dueño root, 755/644, y `/usr` queda en 755.
- La primera versión del lanzador falló: sin root, `lsblk` solo ve la etiqueta `Ventoy` en `/dev/sda1` (ocupada) y no en el `dm`. Ahora busca en `/sys/class/block/dm-*` el `dm` que toma la partición entera. Con eso `miia` montó `/dev/dm-1` con sudo y arrancó MIIA desde la unidad.

Con el paquete final en la unidad (sha256 `5061e05c…`), `miia` funcionó arrancando desde Ventoy:

- **Arch:** como root, montó la unidad y arrancó MIIA.
- **Kali:** montó `/dev/dm-1` con sudo y arrancó MIIA.

- **Ubuntu 26.10** (2026-12-10): con la entrada nueva de `ventoy.json`, montó `/dev/dm-1` con sudo y arrancó MIIA.

Mint 22.3 (2026-12-10) y Fedora 45 (2026-12-11, con Ventoy 1.1.19) también tienen `miia` y el ícono en el menú. Para Fedora, `build_injection.py` corrige `distro/rhel7/hook.sh` de LiveInjection v1.2, que copiaba su hook a `/lib/dracut/hooks`, una ruta que dracut 111 ya no tiene. En Fedora, `udisksctl --no-user-interaction` no tiene permiso y el lanzador monta con `sudo`, que autoriza sin preguntar porque `liveuser` no tiene contraseña. Clonezilla no tiene entrada en `ventoy.json`. Para desactivar la inyección alcanza con borrar `ventoy/ventoy.json` de la unidad. HBCD necesita M4 (Windows PE). Tails, Puppy, GParted y Clonezilla quedan afuera hasta probarlas.

## Consideraciones por imagen

- **Tails:** no montar la unidad por defecto, no escribir y no usar persistencia de Ventoy (Tails tiene la suya). MIIA solo corre si el usuario monta la unidad a mano. Informes en RAM.
- **Puppy (TrixiePup64):** corre como root. El policy engine trata a root igual que a un usuario sin privilegios a efectos de confirmación.
- **Clonezilla:** consola de texto. La TUI no debe depender de un escritorio ni de colores ANSI obligatorios.
- **GParted Live:** escritorio mínimo con terminal y python3 3.13.

## ventoy.json en la unidad

Lo arma `deploy/ventoy_config.py` (ADR 0021). Estas son las entradas de una ISO de Arch; las de la carpeta van una sola vez:

```json
{
  "injection": [
    { "image": "/archlinux-2026.12.01-x86_64.iso", "archive": "/ventoy/miia_injection.tar.gz" },
    { "image": "/archlinux-****.**.**-x**_**.iso", "archive": "/ventoy/miia_injection.tar.gz" },
    { "parent": "/MIIA-ISO", "archive": "/ventoy/miia_injection.tar.gz" }
  ]
}
```

La persistencia (M3) todavía no se declara en la unidad. Probada en VM el 2026-12-13 con Arch (`vtoycow`) y Kali (`persistence`): Ventoy la activa sin cambiar la línea del kernel, así que MIIA la detecta por los montajes. Cuando se agregue, hay que tener en cuenta que sin `autosel` Ventoy pregunta al usuario en cada arranque si quiere usar la persistencia. Según la documentación, `autosel` sin `timeout` elige sin preguntar (`0` = sin persistencia), así que no se usa.
