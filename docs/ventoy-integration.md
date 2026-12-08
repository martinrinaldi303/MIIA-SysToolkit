# Integración con Ventoy

Fuente: documentación oficial de Ventoy (consultada el 2026-12-07): `plugin_injection`, `plugin_persistence`, `plugin_control`, `plugin_entry`, `doc_linux_remount` y `doc_live_injection` en ventoy.net.

## Lo que Ventoy hace y lo que no

- Ventoy **arranca** la imagen. No ejecuta programas propios dentro del sistema arrancado.
- La imagen se mapea con device-mapper, así que la partición de datos (exFAT, `D:` en Windows) puede figurar como "busy" dentro de la ISO.
- La configuración se lee de `ventoy/ventoy.json` en la partición 1. Es UTF-8, sensible a mayúsculas y no admite comentarios. **Hoy no existe en la unidad.**

## Acceso a la partición de datos desde Linux

Según la documentación, desde Ventoy 1.1.18 la mayoría de los escritorios la muestran en el administrador de archivos. La lista de probados incluye Fedora 44, Ubuntu 26.04 y Mint 22.3. Cuando no aparece, el lanzador aplica esta secuencia **en orden y deteniéndose en el primer éxito**:

1. Buscar un montaje existente con etiqueta `Ventoy` (`findmnt -rn -S LABEL=Ventoy`, o recorrer `/proc/mounts` buscando `MIIA/miia.sh`).
2. Montar el dispositivo device-mapper que tenga `LABEL=Ventoy` (`blkid -t LABEL=Ventoy -o device`), con `udisksctl mount -b` si hay sesión de escritorio o con `mount` si es root. La documentación de Ventoy lo llama `/dev/mapper/VentoyPart`, pero **Ventoy 1.1.17 en Arch lo crea como `/dev/mapper/sda1`** (verificado el 2026-12-08), y en ese caso `/dev/sda1` da "Can't open blockdev". El nombre no se asume: se busca por etiqueta.
3. Si el nodo no existe: `udevadm trigger` + `udevadm settle` y reintentar.
4. Si sigue sin existir: crear el mapeo lineal documentado (`dmsetup create VentoyPart` sobre la partición real). Este paso **requiere confirmación**: crea un dispositivo, aunque no escribe en el disco.

El lanzador nunca formatea, repara ni ejecuta `fsck` sobre la partición.

## Mecanismos de integración por entorno

| Mecanismo | Cómo | Entornos | Fase |
|---|---|---|---|
| **M1. Lanzamiento manual** | El usuario abre una terminal y ejecuta `sh /ruta/a/Ventoy/MIIA/miia.sh`. | Cualquier Linux con python3: las 6 ISO verificadas. | MVP (2) |
| **M2. LiveInjection** | Archivo `live_injection.tar.gz` (herramienta oficial `ventoy/LiveInjection`, `sysroot/` → `/`) con un comando `miia` y un acceso `.desktop`. Se declara en `ventoy.json` → `"injection"` por imagen. | Ubuntu, Mint, Fedora, Kali y Arch figuran en la lista de probados de Ventoy, pero con versiones viejas: **hay que probar cada ISO actual**. | 5 |
| **M3. Persistencia** | `.dat` creados con `CreatePersistentImg.sh` y declarados en `"persistence"`. Etiquetas: Ubuntu/Mint `casper-rw`; Kali y Clonezilla `persistence` con `-c persistence.conf`; Arch y Fedora `vtoycow` (Fedora con `selinux=0`). | Opcional, para instalar dependencias faltantes una sola vez. **Nunca en Tails.** | 5 |
| **M4. Inyección WinPE** | El plugin `injection` descomprime `.zip`/`.7z` en `X:` y ejecuta `X:\VentoyAutoRun.bat`. | HBCD PE. Solo modo asistencia (diagnóstico reducido); no hay Python garantizado. | 4 |
| **M5. Sin integración** | Se documentan las limitaciones. | Win11 (instalador) y Rocky boot (instalador de red). | n/a |

## Consideraciones por imagen

- **Tails:** no montar la unidad por defecto, no escribir y no usar persistencia de Ventoy (Tails tiene la suya). MIIA solo corre si el usuario monta la unidad a mano. Informes en RAM.
- **Puppy (TrixiePup64):** corre como root. El policy engine trata a root igual que a un usuario sin privilegios a efectos de confirmación.
- **Clonezilla:** consola de texto. La TUI no debe depender de un escritorio ni de colores ANSI obligatorios.
- **GParted Live:** escritorio mínimo con terminal y python3 3.13.

## ventoy.json previsto (borrador; se escribe en la unidad solo en la Fase 6 y con aprobación)

```json
{
  "injection": [
    { "image": "/ubuntu-26.04-desktop-amd64.iso", "archive": "/MIIA/injection/live_injection.tar.gz" }
  ],
  "persistence": [
    { "image": "/kali-linux-2026.3-live-amd64.iso", "backend": "/MIIA/persistence/kali.dat" }
  ]
}
```

Sin `autosel`, Ventoy le pregunta al usuario en cada arranque si quiere usar la persistencia. Según la documentación, `autosel` sin `timeout` elige sin preguntar (`0` = sin persistencia), así que no se usa.
