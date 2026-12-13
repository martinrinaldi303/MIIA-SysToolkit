#!/usr/bin/env bash
# miia-descripcion: Contar archivos por tipo en una carpeta
# miia-palabras: contar archivos, archivos por tipo, resumen de carpeta
# miia-root: no
# miia-minutos: 10
# miia-pide: carpeta donde Carpeta a revisar
#
# Ejemplo de herramienta propia para MIIA. Copialo, cambiale el nombre y adaptalo.
#
# Obligatorias: miia-descripcion (una línea) y miia-palabras (cómo se lo vas a pedir, separado por comas).
# Opcionales:
#   miia-root     si o no. Con «si», corre como administrador.
#   miia-usa      programas que necesita, separados por comas. Si falta alguno, MIIA lo avisa.
#   miia-minutos  cuánto puede tardar, de 1 a 720. Si se pasa, MIIA la corta.
#   miia-pide     un dato por línea: tipo, nombre y descripción. Tipos: disco, particion, carpeta,
#                 archivo, placa, equipo y texto. Llegan en ese orden como $1, $2…
#
# No puede hacer preguntas: todo lo que necesita se lo pide MIIA antes, con miia-pide.

carpeta="$1"
echo "Archivos por tipo en $carpeta"
find "$carpeta" -xdev -type f -printf '%f\n' 2>/dev/null \
    | awk -F. '{ t = (NF > 1 ? tolower($NF) : "sin extensión"); n[t]++ } END { for (t in n) printf "%7d  %s\n", n[t], t }' \
    | sort -rn | head -n 30
