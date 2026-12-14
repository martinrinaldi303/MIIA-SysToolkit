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

# Programas portables de la unidad (ADR 0023). RuntimeGuard copia los que esta herramienta
# necesita y la distro no tiene a MIIA/portable/path, junto a esta copia del runtime. Se busca
# por la ruta del script porque sudo limpia el entorno, y va al final del PATH: si la distro
# tiene el programa, gana el suyo.
_miia_portable="$(dirname "$0")/../../../../portable/path"
if [ -d "$_miia_portable" ]; then
    PATH="$PATH:$(cd "$_miia_portable" && pwd)"
    export PATH
fi
unset _miia_portable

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

# El dispositivo, sus particiones y lo que device-mapper arma encima (la unidad Ventoy, LVM,
# un disco cifrado abierto), como nombres de /sys/class/block.
miia_block_tree() {  # miia_block_tree <nombre>
    local n="$1" p h
    printf '%s\n' "$n"
    for p in "/sys/class/block/$n/$n"*; do
        [ -e "$p/partition" ] && miia_block_tree "${p##*/}"
    done
    for h in "/sys/class/block/$n/holders/"*; do
        miia_block_tree "${h##*/}"
    done
    return 0
}

# Montajes del dispositivo o de algo armado sobre él, por número de dispositivo (así se ven
# también los que pasan por device-mapper). Una línea por montaje: "destino opciones".
miia_mounts_of() {  # miia_mounts_of <dispositivo>
    local n majmin
    for n in $(miia_block_tree "$(basename "$(readlink -f "$1")")" | sort -u); do
        majmin="$(cat "/sys/class/block/$n/dev" 2>/dev/null)" || continue
        findmnt -rn -S "$majmin" -o TARGET,OPTIONS 2>/dev/null || true
    done
}

# Si el dispositivo está en uso, imprime por qué y devuelve 0; si no, devuelve 1. Revisar o
# reparar un sistema de archivos en uso da errores falsos o lo daña: la partición de la
# unidad Ventoy no figura montada (lo montado es /dev/mapper/sda1) y se revisaba igual
# (revisión de herramientas del 2026-12-10).
miia_device_busy() {  # miia_device_busy <dispositivo>
    local dev n mp h
    dev="$(readlink -f "$1")"
    mp="$(miia_mounts_of "$dev" | head -n 1)"
    if [ -n "$mp" ]; then
        printf 'está montado (en %s, directamente o a través de device-mapper)' "${mp%% *}"
        return 0
    fi
    for n in $(miia_block_tree "${dev#/dev/}"); do
        if awk -v d="/dev/$n" 'NR > 1 && $1 == d {f = 1} END {exit !f}' /proc/swaps 2>/dev/null; then
            printf 'se usa como memoria de intercambio (swap)'
            return 0
        fi
    done
    for h in "/sys/class/block/${dev#/dev/}/holders/"*; do
        printf 'está tomado por device-mapper (%s): un disco cifrado abierto, LVM o la unidad Ventoy' "${h##*/}"
        return 0
    done
    return 1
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

# ¿Se sigue pudiendo escribir en la carpeta? Un disco USB que se desconecta puede no dar error
# hasta que se fuerza la escritura: por eso el sync.
miia_still_writable() {  # miia_still_writable <carpeta>
    local probe="$1/.miia-prueba"
    { echo ok > "$probe" && sync "$probe" && rm -f -- "$probe" && ls -- "$1"; } >/dev/null 2>&1
}

# La unidad desde la que corre MIIA: reparar su partición de arranque, escribirla o instalarle
# GRUB la puede dejar sin arrancar (2026-12-13: fs_repair y mount aceptaban su VTOYEFI).
miia_on_own_drive() {  # miia_on_own_drive <dispositivo>
    local dir d own
    dir="$(cd "$(dirname "$0")/../../../.." && pwd)"
    # Las herramientas corren desde una copia en RAM: MIIA/unidad dice dónde está la real.
    if [ -f "$dir/unidad" ]; then dir="$(head -n 1 "$dir/unidad")"; fi
    own="$(miia_path_disks "$dir")"
    [ -n "$own" ] || return 1
    for d in $(miia_base_disks "$(basename "$(readlink -f "$1")")"); do
        if printf '%s\n' "$own" | grep -qx -- "$d"; then return 0; fi
    done
    return 1
}

# Sin red, cada programa falla con un mensaje distinto que no dice la causa (2026-12-13, equipo
# real). Devuelve 0 si hay una ruta por defecto (IPv4 o IPv6) o si no se puede saber.
miia_has_route() {
    command -v ip >/dev/null 2>&1 || return 0
    [ -n "$(ip -4 route show default 2>/dev/null; ip -6 route show default 2>/dev/null)" ]
}

# Estado del enlace en una frase, o nada si no hay nada raro para decir.
miia_link_hint() {  # miia_link_hint <interfaz>
    local speed
    if [ "$(cat "/sys/class/net/$1/carrier" 2>/dev/null)" = 0 ]; then
        printf 'no hay enlace: revisá el cable y el puerto del router o switch'
        return 0
    fi
    speed="$(cat "/sys/class/net/$1/speed" 2>/dev/null || true)"
    if [[ "$speed" =~ ^[0-9]+$ ]] && [ "$speed" -gt 0 ] && [ "$speed" -lt 100 ]; then
        printf 'el enlace está a %s Mb/s, muy por debajo de lo normal: revisá el cable y que el puerto del router esté habilitado' "$speed"
    fi
    return 0
}

# Para herramientas que solo leen y arman un informe: después de validar los argumentos,
# un paso que falla (un grep sin coincidencias, un archivo opcional ausente) no corta el
# informe. No se usa en herramientas que escriben.
miia_best_effort() {
    set +e +o pipefail
}
