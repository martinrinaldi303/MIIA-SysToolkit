[English](0028-doble-licencia-para-volatility.md) · **Español**

# ADR 0028: Doble licencia para la herramienta que usa Volatility

Estado: **Aceptada** (Martín, 2026-12-13).

## Contexto

La unidad lleva Volatility 3 (ADR 0023). Su licencia, la Volatility Software License 1.0, no es la GPL. Cuenta como agregado a «any software designed to execute the software and parse its results», y pide publicarlo bajo esa misma licencia.

`forensics.memory_info` ejecuta Volatility y filtra su salida, y `miia-run-vol` es su lanzador. MIIA está bajo la GPLv3.

## Decisión

1. `tools/forensics/memory_info/` (`run.sh` y `tool.json`) y el lanzador `miia-run-vol` se ofrecen bajo la GPLv3 **o** la Volatility Software License 1.0, a elección de quien los recibe.
2. El aviso y el texto completo van en `tools/forensics/memory_info/LICENCIA.txt`, dentro del runtime firmado.
3. El resto de MIIA sigue solo bajo la GPLv3.

Se descartó sacar Volatility del paquete: la herramienta solo andaría en las distros que lo traen.

## Consecuencias

- Quien aporte cambios a esos archivos tiene que aceptar las dos licencias.
- `run.sh` carga `tools/_lib/common.sh`, que sigue en GPLv3. No lee resultados de Volatility: son funciones generales de todas las herramientas.
- Si otra herramienta pasa a leer resultados de Volatility, le corresponde lo mismo.
- El código se tiene que publicar en un sitio de acceso libre: se cumple cuando el repositorio sea público, y tiene que pasar antes o junto con el primer release.
- Es una lectura técnica de la licencia, no asesoramiento legal.
