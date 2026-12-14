[English](0020-montar-y-desmontar.md) · **Español**

# ADR 0020: Montar y desmontar particiones desde MIIA

Estado: **Aceptada**. Sin probar en las ISO.

## Contexto

Desde el 2026-12-10, MIIA muestra lo que encuentra en el equipo y se elige con un número. Varias herramientas piden una carpeta montada:

- revisar Windows o Linux;
- el informe de espacio;
- el respaldo, PhotoRec y la copia forense;
- instalar un escritorio en un disco;
- reparar GRUB.

En el live de Arch no se monta nada solo, así que la lista quedaba vacía y había que montar a mano en la terminal. Martín pidió que MIIA lo resuelva.

## Decisión

1. **`storage.mount` (R3, root).** Monta una partición elegida de la lista en `/mnt/miia/<partición>`, siempre con `nosuid,nodev`.
   - **Lectura (por defecto):** `ro,noexec`, y además no reproduce el journal: ext3/ext4 con `noload`, XFS con `norecovery` y btrfs con `rescue=nologreplay`. Un `ro` solo no alcanza: con un journal pendiente, el núcleo escribe en el disco igual.
   - **Escritura:** para el destino de un respaldo o para instalar dentro de un Linux. No lleva `noexec`, porque el chroot de `desktop_install` y de `grub_repair` ejecuta programas del disco.
   - **NTFS:** primero `ntfs3` del núcleo y, si falla, `ntfs-3g`. Con escritura y Windows hibernado o con inicio rápido, falla y lo explica.
   - **FAT, exFAT y NTFS:** quedan con el uid/gid de quien usa MIIA (`SUDO_UID`), así se pueden abrir desde el escritorio.
   - **Se niega con:**
     - swap, LUKS y BitLocker (MIIA no abre discos cifrados);
     - LVM, RAID y ZFS;
     - particiones tomadas por device-mapper, como la unidad Ventoy;
     - una carpeta destino que no está vacía.
   - **Si ya está montada,** dice dónde y no hace nada.
   - Es R3 porque cambia el sistema y, con escritura, permite escribir en el disco. La confirmación es la de siempre.

2. **`storage.unmount` (R3, root).**
   - Desmonta un punto de montaje de `/mnt`, `/media` o `/run/media`, elegido de la lista.
   - Nunca fuerza: sin `umount -f` ni `-l`. Si la carpeta está en uso, dice que se cierre lo que la usa.
   - Se niega con la unidad de MIIA y si hay otra partición montada adentro.

3. **Montar en el momento.** Cuando una herramienta pide una carpeta, la lista termina con "→ montar una partición ahora".
   - Si se elige, la sesión corre `storage.mount` (con su plan, su confirmación y su registro) y vuelve a preguntar la carpeta, que ya aparece en la lista.
   - El modo lo sugiere el manifiesto de la herramienta que la necesita (`mount_mode`):
     - **lectura:** revisar Windows o Linux, el informe de espacio y el origen de un respaldo;
     - **escritura:** los destinos, la raíz para instalar un escritorio y la de GRUB.
   - El usuario lo ve en la confirmación.
   - La acción viaja como un valor que empieza con NUL. Nadie lo puede escribir, y si llegara a una herramienta, la validación lo rechaza por el carácter de control.

4. **Destino en otro disco.** Los destinos que deben estar en otro disco físico (copia forense, PhotoRec, respaldo) declaran `other_disk_than`. La lista marca con "MISMO DISCO QUE …" los montajes de ese disco, atravesando device-mapper. Las herramientas lo siguen rechazando al ejecutar, como antes.

Código: `tools/storage/{mount,unmount}/`, `Session._options` y `Session._mount_for` en `miia/core/session.py`, y `source_disks` y `path_disks` en `miia/core/inventory.py`. Tests: `tests/test_session_questions.py`, `tests/test_inventory.py` y `test_mount_tools_stay_safe` en `tests/test_tools_static.py`.

## Alternativas descartadas

- **Montar siempre con escritura:** con un Windows hibernado puede corromper el disco, y en un caso forense cambia la evidencia.
- **Montar en `/mnt/<etiqueta>`:** la etiqueta la escribe quien formateó el disco (dato no confiable) y puede repetirse. El nombre de la partición es único y ya está validado.
- **Desmontar con `umount -l` si está en uso:** el disco queda en uso por detrás y desenchufarlo puede perder datos.

## Consecuencias

- Un disco hibernado de Windows se puede revisar en lectura, pero no usar como destino hasta apagar Windows del todo.
- No verificado:
  - qué ISO trae `ntfs3` o `ntfs-3g`;
  - `rescue=nologreplay` en los núcleos de cada live;
  - el montaje vía `udisks` que hacen solos los escritorios: sigue funcionando y aparece en la lista.
