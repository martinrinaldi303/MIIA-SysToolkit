[English](0027-el-modelo-chico-solo-conversa.md) · **Español**

# ADR 0027: El modelo chico solo conversa

Estado: **Aceptada** (Martín, 2026-12-12). Cambia el segundo caso del punto 1 del [ADR 0025](0025-reglas-primero-con-el-modelo-chico.es.md): qué hace la IA cuando las reglas no encuentran una tarea. El resto sigue vigente.

## Contexto

Martín probó MIIA en su PC con el modelo del perfil Lite (Qwen2.5-1.5B). Las tareas que reconocen las reglas salieron bien. Lo que no reconocen llegaba al modelo con las 50 intenciones, y el modelo elegía una en lugar de conversar:

| Pedido | Qué hizo el modelo |
|---|---|
| «para que sirve linux» | `administration.failed_services` |
| «que comando de lixuz uso para resetear la compu» | `administration.failed_services` |
| «que harwared tiene esta compu» | `hardware.inventory` (aceptable) |

Además, esas elecciones quedaban en la memoria como experiencias y volvían al modelo como contexto del próximo pedido parecido.

## Decisión

1. **Con un modelo del perfil Lite, la IA no elige tareas.** Lo que las reglas no reconocen se contesta en texto. El modelo no recibe la lista de intenciones ni los recuerdos, y el JSON Schema de la respuesta solo tiene `reply`: no puede pedir una tarea aunque quiera.
2. Después de cada respuesta, MIIA agrega cómo pedir una revisión («pedímelo con otras palabras o mirá /intenciones»).
3. **Las reglas toleran errores de tipeo,** porque la IA ya no los resuelve. Solo si el pedido no coincide con nada tal como está escrito:
   - se compara cada palabra de 5 letras o más con las palabras clave: misma inicial y un cambio de diferencia (dos desde 8 letras);
   - un plural no cuenta como error, y una palabra parecida a «formateá» o «borrá» anula la corrección;
   - MIIA muestra lo que entendió: «entendí «hardware» donde escribiste «harwared»».
4. **Apagar o reiniciar con otras palabras** («resetear la compu», «apagá el equipo») es lo mismo que `/reiniciar` y `/apagar`, y también pide confirmación. Solo cuando el mensaje no dice nada más. Si es una pregunta («¿cómo reseteo la compu?»), MIIA explica cómo salir.
5. Con Medium y Advanced, el modelo sigue eligiendo la tarea. Los puntos 3 y 4 valen siempre que interpreten las reglas o la charla fija, con o sin IA.

## Consecuencias

- Un pedido que las reglas no entienden recibe texto y no una revisión, aunque hubiera una herramienta para eso («mi compu hace un ruido raro»). Las palabras clave del catálogo pasan a ser la única puerta a las tareas con el Lite.
- Una pregunta general que nombra algo del catálogo («¿qué es una partición?») sigue ejecutando la revisión, como ya decía el ADR 0025.
- El modelo chico se equivoca al explicar y a veces escribe un comando en el texto, aunque tiene la orden de no hacerlo. Nada de eso se ejecuta, y MIIA lo avisa en cada respuesta (ADR 0012).
- La IA queda lista antes: las instrucciones son mucho más cortas.
- `--eval-intents llm` sigue midiendo el modelo eligiendo tareas, para saber si un modelo chico nuevo merece salir de `RULES_FIRST`.
- Probado con el modelo real en Arch (VM), ver `compatibility-matrix.md`. Tests: `tests/test_llm.py` (`RulesFirst`, `Backend`), `tests/test_intent_parser.py`, `tests/test_audit_fixes.py` (`SmallTalk`) y `tests/test_handoff.py`.
