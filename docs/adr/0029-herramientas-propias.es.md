[English](0029-herramientas-propias.md) · **Español**

# ADR 0029: Herramientas propias del usuario

Estado: **Aceptada** (Martín, 2026-12-13: «que el usuario pueda agregar sus propias herramientas, llamarlas desde el modelo»).

## Contexto

Hasta ahora MIIA solo ejecutaba las herramientas del runtime firmado (ADR 0014). Martín quiere que cada uno pueda sumar las suyas desde el instalador, y que la IA las pueda elegir como a las demás.

Un script ajeno puede hacer cualquier cosa, y algunos necesitan root. MIIA no puede revisar qué hace: ni un análisis del texto ni la IA alcanzan para asegurarlo.

## Decisión

1. **Un archivo por herramienta**, `.sh` o `.py`, con un encabezado de comentarios `# miia-…` que dice qué hace, con qué palabras se pide y qué datos necesita. Formato y ejemplo en `usage.md`. No hay manifiesto que escribir: MIIA lo arma en memoria.
2. **Se agregan con el instalador**, en una página del asistente o en el modo texto. El instalador lee el archivo pero no lo ejecuta, rechaza el que tiene el encabezado mal y pasa los fines de línea a LF.
3. **Van aparte del runtime firmado**, en `MIIA/herramientas-propias/`, con un `indice.json` que guarda el SHA-256 de cada una. Al arrancar, MIIA usa solo las que figuran ahí y no cambiaron. Las lee una vez y ejecuta esa copia, desde RAM.
4. **Siempre piden autorización.** Se tratan como R3 sin importar lo que diga el archivo, y la pregunta aclara que MIIA no las revisó. Si el runtime no pasa la firma, no se usan.
5. **La IA las puede elegir**, con las mismas reglas que las demás: devuelve el id y, como mucho, valores que el usuario escribió. No ve el código ni escribe comandos. Con el modelo Lite las eligen las reglas, por las palabras del encabezado (ADR 0025).
6. **En Tails no se usan:** un script cualquiera puede sacar tráfico por fuera de Tor.
7. **Una herramienta propia con problemas no frena a MIIA:** se avisa y se sigue sin ella. Nunca reemplaza a una de las 50.

## Consecuencias

- **El índice detecta cambios y copias cortadas, no a un atacante:** quien puede escribir en la unidad puede cambiar también el índice. Es el mismo límite del ADR 0014, y lo que queda es la autorización de cada ejecución.
- Quien agrega una herramienta es responsable de lo que hace. El instalador lo dice en la página.
- Las órdenes de borrar o formatear se siguen rechazando antes de elegir una tarea: una herramienta propia que limpia algo se tiene que pedir con otras palabras o desde `/experto`.
- La descripción y las palabras van al prompt del modelo: se limitan en largo y en caracteres. Lo peor que puede lograr un texto malicioso es que el modelo proponga otra tarea, que igual pide autorización.
- Hasta 12 herramientas, para no ocupar el contexto del modelo.
