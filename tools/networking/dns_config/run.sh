#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"

miia_section "/etc/resolv.conf"
if [ -r /etc/resolv.conf ]; then
    if [ -L /etc/resolv.conf ]; then printf 'enlace a: %s\n' "$(readlink /etc/resolv.conf)"; fi
    grep -E '^(nameserver|search|domain|options)' /etc/resolv.conf || echo "sin servidores configurados"
else
    echo "no existe o no es legible"
fi

if command -v resolvectl >/dev/null 2>&1; then
    miia_section "systemd-resolved"
    resolvectl dns 2>/dev/null || echo "systemd-resolved no está activo"
    resolvectl domain 2>/dev/null || true
fi
