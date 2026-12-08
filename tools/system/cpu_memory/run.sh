#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require ps

miia_section "Carga (1, 5, 15 min)"
cat /proc/loadavg
if command -v nproc >/dev/null 2>&1; then printf 'CPUs disponibles: %s\n' "$(nproc)"; fi

miia_section "Memoria (MB)"
if command -v free >/dev/null 2>&1; then free -m; else grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo; fi

miia_section "Swap"
cat /proc/swaps

# `|| true`: head cierra el pipe antes de que ps termine (SIGPIPE) y pipefail lo daría por error.
miia_section "Procesos con más memoria"
ps -eo pid,user,comm,%cpu,%mem,rss --sort=-%mem 2>/dev/null | head -n 11 || ps | head -n 11 || true

miia_section "Procesos con más CPU"
ps -eo pid,user,comm,%cpu,%mem,rss --sort=-%cpu 2>/dev/null | head -n 11 || true
