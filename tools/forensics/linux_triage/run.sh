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
[ "$root" != / ] || miia_die 2 "esto es para revisar otro sistema montado, no el live"
[ -d "$root/etc" ] || miia_die 5 "$root no parece la raíz de un Linux (falta etc/)"
miia_require_root
miia_best_effort

miia_section "Montaje"
opts="$(findmnt -no OPTIONS -T "$root" 2>/dev/null || true)"
echo "  $root: $(findmnt -no SOURCE,FSTYPE -T "$root" 2>/dev/null || echo '?') ($opts)"
case ",$opts," in *,ro,*) echo "  montado en solo lectura: bien" ;; *) echo "  AVISO: montado con escritura. Para evidencia, montalo con -o ro,noload (ext4) o ro,norecovery (xfs)." ;; esac

miia_section "Sistema"
# Un enlace absoluto (/usr/lib/os-release) apunta adentro del disco revisado, no al live:
# seguirlo tal cual mostraba la distribución del live (revisión del 2026-12-10).
for f in "$root/etc/os-release" "$root/usr/lib/os-release"; do
    if [ -L "$f" ]; then
        link="$(readlink "$f")"
        case "$link" in /*) f="$root$link" ;; *) f="$(dirname "$f")/$link" ;; esac
        case "$(realpath -ms -- "$f")" in "$root"/*) ;; *) continue ;; esac   # sin salir del disco con ../
    fi
    [ -r "$f" ] && { sed -n 's/^PRETTY_NAME=//p' "$f" | head -n 1 | tr -d '"' | sed 's/^/  /'; break; }
done
[ -r "$root/etc/hostname" ] && echo "  hostname: $(head -c 100 "$root/etc/hostname")"

miia_section "Usuarios con shell de inicio de sesión"
awk -F: '$7 !~ /(nologin|false|sync|shutdown|halt)$/ {printf "  %-16s uid=%-6s %s  %s\n", $1, $3, $6, $7}' "$root/etc/passwd"
echo "  uid 0 además de root:"
awk -F: '$3==0 && $1!="root" {print "    AVISO: " $1}' "$root/etc/passwd"
echo "  grupos con privilegios (sudo, wheel, admin):"
awk -F: '$1 ~ /^(sudo|wheel|admin)$/ {print "    " $1 ": " $4}' "$root/etc/group"

miia_section "Tareas programadas (cron)"
for f in "$root/etc/crontab" "$root/etc/cron.d/"* "$root/var/spool/cron/"* "$root/var/spool/cron/crontabs/"*; do
    [ -f "$f" ] || continue
    echo "  ${f#"$root"}:"
    grep -v -E '^[[:space:]]*(#|$)' "$f" | head -n 20 | sed 's/^/    /'
done

miia_section "Servicios systemd habilitados por el administrador (/etc)"
for w in "$root/etc/systemd/system/"*.wants; do
    for u in "$w"/*; do
        printf '  %-28s %s -> %s\n' "${w##*/}" "${u##*/}" "$(readlink "$u")"
    done
done | head -n 120
echo "  unidades propias en /etc/systemd/system:"
find "$root/etc/systemd/system" -maxdepth 1 -type f -name '*.service' -printf '    %f  (modificada %TY-%Tm-%Td)\n' 2>/dev/null | head -n 60

miia_section "Claves SSH autorizadas"
for f in "$root/root/.ssh/authorized_keys" "$root/home/"*/.ssh/authorized_keys; do
    [ -f "$f" ] || continue
    echo "  ${f#"$root"}: $(grep -c -v -E '^[[:space:]]*(#|$)' "$f") clave(s), modificado $(date -r "$f" +%F)"
    awk '!/^[[:space:]]*(#|$)/ { for (i = 1; i <= NF; i++) if ($i ~ /^(ssh-|ecdsa-|sk-)/) {
        c = ""; for (j = i + 2; j <= NF; j++) c = c " " $j; print "    " $i c; break } }' "$f" | head -n 20
done

miia_section "Historiales de shell (solo tamaño y fecha)"
for f in "$root/root/".*_history "$root/home/"*/.*_history; do
    [ -f "$f" ] && echo "  ${f#"$root"}  $(stat -c '%s bytes, modificado %y' "$f" | cut -c1-45)"
done

miia_section "Archivos modificados en los últimos $days días"
for d in etc root home tmp var/tmp usr/local/bin usr/local/sbin opt; do
    [ -d "$root/$d" ] || continue
    find "$root/$d" -xdev -type f -mtime "-$days" -printf '%TY-%Tm-%Td %TH:%TM  %s\t%p\n' 2>/dev/null
done | sort -r | head -n 300 | sed "s|$root||; s/^/  /"

# /bin y /sbin también son del sistema: en las distribuciones sin /usr unificado (Debian 10,
# Ubuntu 18.04) su y mount están ahí y no son sospechosos.
miia_section "Ejecutables SUID/SGID fuera de las carpetas del sistema (/usr, /bin, /sbin)"
find "$root" -xdev \( -path "$root/usr" -o -path "$root/bin" -o -path "$root/sbin" -o -path "$root/proc" -o -path "$root/sys" \) -prune -o \
    -type f \( -perm -4000 -o -perm -2000 \) -printf '  %M %u %p\n' 2>/dev/null | sed "s|$root||" | head -n 50
echo
echo "  MIIA solo leyó archivos. Revisá a mano lo marcado con AVISO."
exit 0
