[English](0025-reglas-primero-con-el-modelo-chico.md) · **Español**

# ADR 0025: Con el modelo chico, la tarea la eligen las reglas

Estado: **Aceptada** (Martín, 2026-12-12). Cambia una parte del [ADR 0010](0010-fase4-runtime-ia.es.md): que con la IA activa siempre interprete el modelo.

## Contexto

Al probar una unidad hecha con el instalador (Arch vía Ventoy, VM), el modelo del perfil Lite (Qwen2.5-1.5B) eligió mal la tarea en pedidos simples:

| Pedido | Modelo Lite | Reglas |
|---|---|---|
| «cuanta memoria ram libre tiene este equipo?» | `administration.failed_services` | `system.performance` |
| «no tengo internet» | ninguna | `network.interface_diagnostic` |
| «revisa el estado smart del disco» | `storage.health_check` | `storage.health_check` |

El catálogo tiene 50 intenciones, y con cada una el pedido al modelo crece (unos 3400 tokens). En el set de evaluación las reglas aciertan 137 de 138. Ese set se usó para ajustar las palabras clave, así que el número es optimista, pero en los pedidos comunes las reglas contestan al instante y mejor que el Lite.

## Decisión

1. Si el **modelo en uso** es del perfil Lite, el pedido pasa primero por las reglas:
   - si encuentran una tarea, o un empate que hay que aclarar, se usa eso y no se consulta al modelo;
   - si no encuentran nada, contesta el modelo (charla o tarea), como hasta ahora.
2. Cuenta el modelo y no la RAM: un equipo con mucha memoria y solo el Lite instalado también usa el Lite.
3. Con los modelos Medium y Advanced no cambia nada: interpreta el modelo y, si falla, las reglas.
4. `/explicar` no cambia: usa el modelo activo, sea cual sea.
5. Al activarse, MIIA avisa que la tarea la eligen las reglas.

## Consecuencias

- Los pedidos comunes salen al instante aunque la IA esté activa, también en equipos lentos.
- Una pregunta general que nombra algo del catálogo («¿qué es SMART?») ejecuta la revisión en lugar de conversar. Las herramientas R0 solo leen, y de R1 en adelante MIIA pide confirmación.
- `--eval-intents llm` sigue midiendo el modelo solo. **Pendiente:** correrlo con el Lite y las 138 frases. Si un modelo chico nuevo acierta más que las reglas, se saca de `RULES_FIRST` (`miia/interface/ai_view.py`).
- Tests: `RulesFirst` en `tests/test_llm.py`.
