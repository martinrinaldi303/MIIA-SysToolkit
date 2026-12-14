#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

mode="" host="" seconds="10"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        --host) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --host"; host="$2"; shift 2 ;;
        --seconds) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --seconds"; seconds="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$seconds" =~ ^[0-9]{1,2}$ ]] && [ "$seconds" -ge 5 ] && [ "$seconds" -le 60 ] || miia_die 2 "segundos inválidos (5 a 60)"
miia_require iperf3 timeout

summary() {  # las dos líneas finales de iperf3: lo que mandó uno y lo que recibió el otro
    awk '/sender$|receiver$/ { for (i = 1; i <= NF; i++) if ($i ~ /bits\/sec$/) { printf "  %-9s %s %s\n", $NF, $(i - 1), $i } }'
}

case "$mode" in
    servidor)
        miia_require ip
        miia_section "Esperando una prueba (hasta 5 minutos, una sola conexión)"
        echo "Desde la otra máquina: iperf3 -c <una de estas IP>, o MIIA con modo cliente."
        ip -4 -o addr show scope global 2>/dev/null | awk '{ split($4, a, "/"); print "  " $2 ": " a[1] }'
        echo "Si no llega nada, revisá el firewall de este equipo (puerto TCP 5201)."
        # El cliente hace dos pruebas (subida y bajada) y -1 atiende una sola: se espera dos
        # veces, con 5 minutos en total (VM Ubuntu 26.10, 2026-12-11: la bajada no conectaba).
        end=$(( $(date +%s) + 300 ))
        for n in 1 2; do
            left=$(( end - $(date +%s) ))
            [ "$left" -gt 0 ] || break
            rc=0
            out="$(timeout "$left" iperf3 -s -1 -p 5201 2>&1)" || rc=$?
            if [ "$rc" -eq 124 ]; then
                [ "$n" -eq 2 ] || miia_die 1 "pasaron 5 minutos sin ninguna conexión"
                break
            fi
            printf '%s\n' "$out" | summary
            [ "$rc" -eq 0 ] || miia_die 1 "iperf3 terminó con error (código $rc)"
        done
        ;;
    cliente)
        [[ "$host" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$ ]] || miia_die 2 "servidor inválido"
        for dir in subida bajada; do
            miia_section "Prueba de $dir ($seconds s)"
            flag=""
            [ "$dir" = bajada ] && flag="-R"
            rc=0
            out="$(timeout $((seconds + 30)) iperf3 -c "$host" -p 5201 -t "$seconds" -f m $flag 2>&1)" || rc=$?
            if [ "$rc" -ne 0 ]; then
                printf '%s\n' "$out" | tail -n 3
                case "$out" in
                    *"etwork is unreachable"*|*"o route to host"*)
                        miia_die 1 "este equipo no llega a $host: revisá el cable y que tenga una IP de esa red" ;;
                esac
                case "$out" in
                    *"onnection refused"*)
                        miia_die 1 "$host contesta, pero no tiene iperf3 esperando. Esta prueba necesita otro equipo con MIIA en modo servidor o «iperf3 -s»; un router común no sirve" ;;
                esac
                [ "$rc" -ne 124 ] || miia_die 1 "$host no contestó: ¿es la IP correcta y está esperando con iperf3 -s?"
                miia_die 1 "no se pudo hacer la prueba (código $rc): ¿el otro equipo está esperando con iperf3 -s?"
            fi
            printf '%s\n' "$out" | summary
            [ "$dir" = bajada ] || sleep 2   # el servidor vuelve a escuchar
        done
        echo "Por cable gigabit se esperan unos 900 Mbits/sec; por Wi-Fi, mucho menos y variable."
        ;;
    *) miia_die 2 "modo inválido (cliente o servidor)" ;;
esac
exit 0
