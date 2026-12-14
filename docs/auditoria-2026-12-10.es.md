[English](auditoria-2026-12-10.md) · **Español**

# Auditoría correctiva (2026-12-10)

Diagnóstico hecho leyendo el código **actual** (commit `6bfba04` más la bitácora sin commitear), antes de modificar nada. Cada punto dice qué se encontró, con la evidencia, y qué se hace. "Ahora" significa en esta jornada; "Decisión" significa que hace falta que Martín elija algo (o aprobar una descarga) antes de implementarlo.

Estados: **Falla** = el código no hace lo que se espera o lo que dice la documentación. **Parcial** = existe pero tiene huecos. **Bien** = verificado que ya está. **No existe** = falta.

## 1. Seguridad e integridad

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| Verificación criptográfica del runtime | **No existe** | Solo los modelos y `llama-server` tienen sha256 en el catálogo. Los scripts de `tools/` y el código Python se ejecutan desde la unidad sin verificar, y las herramientas `root` corren con `sudo`. | Decisión (ver §7). |
| Manifiestos firmados con clave pública | **No existe** | La stdlib de Python no trae firmas asimétricas (Ed25519, RSA). | Decisión (ver §7). |
| Unidad modificada que sustituye scripts | **Falla de diseño** | Quien modifique la unidad puede cambiar `run.sh` de una herramienta `root` y MIIA lo ejecuta con `sudo -n bash`. Además hay una ventana entre leer y ejecutar el script (la unidad sigue montada con escritura). | Decisión (ver §7). |
| Entorno heredado por `llama-server` | **Parcial** | `server_env` quita `LLAMA_*`, `GGML_*` y `HF_*`, pero hereda todo lo demás (incluye `LD_PRELOAD`, variables de proxy, etc.). | **Ahora:** lista blanca mínima (`PATH`, `HOME`, `LANG`, `LC_*`, `TMPDIR`) más `LD_LIBRARY_PATH`. |
| Credenciales visibles en `/proc` | **Falla** | `--api-key <clave>` va en argv: cualquier usuario del sistema la lee en `/proc/<pid>/cmdline` y puede usar el servidor. | **Ahora:** `--api-key-file` dentro del directorio privado (modo 700). Verificado que el binario `b12977` trae esa opción. |
| Separación de privilegios núcleo/herramientas | **Parcial** | El núcleo corre como usuario y solo se eleva la herramienta que lo declara (`privilege: root`, `sudo -n`). En entornos donde el usuario ya es root (Arch live, Puppy) todo corre como root, incluido `llama-server`. | Documentado; bajar `llama-server` a un usuario sin privilegios cuando MIIA es root queda para después. |

## 2. Privilegios y políticas

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| Núcleo sin root cuando se puede | **Bien** | El lanzador y `miia.sh` no piden root; la elevación es por herramienta. | — |
| Elevación controlada por herramienta | **Bien** | `decision.elevate` sale del manifiesto y la política; `sudo -n` con preautorización interactiva. | — |
| Confirmación fuerte de R4 | **Falla** | `confirm_strong` pide escribir `values["device"]`, pero `grub_repair` usa el parámetro `disk`: termina pidiendo el id de la herramienta, no el disco. | **Ahora:** pedir el dispositivo de cualquier parámetro `block_device` y mostrar modelo, tamaño y si está montado antes de confirmar. |
| Identificación inequívoca del destino | **Parcial** | Las confirmaciones muestran `/dev/sdX`, que puede cambiar entre arranques. | **Ahora:** mostrar modelo y tamaño (desde sysfs) junto al nombre. |

## 3. Recuperación y almacenamiento

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| Código de salida de `fs_repair` | **Falla** | Termina siempre con `exit 0`, aunque `e2fsck` deje errores (4) o `ntfsfix` falle. MIIA lo muestra como `ok`. | **Ahora:** salir con error cuando la reparación falla o deja errores. |
| Código de salida de `deleted_files` | **Falla** | `photorec … \|\| true` y `exit 0`: si PhotoRec falla, se informa éxito con 0 archivos. | **Ahora:** guardar el código; error si PhotoRec falla. |
| Respaldo en otro disco físico | **Falla** | `backup_files` verifica que el destino no esté en RAM ni dentro del origen, pero **no** que esté en otro disco físico. | **Ahora:** `miia_require_other_disk` entre origen y destino. |
| Imagen forense de un disco montado | **Falla** | `disk_image` no mira si el origen está montado; con escritura, la imagen sale inconsistente. | **Ahora:** se niega si alguna partición del origen está montada con escritura. |
| GRUB en UEFI | **Parcial** | Exige `--efi` con una carpeta `EFI/`, pero no comprueba que sea un punto de montaje FAT ni que esté en el disco indicado. | **Ahora:** `--efi` debe ser un montaje `vfat` de una partición de `--disk`. |
| Archivos incompletos | **Parcial** | Si `disk_image` se corta, queda un `.img` parcial con el mismo nombre que uno completo. | **Ahora:** se escribe como `.img.partial` y se renombra al verificar. |

## 4. Privacidad

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| Redacción en informes y auditoría | **Parcial** | `redact` cubre claves JSON (`serial`, `wwn`, `uuid`…) y MAC, pero no el **texto**: `smartctl` ("Serial Number:"), `disk_hash` ("serie:") y `lsblk` en texto pasan sin redactar a la memoria y al informe. | **Ahora:** patrones de texto para número de serie, WWN, LU WWN y UUID. |
| Argumentos sensibles en la auditoría | **Parcial** | `audit.jsonl` guarda `values` y `argv` tal cual. | **Ahora:** pasan por `redact`. |
| Rutas, usuarios y red | **Parcial** | Las IP privadas y las rutas quedan en el informe porque son el diagnóstico. | Documentado como limitación; se revisa con el cifrado. |
| Cifrado de lo persistente | **No existe** | La stdlib no trae cifrado simétrico (AES): no se puede cifrar la base sin dependencias. | Decisión (ver §7). |

## 5. Estabilidad

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| Despliegue atómico | **Falla** | `build_bundle.py` borra `runtime/` y copia encima: un corte a mitad deja la unidad sin runtime. | **Ahora:** copiar a `runtime.new`, renombrar y guardar el anterior como `runtime.old` (rollback). |
| Sesiones simultáneas en SQLite | **Falla** | `begin_session` marca **todas** las sesiones abiertas como `interrupted`: al abrir la segunda MIIA (como pasó el 2026-12-10), la primera, que seguía viva, quedó como interrumpida. | **Ahora:** cada sesión tiene un candado (`flock`) mientras está abierta; solo se marcan las que no tienen dueño vivo. |
| Dos IA a la vez | **Falta** | Dos MIIA cargaron dos modelos (14 GB entre los dos). | **Ahora:** antes de iniciar la IA, avisar si hay otro `llama-server` de MIIA y pedir confirmación. |

## 6. Calidad y documentación

| Punto | Estado | Evidencia | Qué se hace |
|---|---|---|---|
| CI | **No existe** | No hay `.github/workflows`. | **Ahora:** workflow con `unittest` (Python 3.12 y la última), `bash -n` y ShellCheck. No se publica nada hasta que lo apruebes. |
| Pruebas de políticas | **Bien** | `tests/test_policy.py` cubre R0-R4, Tails, origen `llm` y la lista revisada de R2+. | Se agregan las de esta auditoría. |
| Implementado / experimental / planificado | **Parcial** | Está repartido entre `roadmap.md`, la bitácora y la matriz. | **Ahora:** tabla única en `docs/estado.md`. |

## Hecho el 2026-12-10

Todo lo marcado **Ahora** está implementado, con tests nuevos en `tests/test_audit_fixes.py`, `tests/test_database.py`, `tests/test_bundle.py` y `tests/test_llm.py`. Pasan los 250 tests en Windows (4 salteados) y `bash -n` en todos los scripts.

**Probado en Kali vía Ventoy (VM `miia-ventoy`, USB real inmutable), 2026-12-10:**
- los 250 tests pasan en Linux (Python 3.14.7);
- `llama-server` real (Lite): la clave no aparece en `/proc/<pid>/cmdline`, el servidor responde con la clave del archivo y rechaza una incorrecta (401); su entorno solo tiene `HOME`, `LANG`, `LANGUAGE`, `LD_LIBRARY_PATH` y `PATH`; `other_servers` lo encuentra con su RAM, y después de `stop` ya no;
- dos MIIA a la vez sobre la unidad exFAT: la segunda contestó la charla sin modelo y la sesión de la primera quedó `open` con su candado (`flock` anda en exFAT);
- con `scsi_debug` y un loop: el respaldo al mismo disco físico se niega y a otro disco anda; la copia forense se niega con el origen montado con escritura (código 5) y desmontado termina verificada, sin `.partial`; `fs_repair` con el inodo raíz dañado termina con error (código 1) y con un sistema sano, bien.

**Sin probar todavía:** `deleted_files` con un PhotoRec que falla, `grub_repair` en UEFI y el CI (corre al subirlo).

## 7. Decisiones pendientes

1. **Integridad del runtime.** Sin un ancla de confianza fuera de la unidad, una firma no protege contra alguien que cambia la unidad: puede cambiar también la clave y el verificador. Propuesta:
   - un manifiesto con el sha256 de cada archivo del runtime, generado al armar el bundle;
   - firma Ed25519 con un verificador en Python puro (RFC 8032; lento pero suficiente para un archivo);
   - la huella de la clave pública se muestra al arrancar, para compararla con la que Martín tiene anotada fuera de la unidad;
   - antes de elevar, la herramienta se copia a RAM (directorio 700), se verifica ahí y se ejecuta esa copia. Eso cierra la ventana entre verificar y ejecutar.
2. **Cifrado de la memoria.** Opciones: un contenedor LUKS en la unidad (lo abre el sistema con `cryptsetup`, no MIIA), o aceptar la limitación y redactar más. Sin dependencias externas no hay cifrado dentro de Python.
3. **GPU.** El `llama-server` de la unidad es la compilación **solo CPU** (no trae bibliotecas Vulkan ni CUDA). Para cargar el modelo en VRAM hace falta el asset Vulkan del mismo release `b12977` (descarga: requiere tu aprobación). La matriz dice que Kali y Mint traen `mesa-vulkan-drivers` y `libvulkan1`; Arch no. En tu equipo la GPU es la integrada del Ryzen 5600GT, que comparte la RAM: la ganancia esperada es moderada, no se puede afirmar sin medirla.

## Decisiones tomadas (2026-12-10)

Martín pidió implementar las tres:
1. Firma del runtime: ADR 0014 (clave en su PC, huella `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`).
2. Cifrado: ADR 0015 (contenedor LUKS de 1 GB), retirado por el ADR 0017 después de probarlo: tardaba mucho y aportaba poco. Se acepta la limitación.
3. GPU: ADR 0016 (asset Vulkan del mismo release, con vuelta automática a CPU).

Las tres tienen tests y falta probarlas en Linux.
