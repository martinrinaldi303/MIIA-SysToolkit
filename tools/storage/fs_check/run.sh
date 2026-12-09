#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
miia_require blkid findmnt
miia_require_root

fstype="$(blkid -o value -s TYPE -- "$device" 2>/dev/null || true)"
[ -n "$fstype" ] || miia_die 5 "no se reconoce un sistema de archivos en $device (¿es el disco entero? elegí una partición)"
if findmnt -rn -S "$device" >/dev/null 2>&1; then
    miia_die 5 "$device está montado en $(findmnt -rno TARGET -S "$device" | head -n 1): desmontalo antes de revisarlo"
fi

echo "Revisando $device ($fstype) SIN modificar nada."
rc=0
out=""
case "$fstype" in
    ntfs) miia_require ntfsfix; out="$(ntfsfix -n "$device" 2>&1)" || rc=$? ;;
    ext2|ext3|ext4) miia_require e2fsck; out="$(e2fsck -n -f "$device" 2>&1)" || rc=$? ;;
    vfat) miia_require fsck.vfat; out="$(fsck.vfat -n "$device" 2>&1)" || rc=$? ;;
    exfat) miia_require fsck.exfat; out="$(fsck.exfat -n "$device" 2>&1)" || rc=$? ;;
    btrfs) miia_require btrfs; out="$(btrfs check --readonly "$device" 2>&1)" || rc=$? ;;
    xfs) miia_require xfs_repair; out="$(xfs_repair -n "$device" 2>&1)" || rc=$? ;;
    *) miia_die 5 "sistema de archivos $fstype no soportado por esta herramienta" ;;
esac
printf '%s\n' "$out"

echo
case "$fstype:$rc" in
    *:0) if grep -qE '\? no$' <<<"$out"; then
             echo "Resultado: hay diferencias menores (por ejemplo contadores de espacio libre) que la reparación corregiría."
         else
             echo "Resultado: sin errores detectados."
         fi ;;
    ext*:4|vfat:1|exfat:4|btrfs:1|xfs:1) echo "Resultado: HAY ERRORES. Se pueden intentar reparar con la reparación de sistemas de archivos (R3)." ;;
    ntfs:*) echo "Resultado: ntfsfix informó un problema (código $rc). Si Windows quedó hibernado o con inicio rápido, apagalo del todo desde Windows primero." ;;
    *) echo "Resultado: la revisión terminó con código $rc; mirá la salida." ;;
esac
exit 0
