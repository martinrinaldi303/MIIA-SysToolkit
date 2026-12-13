#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

target=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --target) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --target"; target="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$target" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$ ]] || miia_die 2 "destino inválido"
miia_require mtr mtr-packet
miia_require_root

# -r: informe al final; -w: nombres completos; -c 10: diez sondas por salto; -n: sin
# resolver cada salto (más rápido y sin depender del DNS para los intermedios).
miia_section "Ruta hacia $target (10 sondas por salto)"
out="$(mtr -r -w -n -c 10 -- "$target" 2>&1)" || {
    miia_has_route || miia_die 1 "este equipo no tiene salida a otras redes (no hay puerta de enlace): revisá primero el cable y la IP"
    miia_die 1 "mtr no pudo trazar la ruta: $(printf '%s' "$out" | tail -n 1)"
}
printf '%s\n' "$out"

miia_section "Interpretación"
printf '%s\n' "$out" | awk '
    $2 ~ /^\|--$/ || $1 ~ /^[0-9]+\.\|--$/ {
        loss = ($1 ~ /\|--$/) ? $3 : $4; host = ($1 ~ /\|--$/) ? $2 : $3
        gsub(/%/, "", loss); hops++; last_loss = loss + 0; last_host = host
        if (loss + 0 > 0 && host != "???") partial++
    }
    END {
        if (!hops) { print "No se pudo leer el informe de mtr."; exit }
        if (last_host == "???") print "[AVISO] el destino no respondió: puede estar caído, filtrar las sondas o no ser alcanzable."
        else if (last_loss >= 20) printf "[ATENCIÓN] se pierde el %d%% de los paquetes hasta el destino.\n", last_loss
        else if (last_loss > 0) printf "[AVISO] se pierde el %d%% de los paquetes hasta el destino.\n", last_loss
        else print "El destino responde sin pérdida."
        if (partial && last_loss == 0 && last_host != "???") print "Pérdida en saltos intermedios con el destino sin pérdida es normal: muchos routers no contestan todas las sondas."
    }'
exit 0
