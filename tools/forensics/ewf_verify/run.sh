#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

image=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --image) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --image"; image="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$image" == /* ]] && [ -f "$image" ] || miia_die 2 "la imagen debe ser un archivo existente"
[[ "$image" =~ \.([Ee]01|[Ee]x01)$ ]] || miia_die 2 "no es la primera parte de una imagen EWF (.E01 o .Ex01)"
miia_require ewfinfo ewfverify

miia_section "Datos de la imagen"
rc=0
ewfinfo "$image" || rc=$?
[ "$rc" -eq 0 ] || miia_die 1 "ewfinfo no pudo leer la imagen (código $rc): ¿están todas las partes .E02, .E03… en la misma carpeta?"

miia_section "Verificación: se relee toda la imagen y se recalculan los hashes"
rc=0
ewfverify -q -d sha256 "$image" || rc=$?
if [ "$rc" -eq 0 ]; then
    echo "La imagen coincide con los hashes que tiene guardados."
else
    echo "[ATENCIÓN] la verificación falló (código $rc): la imagen está dañada, incompleta o fue modificada."
    exit 1
fi
exit 0
