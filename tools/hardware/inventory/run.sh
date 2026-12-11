#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require lshw
miia_require_root
miia_best_effort

# -sanitize: sin números de serie ni direcciones MAC (el informe se puede compartir).
miia_section "Inventario de hardware (lshw)"
lshw -short -sanitize -quiet 2>/dev/null

miia_section "Memoria instalada por ranura"
lshw -short -sanitize -quiet -class memory 2>/dev/null | awk 'NR <= 2 || /DIMM|SODIMM|empty|vacío|vacia/'
exit 0
