#!/bin/sh
# Lanzador de MIIA SysToolkit (mecanismo M1, docs/ventoy-integration.md).
#
# Uso, desde una terminal de la ISO arrancada, con la partición de Ventoy montada:
#     sh /ruta/al/montaje/MIIA/miia.sh [opciones]
#
# POSIX sh (no bash): tiene que funcionar antes de saber qué shell hay. Se invoca con
# `sh` explícito porque la partición exFAT no conserva el bit de ejecución.

set -eu

case "$0" in
    */*) here=$(cd "$(dirname "$0")" && pwd) ;;
    *) here=$(pwd) ;;
esac

# En el bundle: MIIA/miia.sh + MIIA/runtime/. En el repo: launcher/miia.sh + ./
if [ -f "$here/runtime/run_miia.py" ]; then
    runtime="$here/runtime"
elif [ -f "$here/../run_miia.py" ]; then
    runtime=$(cd "$here/.." && pwd)
else
    echo "[MIIA] no se encontró el runtime junto a $0" >&2
    exit 2
fi

py=""
for candidate in python3 python3.14 python3.13 python3.12; do
    if command -v "$candidate" >/dev/null 2>&1; then
        if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
            py=$(command -v "$candidate")
            break
        fi
    fi
done

if [ -z "$py" ]; then
    echo "[MIIA] este entorno no tiene Python 3.12 o superior." >&2
    echo "[MIIA] MIIA no puede correr aquí; ver docs/compatibility-matrix.md." >&2
    exit 5
fi

if [ "$(id -u)" -eq 0 ]; then
    echo "[MIIA] aviso: estás como root. MIIA igual va a pedir confirmación antes de cada operación sensible." >&2
fi

MIIA_BUNDLE="$here"
export MIIA_BUNDLE
exec "$py" -I "$runtime/run_miia.py" "$@"
