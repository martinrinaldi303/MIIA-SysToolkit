# Roadmap

Cada fase termina con un **criterio de salida verificable**. No se pasa a la siguiente sin cumplirlo.
Las estimaciones suponen una persona a tiempo parcial y son orientativas.
La numeración de fases es la del pedido original (`docs/requirements.md`), según el ADR 0008.

## Fase 1: Arquitectura ✅ (2026-12-07)

- [x] Requisitos, componentes y flujo (`docs/architecture.md`)
- [x] Decisiones justificadas (`docs/adr/`)
- [x] Compatibilidad verificada de las ISO de la unidad (`docs/compatibility-matrix.md`)
- [x] Limitaciones y mecanismos de Ventoy (`docs/ventoy-integration.md`)
- [x] Contratos como JSON Schema + validador stdlib + tests (`schemas/`, `miia/core/schema.py`)

**Salida:** `python -m unittest discover -s tests -t .` pasa.

## Fase 2: MVP sin IA (código 2026-12-07; SQLite agregado al alinear con el pedido; falta la verificación en ISO reales)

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
- [x] SQLite (ADR 0009): `database/database_manager`, `database/database_migrations`, registro de sesiones, entornos, herramientas disponibles y ejecuciones; estado de persistencia en la TUI
- [ ] **Prueba real en Ubuntu 26.04 y Clonezilla** (checklist en `docs/usage.md`) y reemplazo de los fixtures sintéticos por capturas reales. Kali y Arch vía Ventoy, desde el USB real en VM: hechas el 2026-12-08 (`docs/vm-testing.md`).

**Salida:** tests en el host + MIIA arrancado a mano desde la unidad en **Kali, Ubuntu 26.04 y Clonezilla reales**, con un informe que valida contra el schema y la sesión registrada en SQLite (`import sqlite3` y versión de SQLite anotados en `compatibility-matrix.md`).

## Fase 3: Memoria persistente (en curso desde 2026-12-08; 1-6 completos, 7 probada en VM con Arch, Kali y Fedora; faltan Ubuntu y la unidad real vía Ventoy)

1. `memory/memory_manager`: memoria de sesión (RAM), episódica (sesiones, diagnósticos, ejecuciones) y semántica (conocimiento consolidado), más el contexto del entorno. Ninguna depende del modelo.
2. `memory/experience_collector`: arma un diagnóstico `observed` desde las ejecuciones de una sesión (problema, entorno, herramientas y resultados).
3. `memory/feedback_manager`: el usuario confirma, rechaza o corrige diagnósticos y soluciones. Solo su feedback lleva una solución a `verified` (lo controla un trigger en la base).
4. `memory/knowledge_manager`: pasa al conocimiento `validated` solo lo que vino de soluciones verificadas. La documentación que importa el usuario entra como `reference` y las notas como `unvalidated`.
5. `memory/retrieval_engine`: busca experiencias anteriores por intención, texto, sistema, equipo, soluciones verificadas y confirmación del usuario, con un puntaje explicable calculado en Python. No usa FTS5, porque no está verificado que el SQLite de cada ISO lo traiga, ni embeddings todavía. Las experiencias rechazadas no se recuperan.
6. TUI: `/memoria` (experiencias anteriores, eliminar sesiones), `/persistencia` y la pregunta "encontré un diagnóstico anterior, ¿lo uso de referencia?".
7. Prueba real: guardar en Kali, reiniciar en Arch y recuperar lo guardado. Desenchufar a mitad de sesión y comprobar `quick_check` al volver.

**Salida:** una experiencia guardada en una ISO se recupera desde otra distinta. Un corte a mitad de sesión deja la base íntegra o la pasa a memoria temporal con aviso. Nada generado por la IA ni por una terminal queda como conocimiento validado sin feedback.

## Fase 4: IA local (~3 semanas)

1. Verificar en la documentación oficial de llama.cpp: flags de build portable, API de `llama-server` y salida restringida por JSON Schema o gramática.
2. Compilar `llama-server` en base glibc 2.39 y probarlo en las ISO de la Fase 2.
3. `ai/model_manager`: perfiles Lite/Medium/Advanced según RAM, CPU y GPU, catálogo con hash y licencia, arranque a pedido. Registro del modelo usado en la tabla `models`.
4. Elegir modelos Qwen concretos por perfil y medir el tiempo de carga desde la unidad USB 2.0.
5. Backend `llm` del intent_parser con gramática generada desde el registry, sin R4.
6. RAG local: el `retrieval_engine` de la Fase 3 entrega contexto (marcado como dato no confiable) al modelo. Evaluar embeddings locales solo si la búsqueda por texto no alcanza.
7. Conjunto de evaluación de frases en español e inglés → intención esperada; umbral mínimo de acierto por perfil.

**Salida:** el set de evaluación alcanza el umbral, y si el modelo falla o no está presente, MIIA sigue funcionando. Cambiar de modelo conserva toda la memoria.

Avance (2026-12-08, ADR 0010). Ítem 2: en vez de compilar se usa el binario del release oficial (decisión del usuario). Hecho y probado contra un servidor falso, sin binario ni modelo reales:

- catálogo `config/models.catalog.json` con su schema;
- `ai/model_manager` (perfiles por RAM, verificación de hashes, `llama-server` solo en 127.0.0.1 con clave aleatoria);
- `ai/llm_backend` (JSON Schema con las intenciones disponibles y sin R4; argumentos revalidados);
- `/ia` en la TUI, con caída a reglas si el modelo falla y registro del modelo en `models`/`sessions`;
- experiencias anteriores como datos no confiables (ítem 6, por búsqueda de texto);
- set `eval/intents.eval.json` (32 frases) y `--eval-intents rules|llm`. Línea de base de reglas: 29/32.

Probado el 2026-12-08/09 desde el USB real vía Ventoy (VM, ver `compatibility-matrix.md`): Arch y Kali con Qwen3-4B, **31/32** en las dos (reglas 29/32), con el binario y el modelo leídos desde la unidad.

Avance (2026-12-09):

- Qwen3-8B (Advanced) bajado y verificado: los tres modelos están en `D:\MIIA`.
- Calentamiento probado en Kali, sin cortes.
- Al arrancar, MIIA ofrece activar la IA, muestra el progreso y avisa "pensando…".
- `llama-server` deja un hilo libre, corre con prioridad baja y no queda huérfano. Ver `bitacora.md`.

Falta:

- en cada ISO: glibc ≥ 2.34, `GLIBCXX_3.4.30`, libgomp y OpenSSL 3. Ya verificado en Arch y Kali;
- el tiempo de carga desde USB 2.0 en hardware real; la VM no expone AVX;
- el umbral por perfil, que se fija con mediciones reales.

## Fase 5: Adaptadores (~continuo)

Fedora Live, Tails (sin escritura ni red por defecto), Puppy (root), GParted, SystemRescue, Rocky, R2 de red (nmap acotado a RFC1918) y R3. Modo asistencia WinPE para HBCD. Para cada entorno: capturar fixtures reales y actualizar `compatibility-matrix.md`.

**Salida:** cada adaptador tiene fixtures reales y las limitaciones documentadas.

Avance (2026-12-09):

- **Fedora:** adaptador `dracut_live`, que sigue a `dracut.cmdline(7)` para detectar si la sesión es live y si tiene persistencia. Probado con una captura real de Fedora 44 en VM (`fedora_vbox_real`).
- **Captura de fixtures:** `--capture-fixture` ahora incluye `/proc/mounts`.
- **GParted:** fixture real `gparted_vbox_real` (`debian_live`, root, sin curl ni firewall).
- **Clonezilla:** captura empezada en la VM `miia-cap`.

- **Herramientas R2/R3 y forense (2026-12-09):** 14 nuevas.
  - Red: switch por LLDP/CDP, consola serie, latencia, Wi-Fi y escaneo nmap.
  - Forense: hash, copia, revisión de Linux y de Windows, línea de tiempo.
  - Recuperación: PhotoRec, respaldo y GRUB (R4).
  - Batería.

  Probadas en Kali y Arch vía Ventoy; ver `bitacora.md`.

Sigue, en este orden: Clonezilla (`debian_live`), Puppy, Tails, Mint y Ubuntu (`casper`), R2/R3 y HBCD (WinPE).

## Fase 6: Ventoy y SSD

`deploy/` arma el bundle `MIIA/`, verifica la versión de Ventoy instalada, prueba LiveInjection ISO por ISO, aplica la plantilla de `ventoy.json` **con aprobación** y la persistencia opcional.

**Salida:** checklist de arranque real completado por cada ISO, con la base SQLite compartida entre todas.

Avance (2026-12-08, USB real en VM con disco inmutable): Arch y Kali arrancan vía Ventoy 1.1.17 y MIIA detecta la partición. Hallazgos de device-mapper en `ventoy-integration.md` y `vm-testing.md`. Faltan Fedora, Ubuntu, Clonezilla y Mint, y verificar en hardware real.

Avance (2026-12-09):

- **LiveInjection probado:** el comando `miia` (`deploy/build_injection.py`) funciona en Arch y Kali desde el USB real.
- **`D:\ventoy\ventoy.json`:** escrito con aprobación, declara la inyección para Kali, Arch, Fedora y Mint.
- **Falta:** probar en Fedora y Mint, y probar el ícono del menú. Ver `ventoy-integration.md`.

## Fase 7: Seguridad y pruebas

Tests de inyección (argumentos, salida maliciosa que intenta un prompt-injection, nombres de archivo hostiles), permisos, timeouts, operaciones R4 bloqueadas, cortes de la unidad durante escrituras, cifrado de la base (ver ADR 0009) y una revisión de seguridad del executor, la política y la memoria.

**Salida:** informe de revisión sin hallazgos críticos abiertos.

## Fase 8: Evolución del aprendizaje (investigación)

Estudiar el ajuste local con LoRA usando solo ejemplos `validated`. No hay entrenamiento automático continuo. La memoria sigue siendo independiente del modelo.

**Salida:** un documento con la viabilidad (hardware, tiempos, licencias) y la decisión en un ADR.
