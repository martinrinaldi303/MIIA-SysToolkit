#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

disk="" root="" mode="" efi=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --disk) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --disk"; disk="$2"; shift 2 ;;
        --root) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --root"; root="$2"; shift 2 ;;
        --mode) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --mode"; mode="$2"; shift 2 ;;
        --efi) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --efi"; efi="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$disk" || miia_die 2 "disco inválido o inexistente"
[ -e "/sys/class/block/${disk#/dev/}/partition" ] && miia_die 2 "--disk debe ser el disco entero (p. ej. /dev/sda), no una partición"
if miia_on_own_drive "$disk"; then
    miia_die 5 "$disk es la unidad desde la que corre MIIA: instalarle GRUB le borra el arranque de Ventoy. Elegí el disco del Linux a reparar."
fi
[[ "$root" == /* ]] && [ -d "$root/boot" ] || miia_die 2 "--root debe ser la raíz montada del Linux a reparar (con boot/)"
[ "$root" != / ] || miia_die 2 "esto repara otro sistema montado, no el live"
if [ ! -e "$root/boot/grub/grub.cfg" ] && [ ! -e "$root/boot/grub2/grub.cfg" ]; then
    # Con /boot en una partición aparte, la carpeta existe pero está vacía hasta montarla.
    if awk '$1 !~ /^#/ && $2 == "/boot" {f = 1} END {exit !f}' "$root/etc/fstab" 2>/dev/null; then
        miia_die 5 "este sistema tiene /boot en otra partición (lo dice su etc/fstab): montala en $root/boot y probá de nuevo"
    fi
    miia_die 5 "no hay boot/grub/grub.cfg en $root: no es un sistema con GRUB"
fi
miia_require grub-install
miia_require_root

if [ -d "$root/boot/grub2" ] && [ ! -d "$root/boot/grub" ]; then
    miia_die 5 "el sistema usa boot/grub2 (Fedora/RHEL): repararlo desde un live de la misma familia, con chroot"
fi

case "$mode" in
    bios)
        echo "Instalando GRUB (BIOS, i386-pc) en el sector de arranque de $disk, con módulos en $root/boot/grub"
        grub-install --target=i386-pc --boot-directory="$root/boot" --recheck -- "$disk"
        ;;
    uefi)
        [[ "$efi" == /* ]] && [ -d "$efi/EFI" ] || miia_die 2 "--efi debe ser la partición EFI montada (con la carpeta EFI/)"
        # Tiene que ser el punto de montaje de una partición FAT del mismo disco que --disk:
        # si no, GRUB se instalaría en otro lado (auditoría 2026-12-10).
        [ "$(findmnt -rn -M "$efi" -o FSTYPE 2>/dev/null)" = vfat ] \
            || miia_die 2 "--efi tiene que ser el punto de montaje de la partición EFI (FAT32)"
        efi_disks="$(miia_path_disks "$efi")"
        printf '%s\n' "$efi_disks" | grep -qx -- "${disk#/dev/}" \
            || miia_die 2 "la partición EFI montada en $efi no está en $disk"
        if [ -e "$efi/EFI/BOOT/BOOTX64.EFI" ]; then
            miia_die 5 "ya existe EFI/BOOT/BOOTX64.EFI (puede ser el de Windows u otro sistema): no se reemplaza; reparalo a mano"
        fi
        echo "Instalando GRUB (UEFI) como cargador de respaldo EFI/BOOT/BOOTX64.EFI en $efi"
        echo "No toca las entradas de arranque del firmware (NVRAM) ni EFI/Microsoft."
        grub-install --target=x86_64-efi --efi-directory="$efi" --boot-directory="$root/boot" --removable --recheck
        ;;
    *) miia_die 2 "modo inválido (bios o uefi)" ;;
esac
echo
echo "Listo. Con Secure Boot activo, un GRUB sin firmar no arranca: desactivalo o usá el shim de la distro."
echo "Si el menú de GRUB falla, regenerá grub.cfg desde el sistema reparado (update-grub o grub-mkconfig)."
exit 0
