[English](pagina-web.md) · **Español**

# La página web, paso a paso

Cómo se hizo y se publicó `https://toolkit.miiaia.com/` el 2026-12-14, y cómo actualizarla.

| Qué | Dónde |
|---|---|
| Archivos de la página | `web/` en este repositorio |
| Alojamiento | Cloudflare Pages, proyecto `miia-systoolkit` (también responde en `miia-systoolkit.pages.dev`) |
| Dirección | `toolkit.miiaia.com`, un subdominio de `miiaia.com` |
| Archivo que se descarga | El release de GitHub, no Cloudflare |

`miiaia.com` es **otro sitio** y también recibe correo: no se toca. Solo se agregó el registro de `toolkit`.

## Cómo se hizo

1. **Boceto.** Se partió de un diseño de Stitch: de ahí salen el orden de las secciones y el fondo oscuro. Los datos inventados del boceto (distros, estados) se reemplazaron por los del proyecto.
2. **HTML y CSS a mano.** `web/index.html` y `web/estilo.css`, sin scripts, sin fuentes externas y sin pedidos a otros sitios.
3. **Imagen del pendrive.** Es un render 3D propio, con el logo de MIIA. Hay dos tamaños: `pendrive.webp` (escritorio) y `pendrive-chico.webp` (celular y tablet).
4. **Captura del instalador.** `instalador.webp`, recortada para que se vea solo la ventana.
5. **Prueba local.** Se miró en escritorio, tablet y celular:

   ```sh
   python -I -m http.server 8792 --bind 127.0.0.1 -d web
   ```

   y se abre `http://127.0.0.1:8792/`.

## Cómo se publicó

El orden importa: si la página sale antes que el release, el botón de descarga da error 404.

1. **Armar el paquete** con `deploy/make_release.py`, los instaladores de un solo archivo con `deploy/make_single.py` y las fuentes con `deploy/stage_sources.py`.
2. **Subir los cambios** a `main` y esperar la CI en verde.
3. **Crear el release en GitHub** (Releases → Draft a new release): etiqueta `v0.1.0`, rama `main`, marcado como versión preliminar, con las notas, los archivos y sus `.sha256`.
4. **Comprobar la descarga:** bajar cada archivo desde el enlace que usa la página y comparar su SHA-256 con el original.
5. **Crear el proyecto en Cloudflare:** Workers & Pages → Create → Pages → Upload assets, nombre `miia-systoolkit`. Se sube un zip con el contenido de `web/` (los archivos en la raíz del zip, sin la carpeta) y se toca *Deploy site*.
6. **Conectar el dominio:** en el proyecto, Custom domains → Set up a custom domain → `toolkit.miiaia.com`. Cloudflare propone un registro `CNAME` de `toolkit` a `miia-systoolkit.pages.dev`: se confirma con *Activate domain*. Tardó alrededor de un minuto.
7. **Probar desde afuera:** que abra con `https`, que carguen las imágenes, que el botón baje el archivo correcto y que `miiaia.com` siga igual.
8. **Activar los avisos privados** en GitHub (Settings → Advanced Security → Private vulnerability reporting): la página manda ahí.

## Cómo actualizarla

La página **no se actualiza sola** al subir cambios a GitHub.

1. Editar `web/` y mirarla en local.
2. Si cambió la versión: `python deploy/update_page.py <carpeta con los instaladores>` pone la versión, los tamaños y los SHA-256 en los dos idiomas. Tienen que ser los mismos archivos que se suben al release.
   Los textos están en `web/index.html` (español) y `web/en/index.html` (inglés): un cambio va en los dos.
   Si cambió `estilo.css`, subir el número de `estilo.css?v=3` en los dos HTML: si no, quien ya entró ve la página con el estilo viejo.
3. Armar el zip:

   ```sh
   python -I -c "import zipfile,pathlib; z=zipfile.ZipFile('dist/pagina/pagina.zip','w',8); [z.write(p,p.relative_to('web')) for p in sorted(pathlib.Path('web').rglob('*')) if p.is_file()]; z.close()"
   ```

4. En Cloudflare: Workers & Pages → `miia-systoolkit` → Create deployment → Production → subir el zip → Deploy.
5. Recargar `https://toolkit.miiaia.com/` sin caché (Ctrl+Shift+R) y probar la descarga.
6. Subir el cambio de `web/` a GitHub.

Si algo sale mal, en la pestaña *Deployments* se puede volver a una publicación anterior con *Rollback*.

## Cosas para saber

- **Cloudflare agrega un script propio** contra bots antes de `</body>`. No está en `web/`.
- **Recién conectado el dominio**, alguna imagen puede no cargar durante un par de minutos, mientras se propaga.
- **No cambiar el nombre de los archivos del release:** la página los busca por ese nombre.
- **La extensión de Chrome adjunta hasta 10 MB:** los archivos grandes del release se arrastran a mano.
