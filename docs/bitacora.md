# Bitácora

Registro de lo hecho, por fecha, con lo que se probó, lo que se encontró y lo que quedó pendiente. Los detalles técnicos están en los documentos enlazados; acá queda el hilo.

## 2026-12-08 / 09: Fase 4 (IA local), comienzo de la Fase 5 y lanzador Ventoy

### IA local (Fase 4, ADR 0010)

- **Binario:** se usa el release oficial de llama.cpp en lugar de compilarlo. El release estable `v1.1.1` no trae binarios y apunta al build `b12977`, que es el que se usa: `llama-b12977-bin-ubuntu-x64.tar.gz`, sha256 `59087e9a…0a76b`. `llama-server` necesita 21 archivos (46,8 MB): los arma `deploy/stage_llama.py`, que lee las dependencias ELF y separa las bibliotecas del sistema. Requisitos: glibc ≥ 2.34, `GLIBCXX_3.4.30`, libgomp y OpenSSL 3.
- **Modelos** (oficiales de Qwen, Apache-2.0, fijados por commit y hash en `config/models.catalog.json`):

  | Perfil | Modelo | Tamaño |
  |---|---|---|
  | Lite | Qwen2.5-1.5B-Instruct Q4_K_M | 1,12 GB |
  | Medium | Qwen3-4B Q4_K_M | 2,50 GB |
  | Advanced | Qwen3-8B Q4_K_M | 5,03 GB |

  Los tres están en `D:\MIIA\models` y su hash está verificado.
- **Seguridad del servidor:**
  - Las herramientas propias de `llama-server` (shell, archivos, MCP) quedan apagadas explícitamente: `--no-agent`, `--no-ui-mcp-proxy`.
  - Corre sin variables `LLAMA_*`, `GGML_*` ni `HF_*`, solo en 127.0.0.1 y con clave aleatoria.
  - Como exFAT no permite ejecutar, se copia a una carpeta privada en `/tmp`.
- **Prueba en VM** con el USB real vía Ventoy (7 GB, 4 vCPU, sin AVX): Qwen3-4B acertó **31/32** en Arch y en Kali, contra 29/32 de las reglas. Unos 25 s por pedido.
- **Calentamiento:** en Kali, el primer pedido superaba los 120 s porque procesaba todo el prompt del sistema. Ahora `/ia iniciar` hace un pedido de preparación con 600 s de margen antes de dar la IA por activa. Probado en Kali: sin cortes.
- **Activar la IA es más fácil:**
  - al arrancar, MIIA pregunta "¿Activo la IA local? [S/n]";
  - muestra el progreso en tres pasos (verificar, cargar, preparar) con porcentajes y tiempos;
  - avisa "pensando…" mientras el modelo responde.

  En Kali quedó activa en 97 a 149 s.
- **El servidor no queda colgado:** antes, cerrar la ventana de la terminal dejaba un `llama-server` huérfano ocupando unos 3 GB. Ahora MIIA termina bien con SIGHUP y SIGTERM, y el kernel mata al servidor si MIIA muere de golpe (`PR_SET_PDEATHSIG`). Probado en Kali con `kill -HUP` y `kill -9`.
- **La VM no queda trabada:** `llama-server` usa un hilo menos que los disponibles y corre con prioridad baja (`nice 10`). Con todos los hilos ocupados, la VM tenía *soft lockups* de hasta 55 s y el teclado perdía teclas.

### Correcciones encontradas al usar MIIA en Kali

- `hardware.pci_usb` ya no termina en error si no hay bus USB: muestra "no se detectaron dispositivos USB".
- `network.interface_diagnostic` se ve legible (interfaz, estado, IP, errores y ruta por defecto) en lugar del JSON crudo de `ip -j`. El informe sigue guardando el JSON completo (`miia/interface/presenters.py`).
- Pendiente: después de `/experto`, un número escrito en el prompt principal se toma como pedido.

### Fase 5: adaptadores

- **Fedora 44:** adaptador nuevo `dracut_live`, según `dracut.cmdline(7)`. Detecta la sesión live por `root=live:` o `rd.live.image`. La persistencia se decide así:
  - `rd.overlay`, `none` y solo lectura: según lo que indique cada opción;
  - si `/run/overlayfs` es un enlace, hay persistencia;
  - si la capa de escritura está en RAM, no hay.

  Antes Fedora caía en `generic` con persistencia `null`. Fixture real `fedora_vbox_real`.
- **GParted 1.8.1:** se detecta como `debian_live`, corre como root, con Python 3.13 y sin `curl`, nft ni iptables. Fixture real `gparted_vbox_real`. El script de captura ahora usa `python3` cuando no hay `curl`.
- `--capture-fixture` ahora guarda también `/proc/mounts`.
- **Clonezilla:** la captura quedó a medias, en la VM `miia-cap`, creada solo para capturas.

### Lanzador `miia` vía Ventoy (Fase 6, M2)

- **Objetivo:** que en cada live alcance con escribir `miia` en una terminal, sin saber dónde está montada la unidad. En Kali, el ícono "Ventoy" del escritorio no puede montarla (`Can't open blockdev`), porque Ventoy toma `/dev/sda1` con device-mapper.
- **Cómo:** con el Injection Plugin de Ventoy y su complemento oficial LiveInjection v1.2 (GPL-3.0). `deploy/build_injection.py` arma el paquete a partir del release oficial, verificando su hash.
  - Se quitó el `chmod -R 777` del original, que podía dejar `/usr` y `/usr/local` escribibles por cualquiera.
  - Los permisos se fijan en 755/644 con dueño root.
  - El código de LiveInjection no se guarda en el repositorio.
- **Lanzador** (`deploy/live_injection/miia`):
  - busca una unidad montada con `MIIA/miia.sh`;
  - si no hay, monta la partición `Ventoy` probando primero el `dm` que la toma entera, buscado en `/sys/class/block/dm-*` (sin root, `lsblk` no ve la etiqueta en el `dm`);
  - monta con `mount`, `udisksctl` o `sudo`, en ese orden, y arranca MIIA.
- **En la unidad:** `D:\ventoy\ventoy.json` declara la inyección para Kali, Arch, Fedora y Mint, con el paquete en `D:\ventoy\miia_injection.tar.gz`. Borrar `ventoy.json` la desactiva.
- **Probado desde el USB real:** en Arch (root) y en Kali (montó `/dev/dm-1` con sudo), MIIA arrancó con solo escribir `miia`.

### Repositorio

- Commits a nombre del usuario, sin coautor, subidos a `main`.
- Se quitaron del repositorio las referencias a una carpeta y a un archivo de clave personales que no son del proyecto. La exclusión genérica de claves sigue: `.ssh`, `id_*`, `*.pem`, `*.key`.
- Se reescribió el historial con `git filter-branch` para que tampoco aparezcan en commits viejos, y se subió con *force push* (protegido con `--force-with-lease`). Los identificadores de todos los commits cambiaron: un clon en otra máquina tiene que volver a bajarse (`git fetch` + `git reset --hard origin/main`). El código final no cambió y la autoría y las fechas se conservaron.

### Herramientas nuevas y `/intenciones` ordenado (2026-12-09)

- **`/intenciones`:** se agrupa por área, sin identificadores técnicos ni comodines, con frases de ejemplo y avisos de "pide autorización" o "no disponible en este entorno". Ajusta las líneas al ancho de la terminal.
- **14 herramientas nuevas** (26 en total), con el dominio nuevo `forensics` en el schema y el tope de tiempo subido a 12 h (un hash de un disco grande por USB 2.0 tarda horas):
  - **Red:**
    - `switch_neighbors` (R1, tcpdump pasivo LLDP/CDP);
    - `serial_console` (R0: lista adaptadores y cómo abrir la consola; MIIA no configura switches);
    - `latency` (R2, ping al router y al DNS);
    - `wifi_scan` (R2, iw);
    - `lan_scan` (R2, nmap, solo RFC1918 ≥ /22).
  - **Forense:**
    - `disk_hash` (R1);
    - `disk_image` (R3). Python stdlib porque `dd` está prohibido. Calcula el sha256 mientras copia, rellena sectores ilegibles con ceros y los anota, verifica la imagen, nunca sobreescribe y rechaza un destino en el mismo disco físico (atraviesa device-mapper) o en RAM.
    - `linux_triage` y `windows_triage` (R1, solo lectura de un sistema montado);
    - `timeline` (R1, Sleuth Kit, solo Kali).
  - **Recuperación:**
    - `deleted_files` (R3, PhotoRec en modo `/cmd`, según la documentación oficial);
    - `backup_files` (R3, rsync sin `--delete`, excluye `.ssh` y claves);
    - `grub_repair` (R4: deshabilitado por defecto, solo `/experto`; en UEFI usa `--removable` y no reemplaza un `BOOTX64.EFI` existente).
  - **Hardware:** `battery` (R0).
- **Qué trae cada ISO:** antes de escribirlas, se leyeron los manifiestos de paquetes de las ISO (copias en el host, montadas solo lectura). Las filas nuevas están en la matriz.
- **Set de evaluación:** pasó de 32 a 74 frases.
  - Reglas en la primera corrida: 37/42 de las frases nuevas.
  - Después de ampliar las palabras clave con prefijos generales (`hacke*`, `escane* red`, `respald*`, `recupera*`, `salva* archivos`), no con las frases del set: **71/74**. Las 3 fallas son las de antes.
  - Falta medir la IA con el set nuevo.
- **Tests:** pasan los 215.
  - El test "sin herramientas R2+" se reemplazó por una lista revisada de R2/R3/R4.
  - Se agregaron chequeos estáticos para herramientas en Python: sin `subprocess`, `eval`, `exec`, borrados ni `O_TRUNC`, y con `O_EXCL`.
- **Prueba en Kali vía Ventoy** (USB real, discos de prueba en RAM con `scsi_debug`):
  - **Funcionó:** las herramientas de red disponibles en la VM, las dos revisiones, el hash, la copia forense, PhotoRec (recuperó un PNG borrado) y el respaldo.
  - **Encontró dos fallas:**
    - con `set -euo pipefail`, un `grep` sin coincidencias cortaba los informes. Se agregó `miia_best_effort` para las herramientas que solo leen.
    - el hash parecía no coincidir, pero era que los dos discos de `scsi_debug` compartían memoria (ver `vm-testing.md`).
- **Prueba de GRUB en Arch vía Ventoy:** BIOS y UEFI instalan bien sobre un disco de prueba, y las validaciones rechazan lo que deben.
- **Sin probar:**
  - Wi-Fi, switch gestionable y adaptador serie reales (la VM no los tiene);
  - batería de una notebook;
  - arrancar un equipo real después de reparar GRUB.

### La IA explica los resultados y herramientas de discos y red (2026-12-09)

- **`/explicar`** (ADR 0011, `miia/ai/explainer.py`): con la IA activa, el modelo explica el último resultado en lenguaje claro y sugiere hasta tres próximos pasos.
  - La salida va al modelo sanitizada, recortada según el contexto del perfil y delimitada como dato (`<<<SALIDA … SALIDA>>>`); no puede cerrar el bloque.
  - El modelo responde con un schema que solo tiene `explanation` y `next`; `next` admite solo ids de intenciones disponibles, nunca R4. Python vuelve a validar y nada se ejecuta.
  - Con la IA activa, MIIA lo ofrece después de cada resultado.
- **Herramientas nuevas** (30 en total, 29 intenciones):
  - `storage.fs_check` (R1): revisa NTFS, ext2/3/4, FAT, exFAT, btrfs y XFS sin modificar nada. Se niega si la partición está montada o si es el disco entero. Avisa cuando `e2fsck -n` encuentra diferencias menores aunque termine con código 0.
  - `storage.fs_repair` (R3): solo correcciones automáticas seguras (`ntfsfix -d`, `e2fsck -p`, `fsck.vfat -a`, `fsck.exfat -p`). Nunca repara btrfs ni XFS, nunca fuerza `e2fsck -y`.
  - `storage.space_report` (R1): carpetas y archivos más grandes, temporales, papelera, cachés de paquetes. Solo informa; MIIA no borra.
  - `networking.ip_config` (R3): agregar o quitar una IP privada, con puerta de enlace opcional, o pedir DHCP (NetworkManager, dhcpcd o dhclient). Solo para la sesión live; denegada en Tails.
- **Núcleo:** tipo de parámetro nuevo `ipv4_interface` (la IP del equipo con su máscara, sin normalizar a la red). Las expresiones de los scripts de red ahora exigen exactamente rangos RFC1918 (antes aceptaban, por ejemplo, 172.32.x.x).
- **Set de evaluación:** 83 frases; reglas 80/83 (las 3 fallas son las de siempre).
- **Prueba en Kali vía Ventoy** (disco de prueba en RAM con `scsi_debug`):
  - **Funcionó:** `e2fsck` (revisión y reparación de contadores), la negativa con la partición montada o con el disco entero, `space_report`, las validaciones de `ip_config` (IP pública, 172.32.x.x, `lo`, interfaz inexistente).
  - **Encontró tres fallas, ya corregidas:**
    - `ntfsfix` no acepta `--` antes del dispositivo y no hacía nada (el dispositivo ya está validado, así que se sacó `--` de todos los `fsck`);
    - la puerta de enlace llegaba sin `/32` y se rechazaba;
    - `e2fsck -n` devuelve 0 con los contadores de espacio libre mal; ahora se avisa cuando la salida dice "Fix? no".
  - **Segunda prueba, con las correcciones:** NTFS, ext4, FAT32 y exFAT se revisan y reparan bien. `e2fsck` avisa de los contadores mal, la reparación los corrige y la revisión siguiente queda limpia. `ip_config` agrega la IP con puerta de enlace, se niega a repetirla, la quita, rechaza una puerta de enlace pública y pide DHCP con NetworkManager. La ruta por defecto nueva se **suma** a la del DHCP (métrica 0 contra 100, gana la nueva) y desaparece al quitar la IP.
  - **Sin probar:** un NTFS realmente "sucio" o hibernado por Windows (no se pudo simular en la VM), btrfs y XFS (Kali no trae las herramientas), y DHCP con `dhcpcd`/`dhclient`.
  - **`/explicar` con el modelo real** (Qwen3-4B, perfil Medium, VM sin AVX): 280 s la primera explicación y 44 s la segunda. Explicó bien el error de `ntfsfix` y la ausencia de batería, sin inventar valores. Una de las sugerencias (`forensics.timeline`) no venía al caso.

- **Unidad:** con la VM apagada y aprobación del usuario, `D:\MIIA\runtime` y `miia.sh` se actualizaron con el bundle probado (idéntico, comparado con `diff -r`). El paquete de inyección no cambió. Próximo paso: probar en un equipo real, sin VM.

### Pendiente

- **Lanzador `miia`:** probar en Fedora (sin `sudo -n`, depende de `udisksctl`) y en Mint, y comprobar que el ícono aparezca en el menú.
- **Fase 5:** Clonezilla, Puppy, Tails, Mint y Ubuntu (`casper`), las herramientas R2 (red, nmap acotado a RFC1918) y R3, y HBCD (WinPE, con `VentoyAutoRun.bat`).
- **IA:**
  - medir tiempos en hardware real; la VM no tiene AVX;
  - probar el perfil Advanced, que necesita 10 GB disponibles;
  - fijar umbrales por perfil.
- **`/explicar`:** medir la calidad y los tiempos en hardware real; probar NTFS con un disco de Windows real (hibernado, inicio rápido).
- **Set de evaluación:** ampliarlo a más de 100 frases escritas por alguien que no vio el prompt.
