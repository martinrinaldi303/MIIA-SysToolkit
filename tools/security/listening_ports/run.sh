#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require ss

miia_section "Puertos en escucha"
ss -tuln
