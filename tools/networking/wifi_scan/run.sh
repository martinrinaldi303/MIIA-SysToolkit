#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
miia_no_args "$@"
miia_require iw
miia_require_root
miia_best_effort

mapfile -t wl < <(iw dev 2>/dev/null | awk '$1=="Interface"{print $2}')
[ "${#wl[@]}" -gt 0 ] || miia_die 5 "no hay placas Wi-Fi (iw dev no muestra interfaces)"

for n in "${wl[@]}"; do
    miia_valid_iface "$n" || continue
    miia_section "Redes visibles desde $n"
    if ! out="$(iw dev "$n" scan 2>&1)"; then
        printf '  no se pudo escanear: %s\n' "$(printf '%s' "$out" | head -n 1)"
        echo "  (si la interfaz está apagada o bloqueada, revisá rfkill; MIIA no la enciende)"
        continue
    fi
    printf '%s\n' "$out" | awk '
        function flush() { if (bss != "") printf "  %-32s %8s dBm  canal %-4s %-6s MHz  %s\n", (ssid == "" ? "(oculta)" : ssid), sig, ch, freq, sec; }
        /^BSS / { flush(); bss=$2; ssid=""; sig="?"; ch="?"; freq="?"; sec="abierta"; next }
        /^\tSSID:/ { sub(/^\tSSID: ?/, ""); ssid=$0; next }
        /^\tsignal:/ { sig=$2; next }
        /^\tfreq:/ { freq=$2; next }
        /DS Parameter set: channel/ { ch=$NF; next }
        /primary channel:/ { if (ch=="?") ch=$NF; next }
        /^\tRSN:/ { sec="WPA2/3"; next }
        /^\tWPA:/ { if (sec=="abierta") sec="WPA"; next }
        END { flush() }
    ' | head -n 80
done
echo
echo "  Señal: -50 dBm excelente, -67 dBm buena para voz/video, -80 dBm o menos, mala."
exit 0
