#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_best_effort

read_attr() { cat "$1/$2" 2>/dev/null || true; }

found=0
for b in /sys/class/power_supply/*; do
    [ "$(read_attr "$b" type)" = Battery ] || continue
    [ "$(read_attr "$b" scope)" != Device ] || continue  # mouse o teclado inalámbricos
    found=1
    miia_section "Batería ${b##*/}"
    printf '  %-22s %s\n' "fabricante/modelo:" "$(read_attr "$b" manufacturer) $(read_attr "$b" model_name)"
    printf '  %-22s %s\n' "tecnología:" "$(read_attr "$b" technology)"
    printf '  %-22s %s\n' "estado:" "$(read_attr "$b" status)"
    printf '  %-22s %s%%\n' "carga:" "$(read_attr "$b" capacity)"
    full="$(read_attr "$b" energy_full)"; design="$(read_attr "$b" energy_full_design)"
    [ -n "$full" ] || { full="$(read_attr "$b" charge_full)"; design="$(read_attr "$b" charge_full_design)"; }
    if [[ "$full" =~ ^[0-9]+$ ]] && [[ "$design" =~ ^[0-9]+$ ]] && [ "$design" -gt 0 ]; then
        health=$((full * 100 / design))
        printf '  %-22s %s%% de la capacidad original\n' "salud:" "$health"
        if [ "$health" -lt 60 ]; then echo "  → muy gastada: conviene reemplazarla"
        elif [ "$health" -lt 80 ]; then echo "  → desgaste notable: dura bastante menos que nueva"
        else echo "  → en buen estado"; fi
    else
        echo "  salud: el firmware no informa la capacidad original"
    fi
    cycles="$(read_attr "$b" cycle_count)"
    [ -z "$cycles" ] || [ "$cycles" = 0 ] || printf '  %-22s %s\n' "ciclos de carga:" "$cycles"
done
[ "$found" = 1 ] || echo "No hay batería (equipo de escritorio, VM o el firmware no la expone)."
for a in /sys/class/power_supply/*; do
    [ "$(read_attr "$a" type)" = Mains ] || continue
    printf '\n  cargador (%s): %s\n' "${a##*/}" "$([ "$(read_attr "$a" online)" = 1 ] && echo conectado || echo desconectado)"
done
exit 0
