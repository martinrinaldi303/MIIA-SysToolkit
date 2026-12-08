# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Estado y comandos

Fase 2 (MVP sin IA): código completo (`4db82c2`). Probada en VirtualBox con Arch live (root) y Kali live (usuario `kali`, elevación con `sudo -n`), las dos arrancadas directo desde la ISO, no vía Ventoy. Resultados en `docs/compatibility-matrix.md`. Faltan Ubuntu, Clonezilla y el arranque real vía Ventoy.

Fase 3 (memoria persistente), empezada el 2026-12-08: están la base SQLite (`miia/database/`, ADR 0009), el registro de sesiones, entornos y ejecuciones, y `miia/memory/` (memory_manager, experience_collector, feedback_manager, knowledge_manager, retrieval_engine) con `/memoria` en la TUI. Probada en VirtualBox (2026-12-08) con un disco compartido particionado como la unidad: Arch, Kali y Fedora 44 compartieron la base, y desenchufar a mitad de sesión deja la base íntegra y MIIA en modo degradado. Ubuntu 26.04 no arrancó en la VM. Falta la unidad real vía Ventoy (método en `docs/usage.md`, resultados en `docs/compatibility-matrix.md`). Ver `docs/roadmap.md`. Sin dependencias externas y sin build.

### Prueba pendiente: USB Ventoy real en VirtualBox (decidida el 2026-12-08, postergada por el usuario)

El usuario eligió probar arrancando el **USB real** (disco 1 de Windows, "USB Disk 2.0", 125 GB, MBR, `D:`) en vez de un disco virtual con Ventoy. Plan acordado, con confirmación del usuario en cada paso que escribe o necesita admin:

1. Copiar el bundle con `python deploy/build_bundle.py D:\MIIA` (pedir aprobación antes de escribir en `D:`).
2. Darle al usuario **un** comando para una PowerShell de administrador que cree el VMDK crudo de `\\.\PhysicalDrive1`. Antes, volver a verificar que el disco 1 es el USB y **nunca** el disco 0 (NVMe del sistema).
3. Conectarlo a una VM **nueva** (no `kalilinux` ni `archilinu`) en modo **inmutable**, para que las escrituras no lleguen al USB. No está verificado que VirtualBox 7.2.8 acepte inmutable en discos crudos: si no lo acepta, frenar y consultar.
4. Durante la prueba: VirtualBox abierto como admin, no usar `D:` desde Windows y rechazar cualquier "examinar y reparar".
5. Sacar los resultados igual que en las pruebas anteriores (servidor HTTP en 127.0.0.1, que la VM ve en 10.0.2.2; ver `docs/usage.md`).


```sh
python -m unittest discover -s tests -t .                       # todos los tests
python -m unittest tests.test_policy                            # un módulo
python -m unittest tests.test_executor.ExecutorTests.test_timeout_kills_process   # uno solo
python run_miia.py --detect | --list-tools                      # sin TUI
python deploy/build_bundle.py <destino>                         # bundle MIIA/ (no escribir en D: sin aprobación)
```

En el host Windows, `--list-tools` marca todo como `missing_deps: bash` porque el sondeo usa un PATH POSIX fijo. Es lo correcto: no se corrige para que "funcione" en Windows.

El host de desarrollo es Windows 11 (Python 3.14, sin WSL), pero **MIIA corre en Linux arrancado desde Ventoy**. Los scripts Bash no se pueden probar en el host: la validación real se hace en las ISO.

## Documentos fuente de verdad

- `docs/requirements.md`: el pedido original del usuario, sin cambios. Define **qué** construir. Desde el ADR 0008, `docs/roadmap.md` usa la misma numeración de fases que el pedido (3 memoria persistente, 4 IA local, 5 adaptadores, 6 Ventoy y SSD, 7 seguridad, 8 LoRA). Los ADR 0001-0007 conservan la numeración vieja: ahí "Fase 3" significa IA local (hoy Fase 4), y así sucesivamente.
- `docs/architecture.md`: componentes, flujo, modelo de seguridad R0-R4, riesgos, alcance del MVP y estructura del repo.
- `docs/adr/`: decisiones. Para cambiar una se escribe un ADR nuevo; no se reescribe la anterior.
- `docs/compatibility-matrix.md`: qué paquetes trae **realmente** cada ISO (verificado leyendo manifiestos). Actualizarla cuando se verifique algo nuevo; no afirmar compatibilidad que no esté ahí.
- `docs/ventoy-integration.md`: acceso a la partición de Ventoy y mecanismos M1-M5 por entorno.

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

USB Disk **2.0** de ~125 GB, MBR, partición de datos exFAT. Todavía no existe `D:\ventoy\ventoy.json`. Las ISO y su estado verificado están en `docs/compatibility-matrix.md`. No escribir en `D:` (bundle, `ventoy.json`, persistencia) sin aprobación explícita: es la Fase 6.


## Reglas del usuario

No inventar compatibilidad no comprobada ni funcionalidad ficticia; documentar las limitaciones de cada distro; cada módulo con tests; nada depende de Internet; consultar documentación oficial (Ventoy, llama.cpp, GGUF, distros) cuando haga falta información actual. Responder en español rioplatense.
