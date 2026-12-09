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
[ -n "$fstype" ] || miia_die 5 "no se reconoce un sistema de archivos en $device"
if findmnt -rn -S "$device" >/dev/null 2>&1; then
    miia_die 5 "$device está montado: desmontalo antes de repararlo"
fi

echo "Reparando $device ($fstype) solo con correcciones automáticas seguras."
rc=0
case "$fstype" in
    ntfs)
        miia_require ntfsfix
        # -d: limpia la marca de "sucio"; ntfsfix corrige inconsistencias básicas y deja
        # programado chkdsk para el próximo arranque de Windows. Se niega si está hibernado.
        ntfsfix -d "$device" || rc=$?
        ;;
    ext2|ext3|ext4)
        miia_require e2fsck
        # -p (preen): solo lo que se puede corregir sin preguntar y sin riesgo.
        e2fsck -p -f "$device" || rc=$?
        ;;
    vfat) miia_require fsck.vfat; fsck.vfat -a "$device" || rc=$? ;;
    exfat) miia_require fsck.exfat; fsck.exfat -p "$device" || rc=$? ;;
    btrfs|xfs) miia_die 5 "MIIA no repara $fstype automáticamente: la reparación puede empeorar el daño. Hacé primero una copia forense." ;;
    *) miia_die 5 "sistema de archivos $fstype no soportado" ;;
esac

echo
case "$fstype:$rc" in
    *:0) echo "Resultado: listo, sin errores pendientes." ;;
    ext*:1) echo "Resultado: se corrigieron errores." ;;
    ext*:4) echo "Resultado: quedan errores que necesitan decisiones manuales (e2fsck sin -p). MIIA no los fuerza." ;;
    ntfs:*) echo "Resultado: ntfsfix terminó con código $rc. Si dice 'hibernated', apagá Windows del todo desde Windows." ;;
    *) echo "Resultado: terminó con código $rc; mirá la salida." ;;
esac
[ "$fstype" != ntfs ] || echo "Para una reparación completa de NTFS, corré chkdsk /f desde Windows."
exit 0
