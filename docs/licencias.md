# Licencias

Revisión del 2026-12-13 del paquete que se va a publicar. Es una revisión técnica hecha leyendo los textos incluidos, no asesoramiento legal.

MIIA SysToolkit es GPLv3. Los programas de terceros son programas separados: MIIA los ejecuta, no se enlaza con ellos.

## Qué lleva el paquete

| Componente | Licencia | Cómo se cumple | Estado |
|---|---|---|---|
| MIIA (`miia/`, `tools/`, `installer/`) | GPLv3 | `LICENSE` en el paquete; el código es el propio paquete y este repo | Bien |
| `llama-server` b12977 | MIT (y las de lo que incluye) | `MIIA/bin/linux-x86_64/LICENCIAS.txt` | Bien |
| OpenSSL 3 de respaldo | Apache 2.0 | Texto y copyright en `compat/` | Bien |
| Python embebible (Windows) | PSF | `python/LICENSE.txt` | Bien |
| LiveInjection de Ventoy, modificado | GPLv3 | Son scripts (la fuente misma); `NOTICE` con los cambios | Bien |
| Programas y bibliotecas de Debian (58 fuentes) | GPL-2, GPL-3, LGPL, BSD, MIT y otras | Copyright de cada paquete y textos completos en `licenses/` | **Falta publicar las fuentes** |
| nvme-cli 3.3, binario estático oficial | GPL-2 | Texto y enlace a la fuente | **Faltan las fuentes y los avisos de lo que trae adentro** |
| Rizin 0.9.1, binario estático oficial | LGPL-3 | Texto y enlace a la fuente | **Faltan los avisos de lo que trae adentro** |
| Volatility 3 | Volatility Software License 1.0 | Texto completo | **Hay que decidir** (abajo) |

Ventoy y los modelos Qwen (Apache 2.0) no van en el paquete: el instalador los baja de su origen.

## Lo que falta antes de publicar

### 1. Las fuentes de los programas GPL

`licenses/FUENTES.txt` dice de dónde sale cada programa, pero un enlace a otro sitio no alcanza con seguridad para la GPL versión 2 (nvme-cli, TestDisk/PhotoRec), que pide ofrecer las fuentes desde el mismo lugar que los binarios.

Solución: publicar, en el mismo release, un segundo archivo con las fuentes exactas. Lo arma `deploy/stage_sources.py` a partir del catálogo. El 2026-12-13 las 58 fuentes de Debian estaban disponibles en la versión exacta: 211 MB, más tres de GitHub.

### 2. Los binarios estáticos

nvme-cli y Rizin se toman ya compilados de su release oficial e incluyen otras bibliotecas adentro. Sus avisos de copyright tienen que acompañar al binario. Salen de las fuentes del punto 1. Para nvme-cli hay otra opción: usar el paquete de Debian 12, más viejo, que trae todo declarado.

### 3. Volatility 3

Su licencia no es GPL y tiene una regla propia: un programa hecho para ejecutar Volatility **y leer sus resultados** cuenta como agregado y se tiene que publicar bajo esa misma licencia. `tools/forensics/memory_info/run.sh` hace justo eso.

- **Opción A:** ofrecer ese script, y el lanzador `miia-run-vol`, también bajo la licencia de Volatility. El resto de MIIA sigue en GPLv3. Lo puede decidir solo el autor.
- **Opción B:** sacar Volatility del paquete. La herramienta queda y anda si la distro lo trae.

## Al cambiar un programa portátil

Volver a correr `deploy/stage_sources.py` y publicar las fuentes nuevas junto con el paquete nuevo.
