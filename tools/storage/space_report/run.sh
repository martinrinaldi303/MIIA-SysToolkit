#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

root=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --root) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --root"; root="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$root" == /* ]] && [ -d "$root" ] || miia_die 2 "--root debe ser una carpeta existente"
miia_require du find df
miia_require_root
miia_best_effort

human() { numfmt --to=iec --suffix=B "$1" 2>/dev/null || echo "$1 B"; }

miia_section "Espacio en $root"
df -h --output=source,fstype,size,used,avail,pcent -- "$root" | sed 's/^/  /'

miia_section "Carpetas más grandes (hasta 2 niveles)"
du -x -B1 -d 2 -- "$root" 2>/dev/null | sort -n | tail -n 25 | sort -rn | while IFS=$'\t' read -r size path; do
    printf '  %10s  %s\n' "$(human "$size")" "${path#"$root"}"
done

miia_section "Archivos de más de 100 MB"
find "$root" -xdev -type f -size +100M -printf '%s\t%p\n' 2>/dev/null | sort -rn | head -n 25 | while IFS=$'\t' read -r size path; do
    printf '  %10s  %s\n' "$(human "$size")" "${path#"$root"}"
done

miia_section "Lugares que se suelen poder limpiar"
for rel in Windows/Temp Windows/SoftwareDistribution/Download '$Recycle.Bin' hiberfil.sys pagefile.sys \
           var/cache/apt/archives var/cache/pacman/pkg var/log/journal var/tmp tmp; do
    p="$root/$rel"
    [ -e "$p" ] || continue
    printf '  %10s  /%s\n' "$(human "$(du -x -s -B1 -- "$p" 2>/dev/null | cut -f1)")" "$rel"
done
for p in "$root"/Users/*/AppData/Local/Temp "$root"/home/*/.cache "$root"/home/*/.local/share/Trash; do
    [ -d "$p" ] || continue
    printf '  %10s  %s\n' "$(human "$(du -x -s -B1 -- "$p" 2>/dev/null | cut -f1)")" "${p#"$root"}"
done
echo
echo "  MIIA no borra nada. Para liberar espacio: Liberador de espacio en Windows, apt clean o"
echo "  paccache en Linux, o borrá a mano lo que el usuario confirme que no necesita."
exit 0
