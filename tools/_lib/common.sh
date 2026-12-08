# shellcheck shell=bash
# Librería común de las herramientas de MIIA. Se carga con:
#   . "$(dirname "$0")/../../_lib/common.sh"
# (ruta relativa al script: no depende de variables de entorno, que sudo limpia).
#
# Contrato de salida (ADR 0003): 0 ok, 1 error, 2 argumentos inválidos,
# 3 dependencia faltante, 4 privilegios insuficientes, 5 no soportado.

set -euo pipefail
IFS=$'\n\t'
shopt -s nullglob

miia_die() {  # miia_die <código> <mensaje>
    printf '[MIIA] %s\n' "$2" >&2
    exit "$1"
}

miia_require() {  # miia_require <binario>...
    local b
    for b in "$@"; do
        command -v "$b" >/dev/null 2>&1 || miia_die 3 "falta la dependencia: $b"
    done
}

miia_require_root() {
    [ "$(id -u)" -eq 0 ] || miia_die 4 "esta herramienta requiere privilegios de root"
}

miia_no_args() {  # acepta solo el separador "--" que agrega el executor
    if [ "${1:-}" = "--" ]; then shift; fi
    [ "$#" -eq 0 ] || miia_die 2 "esta herramienta no acepta argumentos"
}

miia_section() {
    printf '\n== %s ==\n' "$1"
}

# Revalida un dispositivo de bloque (defensa en profundidad: el núcleo ya lo validó).
miia_valid_block_device() {
    [[ "$1" =~ ^/dev/(sd[a-z]{1,2}[0-9]{0,3}|vd[a-z]{1,2}[0-9]{0,3}|xvd[a-z]{1,2}[0-9]{0,3}|hd[a-z][0-9]{0,3}|nvme[0-9]{1,2}n[0-9]{1,2}(p[0-9]{1,3})?|mmcblk[0-9]{1,2}(p[0-9]{1,3})?)$ ]] && [ -b "$1" ]
}
