[English](0006-llama-server-local.md) · **Español**

# ADR 0006: llama.cpp como `llama-server` local con salida restringida

## Contexto
Se necesita inferencia offline en CPU de distintas generaciones, con GPU opcional, desde Python sin dependencias. La unidad es USB 2.0, así que cargar modelos es lento.

## Decisión
- Se distribuye el binario `llama-server` de llama.cpp en `MIIA/bin/linux-x86_64/`. Se copia a tmpfs antes de ejecutarlo (exFAT/noexec) y escucha **solo en 127.0.0.1** con un puerto efímero.
- Python habla por HTTP con `urllib` (stdlib) y pide salida restringida por gramática o JSON Schema derivada de `schemas/intent.schema.json`.
- Compilado con selección de variantes de CPU en runtime y glibc ≤ 2.39 (Mint 22.3 / Ubuntu 24.04 son la base más antigua). **Las opciones exactas de build y de la API se verifican contra la documentación oficial de llama.cpp en la Fase 3.**
- Perfiles por RAM disponible (`MemAvailable`, no total): Lite, Medium y Advanced, con límites de tamaño de archivo y contexto. Los modelos concretos (familia Qwen) se eligen en la Fase 3 con su licencia y hash en `config/models.catalog.json`.
- El modelo se arranca a pedido, no al iniciar MIIA.

## Consecuencias
- Si no hay binario, modelo o RAM suficiente, MIIA sigue con `rules` y `manual`.
- Mantener un binario por arquitectura (por ahora solo x86_64).
