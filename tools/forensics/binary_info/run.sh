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
miia_require rizin timeout
miia_best_effort

# Solo lectura de estructuras (comandos i de Rizin): no analiza código ni lo ejecuta.
# -N: sin configuración ni scripts del usuario; -q: sale después de los comandos.
rz() {
    timeout 120 rizin -N -q -e scr.color=0 -e scr.utf8=false -c "$1" "$file" 2>/dev/null
}

miia_section "Información general"
info="$(rz iI)"
[ -n "$info" ] || miia_die 1 "Rizin no reconoce el formato de $file"
printf '%s\n' "$info"

miia_section "Protecciones"
printf '%s\n' "$info" | awk '
    { v[$1] = $2 }
    END {
        if (v["bintype"] != "elf" && v["bintype"] != "pe") { print "Solo se interpretan ELF (Linux) y PE (Windows)."; exit }
        print "  NX (pila no ejecutable): " (v["nx"] == "true" ? "sí" : "no")
        print "  Canario de pila:         " (v["canary"] == "true" ? "sí" : "no")
        print "  PIE / ASLR:              " (v["pie"] == "true" || v["pic"] == "true" ? "sí" : "no")
        print "  Sin símbolos (stripped): " (v["stripped"] == "true" ? "sí" : "no")
        if (v["bintype"] == "elf" && v["relro"] != "") print "  RELRO:                   " v["relro"]
        if (v["static"] == "true") print "  Enlazado estático: no usa bibliotecas del sistema."
    }'

miia_section "Punto de entrada"
rz ie | head -n 10
miia_section "Bibliotecas que usa"
rz il | head -n 60
miia_section "Secciones"
rz iS | head -n 60
miia_section "Funciones importadas (hasta 80)"
rz ii | head -n 82
exit 0
