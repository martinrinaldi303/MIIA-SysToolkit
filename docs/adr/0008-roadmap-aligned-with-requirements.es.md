[English](0008-roadmap-aligned-with-requirements.md) · **Español**

# ADR 0008: El roadmap sigue las fases del pedido original

## Contexto
El pedido original (`docs/requirements.md`) define ocho fases. La memoria persistente es la Fase 3 y la IA local la Fase 4. El roadmap de la Fase 1 se armó con otra numeración: dejó afuera la memoria persistente, adelantó la IA a la Fase 3 y sacó SQLite del MVP. Por eso, al terminar la Fase 2 no quedó claro cuál era la siguiente. Además, el pedido dice que la persistencia "debe ser un componente central de la arquitectura, no una funcionalidad agregada al final".

## Decisión
- `docs/roadmap.md` usa la numeración del pedido:

  | Fase | Contenido | Antes (roadmap de la Fase 1) |
  |---|---|---|
  | 1 | Arquitectura | 1 |
  | 2 | MVP, **incluye SQLite y el registro de sesiones y ejecuciones** | 2 (sin SQLite) |
  | 3 | Memoria persistente | no existía |
  | 4 | IA local, incluye RAG | 3 |
  | 5 | Adaptadores | 4 |
  | 6 | Ventoy y SSD | 5 |
  | 7 | Seguridad y pruebas | 6 |
  | 8 | Evolución del aprendizaje (LoRA, solo investigación) | no existía |

- La parte que le faltaba a la Fase 2 (base SQLite, registro de sesiones y ejecuciones) se hace primero, al empezar la Fase 3. Las dos fases comparten la capa de base de datos (ADR 0009).
- Los ADR 0001-0007 no se reescriben. Donde dicen "Fase 3" (IA), "Fase 4" (adaptadores), "Fase 5" (Ventoy) o "Fase 6" (seguridad), hay que leer 4, 5, 6 y 7. El resto de los documentos y el código ya usan la numeración nueva.

## Consecuencias
- La IA local llega después de la memoria. Así el RAG de la Fase 4 se apoya en una base que ya existe y está probada, y la memoria no depende del modelo.
- El criterio de salida de la Fase 2 suma algo nuevo: que las sesiones y ejecuciones queden registradas en SQLite en las ISO reales.
