[English](0032-instalador-en-un-archivo.md) · **Español**

# ADR 0032: el instalador en un solo archivo

- Estado: aceptado
- Fecha: 2026-12-14
- Completa el ADR 0024 y el 0030

## Contexto

La página daba un zip: había que descomprimirlo entero y abrir el archivo correcto. Martín pidió que se baje solo el instalador.

## Decisión

`deploy/make_single.py` arma, a partir del zip firmado del release y sin cambiarlo:

- **`Instalar-MIIA-<versión>.exe`**: pide permiso de administrador, descomprime en una carpeta nueva de `Windows\\Temp` a la que solo acceden los administradores, abre el asistente y la borra al terminar.
- **`instalar-miia-<versión>.sh`**: un script con el zip pegado atrás. Descomprime en una carpeta temporal del usuario y la borra al terminar.

El asistente verifica la firma del paquete, igual que antes. Si al lado hay una carpeta `descargas`, se usa para instalar sin Internet.

## Consecuencias

- La página y el release dan un archivo por sistema, más las fuentes de terceros. El zip no se publica aparte: el `.sh` también se abre como un zip.
- El `.exe` no tiene firma de Microsoft y trae todo adentro: SmartScreen o un antivirus pueden avisar más que con el lanzador chico.
- El `.exe` no sale idéntico byte a byte al recompilarlo: lo reproducible es el zip que lleva adentro.
- Sin carpeta `descargas`, el modelo de IA se vuelve a bajar en cada instalación.
