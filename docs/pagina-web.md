**English** · [Español](pagina-web.es.md)

# The website, step by step

How `https://toolkit.miiaia.com/` was built and published on 2026-12-14, and how to update it.

| What | Where |
|---|---|
| Page files | `web/` in this repository |
| Hosting | Cloudflare Pages, project `miia-systoolkit` (it also answers at `miia-systoolkit.pages.dev`) |
| Address | `toolkit.miiaia.com`, a subdomain of `miiaia.com` |
| Downloaded file | The GitHub release, not Cloudflare |

`miiaia.com` is **another site** and also receives email: it is not touched. Only the `toolkit` record was added.

## How it was built

1. **Mockup.** It started from a Stitch design: that is where the order of the sections and the dark background come from. The mockup's made-up data (distros, statuses) was replaced with the project's.
2. **Hand-written HTML and CSS.** `web/index.html` and `web/estilo.css`, with no scripts, no external fonts and no requests to other sites.
3. **USB drive image.** It is an original 3D render, with MIIA's logo. There are two sizes: `pendrive.webp` (desktop) and `pendrive-chico.webp` (phone and tablet).
4. **Installer screenshot.** `instalador.webp`, cropped so only the window shows.
5. **Local test.** It was checked on desktop, tablet and phone:

   ```sh
   python -I -m http.server 8792 --bind 127.0.0.1 -d web
   ```

   and `http://127.0.0.1:8792/` is opened.

## How it was published

The order matters: if the page goes out before the release, the download button returns a 404 error.

1. **Build the package** with `deploy/make_release.py`, the single-file installers with `deploy/make_single.py` and the sources with `deploy/stage_sources.py`.
2. **Push the changes** to `main` and wait for CI to go green.
3. **Create the release on GitHub** (Releases → Draft a new release): tag `v0.1.0`, branch `main`, marked as a pre-release, with the notes, the files and their `.sha256`.
4. **Check the download:** download each file from the link the page uses and compare its SHA-256 with the original.
5. **Create the Cloudflare project:** Workers & Pages → Create → Pages → Upload assets, name `miia-systoolkit`. A zip with the contents of `web/` is uploaded (the files at the root of the zip, without the folder) and *Deploy site* is clicked.
6. **Connect the domain:** in the project, Custom domains → Set up a custom domain → `toolkit.miiaia.com`. Cloudflare proposes a `CNAME` record from `toolkit` to `miia-systoolkit.pages.dev`: it is confirmed with *Activate domain*. It took about a minute.
7. **Test from outside:** that it opens over `https`, the images load, the button downloads the right file and `miiaia.com` stays the same.
8. **Turn on private reports** on GitHub (Settings → Advanced Security → Private vulnerability reporting): the page points there.

## How to update it

The page **does not update by itself** when changes are pushed to GitHub.

1. Edit `web/` and check it locally.
2. If the version changed: `python deploy/update_page.py <folder with the installers>` sets the version, sizes and SHA-256 in both languages. They have to be the same files that are uploaded to the release.
   The texts are in `web/index.html` (Spanish) and `web/en/index.html` (English): a change goes into both.
   If `estilo.css` changed, bump the number in `estilo.css?v=3` in both HTML files: otherwise, anyone who has already visited sees the page with the old style.
3. Build the zip:

   ```sh
   python -I -c "import zipfile,pathlib; z=zipfile.ZipFile('dist/pagina/pagina.zip','w',8); [z.write(p,p.relative_to('web')) for p in sorted(pathlib.Path('web').rglob('*')) if p.is_file()]; z.close()"
   ```

4. On Cloudflare: Workers & Pages → `miia-systoolkit` → Create deployment → Production → upload the zip → Deploy.
5. Reload `https://toolkit.miiaia.com/` without cache (Ctrl+Shift+R) and test the download.
6. Push the `web/` change to GitHub.

If something goes wrong, the *Deployments* tab can roll back to an earlier deployment with *Rollback*.

## Good to know

- **Cloudflare adds its own anti-bot script** before `</body>`. It is not in `web/`.
- **Right after connecting the domain**, an image may fail to load for a couple of minutes while it propagates.
- **Do not rename the release files:** the page looks them up by that name.
- **The Chrome extension attaches up to 10 MB:** the release's large files are dragged in by hand.
