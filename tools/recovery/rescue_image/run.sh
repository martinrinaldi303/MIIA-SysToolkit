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
miia_require ddrescue lsblk findmnt df
miia_require_root
dest="$(readlink -f "$dest")"
# Montar un disco que falla lo empeora (el journal escribe) y la copia no sería consistente.
if why="$(miia_device_busy "$device")"; then
    miia_die 2 "$device $why: desmontalo antes de rescatarlo"
fi
miia_require_other_disk "$device" "$dest"

img="$dest/$name.img" map="$dest/$name.map" origin="$dest/$name.origen"
# Qué disco es: un rescate cortado se puede continuar, pero solo desde el mismo disco.
identity="$(lsblk -dnbo SIZE,MODEL,SERIAL,PTUUID,PARTUUID -- "$device" | tr -s ' ')"
size="$(lsblk -dnbo SIZE -- "$device" | tr -d ' ')"
[[ "$size" =~ ^[0-9]+$ ]] && [ "$size" -gt 0 ] || miia_die 1 "no se pudo leer el tamaño de $device"

if [ -e "$origin" ]; then
    [ -f "$origin" ] && [ "$(cat -- "$origin")" = "$identity" ] \
        || miia_die 2 "$name es el rescate de otro disco: elegí otro nombre"
fi
if [ -e "$img" ] || [ -e "$map" ]; then
    [ -f "$origin" ] \
        || miia_die 2 "ya hay archivos $name.* en el destino que no son de un rescate de MIIA: elegí otro nombre"
    echo "Continúo el rescate anterior de $name: ddrescue retoma desde $name.map."
else
    free="$(df -B1 --output=avail -- "$dest" | tail -n 1 | tr -d ' ')"
    fstype="$(findmnt -no FSTYPE -T "$dest" | head -n 1)"
    [ "$size" -lt "${free:-0}" ] \
        || miia_die 5 "no entra: la imagen ocupa $((size / 1000000)) MB y en el destino hay $((${free:-0} / 1000000)) MB libres"
    if [ "$fstype" = vfat ] && [ "$size" -gt 4294967295 ]; then
        miia_die 5 "el destino es FAT32 y la imagen pasa de 4 GB: usá un disco exFAT, NTFS o ext4"
    fi
    if [ ! -e "$origin" ]; then
        ( set -o noclobber; printf '%s\n' "$identity" > "$origin" ) || miia_die 1 "no se pudo crear $origin"
    fi
    echo "Rescate de $device ($((size / 1000000)) MB) en $img"
fi

# Primero todo lo que se lee sin esfuerzo (-n: sin raspar las zonas con errores), así lo
# sano queda a salvo aunque el disco muera a mitad. Después, hasta 3 reintentos (-r3).
rc=0
miia_section "Pasada 1: lo que se lee sin errores"
ddrescue -q -n "$device" "$img" "$map" || rc=$?
[ "$rc" -eq 0 ] || miia_die 1 "ddrescue falló en la primera pasada (código $rc); el mapa permite continuar después"
miia_section "Pasada 2: zonas con errores (hasta 3 reintentos)"
ddrescue -q -r3 "$device" "$img" "$map" || rc=$?
[ "$rc" -eq 0 ] || miia_die 1 "ddrescue falló en la segunda pasada (código $rc); el mapa permite continuar después"

# Resumen desde el mapa: la primera línea sin # es la del estado; las demás, "inicio tamaño estado".
# IFS propio: common.sh lo deja en salto de línea y tabulador, y el mapa separa con espacios.
ok=0 bad=0 pending=0 line=0
while IFS=$' \t' read -r pos sz st _; do
    case "$pos" in '#'*|'') continue ;; esac
    line=$((line + 1))
    [ "$line" -eq 1 ] && continue
    [[ "$sz" =~ ^0x[0-9A-Fa-f]{1,16}$ ]] || continue
    case "$st" in
        +) ok=$((ok + sz)) ;;
        -) bad=$((bad + sz)) ;;
        *) pending=$((pending + sz)) ;;
    esac
done < "$map"
miia_section "Resultado"
echo "Rescatado: $((ok / 1000000)) MB de $((size / 1000000)) MB ($((ok * 100 / size))%)"
echo "Ilegible:  $((bad / 1000000)) MB · sin terminar de leer: $((pending / 1000000)) MB"
if [ "$bad" -gt 0 ] || [ "$pending" -gt 0 ]; then
    echo "[ATENCIÓN] quedaron zonas sin leer: en la imagen están en cero. Trabajá sobre $name.img, no sobre el disco."
else
    echo "Se leyó todo el disco."
fi
echo "Archivos: $img, $map (para continuar) y $origin (qué disco es)."
exit 0
