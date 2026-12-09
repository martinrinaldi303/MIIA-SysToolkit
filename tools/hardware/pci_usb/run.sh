#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require lspci

miia_section "PCI"
lspci -nn

miia_section "USB"
if ! command -v lsusb >/dev/null 2>&1; then
    echo "lsusb no está disponible"
elif ! out="$(lsusb 2>&1)" || [ -z "$out" ]; then
    # Sin controlador USB (por ejemplo, una VM) lsusb falla o no lista nada.
    echo "no se detectaron dispositivos USB"
else
    printf '%s\n' "$out"
fi
