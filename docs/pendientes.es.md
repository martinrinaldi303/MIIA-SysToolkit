[English](pendientes.md) · **Español**

# Pendientes

Lista al cierre del 2026-12-14, en el orden sugerido. Lo hecho está en la [bitácora](bitacora.es.md).

## 1. Probar en el equipo real

- [ ] Herramientas de red: 19 (IP), 27 (velocidad, necesita otro equipo) y 48 (escritorio). La 20 y la 24 anduvieron.
- [ ] Saber por qué se desconectó el pendrive: repetir una copia grande en otro puerto USB, o usar otro disco.
- [ ] Salud del NVMe (42): tiene que ofrecer solo el NVMe y mostrar la conclusión.
- [ ] Elegir un archivo entrando a las carpetas: 2, 7, 8 y 10.
- [ ] 31 (recuperar borrados) hasta el final, con un disco de destino aparte. 32 (GRUB), solo en una VM.
- [ ] `/explicar` con la IA activa: en la notebook no terminó en 5 minutos. Medir GPU integrada contra CPU.
- [x] Ver en el equipo las correcciones del 2026-12-14: `/experto` y Ctrl+C, en una notebook con Kali.
- [x] Abrir `Instalar-MIIA.exe` y aceptar el permiso: terminó bien en Windows (2026-12-14).
- [ ] Actualizar el pendrive de 8 GB con el instalador nuevo y conversar con la IA Lite.

## 2. Para publicar

- [x] Versión: 0.1.0, beta (2026-12-14).
- [x] Revisar la CI en la pestaña Actions de GitHub: en verde hasta `1572aaf` (2026-12-14).
- [x] Hacer público el repo (2026-12-14).
- [x] Activar *Private vulnerability reporting* (2026-12-14).
- [x] Volver a bajar las fuentes (206 archivos, 258 MB): iguales a `deploy/licenses/FUENTES.sha256` (2026-12-14).
- [x] Release [`v0.1.0`](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases/tag/v0.1.0) publicado como beta, con las fuentes y los SHA-256 (2026-12-14).
- [x] Página de descarga en [toolkit.miiaia.com](https://toolkit.miiaia.com/) (2026-12-14).
- [ ] En cada versión nueva, actualizar `web/index.html` (enlace, tamaño y SHA-256) y volver a subir `web/` a Cloudflare Pages, proyecto `miia-systoolkit`: se sube a mano.
- [ ] Que lo instale alguien ajeno al proyecto.

## 2b. Inglés e instalador en un solo archivo

- [x] Abrir `Instalar-MIIA-<versión>.exe` en Windows: instaló bien en inglés (2026-12-14). Falta ver que borre su carpeta temporal al cerrar.
- [x] Instalar en inglés en un pendrive y usar MIIA en un equipo real (notebook con Arch, 2026-12-14).
- [ ] Ver a la IA contestando en inglés: en la notebook no alcanzó la RAM.
- [x] Publicado: release [`v0.1.1`](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases/tag/v0.1.1) (beta) y página en los dos idiomas (2026-12-14).
- [ ] Probar la 0.1.1 en un pendrive: que «y» muestre las experiencias anteriores y que el aviso de root salga en inglés.

## 3. Arreglos chicos

- [ ] El instalador tiene que avisar que la Rocky **boot** es un instalador de red, donde MIIA no corre.
- [ ] Ícono de MIIA en el menú de las distros (hoy usa el de una terminal).
- [ ] `ai/evaluation.py` cuenta mal algunas charlas; después, medir el modelo Lite.
- [ ] Decidir si «¿qué es una partición?» conversa en lugar de revisar el disco.
- [ ] Probar Fedora desde el ícono con un paso de root, y `miia` en Clonezilla.

## 4. Herramientas propias

Hechas el 2026-12-13 ([ADR 0029](adr/0029-herramientas-propias.es.md)). Falta:

- [x] Usar `buscar_archivos.sh` en un equipo: anduvo en Arch, y la actualización siguiente la conservó (2026-12-14).
- [ ] Probar la página en la ventana de Linux.
- [ ] Paquetes opcionales oficiales (por ejemplo, reglas YARA), firmados por MIIA. Sin empezar.

## 5. Más adelante

- [ ] Asistente de Windows instalando desde cero en un disco real; asistente en Ubuntu y Kali.
- [ ] Secure Boot, SSD, discos externos y de más de 2 TB.
- [ ] Tails con contraseña de administrador (la define Martín).
- [ ] Persistencia como opción del instalador: en la VM funciona en Arch y Kali, pero hoy hay que armarla a mano. Faltan Fedora, Ubuntu y Mint.
- [ ] Windows PE: adaptador y herramientas para Windows (pasos 3, 5 y 6 del [roadmap](roadmap.es.md)). Python y la inyección ya funcionan.
- [ ] Fase 7 (seguridad) y Fase 8 (aprendizaje): ver [roadmap](roadmap.es.md).
