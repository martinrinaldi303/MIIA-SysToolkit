#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require df
miia_require_root
miia_best_effort
# Chequeo general de solo lectura, con un resumen. Nada de esto escribe ni genera tráfico.
# Ojo: common.sh deja IFS en salto de línea y tabulador; los campos se separan con awk.

attention=0 unknown=0
ok() { printf '  [OK] %s\n' "$1"; }
bad() { printf '  [ATENCIÓN] %s\n' "$1"; attention=$((attention + 1)); }
unk() { printf '  [?] %s\n' "$1"; unknown=$((unknown + 1)); }

miia_section "Sistema"
threads="$(grep -c '^processor' /proc/cpuinfo 2>/dev/null)"
load="$(awk '{print $1}' /proc/loadavg 2>/dev/null)"
hours="$(awk '{print int($1 / 3600)}' /proc/uptime 2>/dev/null)"
if [ -n "$load" ] && [ -n "$threads" ] && awk -v l="$load" -v t="$threads" 'BEGIN {exit !(l > t)}'; then
    bad "carga alta: $load con $threads hilos (encendido hace ${hours:-?} h)"
else
    ok "carga ${load:-?} con ${threads:-?} hilos (encendido hace ${hours:-?} h)"
fi

miia_section "Memoria"
read_mem() { awk -v k="$1:" '$1 == k {print int($2 / 1024)}' /proc/meminfo; }
total="$(read_mem MemTotal)" avail="$(read_mem MemAvailable)"
swap_total="$(read_mem SwapTotal)" swap_free="$(read_mem SwapFree)"
if [ -n "$total" ] && [ -n "$avail" ] && [ "$total" -gt 0 ]; then
    pct=$((avail * 100 / total))
    line="$avail MB libres de $total MB ($pct %)"
    if [ "$pct" -lt 10 ]; then bad "poca memoria libre: $line"; else ok "$line"; fi
else
    unk "no se pudo leer /proc/meminfo"
fi
if [ -n "$swap_total" ] && [ "$swap_total" -gt 0 ] && [ $((swap_total - swap_free)) -gt $((swap_total / 2)) ]; then
    bad "se está usando mucho swap: $((swap_total - swap_free)) de $swap_total MB"
fi

miia_section "Temperaturas"
max=0 where=""
for f in /sys/class/hwmon/hwmon*/temp*_input /sys/class/thermal/thermal_zone*/temp; do
    v="$(cat "$f" 2>/dev/null)"
    [[ "$v" =~ ^[0-9]+$ ]] || continue
    [ "$v" -gt 0 ] && [ "$v" -lt 150000 ] || continue
    if [ "$v" -gt "$max" ]; then
        max="$v"
        where="$(cat "$(dirname "$f")/name" 2>/dev/null || cat "$(dirname "$f")/type" 2>/dev/null)"
    fi
done
if [ "$max" -eq 0 ]; then
    unk "no hay sensores de temperatura (normal en una máquina virtual)"
elif [ "$max" -ge 85000 ]; then
    bad "temperatura alta: $((max / 1000)) °C (${where:-sensor}). Revisá ventiladores y pasta térmica"
else
    ok "la más alta es $((max / 1000)) °C (${where:-sensor})"
fi

miia_section "Discos (SMART)"
disks=0
for d in /sys/block/*; do
    n="${d##*/}"
    [[ "$n" =~ ^(sd[a-z]{1,2}|vd[a-z]{1,2}|hd[a-z]|nvme[0-9]{1,2}n[0-9]{1,2}|mmcblk[0-9]{1,2})$ ]] || continue
    [ "$(cat "$d/size" 2>/dev/null)" != 0 ] || continue
    disks=$((disks + 1))
    model="$(cat "$d/device/model" 2>/dev/null | cut -c1-30)"
    label="/dev/$n${model:+ ($model)}"
    if ! command -v smartctl >/dev/null 2>&1; then
        unk "$label: smartctl no está en este sistema"
        continue
    fi
    smartctl -H -A -l error "/dev/$n" >/dev/null 2>&1
    rc=$?
    if (( rc & 8 )); then bad "$label: SMART dice que el disco ESTÁ FALLANDO. Copiá los datos ya"
    elif (( rc & 16 )); then bad "$label: hay atributos SMART por debajo del umbral de falla"
    elif (( rc & 64 )); then bad "$label: el disco registró errores (detalle: «salud del disco»)"
    elif (( rc & 32 )); then bad "$label: algún atributo SMART estuvo bajo el umbral en el pasado"
    elif (( rc & 7 )); then unk "$label: no informa SMART (adaptador USB, lector de tarjetas o máquina virtual)"
    else ok "$label: SMART bien"
    fi
done
[ "$disks" -gt 0 ] || unk "no se encontraron discos"

miia_section "Espacio"
full=0 checked=0
while IFS= read -r line; do
    src="$(awk '{print $1}' <<<"$line")" type="$(awk '{print $2}' <<<"$line")"
    use="$(awk '{print $6}' <<<"$line" | tr -d '%')" mp="$(awk '{print $7}' <<<"$line")"
    case "$src" in /dev/*) ;; *) continue ;; esac
    case "$type" in squashfs|iso9660|udf) continue ;; esac
    [[ "$use" =~ ^[0-9]+$ ]] || continue
    checked=$((checked + 1))
    if [ "$use" -ge 90 ]; then bad "$mp ($src) está al $use %"; full=$((full + 1)); fi
done < <(df -PT 2>/dev/null | tail -n +2)
if [ "$checked" -eq 0 ]; then
    unk "no hay discos montados para medir (montá uno para ver su espacio)"
elif [ "$full" -eq 0 ]; then
    ok "$checked sistemas de archivos montados, ninguno por encima del 90 %"
fi

miia_section "Servicios"
if command -v systemctl >/dev/null 2>&1; then
    failed="$(systemctl --failed --no-legend --plain 2>/dev/null | grep -c . )"
    if [ "${failed:-0}" -gt 0 ]; then bad "$failed servicios fallaron (detalle: «servicios con errores»)"
    else ok "ningún servicio fallado"; fi
else
    unk "sin systemd: no se revisan servicios"
fi

miia_section "Red"
up=()
for d in /sys/class/net/*; do
    n="${d##*/}"
    [ "$n" != lo ] || continue
    [ "$(cat "$d/operstate" 2>/dev/null)" = up ] && up+=("$n")
done
gw="$(awk 'NR > 1 && $2 == "00000000" && $8 == "00000000" {print $1; exit}' /proc/net/route 2>/dev/null)"
dns="$(grep -c '^nameserver' /etc/resolv.conf 2>/dev/null)"
if [ "${#up[@]}" -eq 0 ]; then
    bad "ninguna placa de red conectada"
elif [ -z "$gw" ]; then
    bad "conectada (${up[*]}) pero sin puerta de enlace: no hay salida a Internet"
elif [ "${dns:-0}" -eq 0 ]; then
    bad "conectada por $gw pero sin servidores DNS configurados"
else
    ok "conectada (${up[*]}), salida por $gw, $dns servidores DNS (no se probó la conexión)"
fi

batteries=(/sys/class/power_supply/BAT*)
if [ "${#batteries[@]}" -gt 0 ]; then
    miia_section "Batería"
    for b in "${batteries[@]}"; do
        cap="$(cat "$b/capacity" 2>/dev/null)"
        full_now="$(cat "$b/energy_full" 2>/dev/null || cat "$b/charge_full" 2>/dev/null)"
        design="$(cat "$b/energy_full_design" 2>/dev/null || cat "$b/charge_full_design" 2>/dev/null)"
        if [[ "$full_now" =~ ^[0-9]+$ ]] && [[ "$design" =~ ^[0-9]+$ ]] && [ "$design" -gt 0 ]; then
            health=$((full_now * 100 / design))
            if [ "$health" -lt 70 ]; then bad "${b##*/}: retiene el $health % de su capacidad original (carga ${cap:-?} %)"
            else ok "${b##*/}: $health % de su capacidad original (carga ${cap:-?} %)"; fi
        else
            unk "${b##*/}: carga ${cap:-?} %, sin datos de desgaste"
        fi
    done
fi

miia_section "Errores del sistema"
if command -v dmesg >/dev/null 2>&1; then
    errs="$(dmesg 2>/dev/null | grep -iE 'I/O error|Buffer I/O|ata[0-9.]+: (exception|failed command)|nvme.*(timeout|reset)|EXT4-fs error|critical medium error|Hardware Error|mce:' | tail -n 5)"
    if [ -n "$errs" ]; then
        bad "el núcleo registró errores de disco o de hardware (últimos):"
        printf '%s\n' "$errs" | cut -c1-200 | sed 's/^/      /'
    else
        ok "sin errores de disco ni de hardware en el registro del núcleo"
    fi
else
    unk "dmesg no está disponible"
fi

miia_section "Resumen"
if [ "$attention" -eq 0 ]; then
    extra=""
    [ "$unknown" -eq 0 ] || extra=" ($unknown puntos sin datos, marcados con ?)"
    echo "  Todo lo revisado está bien$extra."
else
    echo "  $attention puntos para mirar (marcados con ATENCIÓN)."
fi
echo "  Es una revisión rápida de solo lectura. Para ir más a fondo: «salud del disco», «prueba de superficie», «temperaturas», «servicios con errores», «no tengo internet»."
exit 0
