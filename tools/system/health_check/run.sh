#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require df
miia_require_root
miia_best_effort
# Chequeo general de solo lectura, con un resumen. Nada de esto escribe ni genera tráfico.
# Ojo: common.sh deja IFS en salto de línea y tabulador; los campos se separan con awk.
#
# [ATENCIÓN] es un problema casi seguro; [AVISO], algo para mirar que puede ser normal
# (un live sin red, un servicio que en un live no hace falta, errores viejos del disco);
# [?], que no hay datos. Revisado el 2026-12-10 para no marcar como problema lo que no lo es.

attention=0 warnings=0 unknown=0
ok() { printf '  [OK] %s\n' "$1"; }
bad() { printf '  [ATENCIÓN] %s\n' "$1"; attention=$((attention + 1)); }
warn() { printf '  [AVISO] %s\n' "$1"; warnings=$((warnings + 1)); }
unk() { printf '  [?] %s\n' "$1"; unknown=$((unknown + 1)); }
join() { local out="" x; for x in "$@"; do out="${out:+$out, }$x"; done; printf '%s' "$out"; }

miia_section "Sistema"
threads="$(grep -c '^processor' /proc/cpuinfo 2>/dev/null)"
load5="$(awk '{print $2}' /proc/loadavg 2>/dev/null)"
hours="$(awk '{print int($1 / 3600)}' /proc/uptime 2>/dev/null)"
minutes="$(awk '{print int($1 / 60)}' /proc/uptime 2>/dev/null)"
ai=""
pgrep -x llama-server >/dev/null 2>&1 && ai=" (la IA de MIIA está cargada y usa CPU)"
# Promedio de 5 minutos y el doble de los hilos: un pico breve no es un problema. En los
# primeros 15 minutos el promedio todavía incluye el arranque del live (Mint en VM, 2026-12-10).
if [ -n "$minutes" ] && [ "$minutes" -lt 15 ]; then
    ok "carga ${load5:-?} en 5 min con ${threads:-?} hilos: recién encendido (hace $minutes min), el arranque todavía pesa en el promedio"
elif [ -n "$load5" ] && [ -n "$threads" ] && awk -v l="$load5" -v t="$threads" 'BEGIN {exit !(l > 2 * t)}'; then
    warn "el equipo estuvo muy cargado: $load5 en promedio con $threads hilos$ai (detalle: «procesos que más consumen»)"
else
    ok "carga ${load5:-?} en 5 min con ${threads:-?} hilos (encendido hace ${hours:-?} h)"
fi

miia_section "Memoria"
read_mem() { awk -v k="$1:" '$1 == k {print int($2 / 1024)}' /proc/meminfo; }
total="$(read_mem MemTotal)" avail="$(read_mem MemAvailable)"
swap_total="$(read_mem SwapTotal)" swap_free="$(read_mem SwapFree)"
ai_mb="$(ps -C llama-server -o rss= 2>/dev/null | awk '{s += $1} END {if (s) print int(s / 1024)}')"
if [ -n "$total" ] && [ -n "$avail" ] && [ "$total" -gt 0 ]; then
    pct=$((avail * 100 / total))
    line="$avail MB libres de $total MB ($pct %)${ai_mb:+; la IA de MIIA usa $ai_mb MB}"
    if [ "$pct" -lt 10 ]; then warn "poca memoria libre: $line"; else ok "$line"; fi
else
    unk "no se pudo leer /proc/meminfo"
fi
if [ -n "$swap_total" ] && [ "$swap_total" -gt 0 ] && [ $((swap_total - swap_free)) -gt $((swap_total / 2)) ]; then
    warn "se está usando mucho espacio de intercambio: $((swap_total - swap_free)) de $swap_total MB"
fi

miia_section "Temperaturas"
# Cada sensor contra su propio límite (temp*_crit o temp*_max) si lo declara y es creíble;
# si no, 90 °C. Las zonas térmicas de ACPI suelen repetir lo mismo: solo si no hay hwmon.
hot=() max=0 where="" seen=0
sensor_name() { cat "$1/name" 2>/dev/null || cat "$1/type" 2>/dev/null || echo sensor; }
for f in /sys/class/hwmon/hwmon*/temp*_input; do
    v="$(cat "$f" 2>/dev/null)"
    [[ "$v" =~ ^[0-9]+$ ]] && [ "$v" -gt 0 ] && [ "$v" -lt 125000 ] || continue   # 127/128 °C = sin dato
    seen=1
    base="${f%_input}" limit=90000
    for l in "${base}_crit" "${base}_max"; do
        lv="$(cat "$l" 2>/dev/null)"
        if [[ "$lv" =~ ^[0-9]+$ ]] && [ "$lv" -ge 50000 ] && [ "$lv" -lt 125000 ]; then limit=$((lv - 5000)); break; fi
    done
    name="$(sensor_name "$(dirname "$f")")"
    [ "$v" -lt "$limit" ] || hot+=("$name $((v / 1000)) °C (límite $((limit / 1000 + 5)) °C)")
    if [ "$v" -gt "$max" ]; then max="$v"; where="$name"; fi
done
if [ "$seen" -eq 0 ]; then
    for z in /sys/class/thermal/thermal_zone*; do
        v="$(cat "$z/temp" 2>/dev/null)"
        [[ "$v" =~ ^[0-9]+$ ]] && [ "$v" -gt 0 ] && [ "$v" -lt 125000 ] || continue
        seen=1
        [ "$v" -lt 90000 ] || hot+=("$(sensor_name "$z") $((v / 1000)) °C")
        if [ "$v" -gt "$max" ]; then max="$v"; where="$(sensor_name "$z")"; fi
    done
fi
if [ "$seen" -eq 0 ]; then
    unk "no hay sensores de temperatura (normal en una máquina virtual)"
elif [ "${#hot[@]}" -gt 0 ]; then
    bad "temperatura alta: $(join "${hot[@]}"). Revisá ventiladores, polvo y pasta térmica"
else
    ok "la más alta es $((max / 1000)) °C ($where)"
fi

miia_section "Discos (SMART)"
smart_disk() {  # smart_disk <dispositivo> <etiqueta>
    local dev="$1" label="$2" out rc raw5 raw197 raw198 used media problems=() notes=()
    out="$(LC_ALL=C smartctl -H -A -l error "$dev" 2>/dev/null)"
    rc=$?
    # Bits del código de salida de smartctl(8): 1 y 2 no se pudo leer; 8 fallando; 16 un
    # atributo bajo el umbral ahora; 32 alguna vez; 64 errores en el registro; 128 autoprueba fallida.
    if (( rc & 3 )) || ! grep -qE 'self-assessment test result|SMART Health Status' <<<"$out"; then
        unk "$label: no informa SMART (adaptador USB, lector de tarjetas o máquina virtual)"
        return
    fi
    if (( rc & 8 )); then bad "$label: SMART dice que el disco ESTÁ FALLANDO. Copiá los datos ya"; return; fi
    (( rc & 16 )) && problems+=("hay atributos por debajo del umbral de falla")
    attr() { awk -v id="$1" '$1 == id {print $10; exit}' <<<"$out"; }
    raw5="$(attr 5)" raw197="$(attr 197)" raw198="$(attr 198)"
    used="$(awk -F: '/^Percentage Used:/ {gsub(/[ %]/, "", $2); print $2; exit}' <<<"$out")"
    media="$(awk -F: '/^Media and Data Integrity Errors:/ {gsub(/[ ,.]/, "", $2); print $2; exit}' <<<"$out")"
    [[ "$raw197" =~ ^[0-9]+$ ]] && [ "$raw197" -gt 0 ] && problems+=("$raw197 sectores pendientes (que no se pudieron leer)")
    [[ "$raw198" =~ ^[0-9]+$ ]] && [ "$raw198" -gt 0 ] && problems+=("$raw198 sectores incorregibles")
    [[ "$media" =~ ^[0-9]+$ ]] && [ "$media" -gt 0 ] && problems+=("$media errores de integridad de datos")
    [[ "$used" =~ ^[0-9]+$ ]] && [ "$used" -ge 90 ] && problems+=("desgaste del $used % (vida útil casi agotada)")
    (( rc & 128 )) && problems+=("falló una autoprueba SMART")
    if [[ "$raw5" =~ ^[0-9]+$ ]] && [ "$raw5" -gt 0 ]; then
        if [ "$raw5" -ge 100 ]; then problems+=("$raw5 sectores reasignados")
        else notes+=("$raw5 sectores reasignados: vigilá que no aumenten"); fi
    fi
    (( rc & 64 )) && notes+=("su registro guarda errores, que pueden ser viejos")
    (( rc & 32 )) && notes+=("algún valor estuvo alguna vez bajo el umbral (a veces es una temperatura alta pasada)")
    if [ "${#problems[@]}" -gt 0 ]; then
        bad "$label: $(join "${problems[@]}"). Copiá los datos y mirá «salud del disco»"
    elif [ "${#notes[@]}" -gt 0 ]; then
        warn "$label: SMART bien, pero $(join "${notes[@]}") (detalle: «salud del disco»)"
    else
        ok "$label: SMART bien"
    fi
}
disks=0
for d in /sys/block/*; do
    n="${d##*/}"
    [[ "$n" =~ ^(sd[a-z]{1,2}|vd[a-z]{1,2}|hd[a-z]|nvme[0-9]{1,2}n[0-9]{1,2}|mmcblk[0-9]{1,2})$ ]] || continue
    [ "$(cat "$d/size" 2>/dev/null)" != 0 ] || continue
    disks=$((disks + 1))
    model="$(cut -c1-30 "$d/device/model" 2>/dev/null | sed 's/ *$//')"
    label="/dev/$n${model:+ ($model)}"
    if ! command -v smartctl >/dev/null 2>&1; then
        unk "$label: smartctl no está en este sistema"
    elif [[ "$n" =~ ^mmcblk ]]; then
        unk "$label: las tarjetas SD y las memorias eMMC no informan SMART"
    else
        smart_disk "/dev/$n" "$label"
    fi
done
[ "$disks" -gt 0 ] || unk "no se encontraron discos"

miia_section "Espacio"
full=0 checked=0
while IFS= read -r line; do
    src="$(awk '{print $1}' <<<"$line")" type="$(awk '{print $2}' <<<"$line")"
    use="$(awk '{print $6}' <<<"$line" | tr -d '%')" mp="$(awk '{print $7}' <<<"$line")"
    # Los discos y también la raíz del live (overlay en RAM): si se llena, nada se puede instalar.
    case "$src" in /dev/*) ;; *) [ "$mp" = / ] || continue ;; esac
    case "$type" in squashfs|iso9660|udf|erofs) continue ;; esac
    [[ "$use" =~ ^[0-9]+$ ]] || continue
    checked=$((checked + 1))
    if [ "$use" -ge 90 ]; then
        if [ "$mp" = / ]; then warn "la raíz del sistema (/) está al $use %"; else warn "$mp ($src) está al $use %"; fi
        full=$((full + 1))
    fi
done < <(df -PT 2>/dev/null | tail -n +2)
if [ "$checked" -eq 0 ]; then
    unk "no hay discos montados para medir (montá uno para ver su espacio)"
elif [ "$full" -eq 0 ]; then
    ok "sistemas de archivos montados: $checked, ninguno por encima del 90 %"
fi

miia_section "Servicios"
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    # Fallan casi siempre en un live o en una VM sin que importe (VM, 2026-12-10): ubicación,
    # tareas diarias, el registro de errores de CPU (mcelog no anda en AMD ni en VM) y el
    # módulo de ZFS que el live no trae (Clonezilla).
    failed=() harmless=()
    while IFS= read -r unit; do
        case "$unit" in
            "") ;;
            geoclue.service|anacron.service|mcelog.service|zfs-load-module.service) harmless+=("${unit%.service}") ;;
            *) failed+=("$unit") ;;
        esac
    done < <(systemctl --failed --no-legend --plain 2>/dev/null | awk '{print $1}' | head -n 8)
    if [ "${#failed[@]}" -gt 0 ]; then
        warn "servicios que fallaron: $(join "${failed[@]}") (en un live algunos fallan sin que importe; detalle: «servicios con errores»)"
    elif [ "${#harmless[@]}" -gt 0 ]; then
        ok "solo fallaron servicios que en un live fallan casi siempre ($(join "${harmless[@]}")): no es un problema"
    else
        ok "ningún servicio fallado"
    fi
else
    unk "sin systemd: no se revisan servicios"
fi

miia_section "Red"
up=()
for d in /sys/class/net/*; do
    n="${d##*/}"
    [ "$n" != lo ] || continue
    [ -e "$d/device" ] || continue   # solo placas reales, no puentes ni interfaces virtuales
    [ "$(cat "$d/operstate" 2>/dev/null)" = up ] && up+=("$n")
done
gw="$(awk 'NR > 1 && $2 == "00000000" && $8 == "00000000" {print $1; exit}' /proc/net/route 2>/dev/null)"
[ -n "$gw" ] || gw="$(awk '$1 == "00000000000000000000000000000000" && $2 == "00" && $5 != "00000000000000000000000000000000" {print $10 " (IPv6)"; exit}' /proc/net/ipv6_route 2>/dev/null)"
dns="$(grep -c '^nameserver' /etc/resolv.conf 2>/dev/null)"
if [ "${#up[@]}" -eq 0 ]; then
    warn "ninguna placa de red conectada (si necesitás red, pedí «no tengo internet»)"
elif [ -z "$gw" ]; then
    warn "conectada ($(join "${up[@]}")) pero sin puerta de enlace: no hay salida a Internet"
elif [ "${dns:-0}" -eq 0 ]; then
    warn "conectada por $gw pero sin servidores DNS configurados"
else
    ok "conectada ($(join "${up[@]}")), salida por $gw, $dns servidores DNS (no se probó la conexión)"
fi

# Igual que la herramienta de batería: por tipo (no todas se llaman BAT*), sin las de un mouse
# o teclado inalámbrico, y con los mismos umbrales (menos de 60 %, muy gastada; de 80 %, gastada).
batteries=()
for b in /sys/class/power_supply/*; do
    [ "$(cat "$b/type" 2>/dev/null)" = Battery ] || continue
    [ "$(cat "$b/scope" 2>/dev/null)" != Device ] || continue
    batteries+=("$b")
done
if [ "${#batteries[@]}" -gt 0 ]; then
    miia_section "Batería"
    for b in "${batteries[@]}"; do
        cap="$(cat "$b/capacity" 2>/dev/null)"
        # Energía con energía o carga con carga: mezclarlas da un porcentaje sin sentido.
        now="$(cat "$b/energy_full" 2>/dev/null)" design="$(cat "$b/energy_full_design" 2>/dev/null)"
        if ! [[ "$now" =~ ^[0-9]+$ && "$design" =~ ^[0-9]+$ ]]; then
            now="$(cat "$b/charge_full" 2>/dev/null)" design="$(cat "$b/charge_full_design" 2>/dev/null)"
        fi
        if [[ "$now" =~ ^[0-9]+$ && "$design" =~ ^[0-9]+$ ]] && [ "$design" -gt 0 ] && [ "$now" -gt 0 ]; then
            health=$((now * 100 / design))
            [ "$health" -le 100 ] || health=100
            line="${b##*/}: retiene el $health % de su capacidad original (carga ${cap:-?} %)"
            if [ "$health" -lt 60 ]; then bad "$line. Está muy gastada: conviene reemplazarla"
            elif [ "$health" -lt 80 ]; then warn "$line. Dura bastante menos que nueva"
            else ok "$line"; fi
        else
            unk "${b##*/}: carga ${cap:-?} %, sin datos de desgaste"
        fi
    done
fi

miia_section "Errores del sistema"
if command -v dmesg >/dev/null 2>&1; then
    # Se ignoran la lectora (sr), la disquetera (fd) y los loop, que en VM y con Ventoy dan
    # errores sin importancia, y los errores de hardware corregidos (PCIe AER, APEI).
    errs="$(dmesg 2>/dev/null \
        | grep -E 'I/O error|Buffer I/O|ata[0-9.]+: (exception|failed command)|nvme[0-9]+.*(I/O [0-9]+ .*timeout|controller is down|resetting controller)|EXT4-fs error|XFS .*(corruption|metadata I/O error)|BTRFS (error|critical)|critical medium error|Hardware Error|Machine check events logged' \
        | grep -vE '(dev|device) (sr|fd|loop)[0-9]+|\b(sr|fd|loop)[0-9]+:|\[(sr|fd)[0-9]+\]' \
        | grep -viE 'corrected error|severity=corrected|event severity: corrected' | tail -n 5)"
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
if [ "$attention" -eq 0 ] && [ "$warnings" -eq 0 ]; then
    extra=""
    [ "$unknown" -eq 0 ] || extra=" ($unknown puntos sin datos, marcados con ?)"
    echo "  Todo lo revisado está bien$extra."
else
    [ "$attention" -eq 0 ] || echo "  $attention problemas (marcados con ATENCIÓN)."
    [ "$warnings" -eq 0 ] || echo "  $warnings cosas para mirar que pueden ser normales (marcadas con AVISO)."
fi
echo "  Es una revisión rápida de solo lectura. Para ir más a fondo: «salud del disco», «prueba de superficie», «temperaturas», «servicios con errores», «no tengo internet»."
exit 0
