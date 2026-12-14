[English](bitacora.md) · **Español**

# Bitácora

Registro de lo hecho, por fecha, con lo que se probó, lo que se encontró y lo que quedó pendiente. Los detalles técnicos están en los documentos enlazados; acá queda el hilo.

## 2026-12-14: segunda vuelta en el equipo real, y correcciones

Martín probó con el pendrive de 128 GB (Arch 7.3.6, Qwen3-8B), recién actualizado. Revisado con sus 16 fotos, la auditoría y la base del pendrive (íntegra). 585 tests. Paquete rearmado, sha256 `0b780243…0b6718a`.

**Anduvo bien:** revisión de un Windows apagado (12), equipos de la red (20), ruta a 8.8.8.8 (24), montar particiones y la IA (lista en 275 s). Quedaron sin correr `buscar_archivos.sh`, la 42, la 48 y `/explicar`.

### Fallas encontradas y corregidas

1. **`/experto` mostraba la lista solo la primera vez.** Ahora sale siempre; con `/experto 27` se va directo. «Mostrame las herramientas» también la muestra.
2. **El pendrive se desconectó del USB** (`error -110`) mientras PhotoRec guardaba en él, y MIIA informó «ok, 0 archivos». Había 17 011 guardados. Ahora es un error que lo explica, y la lista avisa que para guardar mucho conviene otro disco.
3. **Ctrl+C cerraba MIIA** en lugar de cortar la herramienta. Ahora corta la herramienta y vuelve. Si está modificando algo, avisa y hay que repetirlo.
4. **Montar una partición en medio de una pregunta** volvía a la misma lista, y se montaba una y otra vez. Ahora se usa la que se acaba de montar; si hace falta un archivo, se abre.
5. **Un comando escrito en una pregunta** (`/experto`) se tomaba como una ruta. Ahora cancela y se atiende.
6. **Poner una IP (19)** aceptaba «8.8.8.8» como placa, una IP sin máscara y una puerta de enlace de otra red. Ahora se rechazan al escribirlos.
7. **Equipos de la red (20)** ofrecía una «red» de un solo equipo, con «-1 direcciones».
8. **Velocidad (27):** la IP para el otro equipo aparecía recién al terminar los 5 minutos. Ahora se ve mientras espera (`output.live` en el manifiesto). También dice cuándo el otro equipo no tiene iperf3.

### Encontradas al probar las correcciones en la VM

- **Con `sudo`, cortar una herramienta la dejaba viva** (también al vencer el tiempo): `sudo` ignora la señal o muere solo. Ahora se corta el grupo entero con la misma autorización.
- **Con el destino lleno, PhotoRec queda en un ciclo sin fin.** MIIA vigila el espacio, lo corta antes de los últimos 20 MB y lo dice.

### Cómo se probó

En `miia-ventoy`, con el disco inmutable (Arch 2026.12.01): los 585 tests; Ctrl+C como usuario y con `sudo`; PhotoRec con destino sano, lleno y desconectado (`scsi_debug`), y la interfaz con teclado real.

### El pendrive

Después de la desconexión, Windows pidió revisarlo. La revisión no encontró problemas, y los 1184 archivos de MIIA y los tres modelos coinciden con los originales. No se compararon las ISO. Quedó `recuperado-20261214-011740/` (2,2 GB), con archivos recuperados del disco de Windows.

Después se actualizó con el paquete nuevo y se verificó: runtime igual al del instalador, firma válida, modelos intactos, y la base y la herramienta propia sin cambios.

### Prueba en una notebook con Celeron N3350 y 4 GB (Kali, pendrive de 128 GB)

Primera prueba en un equipo con batería, Wi-Fi y tan poca RAM. Revisado con las fotos de Martín.

**Anduvo bien:** arranque y firma, `/experto` siempre con la lista, Ctrl+C corta la herramienta sin cerrar MIIA, chequeo general (batería incluida), Wi-Fi (RTL8xxxu, USB), inventario y prueba de superficie rápida del pendrive (3 min, sin sectores ilegibles). El modelo Lite arrancó con 2,7 GB libres.

**Fallas corregidas:**

- **El asistente podía borrar herramientas propias:** al volver atrás y elegir otro disco, la lista del primero reemplazaba a la del segundo. Ahora, además, la confirmación dice cuáles se sacan. El pendrive volvió sin `buscar_archivos.sh`. Leído después: el instalador dejó el índice vacío en la actualización de las 00:52. No se puede saber si fue por esta falla o porque quedó destildada. Con un solo pendrive también pasaba: elegir «Empezar de cero», volver atrás y elegir «Actualizar». Con la ventana real y un disco simulado, la actualización directa conserva el tilde.
- **SMART en una eMMC:** terminaba en error y mostraba el JSON entero. Ahora dice que esas memorias no informan SMART.
- **Wi-Fi:** un error ajeno salía como error del driver, porque «b43» aparecía dentro de una dirección de memoria.
- **`/IA INICIAR`:** los comandos ya no distinguen mayúsculas.
- **`/explicar` con el Lite:** no terminó en 5 minutos. El mensaje ahora lo dice claro. Corría en la GPU integrada (Intel HD 500, Vulkan), no en la CPU: falta medir si en un equipo así la CPU es más rápida.

**Pendrive leído en solo lectura:** base íntegra, runtime igual al paquete anterior. Hay una carpeta `FOUND.000` con 40 fragmentos de una reparación de Windows; varios son del informe de PhotoRec, que se cortó cuando el pendrive se desconectó el 2026-12-13. Windows volvió a registrar un reintento de lectura o escritura en el disco.

**Segunda vuelta, ya corregido (Arch 2026.12.01, misma notebook):** SMART en la eMMC da una explicación corta, Wi-Fi sin el error ajeno, `buscar_archivos.sh` encontró las ISO del pendrive y la prueba de superficie completa de la eMMC (61,9 GB) tardó 5 min, sin sectores ilegibles. La actualización conservó la herramienta propia. Los comandos en mayúsculas, solo con tests.

### Página web (borrador) y repo público

- El repo pasó a ser público. La CI está en verde hasta `1572aaf`, y `Instalar-MIIA.exe` terminó bien con el arranque normal.
- Borrador de la página en `web/`: HTML y CSS, sin scripts, fuentes ni pedidos a terceros. Dice qué hace y qué no hace MIIA. La tabla de distros sale del README.
- La imagen del pendrive es un render propio hecho para la página, con el logo de MIIA.
- Vista en el navegador en escritorio, tablet y celular. Sin publicar.
- El botón baja el zip directo del release `v0.1.0`, que todavía no existe.
- Preparado para publicar: fuentes de terceros bajadas y verificadas (206 archivos) y paquete rearmado con el aviso de las fuentes en `LEEME.txt`, sha256 `885a647d…5176019c`. 591 tests.

### Beta 0.1.0 publicada

- Release `v0.1.0` en GitHub, como versión preliminar. Los dos zips se bajaron desde los enlaces de la página y son iguales a los originales.
- Página en `https://toolkit.miiaia.com/`, en Cloudflare Pages (carga directa de `web/`). Se quitó el flujo de GitHub Pages, que no hizo falta.
- Cloudflare agrega a la página un script propio contra bots: `web/` no tiene scripts, pero la página publicada sí tiene ese.

### Inglés e instalador en un solo archivo

- **Inglés** (ADR 0031): unos 1500 textos en tres catálogos, comandos y pedidos en inglés, IA, instalador y página. MIIA sigue trabajando en español por dentro. 612 tests; `tests/test_i18n.py` falla si un mensaje nuevo no tiene traducción.
- **Probado en Arch** (VM temporal, ISO directa): una sesión entera en inglés. Encontró lo que los tests no veían: una plantilla demasiado general («{} en {}») que traducía a medias, y títulos sin traducir. Corregido y probado de nuevo: solo quedan en español los nombres de archivos y etiquetas de disco.
- **Instalador en un solo archivo** (ADR 0032), pedido por Martín: la página ya no da un zip.
- **`.exe` probado por Martín** en el pendrive de 125 GB, en inglés: instaló bien, conservó la herramienta propia y guardó el idioma. Falla encontrada: la última página salía vacía si llegaba con la ventana minimizada (el texto quedaba con ancho cero). Reproducida y corregida.
- **Inglés en la notebook** (Arch, Celeron, 4 GB): arranque, `/help` y herramienta propia bien. Fallas corregidas: las preguntas de la memoria solo aceptaban «s» y no «y», y el aviso de root del lanzador salía en español.
- **Página:** lista simple de distros, título nuevo, versión en inglés en `/en/` y paso a paso en `pagina-web.md`. Al cambiar el CSS, Chrome usaba el viejo: ahora lleva `?v=`.

### Beta 0.1.1 publicada

- Release `v0.1.1` (versión preliminar): `.exe`, `.sh` y fuentes de terceros. Bajados desde los enlaces públicos: iguales a los originales.
- Página actualizada en `toolkit.miiaia.com` y `toolkit.miiaia.com/en/`, con la descarga directa de cada instalador.

## 2026-12-13 (noche): herramientas propias, Tails, persistencia y Windows PE

Martín pidió que cada usuario pueda agregar sus herramientas desde el instalador y que la IA las pueda llamar ([ADR 0029](adr/0029-herramientas-propias.es.md)), y probar los tres entornos pendientes. 571 tests. Instalador rearmado, sha256 `9d20347f…c54e31`.

### Herramientas propias

- Un archivo `.sh` o `.py` con un encabezado (formato en [usage.md](usage.es.md)), en `MIIA/herramientas-propias/`. Página nueva en el asistente y paso nuevo en el modo texto. El paquete trae un ejemplo en `ejemplos/`.
- **Windows:** la página y el selector de archivos, recorridos con clics en la ventana real, en simulación (sin escribir). La copia a la unidad está probada solo con tests.
- **Arch vía Ventoy con Qwen3-4B:** la IA eligió las dos herramientas de prueba con frases que no están en sus palabras («contame cuantos modulos del nucleo hay cargados», «quiero contar los archivos por tipo»). MIIA avisó que no las revisó, pidió la carpeta y la autorización, y corrió una como root y otra sobre la unidad.
- **Hallazgo:** «que es un modulo del kernel?» también eligió la herramienta en lugar de conversar. No corrió porque no se autorizó. Es el mismo tema abierto de «¿qué es una partición?».

- **Pendrive de 128 GB:** Martín lo actualizó con el asistente y agregó `buscar_archivos.sh`, un script de prueba. Revisado en solo lectura: runtime igual al paquete, firma válida y la herramienta registrada. Falta usarla en el equipo.

### Ícono del instalador

`Instalar-MIIA.exe` reemplaza al `.cmd`, que queda como `Instalar-alternativo.cmd` ([ADR 0030](adr/0030-lanzador-con-icono.es.md)). 572 tests. Paquete rearmado, sha256 `62bbf79b…e945ea`; el runtime es el mismo que tiene el pendrive. Probado: el ícono y el aviso cuando faltan archivos. Falta abrir el asistente con él y aceptar el permiso.

### Las tres pruebas, en `miia-ventoy` (modo inmutable; el pendrive no cambió)

- **Tails 7.11:** sin contraseña de administrador y sin conectarse a Tor, con MIIA bajada a `/tmp`. Firma verificada, 33 herramientas disponibles de 51, memoria e informes en RAM. La latencia (red activa) y la herramienta propia, denegadas.
  - Tarda unos 5 minutos en mostrar la bienvenida.
  - Sin probar: con contraseña de administrador y desde la unidad montada.
- **Persistencia (M3):** Arch 2026.12.01 (`vtoycow`) y Kali 2026.3 (`persistence`), con archivos `.dat` de 512 MB creados desde Arch. Ventoy pregunta en cada arranque, con la persistencia ya marcada. Los archivos dejados en `/etc` y en la carpeta del usuario siguieron después de reiniciar.
  - **Error encontrado y corregido:** MIIA decía «Persistencia: no», porque miraba la línea del kernel y Ventoy no la cambia. Ahora mira dónde está la capa de escritura de `/`. Comprobado en las dos.
- **Windows PE (Hiren's):** la inyección M4 descomprime en `X:` y ejecuta `VentoyAutoRun.bat` sola, antes del escritorio. El Python embebible 3.14.11 corre con todos los módulos que se probaron (`ssl`, `sqlite3`, `ctypes`…), como SYSTEM. MIIA abre, verifica la firma y conecta la base (en `X:`, RAM).
  - **No sirve todavía para trabajar ahí:** las herramientas son de Linux. Faltan el adaptador y las herramientas para Windows.
  - Error menor: `forensics.disk_image` figura como disponible, porque está escrita en Python.

## 2026-12-13: las 50 herramientas, una por una, en el equipo real

Martín recorrió la lista de `/experto` en su PC (Arch, kernel 7.3.6, arranque BIOS, pendrive de 128 GB, Qwen3-8B). Revisado con sus 52 fotos; la auditoría del pendrive coincide, y la base está íntegra. Su opinión: en general, muy bien.

- **Terminaron bien (28):** 1, 4, 13 a 18, 21, 22, 25, 26, 28, 34, 35, 37 a 47, 49 y 50. La 45 leyó el NVMe entero (1024 GB en 12 min 48 s, sin bloques ilegibles).
- **No correspondían, y MIIA lo dijo (8):** 3 (falta `gdb`), 5, 6 y 33 (mismo disco o disco montado), 9 (no es un Linux), 11 (partición sin sistema de archivos), 29 (sin Wi-Fi) y 36 (sin reglas YARA).
- **Fallaron sin red (4):** 19, 24 (además, con «1» como destino), 27 y 48.
- **Sin completar (7):** 2, 7, 8 y 10 (piden un archivo), 20 (sin red), 23 y 30.
- **No se corrieron (3):** 12, 31 y 32.

### El equipo sin red

- La placa tenía enlace, pero ninguna IPv4, **antes** de usar la herramienta 19, la primera que puede cambiar la red. Pedir DHCP no obtuvo dirección y el enlace estaba a 10 Mb/s.
- Horas después, en Windows, la misma placa negocia 1 Gb/s y tiene IP.
- Martín cree que cerró el puerto del router. Es compatible con lo que se ve, pero las fotos no lo prueban. Ninguna herramienta de MIIA configura el router.
- Las herramientas de red quedan sin probar con una red que funcione.

### Fallas encontradas

1. Pedir un archivo (2, 7, 8 y 10) ofrece solo carpetas, y elegir una siempre da error: hace falta poder recorrerlas.
2. `storage.mount` con `mode=escritura` sobre una partición ya montada en solo lectura contesta «ok, no hace falta montarla otra vez», y sigue en solo lectura.
3. `storage.fs_repair` y `storage.mount` con escritura aceptan la `VTOYEFI` de la propia unidad de MIIA. No hubo daño a la vista (`fsck` no encontró errores), pero no debería ofrecerse.
4. Un destino marcado «MISMO DISCO: elegí otro» se puede elegir igual, y recién se rechaza después de pedir el nombre y la autorización.
5. Sin red, los mensajes no ayudan: la 19 no menciona el enlace a 10 Mb/s, la 27 pregunta si el otro equipo espera, y la 48 intenta bajar paquetes y muestra los errores de cada espejo.
6. `network.dns_config` repite la lista de interfaces y no dice que no hay servidores DNS.
7. «Como activo la ia» no se reconoce.
8. `/experto` reimprime las 50 herramientas cada vez.
9. Menores: la 42 ofrece un disco USB y muestra un aviso de `nvme` en inglés; la 1 muestra líneas `[33B blob data]`.

10. En el registro: la captura de paquetes (23) falló porque el destino estaba montado en solo lectura, y el mensaje no lo decía.

Se repitieron tres de la lista anterior: `/explicar` después de cancelar, los discos en JSON y las reglas YARA.

### Corregido

- **La unidad de MIIA, protegida** (`miia_on_own_drive` en `common.sh`): no se repara, no se monta con escritura y no se le instala GRUB. Lo de GRUB apareció al revisar: `recovery.grub_repair` la aceptaba y le habría borrado el arranque.
- **Montar:** si la partición está en solo lectura y se pide escritura, se vuelve a montar (solo lo que montó MIIA, sin forzar) o termina con error.
- **Destinos:** el mismo disco y lo montado en solo lectura se rechazan al elegirlos, y se vuelve a preguntar (`inventory.destination_problem`).
- **Archivos:** elegir una carpeta la abre. Se recorre con números, con las mismas raíces y exclusiones.
- **Sin red:** 19, 24, 27 y 48 dicen la causa probable, y la 48 no intenta bajar nada. `dns_config` dice si no hay servidores. Un destino como «1» se rechaza.
- **Pantalla:** los discos en forma de árbol, la conclusión del informe siempre visible, y `/experto` lista una sola vez (`/experto 37` va directo).
- **Charla y memoria:** «cómo activo la ia» y «me das los comandos» se entienden; «qué podés hacer para ver si tengo virus» ya no es charla; las experiencias de otra intención necesitan más parecido.
- **`/explicar`:** dice si lo último se canceló, explica los rechazos de una herramienta, y se le aclara al modelo que «ok» es solo que el programa corrió (esto último, sin probar con el modelo).
- **Menores:** la 42 ofrece solo NVMe y filtra el aviso en inglés; la 1 muestra el mensaje completo; el firewall avisa si no hay reglas; YARA dice que la unidad no trae reglas.

Probado en la VM `miia-ventoy` (Arch 2026.12.01 desde el USB real, disco inmutable) con el runtime firmado: 544 tests y cada protección, con la partición de arranque del USB y un disco falso de `scsi_debug`. La falta de red se simuló con `unshare -n` y programas de reemplazo. Sin probar: la salud del NVMe y el DHCP en el equipo real, y las herramientas de red con una red que funcione.

El mismo día se actualizó el pendrive de 128 GB con ese runtime: firma y copia verificadas; datos, modelos e ISO sin cambios, y la partición de arranque con sus valores correctos.

### Licencias y README

- Revisadas las licencias del paquete (`licencias.md`). Faltan tres cosas antes de publicar: las fuentes de los programas GPL en el mismo release, los avisos de lo que traen adentro nvme-cli y Rizin (estáticos), y decidir sobre Volatility 3, cuya licencia alcanza a la herramienta que lee sus resultados. Martín eligió la doble licencia para esa herramienta (ADR 0028).
- `deploy/stage_sources.py` lista y baja las fuentes exactas. Probado listando contra snapshot.debian.org (58 fuentes, 211 MB); bajadas el mismo día (206 archivos, 258 MB), verificadas y después borradas del disco. Los hashes quedaron en `deploy/licenses/FUENTES.sha256`.
- nvme-cli y Rizin traen adentro bibliotecas cuya fuente va aparte (json-c, libarchive, zlib, glibc y musl). `deploy/stage_notices.py` arma los avisos, que ya van en el paquete. Instalador rearmado. La lista de lo que sigue, en `pendientes.md`.
- README reescrito: estaba en la Fase 5 y no mencionaba el instalador.
- En GitHub queda solo `main`. La rama borrada tenía dos commits de la memoria cifrada, retirada por el ADR 0017.

## 2026-12-12: el instalador, probado en un pendrive real

Martín decidió las opciones recomendadas: Python embebible oficial en Windows, solo discos USB, M3 para después y Windows PE después del instalador (ADR 0024).

- **Instalador** (`installer/`): elige el disco, baja y verifica lo que falta, instala Ventoy, copia MIIA y muestra el estado de las ISO.
  - `disks.py`: solo ofrece discos USB y dice por qué rechaza los demás. Justo antes de borrar, relee los discos.
  - `ventoy.py`: Ventoy 1.1.19 fijo, con su herramienta oficial. El resultado se confirma leyendo el disco.
  - `download.py`: solo https, con reanudación y SHA-256.
  - `package.py`: el paquete tiene un manifiesto firmado que cubre todos los archivos.
  - `setup_drive.py`: copia con nombre temporal y hash, y el runtime cambia de una vez. No toca la memoria, la configuración ni las ISO.
- **Paquete** (`deploy/make_release.py`): 77,6 MB, reproducible. No incluye Ventoy ni modelos.
- **`ventoy.json` con comodines siempre:** también en una unidad sin ISO, así lo que se copie después recibe `miia`.
- **La `E:` no era otro pendrive.** Windows mostró la partición de arranque del USB de Ventoy como una unidad aparte y se formateó por error (pasó a exFAT, tipo `7`). El USB quedaba en `grub>`.
  - Se reparó con las funciones del instalador: los 1342 archivos, iguales, y el menú de Ventoy volvió a aparecer en la VM.
  - De ahí salieron tres cambios: reconocer Ventoy por la disposición de las particiones y no por la etiqueta (si no, se hubiera ofrecido borrar el disco), ofrecer la reparación, y reponer el tipo `EF`, que Ventoy para Windows no repone.
- **Pendrive de 8 GB, de punta a punta:** Martín lo instaló a mano con `Instalar-MIIA.cmd`. Arranca en BIOS y en UEFI (primera prueba en UEFI) y MIIA funciona. Al conectarlo, ese pendrive apareció una vez como «2307 PRAM», con 0 bytes: es un problema suyo, y el instalador ahora lo explica.
- **Error encontrado en la IA:** las instrucciones para el modelo crecieron con las 50 intenciones y ya no entraban en el perfil Lite (ni en el Medium, cuando hay recuerdos). `llama-server` respondía 400 y MIIA seguía con reglas.
  - Contexto a 6144 en Lite y Medium; `/explicar` reserva 2400 tokens (necesitaba unos 1900, más el pedido, y reservaba 1400).
  - MIIA muestra el motivo que da `llama-server`, y dos tests comprueban que el catálogo entero entre en cada perfil.
  - **Probado en Arch desde el pendrive actualizado** (VM con 4 núcleos, sin AVX): la IA queda activa en 213 s y `/explicar` contesta. El modelo Lite elige mal la tarea en pedidos simples: ante «cuanta memoria ram libre tiene este equipo?» revisó los servicios fallidos, y antes, con «no tengo internet», no eligió ninguna. Falta medirlo con el set de evaluación; las reglas aciertan 137 de 138.
  - **Con el modelo Lite, ahora deciden primero las reglas** (ADR 0025, decisión de Martín): la IA contesta solo lo que no reconocen, y `/explicar`. Con Medium y Advanced no cambia nada. Solo tests: falta verlo en una distro.
- **Actualización sobre una unidad ya instalada:** Martín corrió el instalador de nuevo en el mismo pendrive, con la opción que no borra. Quedó el runtime nuevo (el anterior, en `runtime.old`), y el modelo y la ISO, iguales.
- **Asistente con ventanas** (pedido de Martín, ADR 0026): se elige el disco, la IA, la carpeta y las ISO con clics, sin escribir nada.
  - Los pasos de la instalación se separaron de las preguntas (`flow.Engine`). `wizard.py` arma las páginas, y las dibujan `ventanas.ps1` (Windows Forms) y `gtk_ui.py` (GTK 3).
  - Borrar ya no pide escribir el nombre del disco: hay que tildar una casilla que lo nombra para habilitar el botón.
  - **Primera instalación desde Linux**, en una VM con un disco USB virtual vacío de 8 GB: Mint 22.3 (doble clic en `instalar.sh`, «Run») y Fedora 44 (Wayland, con `pkexec`). Se probaron los cuatro caminos: disco vacío, actualizar MIIA, empezar de cero y actualizar también Ventoy. En todos, los 1180 archivos quedaron iguales a los del paquete, y las ISO copiadas, también. La unidad resultante arranca en BIOS y en UEFI.
  - Mientras trabaja, el instalador evita que el equipo se suspenda (`systemd-inhibit` en Linux, `SetThreadExecutionState` en Windows). Salió de ver a Fedora apagar la pantalla en plena copia.
  - Error encontrado al probar la ventana de Windows: la lista de ISO avisaba un cambio cuando su página ya no existía. Corregido.
  - El estado de una ISO de GParted o Puppy decía «probada» para cualquier versión. Ahora nombra la que se probó.

### Equipo real con el pendrive del instalador (2026-12-12)

Martín arrancó su PC (Ryzen 5 5600GT, 16 GB) con el pendrive de 8 GB: Arch 2026.08.01 vía Ventoy 1.1.19 y la IA Lite en CPU.

- **Primera escritura real en la unidad:** el informe, la auditoría y la base quedaron guardados, y la base pasa `integrity_check`.
- **Reglas primero (ADR 0025):** la memoria, la red y el estado del disco los resolvieron las reglas, bien. SMART del NVMe, correcto.
- **Error encontrado:** con lo que las reglas no reconocen, el modelo Lite elegía servicios fallidos en lugar de conversar («para que sirve linux», «que comando uso para resetear la compu»).
- **Copia forense al mismo disco, rechazada:** el origen era el NVMe y el destino, una de sus particiones, montada en solo lectura.
- **Opinión de Martín:** anduvo bastante bien; falla cuando le preguntás de Linux.

### El modelo chico solo conversa (2026-12-12, ADR 0027)

Martín aprobó el arreglo de esa falla.

- **Con el Lite, la IA ya no ve la lista de tareas:** solo puede devolver texto. Tampoco recibe los recuerdos, que le repetían la elección equivocada.
- **Las reglas toleran errores de tipeo** («harwared», «disko», «interent») y MIIA muestra qué entendió. Solo se usa si el pedido no coincide con nada: el set de evaluación sigue en 137 de 138.
- **«Resetear la compu» o «apagá el equipo»** hacen lo mismo que `/reiniciar` y `/apagar`, con confirmación.
- **Probado con el modelo real** en una VM con Arch, en tres pasadas: ninguna pregunta terminó en una tarea. De ahí salieron tres cambios: las respuestas largas terminan en una oración completa, las instrucciones dicen que el tema es computación («qué es un paquete» lo contestó como un envío) y ya no nombran Internet.
- **Primera escritura del asistente de Windows en un disco real:** Martín actualizó el pendrive de 8 GB con el paquete nuevo y sumó la ISO de Rocky 10.2 (boot).
  - Revisado después en solo lectura: el runtime es igual al del paquete y su firma es válida, el modelo tiene el hash correcto, las dos ISO son iguales a las originales y Ventoy está sano.
  - La base, la auditoría y el informe de la prueba anterior quedaron sin cambios. El runtime anterior está en `runtime.old`.
- **Pendiente:** verlo en el equipo real. Una pregunta que nombra algo del catálogo («¿qué es una partición?») sigue ejecutando la revisión. `--eval-intents llm` cuenta una respuesta `chat` como error cuando se esperaba `none`: hay que corregirlo antes de medir el Lite.

### Ícono propio en el instalador (2026-12-12)

Martín pidió que en la ventana y en la barra de tareas no se vea el ícono de PowerShell.

- **El ícono** es una «M» hecha como una red, con el nodo del medio encendido. Lo dibuja `deploy/make_icon.py` (solo stdlib): `installer/miia.ico`, de 16 a 256 píxeles, y `installer/miia.png`. También aparece en el panel lateral.
- **En la barra de Windows no alcanza con el ícono de la ventana:** el botón seguía mostrando el de PowerShell. `installer/taskbar.py` le da identidad propia (`System.AppUserModel.ID`). Lo hace el motor, porque `ventanas.ps1` solo puede dibujar.
- **Visto** en Windows 11, abierto desde el paquete, y en Mint 22.3 (VM), los dos en simulación. Sin probar en Wayland (Fedora, Ubuntu): ahí el escritorio no suele tomar el ícono de la ventana, y se vería solo en el panel lateral.
- **No se puede:** ponerle ícono a `Instalar-MIIA.cmd` en el Explorador. Windows no lo permite en los `.cmd`.

### Equipo real con el pendrive de 128 GB y el modelo Advanced (2026-12-12)

Martín probó en su PC: Arch con kernel 7.3.6 vía Ventoy, Qwen3-8B en CPU y el runtime de hoy. Revisado con sus fotos y la auditoría del pendrive. Su opinión: en general, bien.

- **Anduvo:** «para que sirve linux» se contestó como charla; «que comando uso para reiniciar la compu» explicó cómo salir; «harwaware» dio el informe del equipo; SMART, discos, espacio, chequeo general y firewall, bien. Montó tres particiones del NVMe en solo lectura, incluida la de Windows. La IA tardó 277 s en quedar lista (184 de verificar el modelo).
- **No se probó** el modelo Lite solo conversando (ADR 0027): en este pendrive MIIA eligió el Advanced. Falta, en el Kingston.
- **Fallas para corregir:**
  1. «Que podes hacer para ver si tengo virus» muestra la presentación de MIIA: alcanza con que la frase contenga «qué podés hacer».
  2. La búsqueda de malware pide una carpeta con reglas YARA, pero la unidad no trae ninguna ni MIIA explica de dónde sacarlas. Sin reglas no sirve para buscar virus.
  3. `/explicar` después de un error contesta «todavía no hay un resultado para explicar».
  4. `/explicar` dijo que el firewall está «en estado ok», cuando no hay reglas y todo está permitido.
  5. El modelo pasó `device: disco` y se mostró un error antes de la lista: `grounded` acepta la palabra porque está en el pedido.
  6. «Que equipo tiene este dispositivo» y «me das los comandos» terminaron en «no encontré una tarea», también con el Advanced.
  7. Los discos se muestran en JSON crudo.
  8. «El sistema tiene malware» ofreció experiencias anteriores que no tenían relación.
- **Pendiente:** probar las 50 herramientas una por una.

### Próximos pasos (2026-12-12)

- Corregir las fallas de la prueba en el equipo real y ver el modelo Lite en el Kingston.
- Después, una página web sencilla para descargar el instalador desde GitHub. Antes de publicar falta revisar licencias, hacer público el repo y crear el primer release. La lista está en `roadmap.md`, Fase 6.

## 2026-12-11: Fedora 45 vía Ventoy y unidad actualizada

- **Ventoy 1.1.19 en el USB.** Con Ventoy 1.1.17, Fedora 45 no arrancaba (ver la matriz). Martín actualizó el USB con Ventoy2Disk ("Update"). Antes, el zip oficial se verificó contra el SHA-256 publicado en el release.
  - La partición de datos quedó intacta: las ISO, `ventoy.json` y `MIIA/` siguen ahí.
  - Desde esta versión, la partición aparece como `/dev/mapper/VentoyPart` en Arch y Fedora; con la 1.1.17 se llamaba `sda1`. MIIA la detecta igual, porque lee los dm de `/sys`.
  - Para arrancar la VM otra vez hizo falta `VBoxSVC` elevado (procedimiento de `vm-testing.md`).
- **Fedora 45 arranca vía Ventoy 1.1.19**, pero no aparecía `miia`. La causa es que `distro/rhel7/hook.sh` de LiveInjection copia su hook a `/lib/dracut/hooks/pre-pivot`, una ruta fija. Ventoy trata a Fedora como `rhel7`, y dracut 111 guarda los hooks en `/var/lib/dracut/hooks`. LiveInjection v1.2 es la última versión y no lo corrige.
  - `deploy/build_injection.py` lo parchea (segundo cambio, anotado en el NOTICE): la carpeta se elige como en `distro/dracut/hook.sh` del mismo release. Tests en `tests/test_build_injection.py`.
  - Se probó en la VM sin escribir en el USB. Desde Arch (root) se cambió el paquete en la partición de Ventoy, que va al disco diferencial del modo inmutable, y se reinició **desde adentro** del sistema invitado. Así el diferencial no se descarta; al apagar la VM sí se descarta.
  - En Fedora aparecen `miia` y el ícono "MIIA SysToolkit" en GNOME. MIIA arranca desde el ícono: adaptador `dracut_live`, firma verificada, base conectada y memoria persistente. Fedora 45 trae OpenSSL 4.0.3, así que la IA usa el OpenSSL 3 de la unidad.
- **Persistencia mal detectada en Fedora 45.** dracut 111 crea `/run/overlayfs` como enlace a `/run/initramfs/overlay/overlayfs`, aunque el overlay esté en RAM. El adaptador tomaba cualquier enlace como persistencia. Ahora solo lo toma si el destino no está en `tmpfs` o `ramfs` (`adapters/base.fstype_at`), con tests.
- **`sudo` en Fedora 45.**
  - `liveuser` no tiene contraseña (`passwd -S`: NP) y PAM la acepta vacía (`nullok`). `sudoers` no tiene `NOPASSWD`. Entonces `sudo` autoriza sin preguntar, pero esa autorización vale solo para la terminal donde se dio.
  - El ejecutor de MIIA lanza las herramientas en una sesión nueva, sin terminal, y ahí `sudo -n` falla con "a password is required". Por eso, en la prueba de los programas portables en Fedora 45, todas las herramientas de root dieron error.
  - Los 18 programas arrancan (glibc 2.44, Python 3.15), y las herramientas sin root dieron lo esperado, incluida la pila de un core con GDB.
  - En la VM se probó que, con un grupo de procesos propio en la misma sesión (`process_group=0`), `sudo -n` anda: uid 0, sin colgarse.
- **Unidad actualizada (con aprobación de Martín, VM apagada):**
  - `ventoy/miia_injection.tar.gz` con el parche de `rhel7`; el anterior quedó como `miia_injection.tar.gz.anterior`. Se armó a partir del paquete anterior, que salió del release oficial v1.2: mismas entradas, mismo lanzador y NOTICE nuevo.
  - `MIIA/runtime` firmado: 162 archivos, la misma huella, firma verificada en `D:`.
  - `MIIA/portable/linux-x86_64`: los 985 archivos del catálogo, verificados en `D:`. Se habían colado 352 `.pyc` de pruebas en el host y se sacaron.
- **Pendiente para la próxima jornada (pedido de Martín):**
  1. `sudo` en Fedora:
     - el ejecutor usa grupo propio sin sesión nueva cuando eleva;
     - `session._ensure_sudo` vuelve a probar `sudo -n true` antes de cada paso con root (la autorización vence y la detección del arranque puede quedar vieja) y, si falla, corre `sudo -v`, que en Fedora live autoriza sin preguntar;
     - "a password is required" pasa a `insufficient_privilege`;
     - después, repetir la prueba de los programas portables en Fedora 45.
  2. Rearmar la inyección desde el release oficial con `build_injection.py` y comparar el SHA-256 con el de la unidad.
  3. Probar Fedora 45 en la PC real: según el issue de Ventoy, con Secure Boot puede fallar.

### Segunda parte del 2026-12-11: sudo en Fedora y plan con Martín

Pedido de Martín: arreglar `sudo` en Fedora, rearmar la inyección, cerrar los pendientes de las fases 5 y 6 en `miia-ventoy` (él la levantó como administrador) y, con todo confirmado, armar el **instalador**. La idea es que cualquiera pueda preparar un pendrive, un SSD o un disco externo: el instalador prepara el entorno, instala Ventoy y todo lo de MIIA, y el usuario agrega las ISO que quiera.

- **Hecho: `sudo` en Fedora.**
  - `core/executor`: cuando eleva, lanza la herramienta con un grupo de procesos propio en la misma sesión (`process_group=0`, función `_popen_kwargs`) y ya no con `start_new_session`. Así `sudo` ve la autorización de la terminal.
  - Si `sudo -n` sale con "a password is required", el resultado es `insufficient_privilege` (`_status`) y no un `error`.
  - `core/session._ensure_sudo` vuelve a probar `sudo -n true` antes de cada paso con root y, si falla, corre `sudo -v`. Si no se puede probar (sondeo sin comandos), vale lo detectado.
  - Tests en `tests/test_executor.py` (`SudoLaunchTests`) y `tests/test_session_tui.py`.
  - **Probado en la VM:** Fedora 45 vía Ventoy 1.1.19, desde el USB y sin trucos. `miia` está; en una terminal nueva `sudo -n` falla, `sudo -v` autoriza sin pedir contraseña, y con el código nuevo todas las herramientas de root dan lo esperado (`port-fedora45-sudo.log`).
  - **Falta:** copiar el runtime nuevo a `D:\MIIA`, con la VM apagada, y probar el flujo desde el ícono, con un paso de root en la TUI.
- **Hecho: inyección rearmada desde el release oficial** (`live-injection-1.2.tar.gz`, 945.460 bytes, SHA-256 verificado). Salió idéntica, byte a byte, a la que está en `D:` (`45afe5c1…1f69`), así que no hubo que escribir nada.
- **Hecho: captura real de Fedora 45 vía Ventoy** (`fx-fedora45-ventoy.tar.gz` en los resultados de la prueba). Falta pasarla a `tests/fixtures/roots/`.
- **Sigue, en este orden:**
  1. Ubuntu 26.10 vía Ventoy: capturar con `captura.sh` (ver `vm-testing.md`) y corregir `CasperAdapter`, que solo busca `boot=casper` y por eso Ubuntu 26.10 entra por el genérico. Fixture real y tests.
  2. Capturas reales de Clonezilla y Puppy (TrixiePup) vía Ventoy; probar Tails.
  3. Clonezilla en `ventoy.json` (`deploy/ventoy_config.py`), escribiendo en `D:` con la VM apagada. Probar una ISO que entre solo por comodín y otra solo por carpeta, cambiando `ventoy.json` dentro de la VM (Arch como root y reinicio desde adentro: no toca el USB).
  4. Persistencia opcional (M3) y Windows PE (pasos 2 a 6): consultar con Martín el alcance antes de empezar, porque son grandes. La "escritura real en la unidad" ya pasó en la PC de Martín: la base de `D:\MIIA\data` tiene sesiones de Kali y Arch de su equipo.
  5. Instalador (ADR 0018), con lo que pidió Martín. Para probarlo, un disco virtual vacío en una VM; nunca el disco 0 ni el USB `D:`.
  6. Documentar, correr todos los tests, actualizar `D:` (VM apagada) y commit cuando Martín lo pida.

### Tercera parte del 2026-12-11: casper, Puppy, Tails y `ventoy.json`

Todo en `miia-ventoy` (USB real, modo inmutable), con reinicios desde adentro del sistema invitado.

- **Ubuntu 26.10:** el cmdline es `BOOT_IMAGE=/casper/vmlinuz --- quiet splash`, sin `boot=casper`, y por eso entraba por el genérico. `CasperAdapter` ahora también lo reconoce por la squashfs montada en `/rofs` o por el kernel en `/casper/`. En la VM quedó `casper`, live sí, persistencia no. Al reiniciar, casper espera "Please remove the installation medium, then press ENTER" detrás del logo (Esc lo muestra).
- **Clonezilla 3.3.3-15:** `debian_live`, como se esperaba.
- **TrixiePup64 2606:** syslinux muestra varias veces "Fatal! Inconsistent data read from (0xE0)…" al cargar el initrd, pero arranca igual. Entraba por el genérico (live y persistencia `null`).
  - Adaptador nuevo `puppy`: lee `PUPMODE` de `/etc/rc.d/PUPSTATE`. El significado de cada modo se verificó en el `init` y el `rc.shutdown` de woof-CE. `--capture-fixture` ahora copia `PUPSTATE`.
  - En la VM: `PUPMODE=5`, live sí, persistencia no. Al apagar, Puppy ofrece guardar la sesión; se eligió "No".
  - En Puppy no se ofrece instalar entornos gráficos (`desktop_install` no lo incluye).
- **Tails 7.11 (`.img`):** arranca vía Ventoy. En la bienvenida, Alt+S. No se conectó a Tor, y aun así la red local (`10.0.2.2`) responde.
  - Adaptador `tails` (restrictivo), live sí, persistencia `null`, sin `sudo`.
  - No hay `miia` (Tails no está en `ventoy.json`). Sin contraseña de administrador, la partición de datos no se puede montar: `VentoyPart` es `dm-2`, sin enlace en `/dev/mapper`; udisks no conoce `dm-2`, y con `sda1` responde `NotAuthorized`.
  - No se probó con contraseña de administrador: la tiene que definir Martín.
- **Fixtures reales nuevos:** `ubuntu2610_ventoy_real`, `clonezilla_ventoy_real`, `puppy_ventoy_real`, `tails_ventoy_real` y `fedora45_ventoy_real`, con tests.
- **Clonezilla en `ventoy.json`:** `deploy/ventoy_config.py` suma la familia, solo la estable basada en Debian. Se probó dentro de la VM, desde Arch como root, cambiando el diferencial (no el USB):
  - el chequeo F5 de Ventoy da todo `[OK]`/`[*]`;
  - Clonezilla, **solo por comodín**: aparecen `miia` y el ícono, y MIIA arranca desde la unidad (`debian_live`, firma verificada, base conectada, 49/50);
  - Kali movida a `/MIIA-ISO`, **solo por carpeta**: aparece `miia`.
  - Falta escribir el `ventoy.json` final en `D:`, con la VM apagada y aprobación.
- **Instalador:** antes de empezar, Martín tiene que decidir cuatro cosas: cómo corre en Windows, qué discos ofrece, M3 y Windows PE.

## 2026-12-10: primera prueba en un equipo real (sin VM)

Martín arrancó Kali desde el USB Ventoy en su PC y usó MIIA directamente. Según el usuario, "anda de 10". Lo que se ve en las fotos de la pantalla:

- **Equipo:** AMD Ryzen 5 5600GT (12 hilos), 15848 MB de RAM (14266 MB disponibles), kernel 7.1.5+kali-amd64, monitor Acer, disco interno de 1 TB.
- **Lanzador `miia`:** funcionó. Avisó "hace falta montar /dev/dm-1; sudo puede pedir la contraseña del usuario live" y montó la unidad.
- **Banner:** Kali Rolling (`debian_live`), live sí, persistencia no, Ventoy sí, 29/30 herramientas, base de datos conectada y memoria persistente disponible.
- **IA:** con 14 GB disponibles eligió el perfil **Advanced (Qwen3-8B)**, por primera vez en hardware real. Se activó: en las fotos se ve el paso 1/3 y después `llama-server` corriendo y "MIIA: pensando…".
- **Memoria persistente:** guardó la experiencia #6 en la unidad.
- **`/explicar`:** MIIA lo ofreció después del resultado.

**Para revisar:**

- En la lista de procesos aparecen **dos `llama-server`** a la vez (9,5 GB y 4,8 GB de RSS) y dos `qterminal`. Martín confirmó que eran dos MIIA abiertas en dos terminales, cada una con su IA: no es un servidor huérfano. Conviene que MIIA avise cuando ya hay otro `llama-server` de MIIA corriendo, porque dos modelos juntos pueden agotar la RAM.
- "gracias" se interpretó como pedido ("no encontré una tarea que coincida"). Se podría responder a saludos y agradecimientos sin buscar una tarea.
- Falta anotar los tiempos de arranque de la IA y de `/explicar` en este equipo, y probar la revisión de un disco de Windows.

### Programas portables, 14 herramientas nuevas y pruebas vía Ventoy (2026-12-10)

- **Pedido de Martín:** completar el catálogo con las herramientas de GitHub que se habían mencionado y las de ingeniería inversa, antes de la Fase 7. Eligió paquetes oficiales verificados y reemplazar los programas gráficos pesados por equivalentes de consola.
- **Programas portables (ADR 0023).** La unidad lleva 18 programas en `MIIA/portable/linux-x86_64/` (122 MB, 985 archivos): ddrescue, ewfacquire, ewfverify, ewfinfo, smartctl, PhotoRec, `fls`, `mactime`, mtr, `mtr-packet`, iperf3, YARA, lshw, tcpdump, nvme-cli, Rizin, binwalk y Volatility 3.
  - Origen: 72 paquetes de Debian 12 (binwalk y pefile, de Debian 13), con la cadena verificada: firma de `InRelease` con las claves que publica ftp-master, hash de `Packages.xz` y hash de cada `.deb`. nvme-cli, Rizin y Volatility 3 vienen de sus releases oficiales en GitHub, con hash.
  - `deploy/resolve_portable.py` arma la lista de paquetes con sus dependencias. `deploy/stage_portable.py` arma la carpeta, las licencias (`licenses/FUENTES.txt`) y `config/portable.catalog.json`, que va dentro del runtime firmado.
  - Al correr una herramienta, MIIA copia a la carpeta privada en RAM solo los programas que esa herramienta declara y la distro no tiene, con el hash verificado, y los agrega al **final** del `PATH`: si la distro trae el suyo, se usa ese. Hace falta glibc 2.36 o posterior.
  - Quedaron afuera:
    - Ghidra y Cutter: los cubre Rizin.
    - Guymager: lo cubre ewf-tools.
    - Wireshark: lo cubre tcpdump, y el pcap se abre en otra PC.
    - Plaso: lo cubre la línea de tiempo con Sleuth Kit.
    - Lynis: audita el sistema que está corriendo, que es el live.
    - GDB: pide `libpython3.11`; se usa el de la distro.
    - Memtest86+: ya está en el menú de arranque de Arch, GParted y Clonezilla.
- **14 herramientas nuevas (50 en total, con 50 intenciones):**
  - rescate con ddrescue, imagen E01 y su verificación;
  - salud NVMe e inventario de hardware;
  - ruta con mtr, velocidad con iperf3, ajustes del enlace con ethtool y captura de paquetes;
  - YARA, información de un binario con Rizin, firmware con binwalk, volcado de memoria con Volatility y pila de un core con GDB.

  Hay 28 frases nuevas en `eval/intents.eval.json`, y todas aciertan con reglas.
- **Parámetros de archivo:** `path_kind: "file"` en el manifiesto. Si el usuario da una carpeta o un archivo que no existe, MIIA lo dice antes de ejecutar.
- **`/persistencia`** muestra el id anónimo del equipo y marca las sesiones de otro equipo. Sirve para la prueba en la PC real (`docs/prueba-pc-real.md`).
- **Pruebas vía Ventoy en `miia-ventoy`** (resultados en la matriz): Ubuntu 26.10, Clonezilla, Mint 22.3 (con el ícono del menú), Arch, Kali y GParted. Fedora 45 no arranca vía Ventoy 1.1.17, por una falla del hook de dracut que Ventoy corrigió en la 1.1.18.
- **Corregido a partir de la prueba en Ubuntu:**
  - La captura mostraba "10.0.2 > 10.0.2": a las direcciones ICMP, que no tienen puerto, se les cortaba el último número.
  - Rizin informaba PIE "no" en un binario PIE: la clave es `pie`, no `pic`.
  - La bajada de iperf3 no conectaba: el servidor atendía una sola prueba y ahora espera las dos.
  - El rescate con ddrescue decía "0 MB de 50 MB" con todo leído: `common.sh` deja `IFS` sin el espacio, y el mapa separa con espacios.
  - La imagen E01 siempre avisaba "hubo sectores ilegibles", porque el log trae los hashes. Ahora avisa solo si el log anota errores de lectura (sin probar con un disco con errores).
  - El manifiesto de la imagen E01 decía que el SHA-256 queda guardado adentro, pero EnCase 6 guarda solo el MD5.
- **Pendiente:**
  - copiar a `D:\MIIA` el runtime y los programas (requiere aprobación);
  - Fedora con Ventoy 1.1.18 o posterior;
  - la prueba en la PC real.

### OpenSSL 3 de respaldo para la IA y cierre de las fases 5 y 6 (2026-12-10)

- **Problema.** En Ubuntu 26.10 la IA no arrancaba. Ubuntu 26.10 trae OpenSSL 4, y dos bibliotecas del `llama-server` oficial (compilado en Ubuntu 22.04) piden `libssl.so.3` y `libcrypto.so.3`.
- **Solución (ADR 0022), elegida por Martín entre tres opciones.** La unidad lleva OpenSSL 3 del paquete `libssl3` de Debian 12 (3.0.22-1~deb12u2, `bookworm-security`), y MIIA lo usa solo si la distro no lo trae.
  - Se verificó la cadena completa: la firma de `InRelease`, con la clave cuya huella publica ftp-master.debian.org; el hash de `Packages.xz`; y el hash del `.deb`, que también coincide con packages.debian.org.
  - `deploy/stage_compat.py` saca las dos bibliotecas, el copyright y la licencia Apache 2.0. El texto de la licencia salió del Ubuntu live, y su hash es el canónico.
  - `llama-server` corre con `OPENSSL_CONF=/dev/null`.
- **Prueba en Ubuntu 26.10 vía Ventoy** (VM con el USB inmutable, runtime nuevo pasado por HTTP):
  - el plan eligió el respaldo;
  - `/proc/<pid>/maps` muestra `libssl.so.3` y `libcrypto.so.3` cargadas desde la carpeta privada de `llama-server`;
  - Qwen3 4B respondió en 6 s;
  - el banner de la TUI dice "con libcrypto.so.3 y libssl.so.3 de la unidad", y la activación pasó la verificación (1/3) y la carga (2/3);
  - el calentamiento (3/3) tardó más de 6 minutos. Es la lentitud conocida de esta VM sin AVX (el límite es 600 s); en el equipo real tardó 62 s.
  - Martín vio la IA funcionando en Ubuntu y después apagó la VM.
- **En la unidad:** `bin/linux-x86_64/compat/`, con permiso de Martín.
- **Fases 5 y 6:** Martín las dio por cerradas. Lo que quedó sin hacer está anotado en `roadmap.md`, en el cierre de cada fase.
- **Martín borró las ISO viejas** de la unidad: Ubuntu 26.04, Fedora 44, Mint MATE, Puppy 260801 y Rocky 10.2 boot. `ventoy.json` todavía tiene los nombres exactos de las que ya no están. No molestan, pero se limpian volviendo a correr `deploy/ventoy_config.py`.
- 362 tests.

### ISO nuevas, las herramientas en 8 ISO, Windows PE e inyección por comodín (2026-12-10)

- **ISO nuevas en la unidad.** Se bajaron de los sitios oficiales y se verificó la suma oficial leyendo desde el USB:
  - Arch 2026.12.01, Fedora Workstation 45-1.4, Mint 22.3 Cinnamon, Rocky 10.3 Workstation live y Ubuntu 26.10 (SHA256);
  - TrixiePup64 2606-261203 (MD5 de SourceForge, a donde lleva el sitio oficial de Puppy).

  Se bajan primero a la PC: el USB escribe a ~4 MB/s. Las versiones viejas (Ubuntu 26.04, Fedora 44 y Mint MATE) siguen en la unidad, porque el entorno de trabajo no deja borrar en la raíz de `D:`. Las borra Martín.
- **`D:\MIIA`** quedó con lo corregido en la revisión de las herramientas: firma válida y los 130 archivos iguales al repo.
- **Prueba en VM de las 36 herramientas en 8 ISO,** cada una arrancada directo: resultados en `compatibility-matrix.md`. En ninguna hubo falsos positivos en los casos armados a propósito. Se corrigió:
  - **Copia forense:** se negaba a copiar una partición si otra del mismo disco estaba montada con escritura. Ahora solo cuenta lo que se copia: el mismo dispositivo, su disco o sus particiones.
  - **Puppy:** su `ip` es el de BusyBox.
    - El diagnóstico de interfaces ahora explica por qué no puede y sugiere alternativas, en vez de mostrar la ayuda de BusyBox.
    - La IP fija muestra el estado con `ip addr`.
    - Los puertos se leen con `netstat` si no hay `ss`.
    - El ejecutor usa la configuración regional `C` si no existe `C.UTF-8`, porque bash avisaba en cada herramienta.
  - **Chequeo general:**
    - en los primeros 15 minutos no avisa por la carga, porque el promedio todavía incluye el arranque (pasó en Mint);
    - `geoclue`, `anacron`, `mcelog` y `zfs-load-module` no cuentan como AVISO, porque en un live fallan casi siempre.
  - **Servicios con errores:** una línea por mensaje, porque un volcado de memoria de `gnome-shell` tapaba el resto.
  - **Textos:**
    - tamaño en MB en discos de menos de 1 GB;
    - "sistemas de archivos montados: N";
    - la línea de tiempo dice cuántas entradas hay en el período;
    - el aviso del hash ya no tiene paréntesis duplicados.
- **Rocky 10.3:** no arranca en la VM, porque exige un procesador x86-64-v3. Tampoco arrancaría en PC anteriores a ~2013.
- **Hiren's (Windows PE):** relevado, ver la matriz. Trae PowerShell 5.1 y no trae Python.
- **`ventoy.json` con comodín y carpeta** (ADR 0021, `deploy/ventoy_config.py`). Martín preguntó qué pasa si no se actualiza al cambiar una ISO: MIIA desaparece de esa distro sin aviso. Ahora la unidad tiene:
  - los nombres exactos de las ISO probadas;
  - 7 comodines, que cubren las versiones nuevas;
  - la carpeta `/MIIA-ISO`.

  El anterior quedó en `ventoy/ventoy.json.anterior`.
- **VM con el USB real:**
  - **Encendida durante las escrituras.** La VM estaba prendida desde las 13:22, en el menú de Ventoy, mientras se copiaban las ISO, el bundle y `ventoy.json` a `D:`. Esta sesión no la había arrancado, pero tampoco revisó si estaba prendida antes de escribir. Eso va contra la regla de `vm-testing.md`.
  - **La unidad no corrió riesgo.** El disco está en modo inmutable y lo último escrito en `MIIA/data` es de la madrugada, del uso en el equipo real.
  - **Reset.** Con `controlvm reset`, el proceso de VirtualBox se cayó (violación de acceso en `VBoxVMM.DLL`). Volvió a arrancar sin daño, y esta vez **sin elevar**.
  - **`ventoy.json` validado por el propio Ventoy** (F5): los 9 nombres exactos y la carpeta dan `[OK]` y los 7 comodines aparecen como `[*]`.
  - **Ubuntu 26.10 vía Ventoy.** La inyección anduvo y `miia` montó `/dev/dm-1` con sudo. Arrancó MIIA con la firma verificada y la memoria disponible.
  - **La IA no anda en Ubuntu 26.10.** Trae OpenSSL 4.0.3 (`libssl.so.4`), y `llama-server` b12977 pide `libssl.so.3` y `libcrypto.so.3`. MIIA lo detecta y sigue con reglas.
  - **Sin adaptador.** Ubuntu entra por el adaptador genérico: "Live: ?" y "Persistencia: ?", porque falta uno para casper.
  - La VM quedó apagada.
- 351 tests.
- **Pendiente:**
  - arrancar una ISO que entre solo por comodín o solo por carpeta (hace falta copiar o renombrar una ISO en la unidad, con aprobación);
  - IA en distros con OpenSSL 4 (Ubuntu 26.10): resuelto el mismo día (ADR 0022);
  - adaptador para casper (Ubuntu y Mint), para que detecte live y persistencia;
  - actualizar `D:\MIIA` con lo corregido hoy en las VM;
  - Python embebible en Windows PE (descarga con aprobación);
  - borrar las ISO viejas;
  - ver si en Fedora real `sudo` acepta la contraseña vacía de `liveuser`.

### Revisión de las 36 herramientas: falsos positivos y rutas (2026-12-10)

Martín pidió revisar todas las herramientas antes de seguir, para no volver a ver un falso positivo ni una ruta que no existe. Se leyeron los 36 scripts y la biblioteca común.

- **Dos fallas graves, corregidas:** la revisión y la reparación de sistemas de archivos tomaban como libre una partición montada a través de device-mapper, como `/dev/sda1` de la unidad Ventoy, que está montada como `/dev/mapper/sda1`.
  - La revisión daba errores falsos.
  - La reparación habría escrito sobre un sistema de archivos en uso.
  - Ahora `miia_device_busy` (en `common.sh`) busca los montajes por número de dispositivo, atravesando device-mapper, y también mira swap y los dispositivos que device-mapper tiene tomados. La usan la revisión, la reparación y el hash.
- **Avisos falsos corregidos:**
  - **Revisión de sistemas de archivos:**
    - un ext4 o XFS con el journal sin aplicar (no se apagó bien) daba «HAY ERRORES»; ahora da «NO CONCLUYENTE»;
    - si solo difieren los contadores de espacio libre, ya no es un error;
    - un FAT con la marca de «no se desmontó bien» ya no se informa como daño.
  - **Chequeo general:**
    - separa `[ATENCIÓN]` (problema casi seguro) de `[AVISO]` (puede ser normal);
    - ya no cuenta como error de hardware a `mce:` (mensajes del arranque), al timeout de apagado de NVMe, a los errores de la lectora, la disquetera o los loop, ni a los errores corregidos;
    - los bits 32 y 64 de SMART (umbral pasado, errores viejos) pasan a AVISO, y miran sectores pendientes, incorregibles y reasignados, el desgaste NVMe y la autoprueba;
    - la temperatura se compara con el límite de cada sensor;
    - la batería ya no mezcla energía con carga y usa los umbrales de la herramienta de batería;
    - la carga usa el promedio de 5 minutos;
    - sin red ya no es ATENCIÓN.
  - **Wi-Fi:** el firmware de la placa de video, del Bluetooth o de la red por cable (`rtl_nic`) se mostraba como de Wi-Fi. Y si la placa funciona, los intentos fallidos de `iwlwifi` o `brcmfmac` con versiones nuevas son normales.
  - **Revisión de Windows:** decía «pudo quedar hibernado» con solo ver `hiberfil.sys` o `pagefile.sys`, que existen casi siempre. Ahora lee la firma `HIBR`.
  - **Revisión de Linux:** con `os-release` como enlace absoluto mostraba la distribución del live, y listaba como SUID sospechosos a `su` y `mount` de `/bin` (Debian 10).
  - **GRUB:** con `/boot` en otra partición decía «no es un sistema con GRUB». Ahora lo detecta por `etc/fstab`.
- **Pedidos mal enrutados (reglas):**
  - «revisá el sistema de archivos» iba a la reparación (nueva intención `storage.fs_check`, solo lectura);
  - «revisá windows» no encontraba nada;
  - «revisá el linux del disco» iba al resumen de discos;
  - «formateá el disco» iba al resumen de discos. Ahora se rechaza, con o sin IA (`is_refused`); «recuperá archivos de un disco formateado» sigue funcionando.
  - Las frases que las herramientas sugieren («salud del disco», «prueba de superficie», etc.) se verificaron una por una.
  - Evaluación con reglas: 110/110 (antes 98/101).
- **Pequeños:** la copia forense da un mensaje claro si el disco se desenchufa antes de empezar.
- **Sin cambios, revisadas:** listado de discos, uso de disco, SMART, espacio, montar, desmontar, prueba de superficie, DNS, interfaces, latencia, nmap, redes Wi-Fi, switch, consola serie, IP fija, puertos, firewall, servicios, batería, PCI/USB, sensores, CPU y memoria, hardware, línea de tiempo, respaldo, PhotoRec e instalar escritorio. Solo muestran datos o ya validaban lo necesario.
- 334 tests. Falta correr `herramientas.sh` en las VM de Arch y Kali (discos `scsi_debug` con device-mapper, journal pendiente y Windows falso).

### Prueba de montar y los diagnósticos en el equipo real (2026-12-10)

Martín probó en Arch, desde el USB, con Qwen3-8B. Funcionaron montar en el momento (una EFI en solo lectura), la prueba de superficie rápida y el diagnóstico Wi-Fi. Se corrigió:

- **La IA completaba valores que el usuario no dijo:** `/mnt/windows` (el ejemplo de la descripción), un origen para el respaldo y `/dev/sda` (la unidad de MIIA) para la prueba de superficie. La instrucción del prompt no alcanzó. Ahora `llm_backend.grounded` descarta cada argumento del modelo que no aparece en el pedido (las opciones fijas valen por la raíz: «rápida», «descargá»), y la sesión lo pregunta con la lista.
- **Una carpeta que no existe** ya no llega a la herramienta: la sesión la vuelve a preguntar con la lista («¿falta montar el disco?»).
- **Descargar al USB:**
  - pacman 7 baja con el usuario `alpm`, que no podía entrar a la carpeta temporal de root (700): ahora es 755.
  - Además, la descarga iba a la copia verificada en RAM (`/tmp/miia-tool-*`), porque el enlace a `packages/` solo se creaba si ya existía. Ahora la copia lleva `MIIA/unidad` con la ruta real.
- **Wi-Fi:** una línea de systemd (`SysFail`, `/sys/firmware/efi`) salía como error de firmware. Ahora solo cuentan los mensajes del núcleo.
- **Particiones con su rol:** la lista dice «arranque EFI», «datos de Windows (C: u otra unidad)», «recuperación de Windows», «Linux», etc., según el tipo en la tabla (`ID_PART_ENTRY_TYPE` de udev). Sin ese dato no se muestra nada.
- **«¿Cómo salgo?»** (pedido de Martín): responde con salir, `/apagar` y `/reiniciar`, sin pasar por el modelo. «Chau» también nombra `/apagar`.
- 331 tests; evaluación con reglas sin cambios (98/101). Falta probar en Arch: descargar al USB, «revisá windows» con la IA, y los roles en un disco real.

### Montar discos, /apagar y diagnósticos nuevos (2026-12-10)

Martín pidió las tres propuestas que siguen a "elegir con un número".

- **Montar y desmontar** (ADR 0020).
  - `storage.mount` monta en `/mnt/miia/<partición>`:
    - por defecto en solo lectura, sin reproducir el journal (ext4 `noload`, XFS `norecovery`, btrfs `rescue=nologreplay`);
    - con escritura para los destinos;
    - NTFS con `ntfs3` y, si falla, `ntfs-3g`.
  - `storage.unmount` nunca fuerza.
  - Cuando una herramienta pide una carpeta, la lista termina con "→ montar una partición ahora". MIIA monta (en lectura o escritura según la herramienta) y vuelve a preguntar.
- **Más prolijo al elegir:**
  - **`/apagar` y `/reiniciar`** (también sin barra): MIIA se cierra bien y después apaga o reinicia. Usan el mismo mecanismo que el ADR 0019 y por defecto responden que no.
  - **Mismo disco:** los destinos de la copia forense, PhotoRec y el respaldo marcan "MISMO DISCO QUE …" los montajes del disco de origen, también a través de device-mapper.
  - **Opcionales que importan (`ask_if`):** se preguntan con Enter = valor por defecto.
    - La puerta de enlace al poner una IP fija sugiere la actual.
    - Instalar escritorio pregunta acción (instalar o **descargar al USB**, que antes no se podía elegir), destino y origen, en ese orden.
  - Las preguntas por herramienta ya no tienen tope de 4: se cuentan solo las respuestas inválidas. Con el tope viejo, `grub_repair` en UEFI se cortaba antes de preguntar la partición EFI.
- **Diagnósticos nuevos:**
  - **`storage.surface_scan`** (R2): `badblocks` solo lectura. La rápida lee 32 tramos de 128 MB; la completa, todo el disco. Se corta a los 100 bloques ilegibles. Es R2 porque carga el disco por minutos u horas.
  - **`networking.wifi_diagnostic`** (R1): placa y driver, placas PCI sin driver, rfkill (tecla o software), firmware faltante en `dmesg`, y NetworkManager o iwd. Termina con un diagnóstico en criollo y no cambia nada.
  - **`system.health_check`** (R1): carga, memoria, temperaturas, SMART de cada disco, espacio, servicios, red (sin tráfico), batería y errores del núcleo. Marca [OK], [ATENCIÓN] y [?], y termina con un resumen. Con la IA activa, `/explicar` lo resume.
- **Catálogo:** 36 herramientas y 35 intenciones. La evaluación con reglas da 98/101: aciertan todas las frases nuevas, y las 3 que fallan son las de antes. Se agregó "no monta el disco" a la reparación para que no se confunda con montar.
- **Tests:** `test_session_questions.py` y casos nuevos en `test_inventory`, `test_handoff`, `test_registry_planner` y `test_tools_static`. Este último prohíbe `badblocks -w/-n` y `umount -f/-l`. Pasan 325.
- **Para probar en las ISO:**
  - montar en lectura un NTFS y un ext4, también con Windows hibernado;
  - montar con escritura y hacer un respaldo;
  - desmontar algo en uso;
  - la prueba rápida de superficie en un disco real;
  - el diagnóstico Wi-Fi en una notebook;
  - el chequeo general en Kali y Arch;
  - `/apagar` en Arch (root) y en Kali (usuario `kali`, con sudo).

### Salir sin barra, abrir el escritorio y elegir con un número (2026-12-10)

Martín probó MIIA en Kali y en Arch ("anda de 10"). Encontró tres cosas:

- **En Arch no pudo salir de MIIA** y apagó el equipo con el botón.
  - `/salir`, `/exit` y Ctrl+D ya funcionaban, pero la ayuda solo mostraba `/salir`, y `exit` o `salir` sin barra se tomaban como un pedido. Es la causa más probable (no confirmada).
  - Ahora `salir`, `exit` y `quit` cierran MIIA con o sin barra, y el saludo lo dice.
  - Al salir en una consola de texto, MIIA recuerda que el equipo se apaga con `poweroff`.
- **Después de instalar un escritorio, que el entorno se reinicie para que aparezca** (ADR 0019).
  - MIIA pregunta si lo abre ahora. Si la respuesta es sí, se cierra como siempre (informe, IA, base) y ejecuta un comando fijo:
    - en Arch, sin pantalla de inicio: `startx /usr/bin/startxfce4`;
    - en Kali, con lightdm: reinicia la pantalla de inicio. La herramienta antes deja el escritorio nuevo como sesión por defecto (`lightdm.conf.d/90-miia-escritorio.conf`, en la RAM del live).
  - Con gdm no se ofrece: hay que elegir el escritorio al iniciar sesión.
- **Elegir con un número en vez de escribir rutas** ("que escanee el entorno y solo tengas que elegir"). Lo arma `miia/core/inventory.py`, que lee `/sys`, `/proc` y `/run/udev` sin ejecutar nada:
  - **discos y particiones:** SATA (SSD o rígido), NVMe, USB, SD; modelo, tamaño, sistema de archivos, etiqueta y dónde está montada. La unidad Ventoy de MIIA aparece marcada;
  - **carpetas montadas** en `/mnt`, `/media` y `/run/media`, con lo que tienen: Windows, `Linux: <nombre>` según `os-release`, partición EFI o la unidad de MIIA;
  - **placas de red:** cableada, Wi-Fi o virtual, estado, red y puerta de enlace;
  - **redes a escanear:** las conectadas que son privadas y de /22 o más chicas;
  - **opciones de un enum**, numeradas. En `grub_repair` se marca el modo en que arrancó el live (BIOS o UEFI).

  El valor elegido se valida igual que si se escribiera a mano, y escribirlo sigue funcionando.
- **Manifiestos:**
  - `suggest` dice qué ofrecer: `disk` (smart_health, grub_repair), `partition` (fs_check, fs_repair, timeline) o `interface` (ip_config, switch_neighbors);
  - `required_if` pide un parámetro según otra elección: la IP en `ip_config` con agregar o quitar (antes no se preguntaba, y desde la TUI "agregar" fallaba por falta de la IP), la partición EFI en `grub_repair` con UEFI, y la raíz en `desktop_install` con `disco`;
  - `desktop_install` ahora pregunta el destino (`live` o `disco`).
- **Tests:** `test_inventory.py` (raíz sintética `tests/fixtures/roots/inventory/`), `test_handoff.py` y casos nuevos en `test_arguments` y `test_registry_planner`. Pasan 303.
- **Para probar en las ISO:**
  - salir con `exit` en Arch;
  - instalar XFCE en el live de Arch y aceptar que lo abra (`startx` como root);
  - instalar un escritorio en Kali y ver si lightdm entra al nuevo con `autologin-session`;
  - elegir disco, partición, carpeta y placa de red en un equipo con discos SATA, NVMe y USB.

### Preparación para hacer público el repo (2026-12-10)

Martín va a hacer público el repo y pidió no subir nada que vulnere el proyecto.

- **Revisión del árbol actual y de los 13 commits:**
  - sin claves, contraseñas ni tokens, ni en el árbol ni en el historial;
  - las capturas de `tests/fixtures/roots/` no tienen números de serie, hostnames ni IPs públicas;
  - las MAC que aparecen son de ejemplo, y las claves de los tests son los vectores públicos del RFC 8032.
- **Agregado:**
  - `LICENSE`: GPLv3, con el texto oficial de gnu.org;
  - `SECURITY.md`: reporte privado de vulnerabilidades, qué cuenta como vulnerabilidad, limitaciones conocidas y la huella de la firma;
  - secciones de seguridad y licencia en el README.
- **`CLAUDE.md` sale del repo** y queda en `.gitignore`, porque tenía rutas y nombres del entorno de desarrollo. Se conserva en la PC de desarrollo.
- **El historial se conserva como prueba de autoría.** Quedan visibles el email del autor y el `CLAUDE.md` de los commits viejos, que no tiene datos sensibles.
- **Pendiente:**
  - commitear y subir todo esto cuando Martín termine las pruebas en su equipo;
  - al hacer público el repo, activar *Private vulnerability reporting* en GitHub.
- **Windows PE:** el plan de compatibilidad quedó en la Fase 5 del roadmap.

### Diseño del instalador de la unidad (2026-12-10)

Martín propuso un instalador "como el de Ventoy" que deje el pen listo para usarse con la ISO que el usuario quiera. Quedó como ADR 0018 (propuesta) y en la Fase 6 del roadmap:

- trabaja encima de Ventoy, sin reimplementarlo;
- nunca ofrece el disco del sistema y pide confirmación fuerte;
- instala MIIA firmado desde un release y publica la huella fuera del USB;
- baja `llama-server` y el modelo con verificación;
- combina `ventoy.json` sin pisarlo;
- informa el estado de cada ISO según la matriz.

Falta decidir cómo corre en Windows; la opción recomendada es el Python embebible oficial.

### Prueba en el equipo real, corte de luz y se retira el cifrado (2026-12-10)

- Martín empezó la prueba en su equipo (Kali). Al crear la memoria cifrada hubo un corte de luz.
- **Estado de la unidad**, revisada desde Windows solo leyendo:
  - `chkdsk D:` sin `/f`: sin problemas ni sectores defectuosos;
  - la firma del runtime y los 22 archivos de `llama-server` coinciden;
  - la base `data/db/miia.sqlite3` pasa `integrity_check`, sin sesiones abiertas;
  - quedó `data.luks.partial` (1 GB) a medio crear. La memoria original no se tocó: el cifrado se prepara antes de abrir la base.
- Martín decidió **retirar el cifrado** (ADR 0017): tarda mucho en un USB 2.0 y aporta poco. Se borró el código y sus tests.

### Firma del runtime, memoria cifrada y GPU (2026-12-10)

Martín pidió hacer las tres decisiones pendientes de la auditoría (§7).

- **Firma (ADR 0014):** Ed25519 en Python puro, verificado con los vectores del RFC 8032. `build_bundle.py` firma con la clave de `~/.miia-firma/` (fuera del repo y del USB). MIIA verifica todo al arrancar, muestra la huella y ejecuta cada herramienta desde una copia verificada en RAM. Si la firma falla, solo permite lecturas sin privilegios. Huella: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`.
- **Cifrado (ADR 0015):** contenedor LUKS2 de 1 GB, `MIIA/data.luks`, abierto con `cryptsetup` (la contraseña la escribe Martín, MIIA no la ve). La primera vez ofrece crearlo y migrar la memoria; la copia original queda como `data.sin-cifrar/`.
- **GPU (ADR 0016):** se bajó, con aprobación, `llama-b12977-bin-ubuntu-vulkan-x64.tar.gz` (sha256 igual al de GitHub). Es idéntico al de CPU más `libggml-vulkan.so`. MIIA usa la GPU si hay `libvulkan` y una GPU real (no llvmpipe), con `-ngl auto`, y vuelve a CPU si falla.
- Tests: `test_integrity`, `test_encrypted`, `test_gpu`. Pasan 276.
- **Sin probar en Linux:** las tres. Martín las prueba en su equipo.

### Instalar entornos gráficos (2026-12-10)

Martín pidió una herramienta para instalar los distintos entornos gráficos, "como en Arch", que arranca sin escritorio. Eligió que sirva para el live y para un Linux instalado, y con paquetes de Internet o del USB (ADR 0013).

- `system.desktop_install` (R3): XFCE, KDE, GNOME, MATE y LXQt, en Arch, Kali, Debian, Ubuntu/Mint y Fedora.
- `--action descargar` guarda los paquetes en `MIIA/packages/` para instalar sin Internet; se verifican con `SHA256SUMS` antes de usarlos.
- Nombres de paquetes de Kali, Debian y Ubuntu verificados en sus páginas oficiales. La wiki de Arch y la documentación de Fedora bloquearon la consulta automática: esos nombres quedan por verificar.
- Tests: `tests/test_desktop_install.py` corre el script con `--dry-run`. La evaluación de intenciones da 84/87.
- No se probó en VM: las VM tienen 4 GB y Martín lo prueba en su equipo (16 GB).

### Auditoría correctiva, charla y aviso de IA duplicada (2026-12-10)

Martín pidió: que MIIA hable de forma libre y diga qué puede y qué no puede hacer, que avise de una segunda IA, que use la GPU si la hay, y una auditoría correctiva de seguridad antes de la Fase 5. Diagnóstico completo, con evidencia y prioridades: `docs/auditoria-2026-12-10.md`. Estado de cada función: `docs/estado.md`.

- **Charla y conversación libre** (ADR 0012): saludos, "gracias", "qué podés hacer" y "qué no podés hacer" se contestan al instante sin modelo. Con la IA activa, la intención nueva `chat` responde en texto (sanitizado, hasta 800 caracteres, nunca ejecuta nada).
- **Segunda IA:** antes de cargar el modelo, MIIA busca en `/proc` otro `llama-server` de MIIA; si lo hay, avisa cuánta RAM usa y pregunta (por defecto no carga otro).
- **Seguridad:**
  - la clave de `llama-server` pasa a `--api-key-file` (antes se veía en `/proc/<pid>/cmdline`); el binario `b12977` trae la opción;
  - `llama-server` recibe solo una lista blanca de variables de entorno (antes heredaba `LD_PRELOAD`, proxys, etc.);
  - la confirmación fuerte pide el dispositivo de cualquier parámetro `block_device` (con `grub_repair` pedía el id de la herramienta) y todas las confirmaciones muestran modelo y tamaño del dispositivo.
- **Herramientas:**
  - `fs_repair` y `deleted_files` ya no informan éxito cuando la herramienta externa falla;
  - `backup_files` exige otro disco físico;
  - `disk_image` se niega con el origen montado con escritura y escribe `.img.partial` hasta verificar;
  - `grub_repair` en UEFI exige que `--efi` sea el montaje FAT de una partición de `--disk`.
- **Privacidad:** la redacción cubre números de serie, WWN, EUI y UUID en texto (no solo en JSON), y también se aplica a la auditoría.
- **Estabilidad:**
  - candado por sesión (`db/locks`): abrir una segunda MIIA ya no marca como interrumpida a la primera;
  - `build_bundle.py` despliega de forma atómica (`runtime.new` → `runtime`, el anterior queda en `runtime.old`).
- **Calidad:** CI en `.github/workflows/ci.yml` (unittest con Python 3.12 y 3.14, `bash -n`, ShellCheck). Pasan los 250 tests en Windows.
- **GPU:** el `llama-server` de la unidad es la compilación solo CPU. Para usar la GPU hace falta el asset Vulkan del mismo release (descarga pendiente de aprobación). Kali y Mint traen `mesa-vulkan-drivers` y `libvulkan1`; Arch no.
- **Prueba en Kali vía Ventoy (VM):** pasaron los 250 tests en Linux, la clave fuera de `/proc`, la lista blanca del entorno, el aviso de otra IA, la charla, dos MIIA a la vez con `flock` en exFAT, el respaldo a otro disco, la copia forense y `fs_repair`. Detalle en la auditoría ("Hecho el 2026-12-10").
- **Sin probar:** `deleted_files` con PhotoRec fallando, `grub_repair` en UEFI y el CI.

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
- **Set de evaluación:** 83 frases (+9: 2 en español y 1 en inglés por intención nueva). Reglas 80/83; las 3 fallas son las de siempre. Hizo falta la palabra clave `pedi* dhcp`: "la placa no tiene ip, pedí dhcp" empataba con el diagnóstico de red. La IA todavía no se midió con el set nuevo: la corrida de la mañana chocó con una sesión de MIIA abierta en la VM.
- **Tests:** pasan los 230 (3 salteados en Windows). Nuevos: `tests/test_explainer.py` (prompt delimitado, salida hostil, presupuesto por perfil, validación de la respuesta), `ExplainTui` en `tests/test_llm.py` (TUI completa con el servidor falso), `ipv4_interface` en `test_arguments`, R3 de red en Tails en `test_policy`, y la lista revisada de R3 en `test_registry_planner`.
- **Prueba en Kali vía Ventoy** (disco de prueba en RAM con `scsi_debug`):
  - **Funcionó:** `e2fsck` (revisión y reparación de contadores), la negativa con la partición montada o con el disco entero, `space_report`, las validaciones de `ip_config` (IP pública, 172.32.x.x, `lo`, interfaz inexistente).
  - **Encontró tres fallas, ya corregidas:**
    - `ntfsfix` no acepta `--` antes del dispositivo y no hacía nada (el dispositivo ya está validado, así que se sacó `--` de todos los `fsck`);
    - la puerta de enlace llegaba sin `/32` y se rechazaba;
    - `e2fsck -n` devuelve 0 con los contadores de espacio libre mal; ahora se avisa cuando la salida dice "Fix? no".
  - **Segunda prueba, con las correcciones:** NTFS, ext4, FAT32 y exFAT se revisan y reparan bien. `e2fsck` avisa de los contadores mal, la reparación los corrige y la revisión siguiente queda limpia. `ip_config` agrega la IP con puerta de enlace, se niega a repetirla, la quita, rechaza una puerta de enlace pública y pide DHCP con NetworkManager. La ruta por defecto nueva se **suma** a la del DHCP (métrica 0 contra 100, gana la nueva) y desaparece al quitar la IP.
  - **Sin probar:** un NTFS realmente "sucio" o hibernado por Windows (no se pudo simular en la VM), btrfs y XFS (Kali no trae las herramientas), y DHCP con `dhcpcd`/`dhclient`.
  - **`/explicar` con el modelo real** (Qwen3-4B, perfil Medium, VM sin AVX): 280 s la primera explicación y 44 s la segunda. Explicó bien el error de `ntfsfix` y la ausencia de batería, sin inventar valores. Una de las sugerencias (`forensics.timeline`) no venía al caso.

- **Notas de la prueba:**
  - El primer intento de la segunda prueba falló por el script de prueba, no por MIIA: `findmnt` devolvió la unidad dos veces (dos líneas) y la ruta quedó mal armada. Se corrigió con `head -1`.
  - La VM bloquea la pantalla por inactividad. Claude no escribe la contraseña del live: la desbloquea el usuario.
  - El script de prueba guarda la ruta por defecto original y la restaura al final, porque `ip_config` agrega una ruta por defecto.
  - Los heredoc de Bash con Python adentro siguen rompiendo `\n` y `\r` (pasó tres veces). Los scripts se escriben a archivo o se corrige con el editor.
- **Unidad:** con la VM apagada y aprobación del usuario, `D:\MIIA\runtime` y `miia.sh` se actualizaron con el bundle probado (idéntico, comparado con `diff -r`). El paquete de inyección no cambió. Caché del USB vaciada con `Write-VolumeCache`.
- **Repositorio:** commit `6bfba04` en `main`, a nombre del usuario, subido a GitHub.

### Pendiente

- **Prueba en un equipo real (sin VM), próxima:**
  - arrancar Kali o Arch desde el USB, comprobar que el lanzador `miia` aparezca y que la IA arranque (anotar el tiempo de los pasos 1/3 a 3/3);
  - `/explicar` sobre un SMART real y sobre la revisión de un disco: anotar tiempos y si la explicación es correcta;
  - `storage.fs_check` y `storage.fs_repair` con un disco de Windows real, sobre todo hibernado o con inicio rápido;
  - `storage.space_report` con un disco montado en `/mnt`;
  - `networking.ip_config` con un switch o router real (IP fija para entrar a la gestión, y volver a DHCP);
  - batería en una notebook, Wi-Fi real y `switch_neighbors` si hay un switch con LLDP/CDP.
- **Lanzador `miia`:** probar en Fedora (sin `sudo -n`, depende de `udisksctl`) y en Mint, y comprobar que el ícono aparezca en el menú.
- **Fase 5:** Clonezilla, Puppy, Tails, Mint y Ubuntu (`casper`), las herramientas R2 (red, nmap acotado a RFC1918) y R3, y HBCD (WinPE, con `VentoyAutoRun.bat`).
- **IA:**
  - medir tiempos en hardware real; la VM no tiene AVX;
  - probar el perfil Advanced, que necesita 10 GB disponibles;
  - fijar umbrales por perfil.
- **`/explicar`:** medir la calidad y los tiempos en hardware real; probar NTFS con un disco de Windows real (hibernado, inicio rápido).
- **Set de evaluación:** ampliarlo a más de 100 frases escritas por alguien que no vio el prompt.
