#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device="" days=30
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --days) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --days"; days="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[ -n "$device" ] || miia_die 2 "falta --device"
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
[[ "$days" =~ ^[0-9]{1,4}$ ]] && [ "$days" -ge 1 ] && [ "$days" -le 3650 ] || miia_die 2 "--days fuera de rango"
miia_require fls mactime
miia_require_root

tmp="$(mktemp)"
out="$(mktemp)"
trap 'rm -f -- "$tmp" "$out"' EXIT
since="$(date -u -d "-$days days" +%Y-%m-%d)"
until="$(date -u -d "+1 day" +%Y-%m-%d)"

echo "Línea de tiempo de $device desde $since (UTC), con The Sleuth Kit. Lee el sistema de archivos sin montarlo."
if ! fls -r -m / "$device" >"$tmp" 2>/dev/null; then
    miia_die 1 "fls no reconoció el sistema de archivos de $device (¿es una partición y no el disco entero?)"
fi
mactime -b "$tmp" -d -y -z UTC "$since..$until" >"$out" 2>/dev/null || true
n=$(( $(grep -c . "$out" || true) - 1 )); [ "$n" -ge 0 ] || n=0
if [ "$n" -gt 3000 ]; then echo "Entradas en el período: $n. Se muestran las 3000 más recientes."; else echo "Entradas en el período: $n."; fi
echo "Columnas: fecha, tamaño, actividad (m=modificado a=accedido c=cambio de metadatos b=creado), permisos, uid, gid, inodo, archivo"
head -n 1 "$out"; tail -n +2 "$out" | tail -n 3000
exit 0
