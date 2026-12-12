# Estado de las funciones (2026-12-10)

Una sola tabla para saber qué está hecho, qué es experimental y qué está planificado. El detalle por fecha está en `bitacora.md`; qué trae cada distro, en `compatibility-matrix.md`.

- **Implementado:** código con tests y probado en Linux real (VM o equipo).
- **Experimental:** código con tests, pero con poca prueba real o con limitaciones conocidas.
- **Planificado:** todavía no hay código.

| Función | Estado | Dónde se probó | Notas |
|---|---|---|---|
| Detección del entorno (adaptadores `debian_live`, `archiso`, `dracut_live`, genérico) | Implementado | Arch, Kali, Fedora, GParted (VM); Kali (equipo real); tests unitarios en Linux en 8 ISO (VM, 2026-12-10) | Tails: sin probar. Rocky 10.3 no arranca sin x86-64-v3. |
| Planificador, política R0-R4 y ejecutor | Implementado | Arch, Kali (VM y vía Ventoy); Kali (equipo real) | R4 apagado por defecto. |
| Memoria persistente SQLite en la unidad | Implementado | Arch, Kali, Fedora (VM); Kali (equipo real) | Sesiones simultáneas con candado: probado en Kali vía Ventoy (`flock` en exFAT). |
| Lanzador `miia` (LiveInjection) | Implementado | Arch, Kali, Ubuntu 26.10, Mint 22.3 y Fedora 45 vía Ventoy (Fedora con Ventoy 1.1.19 y el parche de `rhel7`, 2026-12-11); Kali (equipo real) | Ícono del menú probado en Mint (Cinnamon) y Fedora (GNOME). En Fedora, las herramientas de root todavía fallan por `sudo` (pendiente). Clonezilla no tiene entrada en `ventoy.json`: se monta `/dev/dm-1` a mano. |
| IA local (`llama-server`, Qwen) | Implementado | Kali y Arch vía Ventoy (Medium); Arch vía Ventoy (Lite); Arch equipo real (Lite, 2026-12-12); Kali y Arch equipo real (Advanced) | Con el Lite, la tarea la eligen las reglas (ADR 0025) y la IA solo conversa (ADR 0027). Solo CPU. En distros con OpenSSL 4 (Ubuntu 26.10) usa el OpenSSL 3 de la unidad (ADR 0022): probado en Ubuntu 26.10 vía Ventoy. Desde el 2026-12-10, los valores que el modelo propone se descartan si el usuario no los escribió (`grounded`): sin probar en ISO. |
| `/explicar` | Experimental | Kali vía Ventoy (Medium) | Calidad y tiempos en equipo real: sin medir. |
| Charla sin modelo y conversación libre (`chat`) | Experimental | Charla: Kali vía Ventoy. `chat` con el Lite: Arch (VM, 2026-12-12). Con Advanced: Arch, equipo real (2026-12-12). Con Medium: solo tests | ADR 0012 y 0027. El Lite se equivoca al explicar y a veces nombra un comando; no ejecuta nada. |
| Aviso de una segunda IA de MIIA | Experimental | Kali vía Ventoy (detección con `llama-server` real) | Lee `/proc`. |
| Herramientas de discos, red, forense y recuperación (50 en total desde el 2026-12-10) | Implementado / experimental | Las 36 primeras en 8 ISO en VM con discos de prueba; las 14 nuevas en Ubuntu 26.10, Clonezilla, Mint 22.3, Arch, Kali y GParted vía Ventoy (2026-12-10); ver bitácora y matriz | Wi-Fi, switch, adaptador serie, batería, SMART, NVMe, sensores y NTFS de un Windows real: sin probar. La imagen E01 y el rescate con ddrescue, con un disco que tenga sectores ilegibles: sin probar. |
| Programas portables de la unidad (ADR 0023) | Experimental | Los 18 en Ubuntu 26.10, Clonezilla, Mint 22.3, Arch, Kali, GParted (2026-12-10) y Fedora 45 (2026-12-11) vía Ventoy, pasados por HTTP | Se usan solo si la distro no trae el programa y con glibc 2.36 o posterior. Copiados a la unidad el 2026-12-11 (985 archivos verificados); falta probarlos leyéndolos desde ella. GDB no va en la unidad. |
| Correcciones de la auditoría del 2026-12-10 | Implementado | Kali vía Ventoy (VM) | Sin probar: `deleted_files` con PhotoRec fallando y `grub_repair` en UEFI. |
| CI (unittest, `bash -n`, ShellCheck) | Experimental | — | `.github/workflows/ci.yml`: corre recién al subirlo. |
| Instalar entornos gráficos (`system.desktop_install`) | Experimental | Solo tests (`--dry-run`) | ADR 0013. Usa Internet o paquetes del USB. Nombres de Arch y Fedora sin verificar. |
| Abrir el escritorio al salir (startx o reinicio de lightdm/sddm) | Experimental | Solo tests | ADR 0019. Falta probar `startx` como root en Arch y `autologin-session` de lightdm en Kali. Con gdm no se ofrece. |
| Elegir disco, partición, carpeta montada, placa de red o red con un número | Experimental | Solo tests (raíz sintética) | `core/inventory.py`: lee `/sys`, `/proc` y `/run/udev`. Sin los datos de udev (`/run/udev/data`) no muestra sistema de archivos ni etiqueta. |
| Salir con `salir`/`exit` con o sin barra | Experimental | Solo tests | En Arch (2026-12-10), `exit` sin barra no cerraba MIIA. |
| `/apagar` y `/reiniciar` | Experimental | La pregunta de confirmación, en Arch (VM); el apagado, solo tests | También con otras palabras («resetear la compu»). Cierran MIIA y después `systemctl poweroff/reboot` (con sudo si no es root). |
| Montar y desmontar (`storage.mount`, `storage.unmount`) y montar en el momento | Experimental | Arch equipo real: montar en el momento una EFI vfat en solo lectura. Desmontar, NTFS, ext4 y escritura: sin probar | ADR 0020. Lectura por defecto, sin reproducir el journal. Falta verificar `ntfs3`/`ntfs-3g` y `rescue=nologreplay` en cada ISO. |
| Opcionales con Enter = valor por defecto (`ask_if`) y destino en el mismo disco marcado | Experimental | Solo tests (raíz sintética) | Instalar escritorio ya permite "descargar al USB". |
| Prueba de superficie (`storage.surface_scan`) | Experimental | Arch equipo real: rápida sobre la unidad USB (2 min 42 s) | `badblocks` solo lectura. MIIA no muestra el avance mientras corre. Qué ISO trae `badblocks`: sin verificar. |
| Diagnóstico Wi-Fi (`networking.wifi_diagnostic`) | Experimental | Arch equipo real sin placa Wi-Fi; con placa: sin probar | Solo lee. Placas USB sin driver: no las detecta (las PCI sí). |
| Chequeo general (`system.health_check`) | Experimental | 8 ISO en VM (2026-12-10), sin falsos positivos | Solo lectura, sin tráfico de red. `[ATENCIÓN]` solo para problemas casi seguros; `[AVISO]` para lo que puede ser normal (revisión del 2026-12-10). |
| Revisión de las 36 herramientas (falsos positivos, device-mapper, rutas) | Hecha el 2026-12-10 | `herramientas.sh` en Kali, Arch, Fedora 45, Mint 22.3, Ubuntu 26.10, Puppy, GParted y Clonezilla (VM) | Ver bitácora. Hardware real: pendiente. |
| GPU (Vulkan) | Experimental | Solo tests (servidor falso) | ADR 0016. En Arch live queda en CPU (sin libvulkan). Ganancia en GPU integrada sin medir. |
| Verificación firmada del runtime | Experimental | Solo tests | ADR 0014. Protege si comparás la huella con la anotada fuera del USB. |
| Cifrado de la memoria (LUKS) | Retirado | Equipo real: tardó mucho y quedó a medio crear por un corte de luz | ADR 0017. La memoria queda sin cifrar (limitación documentada). |
| `ventoy.json` con nombre exacto, comodín y carpeta (`deploy/ventoy_config.py`) | Experimental | Ventoy 1.1.17 lo valida (F5) con el USB real en VM | ADR 0021. Falta arrancar una ISO que entre solo por comodín o solo por carpeta. |
| OpenSSL 3 de respaldo para `llama-server` (`deploy/stage_compat.py`) | Implementado | Ubuntu 26.10 vía Ventoy (VM) | ADR 0022. Se usa solo si la distro no trae OpenSSL 3. |
| Instalador de la unidad (`installer/`, `deploy/make_release.py`) | Experimental | Windows 11: instalación completa en un pendrive de 8 GB y reparación del arranque de otro, sin perder archivos (2026-12-11/12). Actualización sobre la misma unidad, sin borrar nada, en modo texto y con el asistente de Windows (2026-12-12). El pendrive arranca en BIOS y UEFI (VM) y MIIA funciona. Linux, en VM con un disco USB virtual: Mint 22.3 y Fedora 44, con el asistente | ADR 0024 y 0026 (asistente con ventanas). Sin probar: el asistente de Windows instalando Ventoy desde cero en un disco real, SSD y discos externos, y discos de más de 2 TB (GPT). |
| HBCD / WinPE | Planificado | Relevado en VM (2026-12-10) | Fase 5; plan en el roadmap. HBCD trae PowerShell 5.1 y no trae Python ni `curl` (ver matriz). Falta probar el Python embebible. |
| LoRA / aprendizaje | Planificado | — | Fase 8, investigación. |
