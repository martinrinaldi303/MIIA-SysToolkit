[English](usage.md) · **Español**

# Uso y prueba en las ISO (Fase 2)

## 1. Armar el bundle en la unidad

En Windows, desde la raíz del repo:

```powershell
python deploy/build_bundle.py D:\MIIA
```

Crea `D:\MIIA\miia.sh`, `D:\MIIA\runtime\` y `D:\MIIA\config\miia.example.toml`. No toca `ventoy.json`, las ISO ni otras carpetas. Los informes y la auditoría se escriben después en `D:\MIIA\data\`.

## 2. Arrancar MIIA dentro de una ISO

1. Arrancá la ISO desde Ventoy y abrí una terminal.
2. Ubicá la partición de Ventoy. En la mayoría de los escritorios aparece montada en el administrador de archivos; en la terminal la encontrás con:
   ```sh
   findmnt -rn -S LABEL=Ventoy -o TARGET
   ```
   Si no está montada o aparece "busy", seguí la secuencia de `docs/ventoy-integration.md`: montá el dispositivo `/dev/mapper/...` que devuelva `blkid -t LABEL=Ventoy -o device` (en Arch con Ventoy 1.1.17 es `/dev/mapper/sda1`; en Kali es `/dev/dm-1`, y solo aparece con `sudo blkid`). Si montás con `sudo mount`, agregá `-o uid=$(id -u),gid=$(id -g)`, o MIIA no va a poder escribir en la unidad.
3. Ejecutá el lanzador, siempre con `sh` (exFAT no guarda permisos de ejecución):
   ```sh
   sh /ruta/del/montaje/MIIA/miia.sh
   ```

Opciones útiles: `--detect` (entorno en JSON), `--list-tools`, `--capture-fixture DIR`, `--no-color`.

## 3. Checklist del criterio de salida de la Fase 2

Para cada una de **Kali 2026.3, Ubuntu 26.04 y Clonezilla 3.3.3**:

- [ ] `sh .../MIIA/miia.sh --detect` muestra el adaptador esperado (`debian_live`, `casper`, `debian_live`) y `boot.ventoy: true`.
- [ ] `sh .../MIIA/miia.sh --list-tools` coincide con `docs/compatibility-matrix.md` (por ejemplo, `storage.smart_health` como `missing_deps` en Ubuntu).
- [ ] En la TUI: "quiero diagnosticar el almacenamiento" → plan con `storage.block_devices` (automático) y `storage.smart_health` (pide confirmación y el disco).
- [ ] Ejecutar cada herramienta disponible desde `/experto` y anotar cualquier status distinto de `ok`.
- [ ] `/informe` genera `.md` y `.json` en `MIIA/data/reports/`, y las MAC aparecen redactadas.
- [ ] El banner dice "Memoria persistente: disponible" y `/persistencia` muestra la sesión actual con sus pasos. Anotar la versión de SQLite en `compatibility-matrix.md`. Si dice "temporal" o "no disponible", anotar el motivo que muestra.
- [ ] Después de probar una ISO, arrancar otra: `/persistencia` tiene que listar la sesión anterior (otra distro) como `closed`.
- [ ] Memoria entre distros (Fase 3): en la primera ISO, pedir "quiero diagnosticar el almacenamiento", después `/memoria solucion N` y `/memoria funciono S`. En la segunda ISO, hacer el mismo pedido: MIIA tiene que ofrecer la experiencia anterior con la solución verificada, y `/memoria conocimiento` tiene que mostrarla como `[validado]`.
- [ ] Capturar los archivos de detección reales para reemplazar los fixtures sintéticos:
  ```sh
  sh .../MIIA/miia.sh --capture-fixture /tmp/fixture-kali
  cp -r /tmp/fixture-kali .../MIIA/data/
  ```

Traé de vuelta los informes `.json` y las capturas: con eso se ajustan los adaptadores y se actualiza la matriz de compatibilidad.

## Prueba en una VM de VirtualBox (sin tocar la unidad)

Método usado el 2026-12-07 con la VM `archilinu`:

1. Arrancar la VM desde la ISO live (cambiando temporalmente el orden con `VBoxManage modifyvm <vm> --boot1 dvd --boot2 disk`, y restaurándolo al final).
2. En el host, servir el bundle y el repo con un servidor HTTP escuchando **solo en 127.0.0.1**. Con NAT, la VM lo alcanza en `10.0.2.2`, sin abrir el firewall de Windows.
3. Escribir en la consola de la VM con `VBoxManage controlvm <vm> keyboardputstring "curl -fsS http://10.0.2.2:PUERTO/vmrun.sh | bash"`. El script corre los tests, `--detect`, `--list-tools`, una sesión guionada de la TUI y `--capture-fixture`, y sube los resultados por `PUT` al mismo servidor.
4. Ver la pantalla con `VBoxManage controlvm <vm> screenshotpng archivo.png`.

Todo corre en `/tmp` (RAM) de la sesión live; el disco de la VM no se monta.

El procedimiento completo, incluida la prueba con el USB Ventoy real, sus problemas conocidos y los scripts, está en `vm-testing.md`.

### Memoria compartida entre ISO (Fase 3, 2026-12-08)

Para probar que la base se comparte entre distros sin tocar `D:`:

1. Crear un VDI chico (2 GiB) y particionarlo **como la unidad de Ventoy**: MBR con una partición 1 exFAT. Un exFAT ocupando el disco entero, sin tabla de particiones, no lo monta udisks.
2. Conectarlo a cada VM con un **controlador de almacenamiento USB** (`VBoxManage storagectl <vm> --name USB --add usb`). Si va por SATA, el disco no figura como removible y udisks pide contraseña para montarlo, por ejemplo en Fedora live, que no tiene `sudo -n`.
3. Arrancar una ISO por vez: monta la partición (con `sudo`, o con `udisksctl` reusando el automontaje del escritorio), corre MIIA y desmonta limpio antes de pasar a la siguiente.
4. Desenchufar a mitad de sesión: `VBoxManage storageattach <vm> --storagectl USB --port 0 --device 0 --medium none`, y volver a conectarlo sin `--hotpluggable`, porque esa opción no se puede cambiar con la VM encendida.
5. Al terminar, quitar el controlador USB, restaurar el orden de arranque y borrar el VDI (`closemedium disk ... --delete`).

Las VM corren sin ventana (`--type headless`) para ahorrar RAM. Ubuntu 26.04 desktop no llegó a arrancar así en este host (bloqueos de CPU en el guest), ver `compatibility-matrix.md`.

## IA local (Fase 4)

Es opcional: sin binario ni modelo, MIIA usa reglas, igual que el MVP. El banner dice si está disponible y, si no, por qué.

- `/ia`: muestra el estado.
- `/ia iniciar`: verifica los hashes del catálogo, que lee el modelo entero (lento desde USB 2.0), y arranca `llama-server` en 127.0.0.1.
- `/ia detener`: lo apaga. Al salir de MIIA se detiene siempre.

Con el modelo chico (perfil Lite), la IA no elige tareas: conversa y hace `/explicar`. Las tareas las eligen las reglas, que entienden errores de tipeo y muestran lo que interpretaron (ADR 0025 y 0027).

Si el modelo responde algo inválido, MIIA avisa y usa reglas para ese pedido. Lo que el modelo devuelve pasa por la misma política que las reglas: nunca R4 y con argumentos revalidados.

Para medir un intérprete sin abrir la TUI:

```sh
python3 -I run_miia.py --eval-intents rules   # línea de base
python3 -I run_miia.py --eval-intents llm     # arranca el modelo del perfil detectado
```

El catálogo ya fija el binario oficial `b12977`, pero todavía no hay modelos.

El binario se arma desde el release, sin tocar la unidad:

```sh
python deploy/stage_llama.py llama-b12977-bin-ubuntu-x64.tar.gz \
    --sha256 59087e9af2e630a53bc41949c297b69a34d8c2b5aa6b60e1aa1fe11804d0a76b \
    --release b12977 --dest <carpeta vacía>
```

Después, con aprobación, se copia a `MIIA/bin/linux-x86_64/`.

## Arrancar con el comando `miia` (Ventoy LiveInjection)

Si la unidad tiene `D:\ventoy\ventoy.json` con la inyección (ver `ventoy-integration.md`), en Kali, Arch, Fedora y Mint alcanza con abrir una terminal y escribir:

```sh
miia
```

El lanzador busca la unidad, la monta si hace falta y arranca MIIA. En Kali sirve también cuando el ícono "Ventoy" del escritorio falla. También hay un ícono "MIIA SysToolkit" en el menú de aplicaciones, que todavía no se probó. Para rearmar el paquete:

```sh
python deploy/build_injection.py live-injection-1.2.tar.gz --sha256 60127db8c122989341f5b3a2ef9047c119206ad5abb576ca9c12fd750f6a4b54 --dest miia_injection.tar.gz
```

Al arrancar MIIA con la IA disponible, pregunta si la activa ([S/n]). Con Enter verifica el modelo, lo carga y lo prepara, mostrando el avance. Desde la unidad tarda unos minutos y mientras tanto no se puede escribir.

## Conversación (2026-12-10)

- Podés saludar, agradecer o preguntar «¿qué podés hacer?» y «¿qué no podés hacer?»: MIIA contesta al instante, con o sin IA. Lo que dice que puede hacer depende de las herramientas disponibles en ese equipo.
- Con la IA activa también podés conversar o hacer preguntas generales. La respuesta es solo texto: para revisar el equipo, la IA elige una tarea del catálogo y MIIA te muestra el plan como siempre.
- Si abrís MIIA en dos terminales, la segunda te avisa que ya hay una IA cargada y cuánta RAM usa, y por defecto no carga otra.

## Firma y GPU (2026-12-10)

- **Firma:** al arrancar, MIIA muestra «Firma del runtime: verificada · huella …». Tiene que ser `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`. Si no coincide, o si dice «NO VERIFICADA», no uses ese USB para nada que pida root.
- **GPU:** al activar la IA, MIIA dice si corre «en CPU» o «en GPU: …». Si la GPU falla, vuelve sola a la CPU y lo avisa.

## Instalar un entorno gráfico (2026-12-10)

Escribí, por ejemplo, «instalá un escritorio» o «quiero xfce». MIIA pregunta el escritorio (xfce, kde, gnome, mate o lxqt) y usa estos valores por defecto: en este live, con los paquetes del USB si están o, si no, de Internet.

- **En el live** se instala en RAM y se pierde al reiniciar. En el live de Arch, al terminar, salí de MIIA y escribí `startx /usr/bin/startxfce4` (MATE: `mate-session`, LXQt: `startlxqt`).
- **En un Linux instalado:** montá su raíz en `/mnt/...` y elegí destino `disco` con esa ruta. Queda instalado con la pantalla de inicio habilitada.
- **Para usarlo sin Internet:** primero, en un live de la misma distro con red, elegí la acción `descargar`. Los paquetes quedan en `MIIA/packages/` del USB.

## Elegir herramientas, carpetas y archivos (2026-12-13)

- **`/experto`** muestra la lista de herramientas. `/experto 37` va directo a la 37. Ctrl+C corta la que esté corriendo.
- **Cuando se pide un archivo** (firmware, ejecutable, volcado de memoria), elegir una carpeta la abre. Se avanza con números, hay una opción para subir y otra para ver más, y siempre se puede escribir la ruta. Las carpetas privadas (`.ssh`, claves) no aparecen.
- **Cuando se pide una carpeta donde guardar**, las que están en el mismo disco o montadas en solo lectura aparecen marcadas. Si elegís una, MIIA dice por qué no sirve y vuelve a preguntar.
- **La unidad de MIIA está protegida:** no se repara, no se monta con escritura y no se le instala GRUB. Si no arranca, se usa la reparación del instalador desde otra PC.
- **YARA:** la unidad no trae reglas. Hay que copiar archivos `.yar` o `.yara` a una carpeta del USB; sin ellas no se puede buscar malware.

## Idioma / Language (ADR 0031)

- Se elige en la primera página del instalador. Dentro de MIIA: `/idioma en` o `/language es`. Queda guardado en la unidad.
- Los comandos y los pedidos en inglés funcionan con cualquier idioma: `/help`, `/expert`, `/report`, «check the disk health».
- In English: type `/language en`. Commands and requests in English always work.

| Español | English |
|---|---|
| `/ayuda` | `/help` |
| `/herramientas`, `/intenciones`, `/experto` | `/tools`, `/tasks`, `/expert` |
| `/entorno`, `/historial`, `/persistencia` | `/environment`, `/history`, `/persistence` |
| `/memoria`, `/ia`, `/explicar` | `/memory`, `/ai`, `/explain` |
| `/informe`, `/idioma` | `/report`, `/language` |
| `/apagar`, `/reiniciar`, `salir` | `/shutdown`, `/restart`, `exit` |

## Tus propias herramientas (ADR 0029)

Podés sumar scripts tuyos (`.sh` o `.py`) y pedírselos a MIIA o a la IA como a cualquier otra herramienta. Cada archivo empieza con unas líneas que dicen qué hace:

```sh
#!/usr/bin/env bash
# miia-descripcion: Contar archivos por tipo en una carpeta
# miia-palabras: contar archivos, archivos por tipo
# miia-pide: carpeta donde Carpeta a revisar

find "$1" -type f | wc -l
```

| Línea | Para qué | Obligatoria |
|---|---|---|
| `miia-descripcion` | Qué hace, en una línea. La ven el usuario y la IA. | Sí |
| `miia-palabras` | Cómo se la vas a pedir, separado por comas. | Sí |
| `miia-root` | `si` para que corra como administrador. | No (`no`) |
| `miia-usa` | Programas que necesita, separados por comas. | No |
| `miia-minutos` | Cuánto puede tardar, de 1 a 720. | No (10) |
| `miia-pide` | Un dato por línea: tipo, nombre y descripción. | No |

Tipos para `miia-pide`: `disco`, `particion`, `carpeta`, `archivo`, `placa`, `equipo` y `texto`. MIIA los pregunta y los valida antes de empezar, y llegan al script en ese orden como `$1`, `$2`… El script no puede hacer preguntas.

1. Copiá el ejemplo de la carpeta `ejemplos/` del instalador y adaptalo.
2. Abrí el instalador, elegí «Instalar o actualizar MIIA» y agregalo en la página «¿Agregamos herramientas tuyas?».
3. En MIIA, pedila con tus palabras o buscala al final de `/experto`.

Para cambiarla, editá el original y agregalo de nuevo: si se modifica en la unidad, MIIA no la usa. Para sacarla, destildala en la misma página. Se pueden tener hasta 12.

**MIIA no revisa qué hace un script ajeno.** Agregá solo los tuyos o los de alguien de confianza. Siempre pide autorización antes de usarlos. En Tails no se usan.

## Herramientas por área (2026-12-09)

`/intenciones` las muestra agrupadas, con frases de ejemplo y si piden autorización. Las que escriben (R3) piden siempre una carpeta en **otro** disco y nunca sobreescriben.

- **Red:**
  - a qué switch y puerto estás conectado (LLDP/CDP, escucha sin enviar nada);
  - consola serie para configurar un switch (MIIA te dice cómo abrirla; los comandos los escribís vos);
  - latencia y pérdida;
  - redes Wi-Fi;
  - equipos en la red (nmap, solo redes privadas ≥ /22).
- **Forense:**
  - hash de un disco;
  - copia forense con sha256 y verificación (Python, sin `dd`);
  - revisión rápida de un Linux o un Windows montado;
  - línea de tiempo con Sleuth Kit (solo Kali).

  Para evidencia, montá el disco en solo lectura: las herramientas avisan si está con escritura.
- **Recuperación:**
  - archivos borrados con PhotoRec;
  - respaldo de una carpeta con rsync (sin `--delete`, sin `.ssh` ni claves);
  - reinstalar GRUB: R4, solo desde `/experto` y con `policy.allow_destructive`. No toca la NVRAM ni un `BOOTX64.EFI` existente.
- **Discos:**
  - revisar el sistema de archivos de una partición sin modificar nada (NTFS, ext4, FAT, exFAT, btrfs, XFS);
  - repararlo solo con las correcciones automáticas seguras (R3: `ntfsfix -d`, `e2fsck -p`, `fsck.vfat -a`, `fsck.exfat -p`). Nunca repara btrfs ni XFS, nunca fuerza `e2fsck -y` y se niega si la partición está montada. Para NTFS, después conviene `chkdsk /f` desde Windows;
  - qué ocupa el espacio de un disco montado: carpetas y archivos grandes, temporales, papelera, cachés. Solo informa: MIIA no borra.
- **Red:** poner o quitar una IP fija (solo privada) o pedir DHCP en la placa, por ejemplo para entrar a la gestión de un switch (R3). Vale solo para la sesión live; denegado en Tails.
- **Hardware:** batería (salud y ciclos).

Con la IA activa, `/explicar` le pide al modelo que explique el último resultado en lenguaje claro y sugiera hasta tres próximos pasos del catálogo. La explicación puede equivocarse y nunca ejecuta nada (ADR 0011).

Las rutas que piden estas herramientas tienen que estar bajo `/mnt`, `/media` o `/run/media`.

## Limitaciones conocidas del MVP

- La memoria registra hechos (`observed`) y lo que el usuario confirma. Sin IA no hay diagnósticos `proposed` ni soluciones sugeridas: las soluciones las anota el usuario con `/memoria solucion`.
- "Usar como referencia" una experiencia anterior, por ahora, solo la muestra. En la Fase 4 se le pasa al modelo como contexto no confiable.

- Sin IA local: la conversación usa palabras clave (`/intenciones` muestra cuáles). La IA llega en la Fase 4.
- Solo herramientas de lectura (R0/R1). Nada modifica el sistema ni los discos.
- Rocky boot y HBCD PE no están soportados (ver `compatibility-matrix.md`).
