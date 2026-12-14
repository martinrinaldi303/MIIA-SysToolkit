[English](architecture.md) · **Español**

# Arquitectura de MIIA SysToolkit

Estado: **Fase 1, propuesta definitiva**. Fecha: 2026-12-07.
Decisiones justificadas: `docs/adr/`. Datos verificados de las ISO: `docs/compatibility-matrix.md`. Integración con Ventoy: `docs/ventoy-integration.md`.

## 1. Requisitos condensados

| Requisito | Consecuencia técnica |
|---|---|
| Funciona offline desde la unidad Ventoy | Núcleo solo con la stdlib de Python (≥ 3.12), sin pip y sin red. El modelo y llama.cpp viven en la unidad. |
| Multidistribución | Un núcleo común, más adaptadores que **sondean** capacidades en lugar de suponerlas por el nombre de la distro. |
| La IA no ejecuta comandos | El modelo solo produce JSON de intención, con decodificación restringida por gramática. El núcleo valida, planifica y ejecuta scripts registrados. |
| Usable sin IA | Todo el flujo arranca desde una intención. La intención puede venir del LLM, de reglas por palabras clave o de la selección manual (modo experto). |
| Seguridad primero | Lista blanca de herramientas, validación tipada de argumentos, niveles de riesgo, confirmación en MIIA (no se delega en sudo), auditoría append-only. |
| Hardware heterogéneo | Perfiles Lite/Medium/Advanced elegidos por RAM **disponible**, instrucciones de CPU y GPU. La IA es opcional. |

## 2. Vista general

```
           Usuario (texto libre | modo experto)
                         │
                 ┌───────▼────────┐
                 │  interface/tui │  REPL de terminal (stdlib, sin curses)
                 └───────┬────────┘
                         │ texto / selección
             ┌───────────▼────────────┐
             │   ai/intent_parser     │  backends: llm | rules | manual
             │   → Intent (JSON)      │
             └───────────┬────────────┘
                         │ Intent validada por schema
             ┌───────────▼────────────┐      ┌──────────────────────┐
             │   core/planner         │◄─────┤ core/tool_registry   │ manifiestos tool.json
             │   → Plan (pasos)       │      │  (filtrado por       │
             └───────────┬────────────┘      │   capacidades)       │
                         │                   └──────────▲───────────┘
             ┌───────────▼────────────┐                 │
             │   core/policy_engine   │      ┌──────────┴───────────┐
             │   → Decision por paso  │◄─────┤ core/context_detector│ + adapters/*
             └───────────┬────────────┘      │  → EnvironmentContext│
                         │ allow / confirm / confirm_strong / deny
                ┌────────▼─────────┐
                │ confirmación UI  │
                └────────┬─────────┘
             ┌───────────▼────────────┐
             │   core/executor        │  subprocess(argv), sin shell, timeout,
             │   → ExecutionResult    │  entorno limpio, salida acotada
             └───────────┬────────────┘
                         │ (datos NO confiables)
         ┌───────────────┼──────────────────┐
         ▼               ▼                  ▼
   core/audit       core/reporting     ai/ (opcional) resumen e
   (JSONL)          (JSON + Markdown)   interpretación de resultados
```

`core/session` orquesta todo el flujo y es el único camino hacia el `executor`: la interfaz solo aporta las interacciones (confirmar, pedir un parámetro, mostrar un resultado) y no puede saltear la política.

`ai/model_manager` es lateral: detecta el perfil de hardware, elige el GGUF, arranca y detiene `llama-server` en `127.0.0.1` y le entrega al `intent_parser` un cliente. Si falla, el sistema sigue con los backends `rules` y `manual`.

## 3. Componentes y responsabilidades

| Módulo | Responsabilidad | Nunca hace |
|---|---|---|
| `core/context_detector` | Arma un `EnvironmentContext`: os-release, kernel, arquitectura, live o instalado, persistencia, Ventoy, privilegios, hardware, gestor de paquetes y binarios disponibles. Delega en el adaptador que corresponda. | Deducir herramientas por el nombre de la distro. |
| `adapters/` | Una clase por familia (debian-live, casper, archiso, fedora-live, tails, puppy, clonezilla/gparted, más adelante winpe). Aporta heurísticas de detección, rutas de montaje de Ventoy, gestor de paquetes y limitaciones conocidas. | Ejecutar herramientas. |
| `core/tool_registry` | Carga `tools/**/tool.json`, los valida contra `schemas/tool-manifest.schema.json` y marca cada herramienta como `available`, `missing_deps` o `unsupported`. | Cargar manifiestos fuera del directorio `tools/` del bundle. |
| `ai/intent_parser` | Texto → `Intent` (`schemas/intent.schema.json`). Backends: `llm` (salida restringida), `rules` (palabras clave en español e inglés), `manual`. | Producir comandos o rutas a scripts. |
| `core/planner` | `Intent` → `Plan`: una lista ordenada de pasos `{tool_id, args}`. Usa solo herramientas disponibles y explica lo que falta. | Inventar herramientas que no existen. |
| `core/policy_engine` | Decide por paso según el riesgo de la herramienta, la configuración, el entorno (Tails, root, live) y el origen de la intención (`llm`, `rules`, `manual`). | Permitir riesgo R4 a una intención originada por el LLM. |
| `core/executor` | Arma el `argv` desde el manifiesto y los argumentos ya validados, ejecuta con `subprocess.run` (lista, `shell=False`), con timeout, entorno mínimo, salida truncada y elevación solo si se aprobó. | `shell=True`, `eval`, interpolar texto del modelo. |
| `core/audit` | JSONL append-only por sesión con intención, plan, decisión, argv, exit code, duración y hash de la salida. | Guardar secretos o la salida completa sin redactar. |
| `core/reporting` | Informe de sesión en JSON (máquina) y Markdown (humano), con redacción opcional de MAC, números de serie y nombre de host. | Escribir fuera del directorio de datos permitido. |
| `ai/model_manager` | Elige el perfil, valida el GGUF (tamaño y hash del catálogo), administra el ciclo de vida de `llama-server`. | Descargar modelos en tiempo de ejecución sin que el usuario lo pida. |
| `interface/tui` | Conversación, modo experto, lista de herramientas, seguimiento, historial, informes y confirmaciones. | Ejecutar nada sin pasar por el policy engine. |

## 4. Contratos entre módulos

Los contratos son **JSON Schema** (`schemas/`), validados en runtime por un validador mínimo de la stdlib (`miia/core/schema.py`). Los mismos esquemas generan la gramática de llama.cpp en la Fase 4, así que el modelo, los tests y el núcleo comparten una única fuente de verdad.

| Contrato | Productor → consumidor | Archivo |
|---|---|---|
| `ToolManifest` | autor de la herramienta → registry, planner, policy, executor | `schemas/tool-manifest.schema.json` |
| `EnvironmentContext` | context_detector → planner, policy, registry, reporting | `schemas/environment.schema.json` |
| `Intent` | intent_parser → planner | `schemas/intent.schema.json` |
| `Plan` + `Decision` | planner → policy → tui/executor | `schemas/plan.schema.json` |
| `ExecutionResult` | executor → audit, reporting, IA | `schemas/execution-result.schema.json` |
| `IntentCatalog` | autor de herramientas → registry, intent_parser (reglas y, en la Fase 4, gramática del LLM) | `schemas/intent-catalog.schema.json` (`tools/intents.json`) |
| `SessionReport` | reporting → usuario / soporte | `schemas/report.schema.json` |

### Contrato script ↔ executor

- Los scripts se invocan **siempre por intérprete**: `bash <script> -- <args...>` o `python3 -I <script> ...`. Esto hace innecesario el bit de ejecución en la partición exFAT (donde no existe) y evita depender del shebang.
- Argumentos posicionales y flags definidos en el manifiesto. El script los vuelve a validar (defensa en profundidad).
- Salida: `stdout` lleva el resultado (JSON si el manifiesto declara `output.format: json`, si no texto) y `stderr` lleva el diagnóstico.
- Códigos de salida: `0` ok, `1` error de ejecución, `2` argumentos inválidos, `3` dependencia faltante, `4` privilegios insuficientes, `5` no soportado en este entorno.
- Cabecera obligatoria `set -euo pipefail`. Prohibidos `eval` y `source` de rutas variables; las variables se usan siempre entre comillas.

## 5. Modelo de seguridad

### Niveles de riesgo (los declara cada manifiesto)

| Nivel | Significado | Ejemplos | Política por defecto |
|---|---|---|---|
| R0 | Lectura sin privilegios | `uname`, `lsblk`, `ip addr` | ejecutar (se informa) |
| R1 | Lectura que requiere root o accede a datos sensibles | `smartctl -a`, `dmidecode`, journal completo | confirmar |
| R2 | Activa e intrusiva en red o en el sistema | `nmap` a una red, `ping` masivo | confirmar y validar el objetivo (por defecto solo rangos privados) |
| R3 | Modifica el sistema de forma reversible | reiniciar un servicio, instalar un paquete en una sesión live | confirmar con detalle del cambio |
| R4 | Destructivo o irreversible sobre datos | particionar, formatear, `dd`, borrar, escribir en discos | **deshabilitado por defecto** (`config: allow_destructive=false`); con habilitación explícita exige confirmación fuerte: tipear el identificador del dispositivo y su número de serie. **Nunca** se ofrece al LLM. |

### Reglas transversales

- Las herramientas R4 se excluyen de la gramática del LLM: solo pueden llegar por modo experto.
- La confirmación es de MIIA. En las ISO live, `sudo` no pide contraseña (live user de Ubuntu y Kali) y Puppy corre como root, así que tener privilegios **no** equivale a estar autorizado.
- La elevación se hace por paso con `sudo -n` solo para manifiestos con `privilege: root` ya aprobados. El núcleo corre sin root.
- La validación de argumentos es tipada: `enum`, `integer` con rango, `block_device` (debe existir en `lsblk` y ser de tipo disk o part), `path` (normalizada y dentro de raíces permitidas, sin symlinks fuera), `ipv4_cidr` (por defecto RFC1918 y prefijo ≥ /22), `ipv4_interface` (una dirección privada del equipo con su máscara, sin normalizar a la red), `hostname` (regex estricta), `string` con patrón obligatorio.
- La salida de los comandos, los logs y los archivos leídos son datos **no confiables**. Si se pasan al LLM para resumir, van delimitados y truncados, y ninguna intención derivada de esa salida se ejecuta sin una nueva confirmación.
- Las carpetas `.ssh` y los archivos `id_*`, `*.pem` o `*.key` quedan excluidos de lecturas, escaneos e informes (lista de exclusión en la configuración).

## 5.1 Persistencia (ADR 0009)

`miia/database/` guarda en `MIIA/data/db/miia.sqlite3` una sola base para todas las distros, que no depende del modelo de IA. `database_migrations` versiona el esquema con `user_version`. `database_manager.Store` abre la base de forma defensiva (prueba de escritura, `quick_check`, backup antes de migrar) y, si algo falla, sigue en memoria temporal. La sesión escribe a través de `Session._store_call`, que nunca interrumpe una operación.

| Tabla | Contenido |
|---|---|
| `environments` | distro arrancada en un equipo (`host_id` anónimo) y su contexto redactado |
| `sessions` | `open` → `closed`, o `interrupted` si no se cerró (corte, apagado) |
| `tools`, `environment_tools` | manifiesto vigente (hash) y qué herramientas había realmente en cada entorno |
| `executions` | cada paso, ejecutado o no, con salida sanitizada, redactada y acotada (solo el resumen si es sensible) |
| `diagnostics`, `diagnostic_evidence` | `observed` (herramienta o usuario) vs. `proposed` (reglas o LLM), con las ejecuciones que los sustentan |
| `solutions`, `feedback` | `recommended` → `executed` → `verified`/`rejected`; `verified` exige feedback `worked` del usuario (trigger) |
| `knowledge` | `validated` (solo desde soluciones verificadas), `reference` (documentos del usuario), `unvalidated` (notas) |
| `models`, `system_events` | modelos usados (Fase 4); migraciones, backups, sesiones interrumpidas |

Los módulos de memoria de la Fase 3 (`memory_manager`, `experience_collector`, `feedback_manager`, `knowledge_manager`, `retrieval_engine`) se apoyan en este almacén.

## 6. Disposición en la unidad (runtime) vs. repositorio (fuente)

El repositorio es código fuente. En la unidad se despliega un **bundle** generado (Fase 6):

```
D:\                                  (partición 1, exFAT, etiqueta "Ventoy")
├── *.iso / *.img                    imágenes que ya existen (no se mueven)
├── ventoy\ventoy.json               plugins: injection / persistence (Fase 6)
└── MIIA\
    ├── miia.sh                      lanzador POSIX sh: busca python3 y arranca `python3 -I -m miia`
    ├── runtime\miia\                paquete Python (copiado desde el repo)
    ├── runtime\tools\               manifiestos + scripts Bash
    ├── bin\linux-x86_64\            llama-server (Fase 4)
    ├── models\                      *.gguf + catalog.json (hashes, perfil, licencia)
    ├── config\miia.toml             configuración del usuario (tomllib, stdlib)
    ├── persistence\                 .dat de Ventoy (opcional, Fase 6)
    └── data\                        db\miia.sqlite3 (+ db\backups\), reports\, logs\
```

En Tails, `data\` **no** se escribe por defecto: los informes se guardan en RAM (`/tmp`) y exportarlos a la unidad requiere confirmación explícita.

## 7. Estructura del repositorio

```
MIIA-SysToolkit/
├── miia/                    paquete Python (solo stdlib, ≥ 3.12)
│   ├── __main__.py          entrada: python3 -m miia
│   ├── core/                schema, context_detector, tool_registry, planner,
│   │                        policy_engine, executor, audit, reporting, config
│   ├── ai/                  intent_parser, model_manager, llm_client, grammar
│   ├── adapters/            base.py, linux/ (debian_live, casper, archiso, fedora,
│   │                        tails, puppy), recovery/ (clonezilla, gparted),
│   │                        windows/ (winpe, Fase 5)
│   └── interface/           tui.py
├── tools/                   un directorio por herramienta: tool.json + run.sh
│   ├── hardware/ storage/ networking/ security/ administration/ recovery/
├── schemas/                 contratos JSON Schema
├── launcher/                miia.sh y, más adelante, live-injection/
├── deploy/                  armado del bundle y plantilla de ventoy.json
├── config/                  defaults (miia.default.toml, models.catalog.json)
├── tests/                   unittest (stdlib) + fixtures (os-release, salidas reales)
└── docs/                    arquitectura, ADR, compatibilidad, Ventoy, roadmap
```

Cambios respecto de la propuesta original y por qué:

- `models/`, `reports/` y `logs/` salen del repo porque son datos de runtime en la unidad (GB de modelos no van a git).
- `security/` pasa a ser `core/policy_engine` + `core/audit`. Un directorio aparte invitaría a saltear la política.
- Los scripts quedan junto a su manifiesto (`tools/<dominio>/<herramienta>/`) para que documentación, riesgo y código viajen juntos.
- Se agregan `schemas/`, `launcher/` y `deploy/`.

## 8. Riesgos y limitaciones identificados

| # | Riesgo | Impacto | Mitigación |
|---|---|---|---|
| 1 | **La unidad es USB 2.0** (~30-40 MB/s reales), no un SSD | Cargar un GGUF de 2-5 GB tarda 1-3 min | Perfiles por tamaño; mmap; IA opcional y diferida (se arranca el modelo solo si el usuario la pide); mostrar progreso. Recomendación: migrar a un SSD USB 3. |
| 2 | La partición de Ventoy puede estar "busy" dentro de la ISO | MIIA no encuentra su runtime | Secuencia documentada por Ventoy: `/dev/mapper/VentoyPart`, `udevadm trigger`, `dmsetup create` (ver `ventoy-integration.md`). |
| 3 | exFAT no tiene bits de permisos; el montaje puede ser `noexec` | Los scripts no se pueden ejecutar directamente | Invocación siempre por intérprete. `llama-server` se copia a tmpfs antes de ejecutarlo. |
| 4 | Falta soporte de exFAT en alguna ISO | No se puede montar la unidad | Verificado en las 6 ISO legibles. Fedora, Tails y Puppy quedan pendientes de prueba real. |
| 5 | Herramientas ausentes (smartctl en Ubuntu/Mint, nmap en Ubuntu/Mint) | Diagnóstico incompleto | `missing_deps` visible. Opcional: persistencia o binarios vendorizados con hash (se decide en la Fase 5). |
| 6 | Modelos chicos eligen mal la intención | Plan incorrecto | Gramática restringida a las intenciones disponibles; el plan siempre se muestra y se confirma; fallback a reglas; tests con frases reales. |
| 7 | Inyección de prompt desde la salida de comandos o logs | La IA propone acciones dañinas | La salida es dato no confiable; R4 fuera del LLM; toda acción derivada se reconfirma. |
| 8 | Sesiones live con sudo sin contraseña o root (Puppy) | Un error se vuelve destructivo | Confirmación en MIIA, independiente de los privilegios del sistema. |
| 9 | Tails: amnesia, Tor y usuario sin root | Escribir en la unidad rompe la expectativa de privacidad | Adaptador de Tails: sin escritura por defecto, sin red, sin elevación salvo que el usuario haya definido la contraseña de admin. |
| 10 | Compatibilidad de glibc de llama.cpp | El binario no arranca en ISOs con glibc más vieja | Compilar en la base más antigua (Ubuntu 24.04, glibc 2.39) con selección de CPU en runtime (Fase 4, verificar en cada ISO). |
| 11 | WinPE (HBCD) no corre Linux ni Bash | Sin MIIA nativo | Modo asistencia limitado (Fase 5). Se documenta como limitación, no se finge soporte. |
| 12 | Clave SSH privada en la unidad | Exposición si una ISO la lee | Exclusión en la configuración y recomendación de moverla o cifrarla. |
| 13 | Versión de Ventoy instalada desconocida | El auto-montaje de la partición requiere ≥ 1.1.18 | Verificar la versión en la Fase 6 (Ventoy2Disk o menú F-keys). |

## 9. MVP (Fase 2): qué entra y qué no

**Entra:**
- `context_detector` con adaptadores `debian_live` (Kali, Clonezilla, GParted), `casper` (Ubuntu, Mint), `archiso` y un adaptador `generic` de respaldo.
- `tool_registry`, `planner`, `policy_engine`, `executor`, `audit` y `reporting` completos según los contratos.
- `intent_parser` con backends `rules` y `manual` (todavía sin LLM).
- TUI con conversación por reglas, modo experto, lista de herramientas, historial e informe.
- Unas 10 herramientas R0/R1: `system.hardware_report`, `system.cpu_memory`, `hardware.pci_usb`, `hardware.sensors`, `storage.block_devices`, `storage.disk_usage`, `storage.health_check` (SMART), `network.interface_diagnostic`, `network.dns_check`, `security.firewall_status`, `administration.failed_services`.
- Lanzador manual `miia.sh`.

**No entra:** LLM, R2-R4, persistencia, LiveInjection, WinPE, Tails, Fedora y Puppy (solo detección genérica).

**Criterio de aceptación:** `python -m unittest` pasa en el host, y MIIA arranca a mano desde la unidad en Kali, Ubuntu y Clonezilla reales, generando un informe válido según el schema.
