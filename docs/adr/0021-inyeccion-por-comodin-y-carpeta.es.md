[English](0021-inyeccion-por-comodin-y-carpeta.md) · **Español**

# ADR 0021: Inyección por comodín y por carpeta en ventoy.json

Estado: **Aceptada**. Ventoy 1.1.17 reconoce las 17 entradas (F5, verificación del plugin, 2026-12-10). Falta arrancar una ISO que entre solo por comodín o solo por carpeta.

## Contexto

La inyección de Ventoy (mecanismo M2, comando `miia`) se declaraba por imagen, con la ruta exacta. Martín preguntó qué pasa si el usuario cambia una ISO por una versión nueva y no actualiza `ventoy.json`. Pasa esto:

- la ISO arranca normal, pero sin el comando `miia` ni el ícono, y nada avisa;
- MIIA se puede seguir abriendo a mano (M1).

Según la documentación oficial de Ventoy (`plugin_injection`):

- `image` admite `*` en el nombre del archivo, no en la carpeta, y cada `*` vale **exactamente un carácter**;
- `parent` aplica el archivo a todas las imágenes de una carpeta, escrita sin barra final.

La documentación no dice qué hace Ventoy si el JSON tiene un error de sintaxis, ni si falta el archivo que se inyecta.

## Decisión

1. **`deploy/ventoy_config.py`** arma las entradas para las familias en las que MIIA se probó: Kali, Arch, Fedora Workstation, Mint y Ubuntu desktop. Cada familia se reconoce por una expresión regular sobre el nombre de la ISO. Para cada ISO de esas familias que hay en la unidad agrega:
   - **el nombre exacto**, primero;
   - **un comodín**, con cada dígito del nombre cambiado por `*`. Por ejemplo, `archlinux-****.**.**-x**_**.iso` cubre cualquier Arch mensual. En Ubuntu se suma la variante con versión de punto, porque 26.04 y 26.04.1 tienen largos distintos.
   
   Además agrega **una carpeta**, `/MIIA-ISO`: toda ISO que se ponga ahí recibe la inyección.
2. **Una ISO de otra familia no recibe nada.** No se declara un `*.iso` general: en una ISO no probada no se sabe qué hace la inyección.
3. **Combina con lo que ya hay.**
   - Conserva las entradas que no usan el archivo de MIIA y el resto de los plugins.
   - Guarda el archivo anterior en `ventoy/ventoy.json.anterior`.
   - Si `injection` no es una lista, se niega.
   - Antes de escribir valida que no haya `*` en la parte de la carpeta y que `parent` no termine en `/`.
4. **Sin `--escribir`,** solo muestra qué entrada cubre cada ISO de la unidad.

## Consecuencias

- Una versión nueva de esas cinco familias, con el mismo formato de nombre, recibe `miia` sin tocar nada. Si cambia el formato (otra cantidad de dígitos, otro sufijo), no. Hay dos salidas: volver a correr el script o poner la ISO en `/MIIA-ISO`.
- El comodín también cubre versiones de esas familias en las que MIIA no se probó. El riesgo es acotado: la inyección solo agrega un comando y un ícono, y si MIIA falla la distro sigue andando.
- `/MIIA-ISO` inyecta en **cualquier** ISO que se ponga ahí, sea de la familia que sea. Es para las ISO probadas, y así se documenta.
- El instalador de la unidad (ADR 0018, punto 4) usa este módulo para regenerar las entradas: ya no hace falta volver a correrlo por cada ISO nueva de una familia conocida.
- Verificado con Ventoy 1.1.17 (F5 → *Check injection plugin configuration*): los 9 nombres exactos y la carpeta dan `[OK]`, y los 7 comodines aparecen como `[*]`.
