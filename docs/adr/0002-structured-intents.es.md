[English](0002-structured-intents.md) · **Español**

# ADR 0002: El modelo produce intenciones estructuradas, nunca comandos

## Contexto
Ejecutar texto generado por un LLM es inseguro: alucinaciones, inyección de prompt desde la salida de comandos y operaciones destructivas.

## Decisión
- El LLM devuelve solo un objeto `Intent` (`schemas/intent.schema.json`): `intent` (id del catálogo o `clarify`/`none`), `args` (valores para parámetros declarados) y `rationale`.
- La decodificación está restringida por una gramática generada a partir de las intenciones **disponibles en este entorno**, sin R4.
- `Intent` → `Plan` lo resuelve el planner con código determinista y el catálogo. Los argumentos se validan con los tipos del manifiesto.
- El mismo contrato `Intent` lo producen los backends `rules` y `manual`, así que el sistema funciona igual sin modelo.

## Consecuencias
- El modelo no puede referirse a herramientas que no existen ni pasar argumentos libres.
- La calidad depende de un buen catálogo de intenciones con descripciones claras, porque son el "prompt" del modelo.
- Cada `Intent` lleva `source` (`llm|rules|manual`) y la política la usa (por ejemplo, R4 solo desde `manual`).
