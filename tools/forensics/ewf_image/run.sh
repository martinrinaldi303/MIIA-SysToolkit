#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

device="" dest="" name=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --device) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --device"; device="$2"; shift 2 ;;
        --destination) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --destination"; dest="$2"; shift 2 ;;
        --name) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --name"; name="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_block_device "$device" || miia_die 2 "dispositivo inválido o inexistente"
[[ "$dest" == /* ]] && [ -d "$dest" ] || miia_die 2 "el destino debe ser una carpeta existente"
[[ "$name" =~ ^[A-Za-z0-9_-]{1,40}$ ]] || miia_die 2 "nombre inválido (letras, números, - y _)"
miia_require ewfacquire ewfverify lsblk findmnt df
miia_require_root
dest="$(readlink -f "$dest")"
# Evidencia: el origen no puede estar en uso (montado, swap, device-mapper): cambiaría
# mientras se copia y el hash no se podría repetir.
if why="$(miia_device_busy "$device")"; then
    miia_die 2 "$device $why: para una imagen forense tiene que estar desmontado"
fi
miia_require_other_disk "$device" "$dest"

target="$dest/$name"
for f in "$target".E01 "$target".e01 "$target.ewfacquire.log"; do
    [ ! -e "$f" ] || miia_die 2 "ya existe $(basename "$f") en el destino: elegí otro nombre"
done
size="$(lsblk -dnbo SIZE -- "$device" | tr -d ' ')"
[[ "$size" =~ ^[0-9]+$ ]] && [ "$size" -gt 0 ] || miia_die 1 "no se pudo leer el tamaño de $device"
free="$(df -B1 --output=avail -- "$dest" | tail -n 1 | tr -d ' ')"
echo "Imagen E01 de $device ($((size / 1000000)) MB) en $target.E01 (libre: $((${free:-0} / 1000000)) MB)"
if [ "$size" -ge "${free:-0}" ]; then
    echo "[AVISO] el disco es más grande que el espacio libre: con compresión suele entrar si tiene mucho espacio vacío, pero puede no alcanzar."
fi

# -u: sin preguntas; -f encase6: el formato que abren Autopsy, FTK y X-Ways; partes de 1,4 GiB
# por defecto (entran en FAT32); -d sha256: además del MD5, que es el que EnCase 6 guarda dentro
# de la imagen (el SHA-256 queda en la salida y en el log); -l: hashes y sectores ilegibles.
miia_section "Copia (puede tardar horas)"
rc=0
ewfacquire -u -q -t "$target" -f encase6 -c deflate:fast -d sha256 \
    -C "$name" -E "$name" -D "Imagen tomada con MIIA" -l "$target.ewfacquire.log" "$device" || rc=$?
[ "$rc" -eq 0 ] || miia_die 1 "ewfacquire falló (código $rc); revisá $target.ewfacquire.log"

miia_section "Verificación: se relee la imagen y se recalculan los hashes"
rc=0
ewfverify -q -d sha256 "$target.E01" || rc=$?
if [ "$rc" -ne 0 ]; then
    miia_die 1 "[ATENCIÓN] la verificación falló (código $rc): la imagen no coincide con sus hashes"
fi
# El log tiene siempre los hashes; los sectores ilegibles van en una sección propia
# (VM Ubuntu 26.10, 2026-12-11: avisaba por un log que solo tenía los hashes).
if grep -qi 'read error' "$target.ewfacquire.log" 2>/dev/null; then
    echo "[AVISO] hubo sectores ilegibles: están anotados en $target.ewfacquire.log"
fi
echo "Imagen verificada: $target.E01 (y las partes .E02, .E03… si las hay)."
exit 0
