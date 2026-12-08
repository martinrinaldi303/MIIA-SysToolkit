#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require df

excl=(-x tmpfs -x devtmpfs -x squashfs -x overlay -x efivarfs)

miia_section "Espacio"
df -hT "${excl[@]}" 2>/dev/null || df -h

miia_section "Inodos"
df -i "${excl[@]}" 2>/dev/null || echo "df -i no está disponible"
