#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require ping ip
miia_best_effort

probe() {  # probe <descripción> <ip>
    local out loss rtt
    out="$(ping -n -c 10 -i 0.3 -W 2 -- "$2" 2>&1 || true)"
    loss="$(printf '%s\n' "$out" | grep -o '[0-9.]*% packet loss' | head -n 1)"
    rtt="$(printf '%s\n' "$out" | grep -E '^(rtt|round-trip)' | sed 's/.*= //')"
    printf '  %-26s %-16s pérdida %-18s min/prom/max/desvío %s\n' "$1" "$2" "${loss:-?}" "${rtt:-sin respuesta}"
}

miia_section "Latencia y pérdida (10 paquetes por destino)"
gw="$(ip -4 route show default 2>/dev/null | awk '{for (i=1;i<NF;i++) if ($i=="via") {print $(i+1); exit}}')"
if [ -n "$gw" ]; then
    probe "router (puerta de enlace)" "$gw"
else
    echo "  sin ruta por defecto: no hay router al que medir"
fi

dns=()
for f in /run/systemd/resolve/resolv.conf /etc/resolv.conf; do
    [ -r "$f" ] || continue
    while read -r key value _; do
        [ "$key" = nameserver ] || continue
        [[ "$value" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || continue
        case "$value" in 127.*) continue ;; esac
        dns+=("$value")
    done <"$f"
    [ "${#dns[@]}" -eq 0 ] || break
done
if [ "${#dns[@]}" -gt 0 ]; then
    for d in "${dns[@]}"; do probe "servidor DNS" "$d"; done
else
    echo "  sin servidores DNS propios en resolv.conf (o solo el resolvedor local 127.x)"
fi
echo
echo "  Referencia: en una red cableada sana el router responde en menos de 2 ms y sin pérdida."
exit 0
