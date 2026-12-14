[English](0023-programas-portables.md) · **Español**

# ADR 0023: Programas portables en la unidad

Estado: **Aceptada**.

## Contexto

Las herramientas de MIIA envuelven programas de la distro: `smartctl`, `photorec`, `fls`, `nmap`, etcétera. La prueba en 8 ISO (2026-12-10) mostró que faltan mucho:

- Sleuth Kit falta en 7 de 8;
- smartctl, PhotoRec y nmap faltan en Ubuntu, Mint, Fedora y Puppy.

Martín pidió sumar al catálogo herramientas conocidas (ddrescue, ewf-tools, nvme-cli, lshw, mtr, iperf3, ethtool, YARA, Volatility 3) y otras de ingeniería inversa (Rizin, binwalk, GDB). Eligió dos cosas:

- llevarlas en la unidad, desde paquetes oficiales verificados, igual que el OpenSSL del ADR 0022;
- dejar afuera los programas gráficos o muy pesados (Ghidra, Cutter, Guymager, Wireshark y Plaso), cubriéndolos con equivalentes de consola.

Restricciones:

- **Sin bit de ejecución.** La unidad es exFAT y no tiene ese bit, y puede estar montada `noexec`.
- **`sudo` limpia el entorno.** Las herramientas de root corren con `sudo -n bash run.sh`, que borra las variables y reemplaza el `PATH` por `secure_path`.
- **El runtime está firmado (ADR 0014).** Cada herramienta se copia verificada a una carpeta privada en RAM antes de ejecutarse.
- **Sin Internet** y solo con lo que trae Python 3.12.

## Decisión

1. **Dónde.** Los programas van en `MIIA/portable/linux-x86_64/`, fuera del runtime, porque pesan. Su lista está en `config/portable.catalog.json`, que sí está dentro del runtime firmado. El catálogo tiene:
   - el hash de cada archivo;
   - la procedencia: paquete, versión, URL y hash del paquete;
   - qué programas da cada paquete.
2. **Origen.**
   - **Paquetes de Debian 12.** Se verifica la cadena completa: firma de `InRelease` → hash de `Packages.xz` → hash del `.deb`. Debian comprime con xz, que Python 3.12 lee. Glibc 2.36 alcanza para todas las ISO probadas: la más vieja es Mint 22.3, con 2.39.
   - **Programas en Python puro.** Pueden venir de Debian 13, porque no dependen de glibc.
   - **Binarios oficiales de GitHub**, verificados con el hash que publica el release: nvme-cli estático, Rizin estático y la wheel de Volatility 3.
   - **Wheels de PyPI**, verificadas con el hash que publica PyPI.
3. **Armado (`deploy/stage_portable.py`).** Lee una receta con los archivos ya bajados y sus hashes, y extrae solo los programas pedidos. Calcula las bibliotecas que piden (DT_NEEDED, de forma transitiva) y las incluye todas, salvo glibc, `libstdc++` y `libgcc_s`, que ya son bibliotecas del sistema para `llama-server`. Si falta una biblioteca, se niega. Copia los archivos de licencia de cada paquete.
4. **Uso (`miia/core/portable.py`).**
   - Al detectar el entorno, `capabilities.portable` lista los programas que la distro no tiene y la unidad sí. `capabilities.binaries` sigue siendo solo lo de la distro.
   - Una herramienta está disponible si cada binario que pide lo tiene la distro o la unidad.
   - Al ejecutarla, `RuntimeGuard` copia a la carpeta privada en RAM solo los programas portables que esa herramienta declara y que la distro no tiene, verificados con el hash del catálogo. Para cada uno escribe en `portable/path/` un lanzador de una línea, que fija `LD_LIBRARY_PATH` (o el camino de los paquetes de Python) solo para ese programa.
   - `common.sh` agrega `portable/path` **al final** del `PATH`, buscándolo por la ruta del script, porque `sudo` limpia el entorno. Si la distro tiene el programa, siempre gana el suyo.
5. **Licencias.** Debian distribuye las fuentes de cada versión en su archivo. `portable/licenses/` lleva:
   - el copyright de cada paquete;
   - `FUENTES.txt`, con el paquete fuente y la versión exactos, y dónde bajarlos.

## Consecuencias

- Las herramientas que dependían de programas ausentes (SMART, PhotoRec, línea de tiempo) y las nuevas andan en todas las distros probadas.
- La unidad lleva unos cientos de MB más. Copiar a RAM un programa por ejecución cuesta segundos en USB 2.0; se copia solo lo que esa herramienta usa.
- Las copias no reciben parches solas. Hay que volver a armar el paquete con versiones nuevas. Los programas que leen archivos no confiables (YARA, Rizin, binwalk, Volatility) corren sin red y sin root cuando la herramienta no lo necesita.
- GDB no se lleva: el paquete de Debian depende de `libpython3.11`. Su herramienta anda solo si la distro lo trae.
- Lynis no se incluye: audita el sistema que está corriendo, y en un live eso no dice nada del equipo.
- Memtest86+ no es un programa de Linux: ya está en el menú de arranque de GParted.
