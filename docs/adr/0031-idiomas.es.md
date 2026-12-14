[English](0031-idiomas.md) · **Español**

# ADR 0031: español e inglés, traducidos al mostrar

- Estado: aceptado
- Fecha: 2026-12-14

## Contexto

MIIA estaba solo en español. Son unos 1500 textos: 560 en el programa, 245 en el instalador y 720 en los scripts Bash de las herramientas, ya probados en equipos reales.

## Decisión

1. MIIA sigue trabajando en español por dentro. El inglés se aplica **al mostrar**: pantalla, ventanas del instalador e informe en Markdown.
2. Los catálogos son archivos de texto `español ⇒ english` en `miia/i18n/en/`: `core.txt`, `tools.txt` e `installer.txt`. `{}` es una parte variable.
3. La salida de las herramientas usa solo su catálogo, sin mensajes genéricos, para no cambiar nombres de archivos ni datos del equipo.
4. Los comandos y pedidos en inglés (`miia/i18n/english.py`) se entienden **siempre**, con cualquier idioma elegido. Se convierten a los de MIIA antes de atenderlos.
5. El idioma se elige en la primera página del instalador o con `/idioma` y queda en `MIIA/config/idioma`. Sin elección, MIIA abre en español y ofrece `/language en`.
6. La IA recibe la indicación de contestar en inglés.

## Consecuencias

- Los scripts, la política y los argumentos no cambian: un texto traducido nunca llega a la lógica.
- Un texto sin traducción se muestra en español. `tests/test_i18n.py` falla si un mensaje nuevo no está en el catálogo.
- La auditoría, la base y el JSON del informe guardan el original en español.
- El emparejamiento es lineal y sin expresiones regulares: el texto puede venir de una herramienta.
- Los valores de las opciones (`rapida`, `completa`) no cambian; en inglés se muestran con su traducción y se puede escribir cualquiera de las dos.

## Alternativas descartadas

- **gettext**: obliga a tocar los 800 mensajes de Python y no cubre los scripts Bash sin dependencias.
- **Scripts duplicados por idioma**: duplican lo que hay que probar en cada distro.
