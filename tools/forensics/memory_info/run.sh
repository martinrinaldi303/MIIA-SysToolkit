#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
# Doble licencia: GPLv3 o Volatility Software License 1.0, a elección (LICENCIA.txt, ADR 0028).
if [ "${1:-}" = "--" ]; then shift; fi

dump="" symbols=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --dump) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --dump"; dump="$2"; shift 2 ;;
        --symbols) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --symbols"; symbols="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$dump" == /* ]] && [ -f "$dump" ] || miia_die 2 "el volcado debe ser un archivo existente"
[ -r "$dump" ] || miia_die 4 "no tengo permiso para leer $dump (la revisión corre sin root)"
if [ -n "$symbols" ]; then
    [[ "$symbols" == /* ]] && [ -d "$symbols" ] || miia_die 2 "los símbolos deben estar en una carpeta existente"
fi
miia_require vol timeout

# --offline: Volatility no sale a Internet a buscar símbolos (MIIA no depende de la red).
args=(-q --offline -r pretty)
[ -z "$symbols" ] || args+=(-s "$symbols")
vol_run() { timeout 1800 vol "${args[@]}" -f "$dump" "$@" 2>&1; }
miia_best_effort

miia_section "Núcleos de Linux o macOS en el volcado (banners)"
banners="$(vol_run banners.Banners)"
printf '%s\n' "$banners" | grep -E 'Linux version|Darwin Kernel' | head -n 10
linux="$(printf '%s\n' "$banners" | grep -c 'Linux version')"

miia_section "Windows (windows.info)"
info="$(vol_run windows.info.Info)"
if printf '%s\n' "$info" | grep -q 'NtBuildLab\|NTBuildLab\|Kernel Base'; then
    printf '%s\n' "$info" | grep -E 'Kernel Base|NtBuildLab|NTBuildLab|NtMajorVersion|NtMinorVersion|SystemTime|NtProductType|Is64Bit|KeNumberProcessors' | head -n 20
    miia_section "Procesos (windows.pslist)"
    vol_run windows.pslist.PsList | head -n 120
    windows=1
else
    windows=0
    echo "No se pudo: o no es un volcado de Windows, o faltan los símbolos de ese núcleo."
fi

miia_section "Resumen"
if [ "$windows" -eq 1 ]; then
    echo "Volcado de Windows reconocido."
elif [ "$linux" -gt 0 ]; then
    echo "Parece un volcado de Linux. Para listar procesos, Volatility necesita la tabla de símbolos de ese núcleo exacto (ISF, hecha con dwarf2json); con ella, pasá la carpeta en 'symbols'."
else
    echo "[AVISO] No se reconoció el sistema. Para Windows sin Internet hace falta el paquete de símbolos de Volatility (windows.zip) en una carpeta, indicada en 'symbols'."
fi
exit 0
