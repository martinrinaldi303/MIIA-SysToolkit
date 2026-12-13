#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

iface="" mode="" address="" gateway=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --interface) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --interface"; iface="$2"; shift 2 ;;
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        --address) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --address"; address="$2"; shift 2 ;;
        --gateway) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --gateway"; gateway="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_iface "$iface" || miia_die 2 "interfaz inválida o inexistente"
[ "$iface" != lo ] || miia_die 2 "no se configura la interfaz loopback"
cidr='^(10\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01])|192\.168)\.[0-9]{1,3}\.[0-9]{1,3}/([89]|[12][0-9]|3[0-2])$'
case "$mode" in
    agregar|quitar)
        [[ "$address" =~ $cidr ]] || miia_die 2 "falta --address con una IP privada y su máscara, p. ej. 192.168.1.50/24"
        [ "${address#*/}" != 32 ] || [ "$mode" = quitar ] || miia_die 2 "indicá la máscara de la red, p. ej. /24"
        ;;
    dhcp) ;;
    *) miia_die 2 "modo inválido (agregar, quitar o dhcp)" ;;
esac
if [ -n "$gateway" ]; then
    gateway="${gateway%/32}"
    [[ "$gateway/32" =~ $cidr ]] || miia_die 2 "--gateway debe ser una sola IP privada"
fi
miia_require ip
miia_require_root

case "$mode" in
    agregar)
        ip link set dev "$iface" up
        ip addr add "$address" dev "$iface" || miia_die 1 "no se pudo agregar $address (¿ya estaba?)"
        echo "Agregada $address en $iface (se suma a las que ya tenía; no borra nada)."
        if [ -n "$gateway" ]; then
            ip route replace default via "$gateway" dev "$iface" || miia_die 1 "no se pudo poner la puerta de enlace $gateway"
            echo "Puerta de enlace por defecto: $gateway"
        fi
        ;;
    quitar)
        ip addr del "$address" dev "$iface" || miia_die 1 "no se pudo quitar $address de $iface"
        echo "Quitada $address de $iface."
        ;;
    dhcp)
        no_lease() {  # no_lease <mensaje>: si el enlace explica la falla, se dice
            local hint; hint="$(miia_link_hint "$iface")"
            miia_die 1 "$1. ${hint:-El cable tiene enlace, pero nadie contestó: revisá que el router dé direcciones (DHCP) y que ese puerto esté habilitado}."
        }
        if command -v nmcli >/dev/null 2>&1 && nmcli -t -f RUNNING general 2>/dev/null | grep -qx running; then
            nmcli device connect "$iface" || no_lease "NetworkManager no pudo conectar $iface"
        elif command -v dhcpcd >/dev/null 2>&1; then
            timeout 60 dhcpcd -4 -1 "$iface" || no_lease "dhcpcd no obtuvo dirección en $iface"
        elif command -v dhclient >/dev/null 2>&1; then
            timeout 60 dhclient -4 -1 "$iface" || no_lease "dhclient no obtuvo dirección en $iface"
        else
            miia_die 3 "no hay NetworkManager, dhcpcd ni dhclient"
        fi
        echo "Pedido DHCP hecho en $iface."
        ;;
esac
miia_section "Estado de $iface"
# El ip de BusyBox (Puppy) no tiene -br.
{ ip -4 -br addr show dev "$iface" 2>/dev/null || ip -4 addr show dev "$iface"; } | sed 's/^/  /'
ip -4 route show default | sed 's/^/  ruta: /'
echo
echo "  El cambio vale solo para esta sesión live: se pierde al reiniciar."
exit 0
