"""Copia MIIA a la partición de datos de Ventoy, o la actualiza (ADR 0018 y 0024).

No toca `MIIA/data/`, `MIIA/config/miia.toml`, las ISO ni nada que no sea de MIIA. Cada archivo
se escribe con otro nombre y se renombra al final; el runtime cambia entero, de una vez, como
en `deploy/build_bundle.py`. Si la copia se corta, se vuelve a correr y sigue lo que falta.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from deploy import ventoy_config
from installer import InstallerError
from installer.download import CHUNK, Asset, is_valid
from installer.package import INJECTION, Package
from miia.core import integrity, user_tools

MARGIN = 64 * 1024 * 1024
RUNTIME = "MIIA/runtime/"
RECORD = "MIIA/instalacion.json"


@dataclass(frozen=True)
class Item:
    src: Path
    rel: str           # relativa a la raíz de la unidad
    sha256: str
    size: int


def model_asset(entry) -> Asset:
    return Asset(entry.file, entry.source_url, entry.sha256, entry.size_bytes)


def has_model(root: Path, entry, progress=None) -> bool:
    return is_valid(root / "MIIA" / "models" / entry.file, model_asset(entry), progress)


def items(pkg: Package, model: Path | None = None, entry=None) -> list[Item]:
    """Lo que se copia archivo por archivo. El runtime va aparte, y `ventoy.json` se combina."""
    out = []
    for rel in pkg.under("MIIA/"):
        if not rel.startswith(RUNTIME):
            src = pkg.root / rel
            out.append(Item(src, rel, pkg.files[rel], src.stat().st_size))
    src = pkg.root / INJECTION
    out.append(Item(src, INJECTION, pkg.files[INJECTION], src.stat().st_size))
    if model is not None:
        out.append(Item(model, f"MIIA/models/{entry.file}", entry.sha256, entry.size_bytes))
    return out


def pending(root: Path, wanted: list[Item]) -> list[Item]:
    """Los que faltan o no coinciden con el hash."""
    return [i for i in wanted if not is_valid(root / i.rel, Asset(i.rel, "", i.sha256, i.size))]


def check_space(root: Path, todo: list[Item], runtime_size: int, free: int | None = None) -> None:
    free = shutil.disk_usage(root).free if free is None else free
    # Lo que se reemplaza se borra recién después de copiar lo nuevo: se cuenta entero.
    need = sum(i.size for i in todo) + runtime_size + MARGIN
    if need > free:
        raise InstallerError(f"en la unidad no hay lugar: hacen falta {need / 1e9:.1f} GB y quedan "
                             f"{free / 1e9:.1f} GB libres. Borrá alguna ISO o elegí un modelo más chico.")


def copy_item(root: Path, item: Item, progress=None) -> None:
    dest = root / item.rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".parcial")
    h = hashlib.sha256()
    try:
        with open(item.src, "rb") as src, open(part, "wb") as out:
            while chunk := src.read(CHUNK):
                h.update(chunk)
                out.write(chunk)
                if progress:
                    progress(len(chunk))
            out.flush()
            os.fsync(out.fileno())
        if h.hexdigest() != item.sha256:
            raise InstallerError(f"{item.rel} cambió mientras se copiaba; no se instaló")
        os.replace(part, dest)
    except OSError as exc:
        raise InstallerError(f"no se pudo escribir {item.rel} en la unidad: {exc}") from exc
    finally:
        part.unlink(missing_ok=True)


def runtime_size(pkg: Package) -> int:
    return sum((pkg.root / rel).stat().st_size for rel in pkg.under(RUNTIME))


def runtime_is_current(root: Path, pkg: Package) -> bool:
    installed = root / "MIIA" / "runtime"
    manifest = installed / integrity.MANIFEST_NAME
    try:
        same = integrity._sha256(manifest.read_bytes()) == pkg.files[RUNTIME + integrity.MANIFEST_NAME]
    except OSError:
        return False
    return same and integrity.check(installed, required=True).status == "ok"


def install_runtime(root: Path, pkg: Package) -> None:
    base = root / "MIIA"
    final, staging, previous = base / "runtime", base / "runtime.new", base / "runtime.old"
    base.mkdir(exist_ok=True)
    try:
        if staging.exists():
            shutil.rmtree(staging)          # restos de una copia cortada
        for rel in pkg.under(RUNTIME):
            dest = staging / rel[len(RUNTIME):]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pkg.root / rel, dest)
        state = integrity.check(staging, required=True)
        if state.status != "ok" or state.fingerprint != pkg.fingerprint:
            raise InstallerError("el runtime copiado no pasa la verificación de firma: " + "; ".join(state.problems[:3]))
        if final.exists():
            if previous.exists():
                shutil.rmtree(previous)
            final.rename(previous)
        staging.rename(final)
    except OSError as exc:
        raise InstallerError(f"no se pudo escribir el runtime en la unidad: {exc}") from exc


def plan_ventoy_json(root: Path) -> dict:
    try:
        return ventoy_config.plan(root)
    except (OSError, ValueError) as exc:
        raise InstallerError(f"ventoy/ventoy.json de la unidad tiene un problema y no lo voy a pisar: {exc}") from exc


def installed_record(root: Path) -> dict:
    try:
        data = json.loads((root / RECORD).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_record(root: Path, pkg: Package, ventoy_version: str | None) -> None:
    old = installed_record(root)
    data = {"miia": pkg.version, "ventoy": ventoy_version or old.get("ventoy"),
            "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
    (root / RECORD).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def own_tools(root: Path | None) -> tuple[list[user_tools.UserTool], list[str]]:
    """Las herramientas propias que ya están en la unidad (ADR 0029) y los problemas de las que no sirven."""
    if root is None:
        return [], []
    try:
        return user_tools.installed(root / "MIIA" / user_tools.FOLDER)
    except OSError as exc:
        return [], [f"no se pudieron leer las herramientas de la unidad: {exc}"]


def save_own_tools(root: Path, tools: list[user_tools.UserTool]) -> None:
    try:
        user_tools.save(root / "MIIA" / user_tools.FOLDER, tools)
    except (OSError, user_tools.UserToolError) as exc:
        raise InstallerError(f"no se pudieron guardar las herramientas propias: {exc}") from exc


def install(root: Path, pkg: Package, model: Path | None, entry, ventoy_version: str | None,
            say, progress) -> None:
    """`progress(hechos, total)` en bytes. `root`: raíz de la partición de datos de Ventoy."""
    if not root.is_dir():
        raise InstallerError(f"no se encuentra la unidad en {root}")
    data = plan_ventoy_json(root)           # primero lo que puede frenar sin haber escrito nada
    say("Revisando lo que ya está en la unidad…")
    todo = pending(root, items(pkg, model, entry))
    current = runtime_is_current(root, pkg)
    check_space(root, todo, 0 if current else runtime_size(pkg))
    total, done = sum(i.size for i in todo), 0

    def advance(n: int) -> None:
        nonlocal done
        done += n
        progress(done, total)
    for item in todo:
        if item.rel != "MIIA/miia.sh":
            copy_item(root, item, advance)
    if current:
        say("El runtime de MIIA ya estaba al día.")
    else:
        say("Copiando el runtime firmado…")
        install_runtime(root, pkg)
    for item in todo:
        if item.rel == "MIIA/miia.sh":
            copy_item(root, item, advance)
    ventoy_config.write(root, data)
    write_record(root, pkg, ventoy_version)
