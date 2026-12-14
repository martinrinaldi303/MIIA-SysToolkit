[English](0024-instalador-con-ventoy.md) · **Español**

# ADR 0024: El instalador también instala Ventoy

Estado: **Aceptada** (decisiones de Martín, 2026-12-11). El [ADR 0026](0026-asistente-con-ventanas.es.md) cambia los puntos 3 y 6. Reemplaza el punto 1 y cierra las "Decisiones abiertas" del [ADR 0018](0018-instalador-de-la-unidad.es.md). El resto del 0018 sigue vigente.

## Contexto

El ADR 0018 proponía un instalador que trabaja sobre un USB que ya tiene Ventoy, y dejaba su instalación en manos del usuario. Martín pidió que cualquiera pueda preparar un pendrive, un SSD o un disco externo: el instalador prepara el entorno, instala Ventoy y todo lo de MIIA, y el usuario agrega las ISO que quiera.

## Decisión

1. **Ventoy se instala con su herramienta oficial, sin reimplementarla ni distribuirla.**
   - El instalador baja el release oficial de GitHub (1.1.19, la versión con la que se probó MIIA) y verifica su SHA-256, que está fijo en el código firmado.
   - Windows: `Ventoy2Disk.exe VTOYCLI /I /PhyDrive:N /FS:EXFAT`. Nunca se usa `/NOUSBCheck`: así Ventoy también se niega si el disco no es USB.
   - Linux: `Ventoy2Disk.sh -i` (o `-I` para empezar de cero en un disco que ya tenía Ventoy).
   - MBR por defecto, como Ventoy. GPT solo si el disco supera los 2 TB, que MBR no puede direccionar.
   - Los códigos de salida de Ventoy no están documentados como contrato. El éxito se confirma leyendo el disco de nuevo: tienen que estar la partición `Ventoy` y la `VTOYEFI`.

2. **Qué discos se ofrecen: solo USB.** Pendrives, SSD y discos externos. Un disco interno no se ofrece nunca, aunque no sea el del sistema. Tampoco:
   - el disco del sistema, aunque esté en un USB;
   - el disco desde el que corre el instalador;
   - un disco en uso (LVM, LUKS, swap o la sesión live que arrancó desde él);
   - los de solo lectura, los de sectores de 4096 bytes (Ventoy no los admite) y los de menos de 4 GB.

   Los que quedan afuera se listan con el motivo.

3. **Borrar pide confirmación fuerte.** Se muestra qué tiene el disco y hay que escribir su modelo. Justo antes de borrar se vuelven a leer los discos: si el elegido cambió de número, modelo, tamaño o serie, se cancela.

4. **Si el disco ya tiene Ventoy, no se borra nada.** Por defecto se instala o actualiza MIIA conservando las ISO, la memoria (`data/`), `config/miia.toml` y el resto de los archivos. Actualizar Ventoy es una pregunta aparte, y empezar de cero es una opción explícita.

5. **Windows: Python embebible oficial** de python.org, dentro del paquete. Linux: el `python3` de la distro (3.12 o superior, igual que MIIA). Una sola lógica y solo stdlib.

6. **Interfaz de texto,** como MIIA. El Python embebible no trae `tkinter`.

7. **Paquete de release** (`deploy/make_release.py`): un zip con el instalador, el runtime firmado, `llama-server`, los programas portables y la inyección. Un manifiesto firmado cubre todos los archivos, y el instalador lo verifica antes de escribir nada.
   - Se firma con la misma clave del runtime (ADR 0014). La clave pública está fija en el instalador.
   - **Límite:** quien modifique el zip puede modificar también el instalador. Por eso hay que comparar el SHA-256 del zip con el publicado en la página del release.

8. **Se baja solo lo que falta:** Ventoy y el modelo de IA elegido, con reanudación y SHA-256. Si los archivos ya están en `descargas/`, junto al instalador, funciona sin Internet. La IA es opcional.

9. **ISO.** El instalador no baja ISO. Muestra qué dice la matriz de cada una que encuentra en la unidad y puede copiar las que el usuario tenga. `ventoy.json` lleva siempre los comodines de las familias probadas, aunque el disco esté vacío: una ISO agregada después recibe el comando `miia` sin volver a correr el instalador.

10. **La partición de arranque (`VTOYEFI`) queda protegida de un formateo por error** (2026-12-11: pasó con el USB real).
    - Un disco se reconoce como de Ventoy por la posición y el tamaño de sus particiones, igual que lo hace Ventoy, **no por la etiqueta**. Si la partición de arranque fue formateada, el disco sigue siendo de Ventoy y tiene los archivos del usuario: se ofrece repararlo, no borrarlo.
    - Actualizar Ventoy reescribe esa partición, pero en Windows no repone su tipo `EF`, y sin él Windows la muestra como si fuera otro pendrive. El instalador lo repone (`diskpart`, `set id=EF`; en Linux, `sfdisk --part-type`) y le quita la letra.

## Fuera de esta decisión

- **M3 (persistencia):** para después. La memoria de MIIA no la necesita.
- **Windows PE:** después del instalador, reusando el mismo Python embebible.

## Consecuencias

- Hace falta ser administrador (Windows, con UAC) o root (Linux).
- Al publicar una versión nueva de Ventoy hay que cambiar la versión y los dos SHA-256 en `installer/ventoy.py`, y volver a probar.
- El paquete redistribuye programas GPL de Debian: los textos de las licencias y `FUENTES.txt` (ADR 0023) van adentro.
- **Tests:** con listas de discos falsas, con un servidor HTTP local para las descargas y con un sistema falso para el flujo completo. La prueba real se hace en una VM con un disco virtual vacío, nunca en el disco 0 ni en el USB de uso diario.
