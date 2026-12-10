#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device="" dest="" area="todo"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --destination) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --destination"; dest="$2"; shift 2 ;;
        --area) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --area"; area="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
[[ "$dest" == /* ]] && [ -d "$dest" ] || miia_die 2 "el destino debe ser una carpeta existente"
case "$area" in todo) space=wholespace ;; libre) space=freespace ;; *) miia_die 2 "área inválida" ;; esac
miia_require photorec findmnt
miia_require_root
miia_require_other_disk "$device" "$dest"

stamp="$(date +%Y%m%d-%H%M%S)"
out="$dest/recuperado-$stamp"
mkdir -- "$out" || miia_die 1 "no se pudo crear $out"
echo "Recuperando archivos de $device en $out (PhotoRec, espacio: $area)."
echo "PhotoRec busca archivos por su contenido: recupera fotos, documentos, etc., pero sin los nombres originales."
cd -- "$out"
prc=0
# Modo guionado de PhotoRec (/cmd): todas las familias de archivo, sin interacción.
TERM=dumb photorec /log /logname "$out/photorec.log" /d "$out/recup_dir" /cmd "$device" \
    "partition_none,fileopt,everything,enable,$space,search" >/dev/null 2>&1 || prc=$?

total=0
for d in "$out"/recup_dir.*; do
    [ -d "$d" ] || continue
    n="$(find "$d" -type f | wc -l)"
    total=$((total + n))
done
miia_section "Resultado"
echo "  archivos recuperados: $total, en $out/recup_dir.*"
if [ "$total" -gt 0 ]; then
    echo "  por tipo:"
    find "$out" -path "$out/recup_dir.*" -type f -name '*.*' | sed 's/.*\.//' | sort | uniq -c | sort -rn | head -n 15 | sed 's/^/   /'
fi
[ -s "$out/photorec.log" ] && echo "  registro: $out/photorec.log"
if [ "$prc" -ne 0 ]; then
    # Lo recuperado hasta el corte queda en el destino, pero no se informa éxito.
    miia_die 1 "PhotoRec terminó con error (código $prc); revisá el registro"
fi
exit 0
