[English](0003-tool-manifests.md) · **Español**

# ADR 0003: Herramientas como manifiesto + script invocado por intérprete

## Contexto
Cada herramienta necesita documentación, dependencias, riesgo y formato de salida (requisito del usuario). La partición de Ventoy es exFAT: no tiene bit de ejecución y puede montarse `noexec`.

## Decisión
- Cada herramienta es un directorio `tools/<dominio>/<nombre>/` con `tool.json` (`schemas/tool-manifest.schema.json`) y un script.
- El manifiesto declara id, intenciones que atiende, descripción (ES/EN), parámetros tipados, dependencias (binarios en el PATH), privilegio, riesgo, timeout, formato de salida y plantilla de argv.
- El executor arma `[intérprete, script, "--", *args]` a partir de la plantilla. Nunca concatena strings ni usa shell.
- Contrato de códigos de salida: 0 ok, 1 error, 2 argumentos inválidos, 3 dependencia faltante, 4 privilegios insuficientes, 5 no soportado.

## Consecuencias
- Agregar una herramienta no requiere tocar el núcleo.
- El registry puede verificar en runtime qué herramientas son ejecutables (`shutil.which` sobre las dependencias).
- Los scripts se pueden probar aisladamente con fixtures.
