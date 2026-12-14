#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require_root
miia_best_effort
# Diagnóstico de "no tengo Wi-Fi": solo lee. No enciende la placa ni toca rfkill.

notes=()
note() { notes+=("$1"); }

miia_section "Placas Wi-Fi que ve el sistema"
wifi=()
for d in /sys/class/net/*; do
    n="${d##*/}"
    if [ -d "$d/wireless" ] || [ -e "$d/phy80211" ]; then wifi+=("$n"); fi
done
for n in "${wifi[@]}"; do
    drv="$(basename "$(readlink -f "/sys/class/net/$n/device/driver" 2>/dev/null)" 2>/dev/null)"
    state="$(cat "/sys/class/net/$n/operstate" 2>/dev/null)"
    echo "  $n: driver ${drv:-?}, estado ${state:-?}"
done
[ "${#wifi[@]}" -gt 0 ] || echo "  ninguna"

miia_section "Placas inalámbricas PCI"
pci_wifi=0 no_driver=()
for d in /sys/bus/pci/devices/*; do
    class="$(cat "$d/class" 2>/dev/null)"
    case "$class" in 0x0280*) ;; *) continue ;; esac
    pci_wifi=$((pci_wifi + 1))
    ids="$(sed 's/^0x//' "$d/vendor" 2>/dev/null):$(sed 's/^0x//' "$d/device" 2>/dev/null)"
    if [ -e "$d/driver" ]; then
        echo "  ${d##*/} [$ids] con driver $(basename "$(readlink -f "$d/driver")")"
    else
        echo "  ${d##*/} [$ids] SIN DRIVER"
        no_driver+=("$ids")
    fi
done
[ "$pci_wifi" -gt 0 ] || echo "  ninguna (una placa USB no aparece acá: mirala en dispositivos PCI y USB)"

miia_section "Bloqueos (rfkill)"
blocked_hard="" blocked_soft="" any_rfkill=""
for r in /sys/class/rfkill/rfkill*; do
    [ "$(cat "$r/type" 2>/dev/null)" = wlan ] || continue
    any_rfkill=1
    soft="$(cat "$r/soft" 2>/dev/null)" hard="$(cat "$r/hard" 2>/dev/null)"
    echo "  $(cat "$r/name" 2>/dev/null): por software $([ "$soft" = 1 ] && echo BLOQUEADA || echo no), por tecla o interruptor $([ "$hard" = 1 ] && echo BLOQUEADA || echo no)"
    [ "$hard" != 1 ] || blocked_hard=1
    [ "$soft" != 1 ] || blocked_soft=1
done
[ -n "$any_rfkill" ] || echo "  sin datos de rfkill para Wi-Fi"

miia_section "Errores del driver Wi-Fi (registro del núcleo)"
missing_fw=""
if command -v dmesg >/dev/null 2>&1; then
    # Solo mensajes del núcleo de drivers Wi-Fi: systemd también escribe en dmesg (una línea
    # con /sys/firmware/efi/...SysFail salía como error, 2026-12-10, Arch), y la placa de
    # video, el Bluetooth y la placa de red por cable (r8169, rtl_nic/) también piden firmware.
    # El \b evita encontrar «b43» dentro de una dirección de memoria (2026-12-14, Kali).
    wifi_drv='iwlwifi|iwlmvm|iwldvm|ath[0-9]+k|ath1[0-2]k|rtw8[0-9]|rtw_|rtl8[0-9]{3}[a-z]{2}|rtl8xxxu|rtlwifi|r8188|brcmfmac|brcmsmac|b43|mt76|mt79[0-9]{2}|mt7601|rt2800|rt2x00|carl9170|mwifiex|ipw2[12]00|wilc|qtnfmac|wl12xx|wl18xx|wlan[0-9]|wlp[0-9]'
    fw="$(dmesg 2>/dev/null | grep -vE 'systemd\[[0-9]+\]| segfault at |Condition[A-Za-z]+=|rtl_nic/|^\[[ 0-9.]+\] r8169 ' | grep -E "\b($wifi_drv)" \
        | grep -iE '\b(failed|failure|error|not found|missing|unable|no suitable|timeout|timed out)\b' | tail -n 12)"
    if [ -n "$fw" ]; then
        printf '%s\n' "$fw" | cut -c1-200
        if [ "${#wifi[@]}" -gt 0 ]; then
            # iwlwifi y brcmfmac piden primero el firmware más nuevo y, si no está, cargan otro:
            # con la placa funcionando, esos "failed" son normales.
            echo "  (la placa aparece arriba: si son intentos de cargar firmware, el driver usó otra versión)"
        else
            missing_fw="$(printf '%s\n' "$fw" | sed -n 's/.*[Dd]irect firmware load for \([^ ]*\) failed.*/\1/p' | sort -u | head -n 4 | tr '\n' ' ')"
        fi
    else
        echo "  sin errores"
    fi
else
    echo "  dmesg no está disponible"
fi

miia_section "Gestor de red"
radio=""
if command -v nmcli >/dev/null 2>&1; then
    radio="$(nmcli radio wifi 2>/dev/null)"
    echo "  NetworkManager: Wi-Fi ${radio:-?}"
    nmcli -t -f DEVICE,TYPE,STATE device 2>/dev/null | awk -F: '$2 == "wifi" {print "  " $1 ": " $3}'
elif command -v iwctl >/dev/null 2>&1; then
    iwd="$(systemctl is-active iwd 2>/dev/null)"
    echo "  iwd: ${iwd:-?}"
    [ "$iwd" = active ] || note "El servicio de Wi-Fi (iwd) no está corriendo: se arranca con  systemctl start iwd"
else
    echo "  no hay NetworkManager ni iwd"
fi

# --- Conclusión, de lo más grave a lo más simple ---
if [ "${#wifi[@]}" -eq 0 ] && [ "$pci_wifi" -eq 0 ]; then
    note "No se detecta ninguna placa Wi-Fi. En una máquina virtual es normal. En una notebook puede ser una placa USB o una que este sistema no reconoce: mirá dispositivos PCI y USB."
fi
for ids in "${no_driver[@]}"; do
    note "La placa Wi-Fi [$ids] no tiene driver: este sistema no la soporta o le falta el firmware. Con el id [$ids] se puede buscar qué driver usa."
done
if [ -n "$missing_fw" ]; then
    note "Falta firmware: ${missing_fw% }. Este live no lo trae: probá con una ISO que incluya firmware no libre, o instalá el paquete de firmware de la placa."
fi
if [ -n "$blocked_hard" ]; then
    note "La placa está apagada por una tecla o un interruptor (modo avión, Fn + la tecla de la antena): encendela desde el equipo."
fi
if [ -n "$blocked_soft" ]; then
    note "La placa está bloqueada por software. Se desbloquea con:  rfkill unblock wifi  (MIIA no lo cambia sola)."
fi
if [ "$radio" = disabled ] || [ "$radio" = deshabilitado ]; then
    note "El Wi-Fi está apagado en NetworkManager. Se enciende con:  nmcli radio wifi on"
fi
if [ "${#notes[@]}" -eq 0 ] && [ "${#wifi[@]}" -gt 0 ]; then
    up=""
    for n in "${wifi[@]}"; do [ "$(cat "/sys/class/net/$n/operstate" 2>/dev/null)" != up ] || up="$n"; done
    if [ -n "$up" ]; then
        note "La placa $up está conectada a una red. Si igual no hay Internet, pedí «no tengo internet» para revisar IP, puerta de enlace y DNS."
    else
        note "La placa anda pero no está conectada a ninguna red: conectate desde el menú de red del escritorio (o con nmcli / iwctl) y, si falla, mirá la señal con «redes wifi»."
    fi
fi

miia_section "Diagnóstico"
for n in "${notes[@]}"; do echo "  - $n"; done
exit 0
