#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device="" algorithm="sha256"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --algorithm) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --algorithm"; algorithm="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[ -n "$device" ] || miia_die 2 "falta --device"
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
case "$algorithm" in sha256|sha1|md5) ;; *) miia_die 2 "algoritmo inválido" ;; esac
miia_require "${algorithm}sum" blockdev
miia_require_root

name="${device#/dev/}"
size="$(blockdev --getsize64 "$device")"
miia_section "Evidencia"
echo "  dispositivo: $device"
echo "  tamaño: $size bytes ($((size / 1000000)) MB)"
for f in model serial vendor; do
    v="$(cat "/sys/class/block/$(miia_base_disks "$name" | head -n 1)/device/$f" 2>/dev/null | tr -s ' ' || true)"
    [ -z "$v" ] || echo "  $f: $v"
done
echo "  solo lectura en el kernel: $([ "$(cat "/sys/class/block/$name/ro" 2>/dev/null)" = 1 ] && echo sí || echo no)"
# También lo montado a través de device-mapper y las particiones de un disco entero.
mounts="$(miia_mounts_of "$device" | awk '{print $1 " (" ($2 ~ /(^|,)ro(,|$)/ ? "solo lectura" : "con escritura") ")"}' | head -n 5 | paste -sd ';' -)"
if [ -z "$mounts" ]; then
    echo "  montado: no"
elif [[ "$mounts" == *"con escritura"* ]]; then
    echo "  AVISO: está montado y con escritura en al menos un lugar ($mounts). Puede cambiar mientras se calcula y el hash no se podrá repetir."
else
    echo "  montado en solo lectura: $mounts"
fi

miia_section "Hash $algorithm"
start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "  inicio (UTC): $start"
hash="$("${algorithm}sum" <"$device" | awk '{print $1}')"
echo "  fin (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "  $algorithm: $hash"
echo
echo "  Anotá el hash en la cadena de custodia. MIIA solo leyó el dispositivo."
exit 0
