#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi
# Prueba de superficie de SOLO LECTURA con badblocks (sin -w ni -n, que escriben).
# rapida: 32 tramos de 128 MB repartidos por el disco; completa: todo el disco.

device="" mode="rapida"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
case "$mode" in rapida|completa) ;; *) miia_die 2 "--mode debe ser rapida o completa" ;; esac
miia_require badblocks
miia_require_root

name="$(basename "$device")"
sectors="$(cat "/sys/class/block/$name/size" 2>/dev/null || echo 0)"
[[ "$sectors" =~ ^[0-9]+$ ]] || sectors=0
total=$(( sectors * 512 / 4096 ))   # bloques de 4 KB
[ "$total" -gt 0 ] || miia_die 5 "$device no tiene tamaño (¿lector de tarjetas vacío?)"

segment=32768        # 128 MB en bloques de 4 KB
segments=32
out="$(mktemp /tmp/miia-superficie.XXXXXX)"
log="$(mktemp /tmp/miia-superficie-log.XXXXXX)"
trap 'rm -f "$out" "$log"' EXIT

ranges=()
if [ "$mode" = completa ] || [ "$total" -le $(( segment * segments * 2 )) ]; then
    ranges+=("0 $(( total - 1 ))")
    what="todo el disco"
    read_blocks="$total"
else
    for ((i = 0; i < segments; i++)); do
        first=$(( i * (total - segment) / (segments - 1) ))
        ranges+=("$first $(( first + segment - 1 ))")
    done
    what="$segments tramos de 128 MB repartidos por el disco"
    read_blocks=$(( segment * segments ))
fi

miia_section "Prueba de superficie de $device (solo lectura)"
bytes=$(( total * 4096 ))
if [ "$bytes" -ge 1000000000 ]; then size="$(( bytes / 1000000000 )) GB"; else size="$(( bytes / 1000000 )) MB"; fi
echo "  Tamaño: $size. Se lee: $what ($(( read_blocks * 4096 / 1000000 )) MB)."
failed=""
for range in "${ranges[@]}"; do
    first="${range% *}" last="${range#* }"
    rc=0
    # -e 100: se corta a los 100 bloques ilegibles (un disco así ya está fallando).
    badblocks -b 4096 -c 256 -e 100 -v "$device" "$last" "$first" >>"$out" 2>>"$log" || rc=$?
    if [ "$rc" -ne 0 ]; then failed="$rc"; break; fi
    [ "$(grep -c '^[0-9]' "$out" || true)" -lt 100 ] || break
done
elapsed="$SECONDS"
bad="$(grep -c '^[0-9]' "$out" || true)"

echo "  Duración: $(( elapsed / 60 )) min $(( elapsed % 60 )) s$( [ "$elapsed" -gt 0 ] && printf ' (unos %s MB/s)' "$(( read_blocks * 4096 / 1000000 / elapsed ))")."
if [ -n "$failed" ]; then
    echo
    tail -n 3 "$log" | cut -c1-200
    miia_die 1 "badblocks no pudo leer $device (código $failed)"
fi
echo "  Bloques ilegibles: $bad"
echo
if [ "$bad" -eq 0 ]; then
    echo "Resultado: no se encontraron sectores ilegibles en lo que se leyó."
    [ "$mode" = completa ] || [ "${#ranges[@]}" -eq 1 ] || \
        echo "  (La rápida revisa una muestra. Para todo el disco, elegí completa: tarda horas.)"
else
    echo "Resultado: HAY SECTORES ILEGIBLES ($bad bloques de 4 KB; primeros: $(grep '^[0-9]' "$out" | head -n 5 | tr '\n' ' '))."
    [ "$bad" -lt 100 ] || echo "  La prueba se cortó a los 100 bloques ilegibles."
    echo "  El disco está fallando: copiá los datos cuanto antes (respaldo o copia forense) y mirá su estado SMART."
fi
exit 0
