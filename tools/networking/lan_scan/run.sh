#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

network="" mode="descubrir"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --network) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --network"; network="$2"; shift 2 ;;
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
# Defensa en profundidad: el núcleo ya validó RFC1918 y prefijo >= /22.
[[ "$network" =~ ^(10\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01])|192\.168)\.[0-9]{1,3}\.[0-9]{1,3}/(2[2-9]|3[0-2])$ ]] || miia_die 2 "red inválida"
case "$mode" in descubrir|puertos) ;; *) miia_die 2 "modo inválido" ;; esac
miia_require nmap
miia_require_root

if [ "$mode" = descubrir ]; then
    miia_section "Equipos que responden en $network"
    nmap -sn -n --max-retries 1 --host-timeout 15s -- "$network"
else
    miia_section "Equipos y los 100 puertos TCP más comunes en $network"
    nmap -sS -n -T3 --top-ports 100 --open --max-retries 1 --host-timeout 60s -- "$network"
fi
exit 0
