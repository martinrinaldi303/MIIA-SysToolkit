#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
[[ "$device" =~ ^/dev/nvme[0-9]{1,2}n[0-9]{1,2}$ ]] \
    || miia_die 2 "no es un disco NVMe (p. ej. /dev/nvme0n1); para discos SATA está la revisión SMART"
miia_require nvme
miia_require_root
ctrl="${device%n*}"   # /dev/nvme0n1 -> /dev/nvme0
miia_best_effort

miia_section "Identificación"
nvme id-ctrl "$ctrl" 2>/dev/null | awk -F: '
    { k = $1; gsub(/[ \t]+$/, "", k) }
    k == "mn" { print "Modelo:     " substr($0, index($0, ":") + 2) }
    k == "sn" { print "Serie:      " substr($0, index($0, ":") + 2) }
    k == "fr" { print "Firmware:   " substr($0, index($0, ":") + 2) }'

miia_section "Registro de salud (SMART/Health)"
log="$(nvme smart-log "$device" 2>&1)" || miia_die 1 "nvme no pudo leer el registro de salud: $(printf '%s' "$log" | head -n 1)"
# nvme-cli 3.x avisa en inglés que el nombre del comando va a cambiar: no es un dato del disco.
log="$(printf '%s\n' "$log" | grep -v "^WARNING: .*deprecated")"
printf '%s\n' "$log"

miia_section "Interpretación"
# Las etiquetas cambian un poco entre versiones de nvme-cli (2.x de las distros, 3.x de la
# unidad): se busca por nombre sin mayúsculas y se toma el primer número del valor.
printf '%s\n' "$log" | awk -F: '
    BEGIN { cw = spare = thr = used = media = errlog = unsafe = hours = -1 }
    function num(v,   m) { gsub(/,/, "", v); if (match(v, /0x[0-9a-fA-F]+|[0-9]+/)) { m = substr(v, RSTART, RLENGTH); return (m ~ /^0x/) ? hex(m) : m + 0 } return -1 }
    function hex(s,   i, c, n) { n = 0; s = tolower(substr(s, 3)); for (i = 1; i <= length(s); i++) { c = index("0123456789abcdef", substr(s, i, 1)) - 1; n = n * 16 + c } return n }
    {
        k = tolower($1); gsub(/^[ \t]+|[ \t]+$/, "", k); v = substr($0, index($0, ":") + 1)
        if (k == "critical_warning") cw = num(v)
        else if (k == "available_spare") spare = num(v)
        else if (k == "available_spare_threshold") thr = num(v)
        else if (k == "percentage_used" || k == "percent_used") used = num(v)
        else if (k == "media_errors") media = num(v)
        else if (k == "num_err_log_entries") errlog = num(v)
        else if (k == "unsafe_shutdowns") unsafe = num(v)
        else if (k == "power_on_hours") hours = num(v)
    }
    END {
        n = 0
        if (cw > 0) { printf "[ATENCIÓN] el disco informa una advertencia crítica (critical_warning = %d): hacé un respaldo ya.\n", cw; n++ }
        if (spare >= 0 && thr > 0 && spare < thr) { printf "[ATENCIÓN] la reserva de celdas (%d%%) está por debajo del umbral (%d%%).\n", spare, thr; n++ }
        if (used >= 100) { printf "[ATENCIÓN] el fabricante da la vida útil por consumida (%d%%).\n", used; n++ }
        else if (used >= 80) { printf "[AVISO] la vida útil estimada está consumida en un %d%%.\n", used; n++ }
        if (media > 0) { printf "[ATENCIÓN] hubo %d errores de integridad de datos (media_errors).\n", media; n++ }
        if (errlog > 0) { printf "[AVISO] hay %d entradas en el registro de errores: muchos discos anotan ahí errores de comandos sin importancia.\n", errlog; n++ }
        if (used < 0 && cw < 0) { print "No se pudieron interpretar los valores: revisá el registro de arriba."; n++ }
        if (n == 0) print "Sin problemas en el registro de salud."
        if (hours >= 0) printf "Encendido: %d horas; apagados sin aviso: %d.\n", hours, (unsafe < 0 ? 0 : unsafe)
    }'
exit 0
