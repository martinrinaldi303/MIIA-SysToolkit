#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi
# Desmonta una partición. Nunca la unidad de MIIA, nunca forzado (sin umount -l ni -f).

mp=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --mountpoint) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mountpoint"; mp="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
case "$mp" in
    /mnt|/mnt/*|/media/*|/run/media/*) ;;
    *) miia_die 2 "solo se desmonta lo que está en /mnt, /media o /run/media" ;;
esac
miia_require umount findmnt
miia_require_root

findmnt -rn -M "$mp" >/dev/null 2>&1 || miia_die 2 "$mp no es un punto de montaje"
[ ! -e "$mp/MIIA/miia.sh" ] || miia_die 5 "$mp es la unidad de MIIA: no se desmonta mientras MIIA está abierta"
inner="$(findmnt -rn -R -o TARGET -M "$mp" 2>/dev/null | tail -n +2 | head -n 1 || true)"
[ -z "$inner" ] || miia_die 5 "dentro de $mp hay otra partición montada ($inner): desmontala primero"
src="$(findmnt -rn -M "$mp" -o SOURCE 2>/dev/null | head -n 1 || true)"

sync
if ! err="$(umount -- "$mp" 2>&1)"; then
    echo "No se pudo desmontar $mp:"
    printf '%s\n' "$err" | head -n 3 | cut -c1-200
    echo "Si dice que está en uso (busy), hay algo abierto adentro: una terminal parada en esa carpeta o un explorador de archivos. Cerralo y probá de nuevo."
    miia_die 1 "no se pudo desmontar $mp"
fi
case "$mp" in /mnt/miia/*) rmdir -- "$mp" 2>/dev/null || true ;; esac
echo "Desmontada $mp${src:+ ($src)}. Ya se puede revisar con la revisión del sistema de archivos o desenchufar el disco."
exit 0
