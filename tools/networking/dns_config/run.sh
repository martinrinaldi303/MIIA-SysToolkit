#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_best_effort

servers=""
miia_section "/etc/resolv.conf"
if [ -r /etc/resolv.conf ]; then
    if [ -L /etc/resolv.conf ]; then printf 'enlace a: %s\n' "$(readlink /etc/resolv.conf)"; fi
    grep -E '^(nameserver|search|domain|options)' /etc/resolv.conf || echo "sin servidores configurados"
    # 127.x es el intermediario local (systemd-resolved, dnsmasq): no dice a quién le pregunta.
    servers="$(awk '$1 == "nameserver" && $2 !~ /^127\./ && $2 != "::1" {print $2}' /etc/resolv.conf)"
else
    echo "no existe o no es legible"
fi

if command -v resolvectl >/dev/null 2>&1; then
    miia_section "systemd-resolved"
    if dns="$(resolvectl dns 2>/dev/null)"; then
        # Cada línea es "Global: 1.1.1.1" o "Link 2 (enp4s0): 192.168.1.1"; sin servidores, termina en ":".
        with="$(printf '%s\n' "$dns" | grep -E ': *[^ ]')"
        printf '%s\n' "${with:-ningún servidor configurado}"
        servers="$servers$with"
        domains="$(resolvectl domain 2>/dev/null | grep -E ': *[^ ]')"
        [ -z "$domains" ] || printf 'dominios de búsqueda:\n%s\n' "$domains"
    else
        echo "systemd-resolved no está activo"
    fi
fi

miia_section "Interpretación"
if [ -n "$servers" ]; then
    echo "Hay servidores DNS configurados."
elif miia_has_route; then
    echo "[AVISO] no se encontró ningún servidor DNS: los nombres (google.com) pueden no resolverse aunque haya red."
else
    echo "[AVISO] no hay servidores DNS ni puerta de enlace: la placa no recibió configuración de red (DHCP)."
fi
exit 0
