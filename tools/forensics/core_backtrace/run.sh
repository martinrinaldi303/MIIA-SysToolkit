#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi

program="" core="" sysroot=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --program) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --program"; program="$2"; shift 2 ;;
        --core) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --core"; core="$2"; shift 2 ;;
        --sysroot) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --sysroot"; sysroot="$2"; shift 2 ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
[[ "$program" == /* ]] && [ -f "$program" ] || miia_die 2 "el programa debe ser un archivo existente"
[[ "$core" == /* ]] && [ -f "$core" ] || miia_die 2 "el volcado (core) debe ser un archivo existente"
[ -r "$program" ] && [ -r "$core" ] || miia_die 4 "no tengo permiso para leer los archivos (la revisión corre sin root)"
if [ -n "$sysroot" ]; then
    [[ "$sysroot" == /* ]] && [ -d "$sysroot" ] || miia_die 2 "la raíz del sistema debe ser una carpeta existente"
    [[ "$sysroot" != *$'\n'* ]] || miia_die 2 "ruta inválida"
fi
miia_require gdb timeout

# GDB no ejecuta el programa: lee el volcado. Igual se le cierran las puertas a código ajeno:
# -nx/-nh sin .gdbinit; auto-load off: sin los scripts de Python que un disco ajeno puede
# poner junto a sus bibliotecas; debuginfod off: sin red.
args=(-nx -nh -batch
      -iex 'set auto-load off' -iex 'set debuginfod enabled off'
      -iex 'set pagination off' -iex 'set confirm off')
# Con la raíz del sistema analizado, GDB toma sus bibliotecas y no las de este live.
[ -z "$sysroot" ] || args+=(-iex "set sysroot $sysroot")
args+=(-ex 'echo \n== Pila de llamadas del hilo que falló ==\n' -ex 'bt 40'
       -ex 'echo \n== Hilos ==\n' -ex 'info threads'
       -ex 'echo \n== Bibliotecas cargadas ==\n' -ex 'info sharedlibrary')
miia_best_effort
timeout 300 gdb "${args[@]}" "$program" "$core" 2>&1 | head -n 400
[ -n "$sysroot" ] || echo "Sin la raíz del sistema analizado (sysroot), GDB usa las bibliotecas de este live y los nombres de funciones de esas bibliotecas pueden salir mal."
exit 0
