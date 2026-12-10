#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

root="" days=7
while [ "$#" -gt 0 ]; do
    case "$1" in
        --root) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --root"; root="$2"; shift 2 ;;
        --days) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --days"; days="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$root" == /* ]] && [ -d "$root" ] || miia_die 2 "--root debe ser una carpeta existente"
[[ "$days" =~ ^[0-9]{1,3}$ ]] && [ "$days" -ge 1 ] && [ "$days" -le 365 ] || miia_die 2 "--days fuera de rango"
miia_require_root
miia_best_effort

# NTFS montado con ntfs3/ntfs-3g distingue mayúsculas al buscar: se resuelve cada tramo a mano.
ci() {  # ci <base> <tramo>/<tramo>... → ruta real o vacío
    local cur="$1" part entry hit base
    local -a parts
    IFS=/ read -r -a parts <<<"$2"
    for part in "${parts[@]}"; do
        hit=""
        for entry in "$cur"/*; do
            base="${entry##*/}"
            if [ "${base,,}" = "${part,,}" ]; then hit="$entry"; break; fi
        done
        [ -n "$hit" ] || return 0
        cur="$hit"
    done
    printf '%s\n' "$cur"
}

win="$(ci "$root" Windows/System32/config)"
[ -n "$win" ] || miia_die 5 "$root no parece una partición de Windows (falta Windows/System32/config)"

miia_section "Montaje"
opts="$(findmnt -no OPTIONS -T "$root" 2>/dev/null || true)"
echo "  $root: $(findmnt -no SOURCE,FSTYPE -T "$root" 2>/dev/null || echo '?') ($opts)"
case ",$opts," in *,ro,*) echo "  montado en solo lectura: bien" ;; *) echo "  AVISO: montado con escritura. Para evidencia, montalo con -o ro." ;; esac
# hiberfil.sys existe en casi todo Windows 10/11 (inicio rápido): lo que indica que quedó
# hibernado es la firma del principio, HIBR, como mira ntfs-3g. Antes alcanzaba con que el
# archivo existiera, y pagefile.sys no dice nada (revisión del 2026-12-10).
hib="$(ci "$root" hiberfil.sys)"
if [ -n "$hib" ]; then
    sig="$(head -c 4 "$hib" 2>/dev/null | tr -cd 'A-Za-z' | tr 'a-z' 'A-Z')"
    if [ "$sig" = HIBR ]; then
        echo "  Windows quedó HIBERNADO (o se apagó con inicio rápido): no lo montes con escritura, se pierde la sesión guardada."
    else
        echo "  Windows no quedó hibernado (hiberfil.sys existe, pero sin una sesión guardada)."
    fi
fi

miia_section "Usuarios (carpeta, y fecha de NTUSER.DAT ≈ último uso)"
users="$(ci "$root" Users)"
if [ -n "$users" ]; then
    for u in "$users"/*; do
        [ -d "$u" ] || continue
        case "${u##*/}" in Default|"Default User"|Public|"All Users") continue ;; esac
        nt="$(ci "$u" NTUSER.DAT)"
        printf '  %-24s %s\n' "${u##*/}" "${nt:+NTUSER.DAT modificado $(date -r "$nt" '+%F %R')}"
    done
fi

miia_section "Programas que arrancan solos (carpetas Inicio)"
for p in "$(ci "$root" 'ProgramData/Microsoft/Windows/Start Menu/Programs/StartUp')" \
         $( [ -n "$users" ] && for u in "$users"/*; do ci "$u" 'AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup'; done ); do
    [ -n "$p" ] && [ -d "$p" ] || continue
    for e in "$p"/*; do echo "  ${e#"$root"}  ($(date -r "$e" +%F))"; done
done
echo "  (las claves Run del registro no se leen: hace falta un lector de registro)"

miia_section "Tareas programadas"
tasks="$(ci "$root" Windows/System32/Tasks)"
[ -z "$tasks" ] || find "$tasks" -type f -printf '%TY-%Tm-%Td  %P\n' 2>/dev/null | sort -r | head -n 80 | sed 's/^/  /'

miia_section "Programas ejecutados (Prefetch, más recientes primero)"
pf="$(ci "$root" Windows/Prefetch)"
if [ -n "$pf" ]; then
    find "$pf" -maxdepth 1 -type f -iname '*.pf' -printf '%TY-%Tm-%Td %TH:%TM  %f\n' 2>/dev/null | sort -r | head -n 80 | sed 's/^/  /'
else
    echo "  sin carpeta Prefetch (desactivado, o es un disco SSD con Prefetch apagado)"
fi

miia_section "Registros de eventos principales"
logs="$(ci "$root" Windows/System32/winevt/Logs)"
for n in System Security Application "Microsoft-Windows-PowerShell%4Operational" "Microsoft-Windows-TaskScheduler%4Operational"; do
    [ -n "$logs" ] || break
    f="$(ci "$logs" "$n.evtx")"
    [ -z "$f" ] || printf '  %-50s %10s bytes  modificado %s\n' "$n.evtx" "$(stat -c %s "$f")" "$(date -r "$f" '+%F %R')"
done
echo "  (para leerlos, copiá los .evtx y abrilos con el Visor de eventos o evtx_dump)"

miia_section "Archivos de usuario modificados en los últimos $days días (Escritorio, Descargas, Documentos)"
if [ -n "$users" ]; then
    for u in "$users"/*; do
        for d in Desktop Downloads Documents; do
            p="$(ci "$u" "$d")"; [ -n "$p" ] || continue
            find "$p" -type f -mtime "-$days" -printf '%TY-%Tm-%Td %TH:%TM  %s\t%p\n' 2>/dev/null
        done
    done | sort -r | head -n 300 | sed "s|$root||; s/^/  /"
fi
echo
echo "  MIIA solo leyó archivos. Las fechas de NTFS se pueden falsificar: es un triage, no un peritaje."
exit 0
