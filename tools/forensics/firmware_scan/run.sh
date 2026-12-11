#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

file=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --file) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --file"; file="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$file" == /* ]] && [ -f "$file" ] || miia_die 2 "debe ser un archivo existente"
[ -r "$file" ] || miia_die 4 "no tengo permiso para leer $file (la revisión corre sin root)"
miia_require binwalk timeout

# Solo busca firmas y mide entropía: nunca extrae (-e), que corre programas externos sobre
# datos ajenos y tuvo fallas de seguridad (CVE-2022-4510).
miia_section "Firmas encontradas"
rc=0
out="$(timeout 900 binwalk --signature "$file" 2>&1)" || rc=$?
[ "$rc" -eq 0 ] || miia_die 1 "binwalk falló (código $rc): $(printf '%s' "$out" | tail -n 1)"
miia_best_effort
printf '%s\n' "$out" | head -n 150
found="$(printf '%s\n' "$out" | grep -cE '^[0-9]+ +0x[0-9A-Fa-f]+ ')"

miia_section "Entropía (zonas comprimidas o cifradas)"
timeout 600 binwalk --entropy --nplot "$file" 2>/dev/null | grep -E '^[0-9]+ ' | head -n 40

miia_section "Resumen"
echo "Firmas: $found. Una firma es un patrón conocido (un sistema de archivos, un kernel, un comprimido) en esa posición; puede haber coincidencias casuales."
echo "Entropía cerca de 1 en zonas grandes suele ser datos comprimidos o cifrados."
exit 0
