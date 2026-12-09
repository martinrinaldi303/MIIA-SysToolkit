#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_best_effort

miia_section "Adaptadores de consola serie"
found=0
for dev in /dev/ttyUSB* /dev/ttyACM*; do
    found=1
    name="${dev##*/}"
    sys="$(readlink -f "/sys/class/tty/$name/device" 2>/dev/null || true)"
    driver="$(basename "$(readlink -f "$sys/driver" 2>/dev/null)" 2>/dev/null || echo '?')"
    usb="$sys"
    while [ -n "$usb" ] && [ "$usb" != / ] && [ ! -e "$usb/idVendor" ]; do usb="$(dirname "$usb")"; done
    if [ -e "$usb/idVendor" ]; then
        ident="$(cat "$usb/idVendor"):$(cat "$usb/idProduct") $(cat "$usb/manufacturer" 2>/dev/null || true) $(cat "$usb/product" 2>/dev/null || true)"
    else
        ident="?"
    fi
    echo "  $dev  driver=$driver  usb=$ident"
done
[ "$found" = 1 ] || echo "  no hay adaptadores USB-serie conectados (/dev/ttyUSB*, /dev/ttyACM*)"

miia_section "Permisos"
if [ "$(id -u)" -eq 0 ]; then
    echo "  corrés como root: podés abrir el puerto directamente"
elif id -nG | tr ' ' '\n' | grep -qx -E 'dialout|uucp'; then
    echo "  tu usuario está en el grupo del puerto serie (dialout/uucp)"
else
    echo "  tu usuario no está en dialout/uucp: abrí la consola con sudo"
fi

miia_section "Cómo abrir la consola"
echo "  Velocidad habitual: 9600 baudios, 8N1, sin control de flujo (Cisco, HP/Aruba, Mikrotik, Ubiquiti)."
echo "  Algunos equipos usan 115200 (Juniper SRX nuevos, Mikrotik CRS en algunos modelos, OpenWrt)."
port="/dev/ttyUSB0"
for dev in /dev/ttyUSB* /dev/ttyACM*; do port="$dev"; break; done
any=0
if command -v picocom >/dev/null 2>&1; then any=1; echo "  picocom -b 9600 $port        (salir: Ctrl+A y después Ctrl+X)"; fi
if command -v minicom >/dev/null 2>&1; then any=1; echo "  minicom -D $port -b 9600     (salir: Ctrl+A y después X)"; fi
if command -v screen >/dev/null 2>&1; then any=1; echo "  screen $port 9600            (salir: Ctrl+A y después K)"; fi
[ "$any" = 1 ] || echo "  no hay picocom, minicom ni screen en este sistema"
echo "  MIIA no escribe en la consola del switch: los comandos los escribís vos."
exit 0
