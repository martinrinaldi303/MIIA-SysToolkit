#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

iface="" seconds="60" dest=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --interface) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --interface"; iface="$2"; shift 2 ;;
        --seconds) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --seconds"; seconds="$2"; shift 2 ;;
        --destination) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --destination"; dest="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
miia_valid_iface "$iface" || miia_die 2 "interfaz inválida o inexistente"
[[ "$seconds" =~ ^[0-9]{1,3}$ ]] && [ "$seconds" -ge 10 ] && [ "$seconds" -le 600 ] || miia_die 2 "segundos inválidos (10 a 600)"
[[ "$dest" == /* ]] && [ -d "$dest" ] || miia_die 2 "el destino debe ser una carpeta existente"
miia_require tcpdump timeout findmnt
miia_require_root
dest="$(readlink -f "$dest")"
[ -n "$(miia_path_disks "$dest")" ] || miia_die 2 "el destino no está en un disco montado (¿está en RAM?)"
[ -w "$dest" ] || miia_die 2 "no se puede escribir en $dest (¿está montado en solo lectura?): montalo con escritura o elegí otra carpeta"

file="$dest/captura-$iface-$(date +%Y%m%d-%H%M%S).pcap"
[ ! -e "$file" ] || miia_die 2 "ya existe $file"
miia_section "Capturando en $iface durante $seconds segundos"
# -Z root: el tcpdump de la unidad (Debian) pasa al usuario "tcpdump", que las otras distros
# no tienen. -c: tope de paquetes para no llenar el disco. -s 0: paquetes completos.
rc=0
timeout "$seconds" tcpdump -i "$iface" -n -s 0 -c 2000000 -Z root -w "$file" 2>/dev/null || rc=$?
[ "$rc" -eq 0 ] || [ "$rc" -eq 124 ] || miia_die 1 "tcpdump falló (código $rc)"
[ -s "$file" ] || miia_die 1 "no se capturó nada"
chmod 600 -- "$file" 2>/dev/null || true   # exFAT y NTFS no tienen permisos
echo "Guardada: $file ($(( $(stat -c %s -- "$file") / 1000 )) kB). Se abre con Wireshark en cualquier PC."

# El resumen lee paquetes ajenos: tcpdump pasa a nobody (-Z) apenas abre la entrada, que es
# el archivo por la entrada estándar (así no hace falta abrirle los permisos).
miia_best_effort
miia_section "Resumen"
tcpdump -n -q -t -Z nobody -r - < "$file" 2>/dev/null | awk '
    { total++ }
    $1 == "IP" || $1 == "IP6" {
        src = $2; dst = $4; sub(/:$/, "", dst)
        # IPv4 con puerto (TCP/UDP) tiene cinco tramos: 10.0.2.15.443; sin puerto (ICMP), cuatro.
        if ($1 == "IP") { if (split(src, a, ".") == 5) sub(/\.[0-9]+$/, "", src); if (split(dst, b, ".") == 5) sub(/\.[0-9]+$/, "", dst) }
        p = toupper($5 == "" ? "?" : $5); sub(/,$/, "", p)
        pair[src " > " dst]++; proto[p]++; next
    }
    { o = $1; sub(/,$/, "", o); other[o]++ }
    END {
        printf "Paquetes: %d\n", total
        print "Protocolos:"
        for (p in proto) printf "  %-8s %d\n", p, proto[p]
        for (o in other) printf "  %-8s %d\n", o, other[o]
        print "Conversaciones (origen > destino, más de 10 paquetes):"
        for (k in pair) if (pair[k] > 10) printf "  %6d  %s\n", pair[k], k
    }' | head -n 60
exit 0
