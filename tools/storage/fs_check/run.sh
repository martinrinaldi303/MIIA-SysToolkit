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
if why="$(miia_device_busy "$device")"; then
    miia_die 5 "$device $why: un sistema de archivos en uso da errores falsos; desmontalo antes de revisarlo"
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
# Lo que un "solo lectura" no puede saber: con el journal sin aplicar (el sistema no se apagó
# bien o quedó hibernado), e2fsck -n y xfs_repair -n informan diferencias que pueden no ser
# errores. Antes salía "HAY ERRORES" (revisión de herramientas del 2026-12-10).
journal=""
case "$fstype" in
    ext3|ext4) grep -qiE 'skipping journal recovery|needs_recovery|journal.*(recover|replay)' <<<"$out" && journal=1 ;;
    xfs) grep -qiE 'log which (needs to be replayed|is being ignored)|spurious inconsistencies|dirty log' <<<"$out" && journal=1 ;;
esac
# Solo contadores (espacio o inodos libres): ext4 los recalcula al montar. e2fsck -n escribe
# el problema y en la línea siguiente "Fix? no"; otros van en la misma línea ("... Clear? no").
counts_only=""
if [ "$rc" = 4 ] && [[ "$fstype" == ext* ]]; then
    fixes="$(awk '/\? no$/ { if ($0 ~ /^[A-Za-z]+\? no$/) print prev; else print $0 } NF { prev = $0 }' <<<"$out")"
    [ -n "$fixes" ] && ! grep -qvE '^(Free (blocks|inodes) count wrong|Directories count wrong|Padding at end of)' <<<"$fixes" && counts_only=1
fi
if [ -n "$journal" ]; then
    echo "Resultado: NO CONCLUYENTE. El sistema de archivos tiene cambios sin aplicar en el journal (no se apagó bien o quedó hibernado)."
    echo "  En solo lectura no se aplican, así que lo que aparezca arriba puede no ser un error real, y puede faltar alguno."
    echo "  Si es un Linux, arrancalo y apagalo bien; después revisalo de nuevo."
    exit 0
fi
case "$fstype:$rc" in
    *:0) if grep -qE '\? no$' <<<"$out"; then
             echo "Resultado: hay diferencias menores (por ejemplo contadores de espacio libre) que la reparación corregiría."
         else
             echo "Resultado: sin errores detectados."
         fi ;;
    ext*:*|xfs:*) if [ -n "$counts_only" ]; then
             echo "Resultado: solo difieren contadores de espacio o de inodos libres, que se recalculan al montar: no es un daño."
         elif [ "$fstype:$rc" = xfs:1 ] || [[ "$fstype:$rc" == ext*:4 ]]; then
             echo "Resultado: HAY ERRORES. Se pueden intentar reparar con la reparación de sistemas de archivos (R3)."
         else
             echo "Resultado: la revisión terminó con código $rc; mirá la salida."
         fi ;;
    vfat:1) if grep -qiE 'dirty bit' <<<"$out" && [ "$(grep -ciE 'dirty bit|leaving filesystem unchanged|^fsck|^[0-9]+ files|^/dev/' <<<"$out")" -ge "$(grep -c . <<<"$out")" ]; then
             echo "Resultado: solo quedó la marca de \"no se desmontó bien\" (se desenchufó sin expulsar). No es un daño."
         else
             echo "Resultado: HAY ERRORES. Se pueden intentar reparar con la reparación de sistemas de archivos (R3)."
         fi ;;
    exfat:4|btrfs:1) echo "Resultado: HAY ERRORES. Se pueden intentar reparar con la reparación de sistemas de archivos (R3)." ;;
    ntfs:*) echo "Resultado: ntfsfix informó un problema (código $rc). Si Windows quedó hibernado o con inicio rápido, apagalo del todo desde Windows primero." ;;
    *) echo "Resultado: la revisión terminó con código $rc; mirá la salida." ;;
esac
exit 0
