#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

src="" dest=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --source) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --source"; src="$2"; shift 2 ;;
        --destination) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --destination"; dest="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$src" == /* ]] && [ -d "$src" ] || miia_die 2 "el origen debe ser una carpeta existente"
[[ "$dest" == /* ]] && [ -d "$dest" ] || miia_die 2 "el destino debe ser una carpeta existente"
src="$(readlink -f "$src")"; dest="$(readlink -f "$dest")"
case "$dest/" in "$src"/*) miia_die 2 "el destino no puede estar dentro del origen" ;; esac
case "$src/" in "$dest"/*) miia_die 2 "el origen no puede estar dentro del destino" ;; esac
miia_require rsync findmnt
miia_require_root
[ -n "$(miia_path_disks "$dest")" ] || miia_die 2 "el destino no está en un disco montado (¿está en RAM?)"
# Un respaldo en el mismo disco físico no sirve si ese disco falla (auditoría 2026-12-10).
src_disks="$(miia_path_disks "$src")"
for d in $(miia_path_disks "$dest"); do
    if printf '%s\n' "$src_disks" | grep -qx -- "$d"; then
        miia_die 2 "el destino está en el mismo disco físico que el origen ($d): usá otro disco"
    fi
done

out="$dest/respaldo-$(basename "$src")-$(date +%Y%m%d-%H%M%S)"
mkdir -- "$out" || miia_die 1 "no se pudo crear $out"
need="$(du -sxb -- "$src" 2>/dev/null | awk '{print $1}')"
free="$(df -B1 --output=avail -- "$dest" | tail -n 1 | tr -d ' ')"
echo "Respaldando $src ($((${need:-0} / 1000000)) MB) en $out (libre: $((free / 1000000)) MB)"
[ "${need:-0}" -lt "$free" ] || miia_die 5 "no entra en el destino"

# -rt: archivos y fechas (sin dueños ni permisos: el destino puede ser exFAT o NTFS).
# Nunca --delete: un respaldo no borra nada en ningún lado.
rc=0
# Las mismas exclusiones de privacidad que la configuración de fábrica de MIIA.
rsync -rt --modify-window=2 --no-links --info=stats2 \
    --exclude=.ssh/ --exclude='id_rsa*' --exclude='id_ed25519*' --exclude='id_ecdsa*' \
    --exclude='*.pem' --exclude='*.key' -- "$src/" "$out/" || rc=$?
case "$rc" in
    0) echo "Respaldo completo." ;;
    23|24) echo "Respaldo terminado con archivos que no se pudieron leer o que cambiaron (código $rc): revisá la salida." ;;
    *) miia_die 1 "rsync falló (código $rc)" ;;
esac
exit 0
