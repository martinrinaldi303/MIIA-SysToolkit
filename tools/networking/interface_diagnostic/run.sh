#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require ip

# Cada comando produce JSON válido; se combinan en un único objeto.
links="$(ip -j -s link show)"
addrs="$(ip -j addr show)"
routes="$(ip -j route show 2>/dev/null || true)"
printf '{"links":%s,"addresses":%s,"routes":%s}\n' "${links:-[]}" "${addrs:-[]}" "${routes:-[]}"
