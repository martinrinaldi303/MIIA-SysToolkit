#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require lspci

miia_section "PCI"
lspci -nn

miia_section "USB"
if command -v lsusb >/dev/null 2>&1; then lsusb; else echo "lsusb no está disponible"; fi
