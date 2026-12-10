#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require ip
# El ip de BusyBox (Puppy) no tiene -j ni -s: sin JSON no hay diagnóstico (VM, 2026-12-10).
ip -j link show >/dev/null 2>&1 || miia_die 5 "el comando ip de este sistema es el de BusyBox (pasa en Puppy) y no da el detalle que necesita este diagnóstico; probá el chequeo general o «dns»"

# Cada comando produce JSON válido; se combinan en un único objeto.
links="$(ip -j -s link show)"
addrs="$(ip -j addr show)"
routes="$(ip -j route show 2>/dev/null || true)"
printf '{"links":%s,"addresses":%s,"routes":%s}\n' "${links:-[]}" "${addrs:-[]}" "${routes:-[]}"
