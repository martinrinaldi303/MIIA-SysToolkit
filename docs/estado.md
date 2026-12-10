# Estado de las funciones (2026-12-10)

Una sola tabla para saber qué está hecho, qué es experimental y qué está planificado. El detalle por fecha está en `bitacora.md`; qué trae cada distro, en `compatibility-matrix.md`.

- **Implementado:** código con tests y probado en Linux real (VM o equipo).
- **Experimental:** código con tests, pero con poca prueba real o con limitaciones conocidas.
- **Planificado:** todavía no hay código.

| Función | Estado | Dónde se probó | Notas |
|---|---|---|---|
| Detección del entorno (adaptadores `debian_live`, `archiso`, `dracut_live`, genérico) | Implementado | Arch, Kali, Fedora, GParted (VM); Kali (equipo real) | Clonezilla, Ubuntu, Mint, Puppy, Tails: sin probar. |
| Planificador, política R0-R4 y ejecutor | Implementado | Arch, Kali (VM y vía Ventoy); Kali (equipo real) | R4 apagado por defecto. |
| Memoria persistente SQLite en la unidad | Implementado | Arch, Kali, Fedora (VM); Kali (equipo real) | Sesiones simultáneas con candado: probado en Kali vía Ventoy (`flock` en exFAT). |
| Lanzador `miia` (LiveInjection) | Implementado | Arch y Kali vía Ventoy; Kali (equipo real) | Fedora, Mint y el ícono del menú: sin probar. |
| IA local (`llama-server`, Qwen) | Implementado | Kali y Arch vía Ventoy (Medium); Kali equipo real (Advanced) | Solo CPU. |
| `/explicar` | Experimental | Kali vía Ventoy (Medium) | Calidad y tiempos en equipo real: sin medir. |
| Charla sin modelo y conversación libre (`chat`) | Experimental | Charla: Kali vía Ventoy. `chat` con IA: solo tests | ADR 0012. |
| Aviso de una segunda IA de MIIA | Experimental | Kali vía Ventoy (detección con `llama-server` real) | Lee `/proc`. |
| Herramientas de discos, red, forense y recuperación (36 en total desde el 2026-12-10) | Implementado / experimental | Ver bitácora y matriz | Wi-Fi, switch, adaptador serie, batería y NTFS de un Windows real: sin probar. |
| Correcciones de la auditoría del 2026-12-10 | Implementado | Kali vía Ventoy (VM) | Sin probar: `deleted_files` con PhotoRec fallando y `grub_repair` en UEFI. |
| CI (unittest, `bash -n`, ShellCheck) | Experimental | — | `.github/workflows/ci.yml`: corre recién al subirlo. |
| Instalar entornos gráficos (`system.desktop_install`) | Experimental | Solo tests (`--dry-run`) | ADR 0013. Usa Internet o paquetes del USB. Nombres de Arch y Fedora sin verificar. |
| Abrir el escritorio al salir (startx o reinicio de lightdm/sddm) | Experimental | Solo tests | ADR 0019. Falta probar `startx` como root en Arch y `autologin-session` de lightdm en Kali. Con gdm no se ofrece. |
| Elegir disco, partición, carpeta montada, placa de red o red con un número | Experimental | Solo tests (raíz sintética) | `core/inventory.py`: lee `/sys`, `/proc` y `/run/udev`. Sin los datos de udev (`/run/udev/data`) no muestra sistema de archivos ni etiqueta. |
| Salir con `salir`/`exit` con o sin barra | Experimental | Solo tests | En Arch (2026-12-10), `exit` sin barra no cerraba MIIA. |
| `/apagar` y `/reiniciar` | Experimental | Solo tests | Cierran MIIA y después `systemctl poweroff/reboot` (con sudo si no es root). |
| Montar y desmontar (`storage.mount`, `storage.unmount`) y montar en el momento | Experimental | Solo tests | ADR 0020. Lectura por defecto, sin reproducir el journal. Falta verificar `ntfs3`/`ntfs-3g` y `rescue=nologreplay` en cada ISO. |
| Opcionales con Enter = valor por defecto (`ask_if`) y destino en el mismo disco marcado | Experimental | Solo tests (raíz sintética) | Instalar escritorio ya permite "descargar al USB". |
| Prueba de superficie (`storage.surface_scan`) | Experimental | Solo tests (`bash -n`) | `badblocks` solo lectura. MIIA no muestra el avance mientras corre. Qué ISO trae `badblocks`: sin verificar. |
| Diagnóstico Wi-Fi (`networking.wifi_diagnostic`) | Experimental | Solo tests (`bash -n`) | Solo lee. Placas USB sin driver: no las detecta (las PCI sí). |
| Chequeo general (`system.health_check`) | Experimental | Solo tests (`bash -n`) | Solo lectura, sin tráfico de red. |
| GPU (Vulkan) | Experimental | Solo tests (servidor falso) | ADR 0016. En Arch live queda en CPU (sin libvulkan). Ganancia en GPU integrada sin medir. |
| Verificación firmada del runtime | Experimental | Solo tests | ADR 0014. Protege si comparás la huella con la anotada fuera del USB. |
| Cifrado de la memoria (LUKS) | Retirado | Equipo real: tardó mucho y quedó a medio crear por un corte de luz | ADR 0017. La memoria queda sin cifrar (limitación documentada). |
| Instalador de la unidad | Planificado | — | ADR 0018 (propuesta), Fase 6. Falta decidir cómo corre en Windows. |
| HBCD / WinPE | Planificado | — | Fase 5; plan en el roadmap. HBCD no trae Python ni PowerShell: primero relevarlo y probar el Python embebible. |
| LoRA / aprendizaje | Planificado | — | Fase 8, investigación. |
