#!/bin/sh
# Instalador de MIIA SysToolkit en un solo archivo (ADR 0032).   sh instalar-miia-<version>.sh
# Despues de la ultima linea sigue el zip firmado del release. Lo descomprime en una carpeta
# temporal propia, abre el asistente y la borra al terminar. Las opciones son las de instalar.sh.
set -eu

py=""
for candidate in python3 python3.15 python3.14 python3.13 python3.12; do
    if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
        py=$(command -v "$candidate")
        break
    fi
done
if [ -z "$py" ]; then
    echo "[MIIA] hace falta Python 3.12 o superior / Python 3.12 or later is needed." >&2
    exit 5
fi

dir=$(mktemp -d "${TMPDIR:-/tmp}/miia-instalador.XXXXXX")
trap 'rm -rf -- "${dir:?}"' EXIT
trap 'exit 130' HUP INT TERM

echo "[MIIA] abriendo el instalador / opening the installer..."
"$py" -I -c '
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    z.extractall(sys.argv[2])
' "$0" "$dir" 2>/dev/null || {
    echo "[MIIA] el archivo esta incompleto o no hay lugar en $dir: bajalo de nuevo o libera espacio." >&2
    echo "[MIIA] the file is incomplete or there is no room in $dir: download it again or free some space." >&2
    exit 2
}

code=0
sh "$dir"/*/instalar.sh "$@" || code=$?
exit "$code"
