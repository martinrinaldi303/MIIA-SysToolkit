#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require uname

miia_section "Kernel"
uname -srm

miia_section "Distribución"
grep -E '^(PRETTY_NAME|ID|ID_LIKE|VERSION_ID)=' /etc/os-release 2>/dev/null || echo "sin /etc/os-release"

miia_section "Equipo (DMI)"
for f in sys_vendor product_name product_version board_vendor board_name bios_vendor bios_version bios_date; do
    v="$(cat "/sys/class/dmi/id/$f" 2>/dev/null || true)"
    printf '%s: %s\n' "$f" "${v:-n/d}"
done

miia_section "Firmware de arranque"
if [ -d /sys/firmware/efi ]; then echo "UEFI"; else echo "BIOS / legacy"; fi

miia_section "CPU"
if command -v lscpu >/dev/null 2>&1; then
    lscpu | grep -E '^(Architecture|Model name|Socket\(s\)|Core\(s\) per socket|Thread\(s\) per core|CPU\(s\)|Virtualization|Hypervisor vendor):' || true
else
    grep -m1 '^model name' /proc/cpuinfo || true
    printf 'CPU(s): %s\n' "$(grep -c '^processor' /proc/cpuinfo || true)"
fi

miia_section "Memoria"
if command -v free >/dev/null 2>&1; then free -h; else grep -E '^(MemTotal|MemAvailable|SwapTotal):' /proc/meminfo; fi
