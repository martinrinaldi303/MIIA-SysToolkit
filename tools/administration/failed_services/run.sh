#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
command -v systemctl >/dev/null 2>&1 || miia_die 5 "este sistema no usa systemd"

miia_section "Servicios fallidos"
out="$(systemctl --failed --no-pager --plain --no-legend 2>&1 || true)"
if [ -n "$out" ]; then printf '%s\n' "$out"; else echo "ninguno"; fi

if command -v journalctl >/dev/null 2>&1; then
    miia_section "Errores del journal en este arranque (últimos 50)"
    # -a: muestra también los mensajes con caracteres raros, que si no salen como "[33B blob data]"
    # (2026-12-13). MIIA los sanea antes de mostrarlos. Una línea por mensaje: los de varias líneas (volcados de memoria) tapaban el resto (VM, 2026-12-10).
    journalctl -a -b -p err -n 50 --no-pager -o short-iso 2>&1 \
        | awk '/^[[:space:]]/ { skipped++; next } { print } END { if (skipped) print "  (" skipped " líneas de detalle omitidas, por ejemplo volcados de memoria)" }' \
        || echo "sin permiso para leer el journal"
fi
