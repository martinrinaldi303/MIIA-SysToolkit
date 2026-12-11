#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

iface=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --interface) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --interface"; iface="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_iface "$iface" || miia_die 2 "interfaz inválida o inexistente"
miia_require ethtool
miia_require_root
miia_best_effort

miia_section "Enlace de $iface"
settings="$(ethtool "$iface" 2>/dev/null)"
printf '%s\n' "$settings" | grep -E '^\s*(Speed|Duplex|Auto-negotiation|Port|Link detected):'

miia_section "Controlador"
ethtool -i "$iface" 2>/dev/null | grep -E '^(driver|version|firmware-version|bus-info):'

miia_section "Contadores de error distintos de cero"
errors="$(ethtool -S "$iface" 2>/dev/null | awk -F: 'tolower($1) ~ /err|crc|drop|collision|miss|fifo|align|symbol/ && $2 + 0 > 0 { gsub(/^[ \t]+/, "", $1); print "  " $1 ":" $2 }')"
printf '%s\n' "${errors:-  ninguno}"

miia_section "Interpretación"
printf '%s\n' "$settings" | awk -v errors="${errors:+1}" '
    /Link detected:/ { link = $3 }
    /Speed:/ { speed = $2; sub(/Mb\/s/, "", speed) }
    /Duplex:/ { duplex = $2 }
    /Supported link modes:/ { modes = 1 }
    modes && /1000base|2500base|10000base/ { giga = 1 }
    /Supported pause|Supports auto|Advertised link/ { modes = 0 }
    END {
        n = 0
        if (link == "no") { print "[ATENCIÓN] sin enlace: revisá el cable, el puerto del switch o el router."; n++ }
        else if (link == "yes") {
            if (speed ~ /^[0-9]+$/ && speed + 0 < 1000 && giga) { printf "[AVISO] la placa admite 1 Gb/s pero negoció %s Mb/s: cable dañado o de 4 hilos, o puerto viejo.\n", speed; n++ }
            if (duplex == "Half") { print "[AVISO] negoció half duplex: suele ser un problema de autonegociación o de cable."; n++ }
        }
        if (errors) { print "[AVISO] hay contadores de error: si siguen subiendo, sospechá del cable o del puerto."; n++ }
        if (link == "") { print "ethtool no informa el enlace (las placas Wi-Fi casi no lo hacen): para Wi-Fi está el diagnóstico Wi-Fi."; n++ }
        if (n == 0) printf "Enlace bien: %s Mb/s, %s duplex.\n", speed, duplex
    }'
exit 0
