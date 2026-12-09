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

### Pendiente

- **Lanzador `miia`:** probar en Fedora (sin `sudo -n`, depende de `udisksctl`) y en Mint, y comprobar que el ícono aparezca en el menú.
- **Fase 5:** Clonezilla, Puppy, Tails, Mint y Ubuntu (`casper`), las herramientas R2 (red, nmap acotado a RFC1918) y R3, y HBCD (WinPE, con `VentoyAutoRun.bat`).
- **IA:**
  - medir tiempos en hardware real; la VM no tiene AVX;
  - probar el perfil Advanced, que necesita 10 GB disponibles;
  - fijar umbrales por perfil.
- **Que la IA explique los resultados:** hoy el modelo solo elige la intención; lo que más le serviría a un técnico es que interprete la salida, por ejemplo de `smartctl` o del journal.
- **Set de evaluación:** ampliarlo a más de 100 frases escritas por alguien que no vio el prompt.
