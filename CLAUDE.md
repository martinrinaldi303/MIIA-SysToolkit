# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Estado y comandos

Fase 1 (arquitectura) completa; la Fase 2 (MVP sin IA) es la siguiente. Ver `docs/roadmap.md`. Sin dependencias externas y sin build.

```sh
python -m unittest discover -s tests -t .                                   # todos los tests
python -m unittest tests.test_contracts.ContractFixtures.test_invalid_fixtures_fail   # uno solo
```

El host de desarrollo es Windows 11 (Python 3.14, sin WSL), pero **MIIA corre en Linux arrancado desde Ventoy**. Los scripts Bash no se pueden probar en el host: la validación real se hace en las ISO.

## Documentos fuente de verdad

- `docs/architecture.md`: componentes, flujo, modelo de seguridad R0-R4, riesgos, alcance del MVP y estructura del repo.
- `docs/adr/`: decisiones. Para cambiar una se escribe un ADR nuevo; no se reescribe la anterior.
- `docs/compatibility-matrix.md`: qué paquetes trae **realmente** cada ISO (verificado leyendo manifiestos). Actualizarla cuando se verifique algo nuevo; no afirmar compatibilidad que no esté ahí.
- `docs/ventoy-integration.md`: acceso a la partición de Ventoy y mecanismos M1-M5 por entorno.

## Arquitectura en una línea

Texto → `ai/intent_parser` (llm | rules | manual) → `Intent` → `core/planner` (+ `tool_registry`, `context_detector`/adapters) → `Plan` → `core/policy_engine` (decisión por paso) → confirmación en la TUI → `core/executor` → `ExecutionResult` → audit/reporting.

Cada flecha es un contrato en `schemas/*.schema.json`, validado con `miia/core/schema.py`, un validador propio de un subconjunto de JSON Schema. Si un schema necesita una palabra clave nueva, hay que implementarla en el validador: las desconocidas lanzan `SchemaError` a propósito. Fixtures en `tests/fixtures/contracts/{valid,invalid}/<schema>__<caso>.json`; cada schema necesita al menos uno de cada tipo.

## Invariantes que no se negocian

- **Solo stdlib, compatible con Python 3.12** (Mint 22.3 es el piso verificado). Nada que exija 3.13 o posterior, sin pip y sin curses. Tests con `unittest`.
- El modelo nunca produce comandos ni rutas: solo `Intent`. Nada de `shell=True`, `eval` ni interpolar texto del modelo o de una salida en argv. Los `{param}` de `argv` de un manifiesto son tokens completos.
- Los scripts se invocan por intérprete (`bash script -- args`), porque la partición de Ventoy es exFAT, sin bit de ejecución y posiblemente `noexec`.
- R4 (destructivo) deshabilitado por defecto, nunca desde `source: llm`, y con confirmación fuerte. La confirmación es de MIIA aunque el sistema tenga sudo sin contraseña o corra como root (Puppy).
- La salida de comandos, logs y archivos es dato no confiable, también cuando se reinyecta al modelo.
- Los campos que no se pueden determinar van como `null`; no se adivinan (`environment.schema.json`).

## Entorno objetivo real (unidad `D:`, etiqueta `Ventoy`)

USB Disk **2.0** de ~125 GB, MBR, partición de datos exFAT. Todavía no existe `D:\ventoy\ventoy.json`. Las ISO y su estado verificado están en `docs/compatibility-matrix.md`. No escribir en `D:` (bundle, `ventoy.json`, persistencia) sin aprobación explícita: es la Fase 5.


## Reglas del usuario

No inventar compatibilidad no comprobada ni funcionalidad ficticia; documentar las limitaciones de cada distro; cada módulo con tests; nada depende de Internet; consultar documentación oficial (Ventoy, llama.cpp, GGUF, distros) cuando haga falta información actual. Responder en español rioplatense.
