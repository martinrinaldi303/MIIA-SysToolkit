[English](0022-openssl-de-respaldo.md) · **Español**

# ADR 0022: OpenSSL 3 de respaldo para llama-server

Estado: **Aceptada**.

## Contexto

En Ubuntu 26.10 arrancado desde el USB (2026-12-10), MIIA respondió "IA local: no disponible (faltan libcrypto.so.3, libssl.so.3)".

- Ubuntu 26.10 trae **OpenSSL 4.0.3** (`libssl.so.4`, `libcrypto.so.4`) y ya no trae la versión 3.
- El `llama-server` del catálogo es el release oficial b12977 de llama.cpp, compilado en Ubuntu 22.04. `libllama-common.so.1` y `libllama-server-impl.so` piden `libssl.so.3` y `libcrypto.so.3`; el ejecutable no.
- Las ABI de OpenSSL 3 y 4 son distintas. Un enlace de `.so.3` a `.so.4` no sirve.
- Un release más nuevo de llama.cpp no lo arregla: también enlaza con OpenSSL 3.
- MIIA no usa TLS. `llama-server` escucha solo en 127.0.0.1 y nunca descarga modelos.
- Es probable que otras distros pasen a OpenSSL 4. Ese día el problema se repite.

Opciones:

1. **Llevar OpenSSL 3 en la unidad y usarlo solo si la distro no lo trae.**
2. Compilar `llama-server` sin OpenSSL. Hace falta compilar dentro de una VM con Internet, deja de ser el binario oficial y es más difícil de verificar.
3. Que el usuario instale `libssl3` con el gestor de paquetes. No anda sin Internet, y en Ubuntu 26.10 el paquete ya no existe.

## Decisión

Se elige la opción 1.

1. **Origen.** Las bibliotecas salen del paquete oficial `libssl3` de **Debian 12** (`bookworm-security`, hoy 3.0.22-1~deb12u2), con parches de seguridad. Antes de usarlo se verifica la cadena completa:
   - la firma de `InRelease`, con la clave publicada en ftp-master.debian.org;
   - el hash de `Packages.xz`, que figura en `InRelease`;
   - el hash del `.deb`, que figura en `Packages.xz`.
   
   Debian comprime los paquetes con xz, que Python 3.12 lee sin módulos externos; Ubuntu usa zstd.
2. **`deploy/stage_compat.py`** saca del paquete `libssl.so.3`, `libcrypto.so.3`, el copyright de Debian y el texto de la licencia Apache 2.0. Comprueba que las bibliotecas solo dependan de glibc y entre sí, y que no pidan una glibc más nueva que la del release (2.34). Escribe en `bin/linux-x86_64/compat/` e imprime la entrada `compat_libs` del catálogo, con el hash de cada archivo y la procedencia del paquete.
3. **Selección (`model_manager.plan_model`).**
   - Si a la distro le falta alguna biblioteca del sistema y `compat_libs` cubre todas las que faltan, se usan **todas** las de respaldo juntas (`libssl` y `libcrypto` son un par).
   - Si la distro las tiene, nunca se usan las de la unidad.
   - Se verifican con el hash del catálogo, como el resto del release. Se copian a la carpeta privada de `llama-server`, que es la de `LD_LIBRARY_PATH`.
4. **`OPENSSL_CONF=/dev/null`** en el entorno de `llama-server`:
   - el OpenSSL 3 de respaldo no lee la configuración del OpenSSL 4 de la distro;
   - OpenSSL no carga motores ni módulos desde la configuración del sistema.
   
   Se aplica siempre: MIIA no usa TLS.
5. **Aviso.** El banner muestra "con libcrypto.so.3 y libssl.so.3 de la unidad" cuando se usan.

## Consecuencias

- La IA vuelve a andar en Ubuntu 26.10 y en cualquier distro que pase a OpenSSL 4.
- La unidad lleva unos 5 MB más.
- La copia de OpenSSL no recibe parches sola: hay que volver a correr `stage_compat.py` con la versión nueva del paquete. El riesgo es bajo, porque MIIA nunca abre conexiones TLS.
- Licencia: OpenSSL 3 es Apache 2.0, compatible con la GPLv3 de MIIA. El texto completo viaja junto a las bibliotecas (`compat/Apache-2.0.txt`, copia en `deploy/licenses/`).
- Si un release futuro de llama.cpp pide otra biblioteca que falte, se puede agregar al mismo mecanismo, siempre desde un paquete oficial de Debian.
