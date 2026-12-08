# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Estado y comandos

Fase 2 (MVP sin IA): código completo; falta probarla en las ISO reales (checklist en `docs/usage.md`). Ver `docs/roadmap.md`. Sin dependencias externas y sin build.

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

- `docs/architecture.md`: componentes, flujo, modelo de seguridad R0-R4, riesgos, alcance del MVP y estructura del repo.
- `docs/adr/`: decisiones. Para cambiar una se escribe un ADR nuevo; no se reescribe la anterior.
- `docs/compatibility-matrix.md`: qué paquetes trae **realmente** cada ISO (verificado leyendo manifiestos). Actualizarla cuando se verifique algo nuevo; no afirmar compatibilidad que no esté ahí.
- `docs/ventoy-integration.md`: acceso a la partición de Ventoy y mecanismos M1-M5 por entorno.

## Arquitectura en una línea

Texto → `ai/intent_parser` (llm | rules | manual) → `Intent` → `core/planner` (+ `tool_registry`, `context_detector`/adapters) → `Plan` → `core/policy_engine` (decisión por paso) → confirmación en la TUI → `core/executor` → `ExecutionResult` → audit/reporting.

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

USB Disk **2.0** de ~125 GB, MBR, partición de datos exFAT. Todavía no existe `D:\ventoy\ventoy.json`. Las ISO y su estado verificado están en `docs/compatibility-matrix.md`. No escribir en `D:` (bundle, `ventoy.json`, persistencia) sin aprobación explícita: es la Fase 5.


## Reglas del usuario

No inventar compatibilidad no comprobada ni funcionalidad ficticia; documentar las limitaciones de cada distro; cada módulo con tests; nada depende de Internet; consultar documentación oficial (Ventoy, llama.cpp, GGUF, distros) cuando haga falta información actual. Responder en español rioplatense.
