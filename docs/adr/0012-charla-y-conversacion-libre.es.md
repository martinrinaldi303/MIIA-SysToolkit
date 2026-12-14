[English](0012-charla-y-conversacion-libre.md) · **Español**

# ADR 0012: Charla y conversación libre

## Contexto

En la primera prueba en un equipo real (2026-12-10), "gracias" se interpretó como un pedido y MIIA contestó "no encontré una tarea que coincida". Martín pidió que MIIA pueda hablar de forma libre, que diga qué puede hacer y qué no, y que responda con cierta normalidad. El invariante de ADR 0002 sigue: el modelo nunca produce comandos que se ejecuten.

## Decisión

1. **Charla sin modelo** (`miia/interface/smalltalk.py`). Saludos, agradecimientos, despedidas, "¿qué podés hacer?" y "¿qué no podés hacer?" se reconocen antes de interpretar el pedido y se contestan al instante, con o sin IA.
   - Solo se reconocen mensajes cortos (hasta 7 palabras) formados únicamente por palabras de charla. "Gracias, ahora revisá el disco" sigue siendo un pedido.
   - "Qué podés hacer" se arma con las intenciones **disponibles en este entorno**, agrupadas por área: no promete herramientas que faltan.
   - "Qué no podés hacer" es una lista fija de límites: sin comandos inventados, sin borrar ni formatear, R4 solo desde `/experto`, sin Internet, cambios solo en la sesión live, la IA puede equivocarse.
2. **Conversación libre con la IA.** El schema de respuesta del modelo suma la intención `chat` con un campo `reply` (texto, hasta 800 caracteres). El prompt le indica usar `chat` para conversación o preguntas generales que no necesitan mirar el equipo, responder en rioplatense y breve, y elegir una intención del catálogo si hay que revisar algo.
   - `chat` no lleva argumentos y no pasa por el planificador: no se ejecuta nada.
   - Python sanitiza `reply` y lo corta; un `chat` sin texto es una respuesta inválida y se cae a reglas.
   - La respuesta se muestra con la aclaración "respuesta de la IA: puede equivocarse; no ejecuta nada". La auditoría anota el evento `chat`, no el texto.
   - `intent.schema.json` acepta `chat` y `reply`.

## Consecuencias

- La IA puede escribir en `reply` algo que parezca un comando. Es texto para leer, no se ejecuta; el prompt le pide no hacerlo, pero un modelo chico puede no cumplir. Queda documentado como limitación.
- Sin IA, la conversación libre no existe: solo la charla fija y las reglas.
- Tests: `tests/test_audit_fixes.py` (`SmallTalk`, `Chat`) y `tests/test_llm.py` (`TalkTui`).
