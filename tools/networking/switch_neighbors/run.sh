#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

iface="" seconds=65
while [ "$#" -gt 0 ]; do
    case "$1" in
        --interface) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --interface"; iface="$2"; shift 2 ;;
        --seconds) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --seconds"; seconds="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$seconds" =~ ^[0-9]{2,3}$ ]] && [ "$seconds" -ge 35 ] && [ "$seconds" -le 180 ] || miia_die 2 "--seconds fuera de rango (35-180)"
miia_require tcpdump timeout
miia_require_root

ifaces=()
if [ -n "$iface" ]; then
    miia_valid_iface "$iface" || miia_die 2 "interfaz inválida o inexistente"
    ifaces=("$iface")
else
    # Interfaces cableadas con enlace: sin loopback, Wi-Fi, puentes ni virtuales.
    for d in /sys/class/net/*; do
        n="${d##*/}"
        [ "$n" != lo ] || continue
        [ -e "$d/device" ] || continue
        [ ! -e "$d/wireless" ] && [ ! -e "$d/phy80211" ] || continue
        [ "$(cat "$d/carrier" 2>/dev/null)" = 1 ] || continue
        ifaces+=("$n")
    done
fi
[ "${#ifaces[@]}" -gt 0 ] || miia_die 5 "no hay interfaces cableadas con cable conectado"
miia_best_effort

tmp="$(mktemp -d)"
cleanup() { rm -f -- "$tmp"/*.txt; rmdir -- "$tmp" 2>/dev/null || true; }
trap cleanup EXIT

echo "Escuchando avisos LLDP y CDP del switch durante $seconds s en: ${ifaces[*]}"
echo "(LLDP se repite cada 30 s y CDP cada 60 s; si el switch no los envía, no aparece nada)"
for n in "${ifaces[@]}"; do
    # LLDP (ethertype 0x88cc) o CDP (multicast 01:00:0c:cc:cc:cc). Se detiene con el primero de cada interfaz.
    timeout "$seconds" tcpdump -i "$n" -nn -v -s 1600 -c 1 \
        'ether proto 0x88cc or (ether dst 01:00:0c:cc:cc:cc and ether[20:2] = 0x2000)' >"$tmp/$n.txt" 2>/dev/null &
done
wait || true

for n in "${ifaces[@]}"; do
    miia_section "$n"
    if [ -s "$tmp/$n.txt" ] && grep -q -E 'LLDP|CDP' "$tmp/$n.txt"; then
        grep -E -i 'LLDP|CDP|System Name|Device-ID|Port Description|Port-ID|Port ID|Subtype|VLAN|Native VLAN|Management Address|Address|Platform|System Description|Software Version|Duplex|Capabilities' "$tmp/$n.txt" | sed 's/^[[:space:]]*/  /' | head -n 60
    else
        echo "  sin avisos del switch (no gestionable, LLDP/CDP apagado o puerto con filtro)"
    fi
done
exit 0
