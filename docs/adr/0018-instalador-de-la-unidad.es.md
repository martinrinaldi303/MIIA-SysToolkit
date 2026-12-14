[English](0018-instalador-de-la-unidad.md) · **Español**

# ADR 0018: Instalador de la unidad

Estado: **Propuesta**. Falta decidir el empaquetado en Windows (ver "Decisiones abiertas").

## Contexto

Hoy preparar un USB con MIIA requiere varios pasos a mano: instalar Ventoy, copiar el bundle con `deploy/build_bundle.py`, escribir `ventoy.json` y la inyección, armar `llama-server` con `deploy/stage_llama.py` y bajar los modelos. Solo lo puede hacer Martín, con el repo y su clave.

Martín propuso (2026-12-10) un instalador "como el de Ventoy" que deje el pen listo para usar con las ISO que el usuario quiera. Es lo que convierte a MIIA en algo que otra persona puede usar.

## Decisión

1. **No se reimplementa Ventoy.** Particionar el USB e instalar un gestor de arranque para BIOS, UEFI y Secure Boot es lo más riesgoso del proyecto, y Ventoy ya lo resuelve. Ventoy es GPLv3: no se empaqueta dentro de MIIA. El instalador de MIIA trabaja **encima de un USB con Ventoy**.
   - Si el USB no tiene Ventoy, el instalador lo dice y guía al usuario al instalador oficial de Ventoy (`Ventoy2Disk`), que corre el propio usuario.
   - Automatizarlo con el modo de línea de comandos de Ventoy queda para después de verificarlo en su documentación oficial.

2. **Elección del USB.** Es la parte más peligrosa y sigue las mismas reglas que se usan en el desarrollo con el disco 1:
   - lista solo discos extraíbles y **nunca ofrece el disco del sistema**: el que tiene `C:\` en Windows o `/` en Linux;
   - muestra modelo, tamaño y particiones de cada uno;
   - exige que la partición de datos tenga la etiqueta `Ventoy`;
   - pide confirmación fuerte: escribir el modelo del disco, no solo responder "sí";
   - no formatea, no particiona y no borra nada que no sea de MIIA.

3. **Qué instala:**
   - `MIIA/` firmado (ADR 0014), desde un paquete de release, no desde el repo. El instalador verifica la firma antes de copiar y muestra la huella. La huella se publica también en el README y en la página de releases de GitHub: así el usuario la compara contra una fuente que no está en el USB, que es lo que faltaba para que la firma proteja de verdad.
   - `llama-server` (asset Vulkan, ADR 0016) y un modelo a elección: Lite (~1 GB), Medium (~2,4 GB) o Advanced (~5 GB). Se bajan de las fuentes oficiales, con reanudación, y se verifican con los sha256 del catálogo firmado.
   - La inyección `miia_injection.tar.gz` y las entradas de `ventoy.json`. **Si ya hay un `ventoy.json`, se combinan las entradas, no se pisa** la configuración del usuario.

4. **"La ISO que el usuario quiera".**
   - El instalador puede copiar cualquier ISO, pero informa por cada una qué dice `docs/compatibility-matrix.md`: probada con MIIA, con Python 3.12 pero sin probar, o sin soporte (Windows, HBCD, Tails con sus límites).
   - Como la inyección de Ventoy se declara por imagen, al agregar ISO hay que volver a correr el instalador en modo actualización, que regenera las entradas. Si Ventoy permite declararla por carpeta (`parent`), alcanzaría con una entrada; eso se verifica en su documentación antes de implementar.

5. **Modo actualización.** Si el USB ya tiene MIIA, reemplaza solo el runtime de forma atómica, como `build_bundle.py`. No toca las ISO, la memoria (`data/`) ni los modelos que ya coinciden con el catálogo.

6. **Internet solo al instalar.** El instalador baja el release, `llama-server` y los modelos. MIIA sigue sin depender de Internet al usarse. Con un paquete completo descargado aparte, el instalador funciona sin red.

## Decisiones abiertas

- **Cómo corre en Windows**, donde la mayoría de los usuarios no tiene Python:
  - **A. Python embebible oficial** (zip de python.org, ~10 MB) junto al instalador. Reusa el código de `deploy/` y sigue siendo solo stdlib. Es la opción recomendada.
  - **B. Script de PowerShell.** No necesita nada extra, pero duplica la lógica en otro lenguaje.
  - **C. Ejecutable empaquetado** (PyInstaller o similar). Agrega una dependencia de build y los antivirus suelen marcarlo.
- **Interfaz:** texto (como MIIA) o una ventana simple con `tkinter`. `tkinter` es parte de la stdlib, pero no siempre viene instalado en Linux.
- **Clave de firma de los releases:** la de la PC de Martín o una aparte solo para releases.

## Consecuencias

- Pasa a ser parte de la Fase 6 ("Ventoy y SSD"), no de después de la Fase 8: es lo que hace usable el proyecto para otros.
- Hace falta un paso de release (`deploy/make_release.py`): un paquete firmado con el runtime, la inyección, la plantilla de `ventoy.json` y el catálogo.
- **Tests:**
  - con listas de discos falsas: el disco del sistema nunca aparece y sin la etiqueta `Ventoy` no se instala;
  - combinación de `ventoy.json`;
  - verificación de la firma del paquete;
  - modo actualización sin tocar datos.
- La prueba real se hace con el USB en la VM inmutable (como en `docs/vm-testing.md`) y después en un pen de prueba que no sea el de uso diario.
