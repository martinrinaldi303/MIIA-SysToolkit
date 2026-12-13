#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

rules="" target=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --rules) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --rules"; rules="$2"; shift 2 ;;
        --target) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --target"; target="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$rules" == /* ]] && [ -d "$rules" ] || miia_die 2 "las reglas deben estar en una carpeta existente"
[[ "$target" == /* ]] && [ -d "$target" ] || miia_die 2 "lo que se revisa debe ser una carpeta existente"
miia_require yara find

# Reglas: los .yar/.yara de la carpeta (sin subcarpetas). YARA lee "a:b.yar" como espacio de
# nombres "a" y archivo "b.yar": esos nombres se saltean.
files=()
while IFS= read -r -d '' f; do
    case "$f" in *:*) echo "[AVISO] salteo $f: el nombre tiene dos puntos"; continue ;; esac
    files+=("$f")
    [ "${#files[@]}" -lt 200 ] || break
done < <(find "$rules" -maxdepth 1 -type f \( -name '*.yar' -o -name '*.yara' \) -print0)
[ "${#files[@]}" -gt 0 ] || miia_die 2 "no hay archivos .yar ni .yara en $rules. La unidad no trae reglas: hay que bajarlas aparte y copiarlas al USB, y sin ellas MIIA no puede buscar virus."
echo "Reglas: ${#files[@]} archivo(s) de $rules"

# -r: subcarpetas; -N: sin seguir enlaces (podrían apuntar fuera de lo elegido); -w: sin
# advertencias de las reglas; -a 60: tope por archivo; --skip-larger: no lee archivos de más
# de 512 MB (volcados e imágenes, que tardarían horas).
miia_section "Coincidencias en $target"
errfile="$(mktemp)"
trap 'rm -f -- "$errfile"' EXIT
rc=0
out="$(yara -r -N -w -a 60 --skip-larger=536870912 "${files[@]}" "$target" 2>"$errfile")" || rc=$?
if [ "$rc" -ne 0 ] && [ -z "$out" ]; then
    head -n 5 "$errfile"
    miia_die 1 "YARA no pudo correr (código $rc): ¿las reglas tienen errores?"
fi
miia_best_effort
total="$(printf '%s' "$out" | grep -c .)"
printf '%s\n' "$out" | head -n 200
[ "$total" -le 200 ] || echo "… y $((total - 200)) coincidencias más"
unread="$(grep -c 'could not open\|can not open\|error scanning' "$errfile")"

miia_section "Resumen"
if [ "$total" -eq 0 ]; then
    echo "Ninguna regla coincidió."
else
    echo "[ATENCIÓN] $total coincidencia(s). Por regla:"
    printf '%s\n' "$out" | awk '{ n[$1]++ } END { for (r in n) printf "  %5d  %s\n", n[r], r }' | sort -rn | head -n 20
    echo "Una coincidencia es un indicio según esas reglas, no una prueba: revisá cada archivo."
fi
[ "$unread" -eq 0 ] || echo "[AVISO] $unread archivo(s) no se pudieron leer (permisos: la revisión corre sin root)."
exit 0
