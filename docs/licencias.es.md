[English](licencias.md) · **Español**

# Licencias

Revisión del 2026-12-13 del paquete que se va a publicar. Es una revisión técnica hecha leyendo los textos incluidos, no asesoramiento legal.

MIIA SysToolkit es GPLv3, salvo una herramienta con doble licencia (abajo). Los programas de terceros son programas separados: MIIA los ejecuta, no se enlaza con ellos.

## Qué lleva el paquete

| Componente | Licencia | Cómo se cumple | Estado |
|---|---|---|---|
| MIIA (`miia/`, `tools/`, `installer/`) | GPLv3 | `LICENSE` en el paquete; el código es el propio paquete y este repo | Bien |
| `llama-server` b12977 | MIT (y las de lo que incluye) | `MIIA/bin/linux-x86_64/LICENCIAS.txt` | Bien |
| OpenSSL 3 de respaldo | Apache 2.0 | Texto y copyright en `compat/` | Bien |
| Python embebible (Windows) | PSF | `python/LICENSE.txt` | Bien |
| LiveInjection de Ventoy, modificado | GPLv3 | Son scripts (la fuente misma); `NOTICE` con los cambios | Bien |
| Programas y bibliotecas de Debian (58 fuentes) | GPL-2, GPL-3, LGPL, BSD, MIT y otras | Copyright de cada paquete y textos completos en `licenses/` | Fuentes en el release, en `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| nvme-cli 3.3, binario estático oficial | GPL-2 | Texto y enlace a la fuente | Fuentes en el release, en `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| Rizin 0.9.1, binario estático oficial | LGPL-3 | Texto y enlace a la fuente | Fuentes en el release, en `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| Volatility 3 | Volatility Software License 1.0 | Texto completo; el script que la usa tiene doble licencia (abajo) | Bien, con el repo público |

Ventoy y los modelos Qwen (Apache 2.0) no van en el paquete: el instalador los baja de su origen.

## Lo que falta antes de publicar

### 1. Las fuentes de los programas GPL

`licenses/FUENTES.txt` dice de dónde sale cada programa, pero un enlace a otro sitio no alcanza con seguridad para la GPL versión 2 (nvme-cli, TestDisk/PhotoRec), que pide ofrecer las fuentes desde el mismo lugar que los binarios.

Solución: publicar, en el mismo release, un segundo archivo con las fuentes exactas. Lo arma `deploy/stage_sources.py` a partir del catálogo. El 2026-12-13 las 58 fuentes de Debian estaban disponibles en la versión exacta: 211 MB, más tres de GitHub. Ese día se bajaron y verificaron (206 archivos, 258 MB con las de abajo) y después se borraron del disco; sus hashes quedaron en `deploy/licenses/FUENTES.sha256`.

### 2. Los binarios estáticos

nvme-cli y Rizin se toman ya compilados de su release oficial e incluyen otras bibliotecas. Sus avisos tienen que acompañar al binario, y sus fuentes, al release. Revisado el 2026-12-13 mirando los binarios y cómo los arma cada proyecto:

| Binario | Qué trae adentro | Fuente |
|---|---|---|
| Rizin 0.9.1 | Unas 25 bibliotecas (capstone, tree-sitter, pcre2, zstd y otras) | Dentro de su propio archivo de fuentes |
| Rizin 0.9.1 | musl, de Alpine | Aparte: musl 1.2.5 |
| nvme-cli 3.3 | json-c 0.18, libarchive 3.8.9 y zlib 1.3.2 | Aparte, con el hash que declara nvme-cli |
| nvme-cli 3.3 | glibc, de Debian 13 | Aparte: glibc 2.41 |

La revisión exacta de glibc y de musl no figura en los binarios: se toma la última de la versión que corresponde a la distro donde se compilaron.

`deploy/stage_sources.py` baja esas fuentes y `deploy/stage_notices.py` arma los avisos. Los avisos van en el paquete desde el 2026-12-13: `licenses/nvme-cli.incluye.txt` y `licenses/rizin.incluye.txt`.

## Volatility 3: doble licencia

Su licencia no es GPL: un programa hecho para ejecutar Volatility **y leer sus resultados** se tiene que publicar bajo esa misma licencia. Desde el [ADR 0028](adr/0028-doble-licencia-para-volatility.es.md), `tools/forensics/memory_info/` y el lanzador `miia-run-vol` se ofrecen bajo la GPLv3 o la Volatility Software License 1.0, a elección. El resto de MIIA sigue en GPLv3.

Para cumplirla, ese código tiene que estar en un sitio de acceso libre: el repositorio tiene que ser público cuando salga el release.

## Al cambiar un programa portátil

Volver a correr `deploy/stage_sources.py` y publicar las fuentes nuevas junto con el paquete nuevo.
