#!/bin/sh
# Instalador de MIIA SysToolkit en Linux (ADR 0024).  Uso: sudo sh instalar.sh
#
# POSIX sh: busca un Python 3.12 o superior y, si no sos root, se vuelve a abrir con sudo.
# `--listar` y `--simular` no necesitan root.

set -eu

case "$0" in
    */*) here=$(cd "$(dirname "$0")" && pwd) ;;
    *) here=$(pwd) ;;
esac

if [ ! -f "$here/instalar.py" ]; then
    echo "[MIIA] falta instalar.py: descomprimi el zip completo." >&2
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
    echo "[MIIA] hace falta Python 3.12 o superior." >&2
    exit 5
fi

needs_root=1
for arg in "$@"; do
    case "$arg" in --listar|--simular|-h|--help) needs_root=0 ;; esac
done
if [ "$needs_root" -eq 1 ] && [ "$(id -u)" -ne 0 ]; then
    echo "[MIIA] preparar un disco necesita root; sudo puede pedir tu contrasena."
    exec sudo -- "$py" -I -B "$here/instalar.py" "$@"
fi
exec "$py" -I -B "$here/instalar.py" "$@"
