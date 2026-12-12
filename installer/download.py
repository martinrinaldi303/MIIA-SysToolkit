"""Descargas verificadas, con reanudación (ADR 0024).

Cada archivo tiene tamaño y SHA-256 fijos (en el código firmado o en el catálogo firmado): lo
que no coincide se descarta. Si el archivo ya está en `descargas/`, no se usa Internet.
"""

from __future__ import annotations

import hashlib
import http.client
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from installer import InstallerError

CHUNK = 1024 * 1024
USER_AGENT = "MIIA-SysToolkit-installer"
RETRIES = 5
TIMEOUT_S = 60.0


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    sha256: str
    size: int


def sha256_file(path: Path, progress=None) -> str:
    h, done = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        while chunk := fh.read(CHUNK):
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done)
    return h.hexdigest()


def is_valid(path: Path, asset: Asset, progress=None) -> bool:
    try:
        return path.stat().st_size == asset.size and sha256_file(path, progress) == asset.sha256
    except OSError:
        return False


class _SecureRedirects(urllib.request.HTTPRedirectHandler):
    """Los releases de GitHub y Hugging Face redirigen a su CDN: se acepta solo el mismo esquema."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != urlsplit(req.full_url).scheme:
            raise urllib.error.URLError("redirección a un protocolo distinto")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    return urllib.request.build_opener(_SecureRedirects(),
                                       urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def _append(asset: Asset, part: Path, progress, opener) -> None:
    """Un intento: sigue desde donde quedó `part`, o empieza si el servidor no lo permite."""
    have = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    if have:
        headers["Range"] = f"bytes={have}-"
    with opener.open(urllib.request.Request(asset.url, headers=headers), timeout=TIMEOUT_S) as resp:
        resumed = resp.status == 206 and resp.headers.get("Content-Range", "").startswith(f"bytes {have}-")
        done = have if resumed else 0
        with open(part, "ab" if resumed else "wb") as out:
            while chunk := resp.read(CHUNK):
                done += len(chunk)
                if done > asset.size:
                    raise InstallerError(f"{asset.name}: el servidor mandó más datos que los esperados")
                out.write(chunk)
                if progress:
                    progress(done)


def fetch(asset: Asset, folder: Path, progress=None, opener=None, sleep=time.sleep) -> Path:
    """Deja `asset` verificado en `folder` y devuelve su ruta."""
    final, part = folder / asset.name, folder / (asset.name + ".parcial")
    if is_valid(final, asset):
        return final
    if opener is None:
        if urlsplit(asset.url).scheme != "https":
            raise InstallerError(f"{asset.name}: solo se descarga por https")
        opener = _opener()
    folder.mkdir(parents=True, exist_ok=True)
    if part.exists() and part.stat().st_size > asset.size:
        part.unlink()
    error: Exception | None = None
    for attempt in range(RETRIES):
        if attempt:
            sleep(min(2 ** attempt, 15))
        try:
            if not part.exists() or part.stat().st_size < asset.size:
                _append(asset, part, progress, opener)
        except urllib.error.HTTPError as exc:
            error = exc
            exc.close()
            if exc.code not in (408, 429, 500, 502, 503, 504):
                break
            continue
        except (OSError, http.client.HTTPException) as exc:   # URLError es OSError; corte de red
            error = exc
            continue
        if part.stat().st_size < asset.size:
            error = InstallerError("la descarga se cortó")
            continue
        if sha256_file(part) != asset.sha256:
            part.unlink()
            raise InstallerError(f"{asset.name}: el SHA-256 no coincide con el esperado. Se descartó lo "
                                 "descargado; no se usó.")
        part.replace(final)
        return final
    raise InstallerError(
        f"no se pudo bajar {asset.name} ({error}). Volvé a correr el instalador: sigue desde donde quedó. "
        f"También podés bajarlo a mano de {asset.url} y dejarlo en {folder}")
