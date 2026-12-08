# Roadmap

Cada fase termina con un **criterio de salida verificable**. No se pasa a la siguiente sin cumplirlo.
Las estimaciones suponen una persona a tiempo parcial y son orientativas.

## Fase 1: Arquitectura ✅ (2026-12-07)

- [x] Requisitos, componentes y flujo (`docs/architecture.md`)
- [x] Decisiones justificadas (`docs/adr/`)
- [x] Compatibilidad verificada de las ISO de la unidad (`docs/compatibility-matrix.md`)
- [x] Limitaciones y mecanismos de Ventoy (`docs/ventoy-integration.md`)
- [x] Contratos como JSON Schema + validador stdlib + tests (`schemas/`, `miia/core/schema.py`)

**Salida:** `python -m unittest discover -s tests -t .` pasa.

## Fase 2: MVP sin IA (~3-4 semanas)

1. `core/config` (TOML con defaults y lista de exclusión de rutas) y `core/audit`.
2. `core/context_detector` + adaptadores `generic`, `debian_live`, `casper` y `archiso`, con fixtures de os-release y cmdline.
3. `core/tool_registry` (carga y valida manifiestos, sondea dependencias).
4. `core/policy_engine`: tabla de casos exhaustiva, que es el componente más testeado.
5. `core/executor`: argv sin shell, timeout, entorno mínimo, truncado, `sudo -n` solo si se aprobó. Tests con scripts falsos (dormir, salida enorme, exit codes).
6. Unas 10 herramientas R0/R1 (lista en `architecture.md` §9), cada una con fixture de salida real.
7. `ai/intent_parser` backends `rules` y `manual`, y `core/planner`.
8. `core/reporting` (JSON + Markdown con redacción) e `interface/tui`.
9. `launcher/miia.sh` (búsqueda del montaje de Ventoy según `ventoy-integration.md`).

**Salida:** tests en el host + MIIA arrancado a mano desde la unidad en **Kali, Ubuntu 26.04 y Clonezilla reales**, con un informe que valida contra el schema.

## Fase 3: IA local (~3 semanas)

1. Verificar en la documentación oficial de llama.cpp: flags de build portable, API de `llama-server` y salida restringida por JSON Schema o gramática.
2. Compilar `llama-server` en base glibc 2.39 y probarlo en las ISO de la Fase 2.
3. `ai/model_manager`: perfiles Lite/Medium/Advanced, catálogo con hash y licencia, arranque a pedido.
4. Elegir modelos Qwen concretos por perfil y medir el tiempo de carga desde la unidad USB 2.0.
5. Backend `llm` del intent_parser con gramática generada desde el registry, sin R4.
6. Conjunto de evaluación de frases en español e inglés → intención esperada; umbral mínimo de acierto por perfil.

**Salida:** el set de evaluación alcanza el umbral, y si el modelo falla o no está presente, MIIA sigue funcionando.

## Fase 4: Adaptadores (~continuo)

Fedora Live, Tails (sin escritura ni red por defecto), Puppy (root), GParted, R2 de red (nmap acotado a RFC1918) y R3. Modo asistencia WinPE para HBCD. Para cada entorno: capturar fixtures reales y actualizar `compatibility-matrix.md`.

**Salida:** cada adaptador tiene fixtures reales y las limitaciones documentadas.

## Fase 5: Ventoy y despliegue

`deploy/` arma el bundle `MIIA/`, verifica la versión de Ventoy instalada, prueba LiveInjection ISO por ISO, aplica la plantilla de `ventoy.json` **con aprobación** y la persistencia opcional.

**Salida:** checklist de arranque real completado por cada ISO.

## Fase 6: Seguridad y pruebas

Tests de inyección (argumentos, salida maliciosa que intenta un prompt-injection, nombres de archivo hostiles), permisos, timeouts, operaciones R4 bloqueadas y una revisión de seguridad del executor y la política.

**Salida:** informe de revisión sin hallazgos críticos abiertos.
