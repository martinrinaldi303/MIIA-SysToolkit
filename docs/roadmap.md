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

## Fase 2: MVP sin IA (código completo 2026-12-07; falta la verificación en ISO reales)

- [x] `core/config`, `core/audit`, `core/paths` (exclusión de rutas sensibles)
- [x] `core/context_detector` + adaptadores `tails`, `debian_live`, `casper`, `archiso`, `generic` (fixtures **sintéticos**)
- [x] `core/tool_registry` + catálogo `tools/intents.json` con chequeos semánticos
- [x] `core/policy_engine` (tabla de casos), `core/planner`, `core/arguments` (validación tipada)
- [x] `core/executor`: sin shell, entorno mínimo, timeout por grupo de procesos, salida acotada
- [x] 12 herramientas R0/R1 en Bash, más chequeos estáticos (sin eval, sin comandos destructivos, LF)
- [x] `ai/intent_parser` (reglas + manual), `core/session`, `core/reporting` (JSON + Markdown con redacción), `interface/tui`
- [x] `launcher/miia.sh`, `run_miia.py` (`python3 -I`) y `deploy/build_bundle.py`
- [x] Prueba en Arch live (VirtualBox, 2026-12-07): 3 bugs encontrados y corregidos; primera fixture real (`tests/fixtures/roots/archiso_vbox_real`)
- [x] Prueba en Kali live (VirtualBox, 2026-12-07), como usuario no root: elevación con `sudo -n` verificada, sin bugs nuevos; fixture real `kali_vbox_real`
- [ ] **Prueba real en Ubuntu 26.04 y Clonezilla, y en Kali arrancada vía Ventoy desde la unidad** (checklist en `docs/usage.md`) y reemplazo de los fixtures sintéticos por capturas reales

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
