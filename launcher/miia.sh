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

# Idioma guardado por el instalador o con /idioma (ADR 0031). Acá todavía no hay Python.
english=""
[ "$(head -c 2 "$here/config/idioma" 2>/dev/null || true)" = en ] && english=1
say() {  # say <español> <english>
    if [ -n "$english" ]; then echo "[MIIA] $2" >&2; else echo "[MIIA] $1" >&2; fi
}

# En el bundle: MIIA/miia.sh + MIIA/runtime/. En el repo: launcher/miia.sh + ./
if [ -f "$here/runtime/run_miia.py" ]; then
    runtime="$here/runtime"
elif [ -f "$here/../run_miia.py" ]; then
    runtime=$(cd "$here/.." && pwd)
else
    say "no se encontró el runtime junto a $0" "the runtime was not found next to $0"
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
    say "este entorno no tiene Python 3.12 o superior." "this environment does not have Python 3.12 or later."
    say "MIIA no puede correr aquí; ver docs/compatibility-matrix.md." "MIIA cannot run here; see docs/compatibility-matrix.md."
    exit 5
fi

if [ "$(id -u)" -eq 0 ]; then
    say "aviso: estás como root. MIIA igual va a pedir confirmación antes de cada operación sensible." \
        "note: you are root. MIIA will still ask for confirmation before every sensitive operation."
fi

MIIA_BUNDLE="$here"
export MIIA_BUNDLE
exec "$py" -I "$runtime/run_miia.py" "$@"
