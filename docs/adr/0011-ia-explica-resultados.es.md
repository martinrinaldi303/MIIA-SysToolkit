[English](0011-ia-explica-resultados.md) · **Español**

# ADR 0011: La IA explica los resultados (`/explicar`)

## Contexto

Hasta el ADR 0010 el modelo solo elegía la intención. Lo que más le sirve a un técnico es que alguien le interprete la salida: un informe SMART, un error del journal, el resultado de `fsck`. Esa salida es **dato no confiable**: puede traer texto armado para engañar al modelo (por ejemplo un nombre de archivo o una línea de log con instrucciones).

## Decisión

1. **A pedido.** El comando `/explicar` explica el resultado de la última operación. Con la IA activa, MIIA lo ofrece después de cada resultado; sin IA, avisa cómo activarla. No se explica nada automáticamente.
2. **Mismo texto que ve el usuario.** Al modelo le llega el resumen o la vista legible de cada paso que corrió (no los cancelados ni denegados), sanitizado con `sanitize_text`, sin `<<<`/`>>>` para que no pueda cerrar el bloque, recortado según el contexto del perfil (unos 2,5 caracteres por token, descontando 1400 tokens para instrucciones y respuesta) y delimitado entre `<<<SALIDA` y `SALIDA>>>`. El pedido original va entre `<<<PEDIDO` y `PEDIDO>>>`. El prompt dice que lo de adentro son datos y no órdenes.
3. **Respuesta restringida** por `json_schema`: `{"explanation": string, "next": [id, …]}`, sin otros campos. `next` solo admite ids de intenciones disponibles en el entorno y **nunca** las que tienen herramientas R4. Python vuelve a validar, descarta ids desconocidos o repetidos, sanitiza el texto y lo corta a 1500 caracteres.
4. **Nada se ejecuta.** La explicación se muestra con la etiqueta "Explicación de la IA (puede equivocarse; no ejecuta nada)". Los próximos pasos se muestran como el resumen de la intención; el usuario decide si los pide, y pasan por el planificador y la política como cualquier pedido.
5. **Registro.** La auditoría anota `explained` (herramientas y próximos pasos sugeridos), no el texto. Si el modelo falla, se anota `llm_error` y MIIA sigue.

## Consecuencias

- La explicación puede estar mal: el modelo es chico (1,5 a 8 B) y solo ve una parte de la salida si es larga.
- Una salida hostil puede sesgar la explicación, pero no puede producir comandos ni acciones: el formato no lo permite y los próximos pasos son ids del catálogo.
- Implementación: `miia/ai/explainer.py`, `AiView.explain` y `/explicar` en la TUI; tests en `tests/test_explainer.py` y `tests/test_llm.py` (`ExplainTui`).
