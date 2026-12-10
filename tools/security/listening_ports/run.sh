#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"

miia_section "Puertos en escucha"
# Puppy no trae ss (iproute2): se usa el netstat de BusyBox (VM, 2026-12-10).
if command -v ss >/dev/null 2>&1; then
    ss -tuln
elif command -v netstat >/dev/null 2>&1; then
    netstat -tuln
else
    miia_die 3 "falta la dependencia: ss (o netstat)"
fi
