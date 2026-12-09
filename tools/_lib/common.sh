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

# Revalida un nombre de interfaz de red existente.
miia_valid_iface() {
    [[ "$1" =~ ^[A-Za-z0-9_.:@][A-Za-z0-9_.:@-]{0,14}$ ]] && [ -e "/sys/class/net/$1" ]
}

# Discos físicos debajo de un dispositivo (atraviesa device-mapper y particiones).
miia_base_disks() {  # miia_base_disks <nombre en /sys/class/block>
    local n="$1" s found=""
    for s in "/sys/class/block/$n/slaves/"*; do
        found=1
        miia_base_disks "${s##*/}"
    done
    [ -z "$found" ] || return 0
    if [ -e "/sys/class/block/$n/partition" ]; then
        n="$(basename "$(dirname "$(readlink -f "/sys/class/block/$n")")")"
    fi
    printf '%s\n' "$n"
}

# Discos físicos donde está una ruta. Vacío si está en RAM o no se puede saber.
miia_path_disks() {  # miia_path_disks <ruta>
    local src
    src="$(findmnt -no SOURCE -T "$1" 2>/dev/null | head -n 1)" || return 0
    src="${src%%\[*}"
    case "$src" in /dev/*) ;; *) return 0 ;; esac
    src="$(readlink -f "$src")"
    [ -b "$src" ] || return 0
    miia_base_disks "${src#/dev/}"
}

# Falla si la ruta está en el mismo disco físico que el dispositivo, o en RAM.
miia_require_other_disk() {  # miia_require_other_disk <dispositivo> <ruta destino>
    local src_disks dst_disks d
    src_disks="$(miia_base_disks "$(basename "$(readlink -f "$1")")")"
    dst_disks="$(miia_path_disks "$2")"
    [ -n "$dst_disks" ] || miia_die 2 "no se pudo determinar el disco del destino (¿está en RAM?): usá un disco montado"
    for d in $dst_disks; do
        if printf '%s\n' "$src_disks" | grep -qx -- "$d"; then
            miia_die 2 "el destino está en el mismo disco que se va a leer ($d): usá otro disco"
        fi
    done
}

# Para herramientas que solo leen y arman un informe: después de validar los argumentos,
# un paso que falla (un grep sin coincidencias, un archivo opcional ausente) no corta el
# informe. No se usa en herramientas que escriben.
miia_best_effort() {
    set +e +o pipefail
}
