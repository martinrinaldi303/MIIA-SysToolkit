[English](0001-python-stdlib-bash.md) · **Español**

# ADR 0001: Núcleo Python solo con stdlib (≥ 3.12) + herramientas en Bash

## Contexto
Las ISO live no tienen pip ni Internet y no se pueden modificar. Se verificó python3 en Arch (3.14.6), Clonezilla (3.14.6), GParted (3.13.9), Kali (3.14.7), Mint (3.12.3) y Ubuntu (3.14.3). Ver `docs/compatibility-matrix.md`.

## Decisión
- Núcleo, IA, política, informes y TUI en Python **usando solo la stdlib**, con compatibilidad mínima **3.12** (el piso verificado). La configuración usa `tomllib`.
- Los diagnósticos del sistema van en Bash cuando envuelven utilidades del sistema. Si el parseo es complejo, se usa Python con `-I`.
- C++ no entra. Solo se reconsidera si una medición demuestra un cuello de botella.
- Tests con `unittest` (stdlib), sin pytest.

## Consecuencias
- No hay dependencias externas, así que no hay vendoring ni conflictos con el Python de la ISO.
- Hay que escribir un validador mínimo de JSON Schema (`miia/core/schema.py`) en lugar de usar `jsonschema`.
- La TUI no usa curses (falta o está limitado en algunas builds) ni `rich`: es un REPL con ANSI opcional.
