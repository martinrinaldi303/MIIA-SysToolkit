# Pendientes

Lista al cierre del 2026-12-14, en el orden sugerido. Lo hecho está en la [bitácora](bitacora.md).

## 1. Probar en el equipo real

- [ ] Herramientas de red: 19 (IP), 27 (velocidad, necesita otro equipo) y 48 (escritorio). La 20 y la 24 anduvieron.
- [ ] Saber por qué se desconectó el pendrive: repetir una copia grande en otro puerto USB, o usar otro disco.
- [ ] Salud del NVMe (42): tiene que ofrecer solo el NVMe y mostrar la conclusión.
- [ ] Elegir un archivo entrando a las carpetas: 2, 7, 8 y 10.
- [ ] 31 (recuperar borrados) hasta el final, con un disco de destino aparte. 32 (GRUB), solo en una VM.
- [ ] `/explicar` con la IA activa.
- [ ] Ver en el equipo las correcciones del 2026-12-14: `/experto` siempre con la lista y Ctrl+C.
- [ ] Abrir `Instalar-MIIA.exe` y aceptar el permiso: falta ver el arranque normal.
- [ ] Actualizar el pendrive de 8 GB con el instalador nuevo y conversar con la IA Lite.

## 2. Para publicar

- [ ] Decidir el número de versión (hoy 0.1.0) y si sale como beta.
- [ ] Revisar la CI en la pestaña Actions de GitHub.
- [ ] Decisiones del autor: hacer público el repo (lo pide la licencia de Volatility, [ADR 0028](adr/0028-doble-licencia-para-volatility.md)), aceptar que el mail queda a la vista en los commits y activar *Private vulnerability reporting*.
- [ ] Volver a bajar las fuentes con `python deploy/stage_sources.py --bajar dist/fuentes` (206 archivos, 258 MB) y comprobarlas contra `deploy/licenses/FUENTES.sha256`. Se borraron del disco: solo hacen falta para subirlas.
- [ ] Crear el release con el zip, su SHA-256 y las fuentes en un segundo archivo. Decir en `LEEME.txt` dónde están.
- [ ] Página web de descarga. Explicar el aviso de SmartScreen: `Instalar-MIIA.exe` no está firmado (ADR 0030).
- [ ] Que lo instale alguien ajeno al proyecto.

## 3. Arreglos chicos

- [ ] El instalador tiene que avisar que la Rocky **boot** es un instalador de red, donde MIIA no corre.
- [ ] Ícono de MIIA en el menú de las distros (hoy usa el de una terminal).
- [ ] `ai/evaluation.py` cuenta mal algunas charlas; después, medir el modelo Lite.
- [ ] Decidir si «¿qué es una partición?» conversa en lugar de revisar el disco.
- [ ] Probar Fedora desde el ícono con un paso de root, y `miia` en Clonezilla.

## 4. Herramientas propias

Hechas el 2026-12-13 ([ADR 0029](adr/0029-herramientas-propias.md)). Falta:

- [ ] Usar en el equipo `buscar_archivos.sh`, que ya está en el pendrive de 128 GB.
- [ ] Probar la página en la ventana de Linux.
- [ ] Paquetes opcionales oficiales (por ejemplo, reglas YARA), firmados por MIIA. Sin empezar.

## 5. Más adelante

- [ ] Asistente de Windows instalando desde cero en un disco real; asistente en Ubuntu y Kali.
- [ ] Secure Boot, SSD, discos externos y de más de 2 TB.
- [ ] Tails con contraseña de administrador (la define Martín).
- [ ] Persistencia como opción del instalador: en la VM funciona en Arch y Kali, pero hoy hay que armarla a mano. Faltan Fedora, Ubuntu y Mint.
- [ ] Windows PE: adaptador y herramientas para Windows (pasos 3, 5 y 6 del [roadmap](roadmap.md)). Python y la inyección ya funcionan.
- [ ] Fase 7 (seguridad) y Fase 8 (aprendizaje): ver [roadmap](roadmap.md).
