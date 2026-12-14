[English](0005-ventoy-integration.md) · **Español**

# ADR 0005: Lanzamiento manual primero; inyección y persistencia después

## Contexto
Ventoy no ejecuta nada dentro de las ISO. Para Linux ofrece LiveInjection (probado oficialmente en versiones viejas de cada distro) y persistencia; para WinPE, inyección con `VentoyAutoRun.bat`. La partición de datos puede estar "busy" (device-mapper).

## Decisión
- MVP: el usuario ejecuta `sh <montaje>/MIIA/miia.sh`. Funciona en todas las ISO Linux con python3 y no toca `ventoy.json`.
- Fase 5: LiveInjection por imagen, **solo después de probarla en la ISO real**, y persistencia opcional con selección manual en el menú.
- El lanzador sigue la secuencia oficial de remontaje (`/dev/mapper/VentoyPart`, udevadm, dmsetup) y nunca escribe en la tabla de particiones.

## Consecuencias
- En el MVP el usuario tiene que abrir una terminal. Se acepta a cambio de no depender de mecanismos sin verificar.
- `ventoy.json` se versiona como plantilla en `deploy/`, y se escribe en la unidad solo con aprobación del usuario.
