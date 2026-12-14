[English](0010-fase4-runtime-ia.md) · **Español**

# ADR 0010: Runtime de la IA local (Fase 4)

## Contexto

El ADR 0006 fijó `llama-server` local con salida restringida y dejó los detalles para cuando se consultara la documentación oficial. Se consultó el 2026-12-08: el README del servidor, `docs/build.md` y `grammars/README.md` de la rama master de llama.cpp. El usuario decidió dos cosas ese mismo día:

- usar el **binario de la release oficial** de llama.cpp para Linux x86_64 (no compilarlo);
- guardar los modelos GGUF en la unidad, en **`MIIA/models/`** (`D:\MIIA\models`). Escribir ahí requiere aprobación, como cualquier escritura en `D:`.

## Decisión

1. **Binario.** Va en `MIIA/bin/linux-x86_64/llama-server`, con el hash SHA-256 de la release anotado en `config/models.catalog.json`. Antes de ejecutarlo se copia a un directorio privado en `/tmp` (modo 700), porque la partición es exFAT, sin bit de ejecución y posiblemente `noexec`. Hay que verificar en cada ISO que corra: la documentación no dice con qué glibc se compila la release.
2. **Arranque a pedido**, nunca al iniciar MIIA, y desde el comando `/ia`. Argumentos, siempre como lista (sin shell):
   - `--host 127.0.0.1` y `--port <puerto libre>`. El puerto lo elige Python: la documentación no dice si `--port 0` funciona.
   - `--api-key <aleatoria por arranque>`, `--no-webui` y `--offline`.
   - `-m <modelo>`, `-c <contexto del perfil>`, `-t <hilos>` y `-ngl 0`: solo CPU por defecto. La GPU queda para cuando se verifique.
   - Las herramientas, los agentes y MCP vienen apagados por defecto en el servidor, y MIIA no los activa.
3. **Disponibilidad.** Se consulta `GET /health` hasta que responda 200, con un tiempo máximo que depende del tamaño del archivo, porque la carga desde USB 2.0 es lenta. El 503 de "cargando" sale de un resumen y se confirma con el binario real.
4. **Salida restringida.** Se usa `POST /v1/chat/completions` con `response_format: {"type": "json_schema", "json_schema": {"schema": ...}}`, que está documentado en `grammars/README.md`. El servidor aplica la plantilla de chat del modelo, así que MIIA no fija a mano la de Qwen; `/completion` exigiría armar el prompt con esa plantilla. La respuesta se lee de `choices[0].message.content`, el formato compatible con OpenAI. Hay que verificarlo con el binario real, porque esa parte del README no se leyó completa. El schema lo arma Python a partir del registry, y solo usa lo que el conversor documenta como soportado:
   - objetos con `properties` y `required`;
   - `enum` de intenciones disponibles más `clarify` y `none`. Las intenciones cuyas herramientas son R4 no entran nunca;
   - en `args`, solo los parámetros que declaran esas herramientas, como strings con `maxLength`;
   - sin `$ref`, sin `oneOf`/`anyOf` mezclados con `properties` y sin `pattern`.

   El modelo no ve el schema, así que el prompt describe el formato. **Python vuelve a validar** la respuesta contra `schemas/intent.schema.json` y la lista de intenciones; `source` lo fija Python como `"llm"`, no el modelo.
5. **Contexto no confiable.** Las experiencias de la memoria y el texto del usuario van al prompt sanitizados y delimitados, marcados como datos y no como instrucciones. La salida del modelo nunca se ejecuta ni se interpola en argv (ADR 0002).
6. **Caída a reglas.** Si no hay binario, modelo o RAM suficiente, si el servidor no arranca o si la respuesta es inválida o tarda demasiado, MIIA usa el backend `rules` y lo avisa una sola vez. La IA nunca es requisito para operar.
7. **Perfiles**, por `MemAvailable`, no por la RAM total. Lite, Medium y Advanced, con un umbral mínimo de RAM, un tamaño máximo de archivo y un contexto por perfil. Los modelos concretos (familia Qwen), su cuantización, licencia y hash se cargan en el catálogo en la segunda parte de la fase, con la descarga aprobada.
8. **Memoria independiente del modelo.** El modelo usado se registra en la tabla `models` (nombre, archivo, sha256, perfil). Cambiar de modelo no toca experiencias ni conocimiento.

### Verificado en el release (2026-12-08)

- **Esquema de versiones de llama.cpp.**
  - Las versiones estables (`v1.1.1`, del 2026-12-04) no traen binarios. Su nota apunta al build nocturno del que salen: `b12977`.
  - Los binarios están en ese build, marcado como *prerelease*. Para Linux x86_64 sin GPU es `llama-b12977-bin-ubuntu-x64.tar.gz`. GitHub publica su sha256.
  - El catálogo fija el tag `bNNNNN` del build que corresponde a una estable, no el último nocturno.
- **Herramientas del servidor.** `llama-server` trae herramientas para agentes: `exec_shell_command`, `write_file`, `edit_file`, servidores MCP y un proxy.
  - Vienen apagadas por defecto, pero se encienden también con variables de entorno (`LLAMA_ARG_TOOLS`, `LLAMA_ARG_AGENT`).
  - MIIA las apaga explícitamente con `--no-agent` y `--no-ui-mcp-proxy`, y no pasa `--tools` ni `--mcp-servers-*`.
  - El proceso arranca con un entorno sin `LLAMA_*`, `GGML_*` ni `HF_*`, y con el directorio de trabajo privado.
  - Si una versión futura no acepta esos flags, el arranque falla y MIIA sigue con reglas: nunca se arranca sin ellos.
- **El release son varios archivos.** `llama-server` (30 KB) carga `libllama-server-impl.so` y otras bibliotecas por `RUNPATH $ORIGIN`, y ggml elige al arrancar un backend `libggml-cpu-<generación>.so` según el procesador.
  - `deploy/stage_llama.py` arma `bin/linux-x86_64/` a partir del `.tar.gz`, siguiendo `DT_NEEDED`: 21 archivos, 46,8 MB.
  - Guarda cada biblioteca con su nombre de soname, porque exFAT no guarda enlaces. El catálogo anota el hash de cada archivo.
  - `LlamaServer` copia todo junto a la carpeta privada.
- **Requisitos de la distro** (b12977): glibc ≥ 2.34 y libstdc++ con `GLIBCXX_3.4.30` (GCC 12 o posterior).
  - Además tiene que traer `libgomp.so.1`, `libssl.so.3`, `libcrypto.so.3`, `libstdc++.so.6` y `libgcc_s.so.1`.
  - `plan_model` revisa esas bibliotecas antes de arrancar y, si falta alguna, dice cuál. En la versión de libstdc++ no se mete: si es vieja, el arranque falla con el error del cargador y MIIA sigue con reglas.
  - Falta verificarlo en cada ISO.

## Consecuencias

- La primera parte de la fase (gestor, backend, evaluación) se desarrolla y prueba en Windows con un servidor falso, sin descargar nada.
- La segunda parte necesita descargas aprobadas: el binario de la release y los modelos. También hay que verificar en cada ISO que el binario corre, cuánto tarda la carga desde USB 2.0 y cuánto acierta el set de evaluación.
- Si una actualización de llama.cpp cambia flags o campos, solo cambia `model_manager`. La versión de la release se fija en el catálogo.
