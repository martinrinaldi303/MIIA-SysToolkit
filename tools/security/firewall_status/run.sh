#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require_root
found=0

if command -v nft >/dev/null 2>&1; then
    found=1; miia_section "nftables (nft list ruleset)"
    out="$(nft list ruleset 2>&1 || true)"
    if [ -n "$out" ]; then printf '%s\n' "$out"; else echo "sin reglas cargadas"; fi
fi
if command -v iptables >/dev/null 2>&1; then
    found=1; miia_section "iptables (iptables -S)"
    iptables -S 2>&1 || true
fi
if command -v ufw >/dev/null 2>&1; then
    found=1; miia_section "ufw"
    ufw status verbose 2>&1 || true
fi
if command -v firewall-cmd >/dev/null 2>&1; then
    found=1; miia_section "firewalld"
    firewall-cmd --state 2>&1 && firewall-cmd --list-all 2>&1 || true
fi

[ "$found" -eq 1 ] || miia_die 3 "no hay ninguna herramienta de firewall instalada"
