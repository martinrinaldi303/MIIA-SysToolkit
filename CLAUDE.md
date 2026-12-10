# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Estado y comandos

Fase 2 (MVP sin IA): código completo (`4db82c2`). Probada en VirtualBox con Arch live (root) y Kali live (usuario `kali`, elevación con `sudo -n`), las dos arrancadas directo desde la ISO, no vía Ventoy. Resultados en `docs/compatibility-matrix.md`. Faltan Ubuntu y Clonezilla. El arranque real vía Ventoy ya se probó en Arch y Kali (ver abajo).

Fase 3 (memoria persistente), empezada el 2026-12-08: están la base SQLite (`miia/database/`, ADR 0009), el registro de sesiones, entornos y ejecuciones, y `miia/memory/` (memory_manager, experience_collector, feedback_manager, knowledge_manager, retrieval_engine) con `/memoria` en la TUI. Probada en VirtualBox (2026-12-08) con un disco compartido particionado como la unidad: Arch, Kali y Fedora 44 compartieron la base, y desenchufar a mitad de sesión deja la base íntegra y MIIA en modo degradado. Ubuntu 26.04 no arrancó en la VM. Con el USB real vía Ventoy, la memoria persistente quedó disponible en Arch y Kali (resultados en `docs/compatibility-matrix.md`). Ver `docs/roadmap.md`. Sin dependencias externas y sin build.

Fase 4 (IA local), empezada el 2026-12-08 (ADR 0010).

- Hecho:
  - `ai/model_manager`, `ai/llm_backend` e `interface/ai_view` (`/ia`).
  - El catálogo `config/models.catalog.json`.
  - El set `eval/intents.eval.json`, con `--eval-intents`.
- Probado solo con `tests/fixtures/fake_llama_server.py`.
- El catálogo fija `llama-server` `b12977` (21 archivos, armados con `deploy/stage_llama.py`) y tres modelos Qwen: Qwen2.5-1.5B (Lite), Qwen3-4B (Medium) y Qwen3-8B (Advanced).
- En `D:\MIIA` están el binario y los tres modelos (Lite, Medium y Advanced), con los hashes verificados.
- Al arrancar, la TUI ofrece activar la IA ([S/n]) y muestra el progreso en pasos 1/3 a 3/3. `llama-server` deja un hilo libre, corre con `nice 10` y muere con MIIA (SIGHUP, SIGTERM y `PR_SET_PDEATHSIG`): probado en Kali con `kill -HUP` y `kill -9`.
- Probado vía Ventoy en VM (Arch y Kali, Qwen3-4B, 31/32): ver `docs/compatibility-matrix.md`.

Fase 5 (adaptadores), empezada el 2026-12-09: adaptador `dracut_live` (Fedora) con fixture real. Fixture real de GParted (`gparted_vbox_real`, `debian_live`). Falta Clonezilla (VM `miia-cap`, creada para capturas) y lo que sigue según el roadmap.

Herramientas: 31, en 8 áreas, con 30 intenciones (`tools/intents.json`). Son R2 latencia, Wi-Fi y nmap; R3 copia forense, PhotoRec, respaldo, reparación de sistemas de archivos, IP fija/DHCP e instalar entornos gráficos (ADR 0013, la única que puede usar Internet); R4 solo `recovery.grub_repair`. Con la IA activa, `/explicar` explica el último resultado (ADR 0011): la salida va como dato delimitado y el modelo solo devuelve texto e ids de intenciones, nunca comandos. La charla (saludos, qué puede y qué no puede hacer) se contesta sin modelo, y con IA la intención `chat` responde en texto sin ejecutar nada (ADR 0012). `tests/test_registry_planner` lista las R2+ a propósito: agregar una obliga a revisarla. Las que solo arman informes llaman a `miia_best_effort` después de validar; las que escriben, no. Las pruebas de discos se hacen con `scsi_debug` (ver `docs/vm-testing.md`).

Lanzador `miia` vía Ventoy LiveInjection (`deploy/build_injection.py`, `deploy/live_injection/`): probado en Arch y Kali desde el USB real; falta probar Fedora, Mint y el ícono del menú. Ver `docs/ventoy-integration.md`. Las capturas se hacen con las VMs de ISO directa (`f`, `archilinu`, `kalilinux`, `u`, que leen las ISO de `C:\Users\martin\Desktop\ios`, no del USB) y `capture.sh`. Orden pendiente en `docs/roadmap.md`. Descargar el release oficial de llama.cpp y los GGUF, y copiarlos a `D:\MIIA`, requiere aprobación del usuario en cada paso.

### Prueba con el USB Ventoy real (hecha el 2026-12-08 en Arch y Kali)

Método: `D:\MIIA` copiado con `build_bundle.py`, el disco 1 (siempre verificado como "USB Disk 2.0" y **nunca** el 0) como VMDK crudo en una VM nueva, en modo **inmutable** (VirtualBox 7.2.8 lo acepta), y NAT con `--nat-localhostreachable1 on`. El usuario corrió el script de creación en una PowerShell de administrador; después la VM se pudo manejar sin elevación. Las escrituras de la VM no llegaron al USB (`D:\MIIA\data` no existe). Al terminar se desconecta el disco crudo **antes** de borrar la VM, y el descriptor `.vmdk` se borra a mano. Resultados y hallazgos (Ventoy 1.1.17 crea `/dev/mapper/sda1`, no `VentoyPart`) en `docs/compatibility-matrix.md`. Kali: `/dev/dm-1` sin enlace en `/dev/mapper`, y la detección se corrigió para leer `/sys/class/block/dm-*`. La VM `miia-ventoy` es del usuario: no borrarla. Para arrancarla, VBoxSVC tiene que estar elevado: el usuario cierra VirtualBox y corre `startvm` desde una PowerShell de administrador. Faltan Fedora, Ubuntu y Clonezilla, y la escritura real en la unidad. Para actualizar `D:\MIIA` o `D:\ventoy`, la VM tiene que estar apagada y hace falta aprobación. **Procedimiento completo, problemas conocidos y scripts: `docs/vm-testing.md`.**

```sh
python -m unittest discover -s tests -t .                       # todos los tests
python -m unittest tests.test_policy                            # un módulo
python -m unittest tests.test_executor.ExecutorTests.test_timeout_kills_process   # uno solo
python run_miia.py --detect | --list-tools                      # sin TUI
python deploy/build_bundle.py <destino>                         # bundle MIIA/ (no escribir en D: sin aprobación)
```

En el host Windows, `--list-tools` marca todo como `missing_deps: bash` porque el sondeo usa un PATH POSIX fijo. Es lo correcto: no se corrige para que "funcione" en Windows.

El host de desarrollo es Windows 11 (Python 3.14, sin WSL), pero **MIIA corre en Linux arrancado desde Ventoy**. Los scripts Bash no se pueden probar en el host: la validación real se hace en las ISO.

Lo hecho por fecha, hallazgos y pendientes: `docs/bitacora.md` (agregar una entrada por jornada de trabajo). Qué está implementado, experimental o planificado: `docs/estado.md`. Auditoría de seguridad del 2026-12-10: `docs/auditoria-2026-12-10.md`. Sus tres decisiones quedaron en los ADR 0014 (runtime firmado: `build_bundle.py` firma con la clave de `~/.miia-firma/`, que nunca va al USB ni al repo; sin ella no se publica una versión), 0015 (memoria en LUKS, retirada por el ADR 0017: tardaba mucho y aportaba poco) y 0016 (GPU Vulkan con vuelta a CPU).

## Documentos fuente de verdad

- `docs/requirements.md`: el pedido original del usuario, sin cambios. Define **qué** construir. Desde el ADR 0008, `docs/roadmap.md` usa la misma numeración de fases que el pedido (3 memoria persistente, 4 IA local, 5 adaptadores, 6 Ventoy y SSD, 7 seguridad, 8 LoRA). Los ADR 0001-0007 conservan la numeración vieja: ahí "Fase 3" significa IA local (hoy Fase 4), y así sucesivamente.
- `docs/architecture.md`: componentes, flujo, modelo de seguridad R0-R4, riesgos, alcance del MVP y estructura del repo.
- `docs/adr/`: decisiones. Para cambiar una se escribe un ADR nuevo; no se reescribe la anterior.
- `docs/compatibility-matrix.md`: qué paquetes trae **realmente** cada ISO (verificado leyendo manifiestos). Actualizarla cuando se verifique algo nuevo; no afirmar compatibilidad que no esté ahí.
- `docs/ventoy-integration.md`: acceso a la partición de Ventoy y mecanismos M1-M5 por entorno.
- `docs/vm-testing.md`: cómo probar en VirtualBox (ISO directa, disco compartido, USB real vía Ventoy), con los scripts.

## Arquitectura en una línea

Texto → `ai/intent_parser` (llm | rules | manual) → `Intent` → `core/planner` (+ `tool_registry`, `context_detector`/adapters) → `Plan` → `core/policy_engine` (decisión por paso) → confirmación en la TUI → `core/executor` → `ExecutionResult` → audit/reporting.

La memoria persistente (`database/database_manager.Store`) es una sola base en la unidad para todas las distros. Usa journal de rollback, no WAL. Ante una base dañada, de una versión más nueva, sin permiso de escritura o en Tails, pasa a memoria temporal y **nunca** borra ni "repara" el archivo. Las reglas de confianza (observado vs. propuesto, `verified` solo con feedback del usuario, `validated` solo desde soluciones verificadas) se aplican como CHECK y triggers en el esquema. Para cambiar el esquema se agrega una migración nueva; las ya publicadas no se editan.

`core/session.py` orquesta el flujo y es el único que llama a `executor.execute`; la TUI implementa `session.UserInterface` y no puede saltear la política. Las herramientas son `tools/<dominio>/<nombre>/{tool.json,run.sh}`; el catálogo `tools/intents.json` define qué herramientas resuelven cada intención y las palabras clave del backend de reglas. `load_registry` valida la coherencia manifiesto ↔ catálogo y aborta ante cualquier inconsistencia.

Toda lectura del sistema durante la detección pasa por `core/probe.Probe(root)`: los tests usan raíces falsas en `tests/fixtures/roots/`, que son **sintéticas** hasta capturar las reales (`--capture-fixture`). Para probar el ejecutor y la sesión, `tests/helpers.python_tool` crea herramientas falsas en Python que corren en Windows.

Cada flecha es un contrato en `schemas/*.schema.json`, validado con `miia/core/schema.py`, un validador propio de un subconjunto de JSON Schema. Si un schema necesita una palabra clave nueva, hay que implementarla en el validador: las desconocidas lanzan `SchemaError` a propósito. Fixtures en `tests/fixtures/contracts/{valid,invalid}/<schema>__<caso>.json`; cada schema necesita al menos uno de cada tipo.

## Invariantes que no se negocian

- **Solo stdlib, compatible con Python 3.12** (Mint 22.3 es el piso verificado). Nada que exija 3.13 o posterior, sin pip y sin curses. Tests con `unittest`.
- El modelo nunca produce comandos ni rutas: solo `Intent`. Nada de `shell=True`, `eval` ni interpolar texto del modelo o de una salida en argv. Los `{param}` de `argv` de un manifiesto son tokens completos.
- Los scripts se invocan por intérprete (`bash script -- args`), porque la partición de Ventoy es exFAT, sin bit de ejecución y posiblemente `noexec`. Primera línea `#!/usr/bin/env bash`, segunda `. "$(dirname "$0")/../../_lib/common.sh"` (ruta relativa: `sudo` limpia el entorno); esto y la ausencia de eval, dd, mkfs y `rm -r` lo verifica `tests/test_tools_static.py`.
- Valores de texto que empiezan con `-` se rechazan (inyección de opciones); las redes a escanear se limitan a RFC1918 con prefijo ≥ /22.
- La salida de herramientas pasa por `core/textsafe.sanitize_text` antes de mostrarse o de ir al Markdown (escapes ANSI).
- R4 (destructivo) deshabilitado por defecto, nunca desde `source: llm`, y con confirmación fuerte. La confirmación es de MIIA aunque el sistema tenga sudo sin contraseña o corra como root (Puppy).
- La salida de comandos, logs y archivos es dato no confiable, también cuando se reinyecta al modelo.
- Los campos que no se pueden determinar van como `null`; no se adivinan (`environment.schema.json`).

## Entorno objetivo real (unidad `D:`, etiqueta `Ventoy`)

USB Disk **2.0** de ~125 GB, MBR, partición de datos exFAT. `D:\ventoy\ventoy.json` existe desde el 2026-12-09: inyecta `D:\ventoy\miia_injection.tar.gz` en Kali, Arch, Fedora y Mint. Borrarlo desactiva la inyección. Las ISO y su estado verificado están en `docs/compatibility-matrix.md`. No escribir en `D:` (bundle, `ventoy.json`, persistencia) sin aprobación explícita: es la Fase 6.

## Reglas del usuario

No inventar compatibilidad no comprobada ni funcionalidad ficticia; documentar las limitaciones de cada distro; cada módulo con tests; nada depende de Internet; consultar documentación oficial (Ventoy, llama.cpp, GGUF, distros) cuando haga falta información actual. Responder en español rioplatense.
