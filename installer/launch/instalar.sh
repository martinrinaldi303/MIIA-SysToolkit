#!/bin/sh
# Instalador de MIIA SysToolkit en Linux (ADR 0024 y 0026). Usa el python3 de la distro.
#   sh instalar.sh                 con ventanas si hay escritorio; si no, en la terminal
#   sudo sh instalar.sh --texto    siempre en la terminal
#   sh instalar.sh --simular       las mismas preguntas, sin escribir nada
set -eu

case "$0" in
    */*) here=$(cd "$(dirname "$0")" && pwd) ;;
    *) here=$(pwd) ;;
esac

if [ ! -f "$here/instalar.py" ]; then
    echo "[MIIA] falta instalar.py: baja de nuevo el instalador / instalar.py is missing: download the installer again." >&2
    exit 2
fi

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

needs_root=1
windows=1
simulate=""
for arg in "$@"; do
    case "$arg" in
        --texto) windows=0 ;;
        --simular) needs_root=0; simulate="--simular" ;;
        --listar|-h|--help) needs_root=0; windows=0 ;;
    esac
done

# Las ventanas corren como el usuario y piden permiso ellas mismas. El codigo 3 quiere decir
# que no hay escritorio o falta GTK: se sigue en la terminal.
if [ "$windows" -eq 1 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    code=0
    # shellcheck disable=SC2086
    "$py" -I -B "$here/instalar.py" --ventanas $simulate || code=$?
    [ "$code" -eq 3 ] || exit "$code"
    echo "[MIIA] no se pudieron abrir las ventanas; sigo en la terminal / could not open the windows; continuing in the terminal."
fi

if [ "$needs_root" -eq 1 ] && [ "$(id -u)" -ne 0 ]; then
    echo "[MIIA] preparar un disco necesita root; sudo puede pedir tu contrasena / preparing a disk needs root; sudo may ask for your password."
    exec sudo -- "$py" -I -B "$here/instalar.py" "$@"
fi
exec "$py" -I -B "$here/instalar.py" "$@"
