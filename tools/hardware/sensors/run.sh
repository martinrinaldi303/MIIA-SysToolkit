#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
found=0

if command -v sensors >/dev/null 2>&1; then
    miia_section "lm-sensors"
    if sensors; then found=1; fi
fi

miia_section "Zonas térmicas (/sys/class/thermal)"
for z in /sys/class/thermal/thermal_zone*; do
    [ -r "$z/temp" ] || continue
    t="$(cat "$z/temp" 2>/dev/null || true)"
    [[ "$t" =~ ^-?[0-9]+$ ]] || continue
    printf '%s: %s °C\n' "$(cat "$z/type" 2>/dev/null || echo "$z")" "$((t / 1000))"
    found=1
done

miia_section "hwmon (/sys/class/hwmon)"
for h in /sys/class/hwmon/hwmon*; do
    name="$(cat "$h/name" 2>/dev/null || echo "?")"
    for input in "$h"/temp*_input; do
        t="$(cat "$input" 2>/dev/null || true)"
        [[ "$t" =~ ^-?[0-9]+$ ]] || continue
        label="$(cat "${input%_input}_label" 2>/dev/null || basename "${input%_input}")"
        printf '%s / %s: %s °C\n' "$name" "$label" "$((t / 1000))"
        found=1
    done
done

[ "$found" -eq 1 ] || miia_die 5 "no se encontraron sensores de temperatura en este equipo"
