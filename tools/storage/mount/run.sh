#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi
# Monta una partición en /mnt/miia/<nombre> para que las demás herramientas la usen.
# lectura (por defecto): ro, sin ejecutables ni dispositivos, y sin reproducir el journal,
# así no se escribe nada en el disco. escritura: para el destino de un respaldo o para
# instalar dentro de un Linux (chroot), que necesita ejecutar programas del disco.

device="" mode="lectura"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
case "$mode" in lectura|escritura) ;; *) miia_die 2 "--mode debe ser lectura o escritura" ;; esac
miia_require mount blkid findmnt
miia_require_root

name="$(basename "$device")"
current="$(findmnt -rn -S "$device" -o TARGET 2>/dev/null | head -n 1 || true)"
if [ "$mode" = escritura ] && miia_on_own_drive "$device"; then
    miia_die 5 "$device es de la unidad desde la que corre MIIA: no se monta con escritura. Para guardar algo en la unidad, elegí su carpeta (ya está montada)."
fi
remounting=""
if [ -n "$current" ]; then
    case ",$(findmnt -rn -M "$current" -o OPTIONS 2>/dev/null | head -n 1)," in
        *,ro,*) now=lectura ;;
        *) now=escritura ;;
    esac
    if [ "$now" = "$mode" ]; then
        echo "$device ya está montada en $current: no hace falta montarla otra vez."
        exit 0
    fi
    if [ "$mode" = lectura ]; then
        echo "[AVISO] $device ya está montada en $current, pero CON ESCRITURA. Para pasarla a solo lectura, desmontala y volvé a montarla."
        exit 0
    fi
    # Pidieron escritura y está en solo lectura (2026-12-13: se contestaba «ok» y seguía igual).
    # Solo se vuelve a montar lo que montó MIIA, y sin forzar.
    [ "$current" = "/mnt/miia/$name" ] \
        || miia_die 5 "$device está montada en $current en SOLO LECTURA: desmontala y volvé a montarla con escritura"
    umount -- "$current" 2>/dev/null \
        || miia_die 1 "$device está en SOLO LECTURA en $current y no se pudo desmontar (hay algo usándola): cerralo y probá de nuevo"
    remounting=1
    echo "Estaba montada en solo lectura: la vuelvo a montar con escritura."
fi
holders=(/sys/class/block/"$name"/holders/*)
if [ "${#holders[@]}" -gt 0 ]; then
    miia_die 5 "$device está tomada por device-mapper (${holders[0]##*/}): puede ser la unidad Ventoy, LVM o un disco cifrado abierto"
fi

fstype="$(blkid -o value -s TYPE -- "$device" 2>/dev/null || true)"
label="$(blkid -o value -s LABEL -- "$device" 2>/dev/null || true)"
case "$fstype" in
    "") miia_die 5 "no se reconoce un sistema de archivos en $device (¿es el disco entero? elegí una partición)" ;;
    swap) miia_die 5 "$device es memoria de intercambio (swap): no se monta" ;;
    crypto_LUKS|BitLocker) miia_die 5 "$device está cifrada ($fstype): MIIA no abre discos cifrados" ;;
    LVM2_member|linux_raid_member|zfs_member) miia_die 5 "$device es parte de LVM, RAID o ZFS ($fstype): MIIA todavía no los arma" ;;
esac
[[ "$fstype" =~ ^[a-z0-9_]{1,20}$ ]] || miia_die 5 "tipo de sistema de archivos inesperado"

opts="nosuid,nodev"
if [ "$mode" = lectura ]; then
    opts="ro,noexec,$opts"
    case "$fstype" in
        ext3|ext4) opts="$opts,noload" ;;
        xfs) opts="$opts,norecovery" ;;
        btrfs) opts="$opts,rescue=nologreplay" ;;
    esac
else
    opts="rw,$opts"
fi
# FAT, exFAT y NTFS no guardan dueños: los archivos quedan de quien usa MIIA.
case "$fstype" in
    vfat|exfat|ntfs)
        if [[ "${SUDO_UID:-}" =~ ^[0-9]{1,7}$ ]] && [[ "${SUDO_GID:-}" =~ ^[0-9]{1,7}$ ]]; then
            opts="$opts,uid=$SUDO_UID,gid=$SUDO_GID"
        fi ;;
esac

mp="/mnt/miia/$name"
mkdir -p "$mp"
if [ -n "$(ls -A "$mp" 2>/dev/null)" ]; then
    miia_die 1 "$mp no está vacía: no se monta encima"
fi

failed="" err=""
if [ "$fstype" = ntfs ]; then
    # ntfs3 (del núcleo) primero; si no está o se niega, ntfs-3g.
    if ! err="$(mount -t ntfs3 -o "$opts" -- "$device" "$mp" 2>&1)"; then
        if command -v ntfs-3g >/dev/null 2>&1; then
            err="$(ntfs-3g -o "$opts" "$device" "$mp" 2>&1)" || failed=1
        else
            failed=1
        fi
    fi
else
    err="$(mount -t "$fstype" -o "$opts" -- "$device" "$mp" 2>&1)" || failed=1
fi
if [ -n "$failed" ]; then
    rmdir "$mp" 2>/dev/null || true
    echo "No se pudo montar $device ($fstype):"
    printf '%s\n' "$err" | head -n 5 | cut -c1-200
    if [ "$fstype" = ntfs ] && [ "$mode" = escritura ]; then
        echo "Si Windows quedó hibernado o con inicio rápido, apagalo del todo desde Windows o montala en lectura."
    fi
    [ -z "$remounting" ] || echo "Quedó desmontada: para revisarla, montala de nuevo en lectura."
    miia_die 1 "no se pudo montar $device"
fi

if [ "$mode" = lectura ]; then how="en SOLO LECTURA (no se cambia nada del disco)"; else how="con escritura"; fi
echo "Montada $device ($fstype${label:+ «$label»}) en $mp, $how."
osr="$mp/etc/os-release"
if [ -L "$osr" ]; then
    link="$(readlink "$osr")"
    case "$link" in /*) osr="$mp$link" ;; *) osr="$mp/etc/$link" ;; esac
fi
if [ -d "$mp/Windows/System32" ]; then
    echo "  Tiene un Windows."
elif [ -f "$osr" ]; then
    pretty="$(sed -n 's/^PRETTY_NAME=//p' "$osr" 2>/dev/null | head -n 1 | tr -d "\"'" | cut -c1-60 || true)"
    echo "  Tiene un Linux${pretty:+: $pretty}."
elif [ -d "$mp/EFI" ]; then
    echo "  Es una partición EFI (arranque UEFI)."
fi
df -Ph "$mp" | awk 'NR==2 {print "  Tamaño " $2 ", usado " $3 ", libre " $4 "."}'
echo "  Ahora aparece en la lista cuando una herramienta pide una carpeta. Para sacarla: «desmontar»."
exit 0
