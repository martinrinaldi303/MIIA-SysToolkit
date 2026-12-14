#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[ -n "$device" ] || miia_die 2 "falta --device"
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
case "$device" in
    /dev/mmcblk*) miia_die 5 "las tarjetas SD y las memorias eMMC no informan SMART: probá «prueba de superficie» para buscar sectores ilegibles" ;;
esac
miia_require smartctl
miia_require_root

rc=0
out="$(smartctl -j -H -i -A -- "$device")" || rc=$?
# Bit 0: error de línea de comando; bit 1: no se pudo abrir el dispositivo.
if (( rc & 3 )); then
    # El JSON entero no le sirve a nadie: solo el motivo que da smartctl.
    sed -n 's/^ *"string": "\(.*\)",\{0,1\}$/\1/p' <<<"$out"
    miia_die 1 "smartctl no pudo leer el dispositivo (código $rc)"
fi
printf '%s\n' "$out"
exit 0
