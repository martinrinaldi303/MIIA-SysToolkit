"""Integridad del runtime firmado (ADR 0014).

Al armar el bundle, `deploy/build_bundle.py` escribe en `runtime/`:
- `MANIFEST.json`: el sha256 de cada archivo del runtime;
- `MANIFEST.sig`: la firma Ed25519 del manifiesto (hex), hecha con la clave privada que
  queda en la PC de Martín y nunca va a la unidad;
- `firma.pub`: la clave pública (hex).

Al arrancar, MIIA verifica la firma y todos los archivos, y muestra la huella de la clave.
La huella solo protege si se compara con una anotada fuera de la unidad: quien puede
escribir en la unidad puede cambiar también la clave, el verificador y el lanzador.

Antes de ejecutar una herramienta, `RuntimeGuard.stage` la copia a un directorio privado en
RAM verificando cada archivo contra el manifiesto, y se ejecuta esa copia: lo que se
verificó es lo que corre, aunque el archivo de la unidad cambie después.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from miia.core import ed25519

MANIFEST_NAME = "MANIFEST.json"
SIG_NAME = "MANIFEST.sig"
PUB_NAME = "firma.pub"
_SKIP_FILES = {MANIFEST_NAME, SIG_NAME, PUB_NAME}
_SKIP_DIRS = {"__pycache__"}


class IntegrityError(Exception):
    pass


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_tree(root: Path) -> dict[str, str]:
    """sha256 de cada archivo debajo de `root`, con rutas relativas en formato POSIX."""
    out: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        for name in sorted(filenames):
            if rel_dir == Path(".") and name in _SKIP_FILES:
                continue
            if name.endswith(".pyc"):
                continue
            rel = (rel_dir / name).as_posix()
            out[rel] = _sha256((Path(dirpath) / name).read_bytes())
    return out


def manifest_bytes(files: dict[str, str], version: str) -> bytes:
    doc = {"schema_version": 1, "version": version, "files": dict(sorted(files.items()))}
    return (json.dumps(doc, ensure_ascii=True, sort_keys=True, indent=1) + "\n").encode("ascii")


def fingerprint(public: bytes) -> str:
    """Huella para comparar a ojo: 8 grupos de 4 hex del sha256 de la clave pública."""
    h = _sha256(public)[:32].upper()
    return " ".join(h[i:i + 4] for i in range(0, 32, 4))


def sign_runtime(root: Path, secret: bytes, version: str) -> str:
    """Escribe MANIFEST.json, MANIFEST.sig y firma.pub en `root`. Devuelve la huella."""
    public = ed25519.public_key(secret)
    data = manifest_bytes(hash_tree(root), version)
    (root / MANIFEST_NAME).write_bytes(data)
    (root / SIG_NAME).write_text(ed25519.sign(secret, data).hex() + "\n", encoding="ascii")
    (root / PUB_NAME).write_text(public.hex() + "\n", encoding="ascii")
    return fingerprint(public)


def is_bundle(root: Path) -> bool:
    """En la unidad el runtime es `MIIA/runtime`, junto a `miia.sh`: ahí la firma es obligatoria."""
    return root.name == "runtime" and (root.parent / "miia.sh").is_file()


@dataclass
class Integrity:
    status: str                          # ok | unsigned | failed
    fingerprint: str | None = None
    problems: list[str] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)

    @property
    def trusted(self) -> bool:
        return self.status in ("ok", "unsigned")


def check(root: Path, *, required: bool) -> Integrity:
    manifest, sig, pub = root / MANIFEST_NAME, root / SIG_NAME, root / PUB_NAME
    if not manifest.exists() and not sig.exists() and not pub.exists():
        if required:
            return Integrity("failed", problems=["el runtime no tiene firma (falta MANIFEST.json)"])
        return Integrity("unsigned")
    try:
        public = bytes.fromhex(pub.read_text(encoding="ascii").strip())
        signature = bytes.fromhex(sig.read_text(encoding="ascii").strip())
        data = manifest.read_bytes()
    except (OSError, ValueError) as exc:
        return Integrity("failed", problems=[f"firma ilegible: {exc}"])
    fp = fingerprint(public) if len(public) == 32 else None
    if not ed25519.verify(public, data, signature):
        return Integrity("failed", fp, ["la firma del manifiesto no es válida"])
    try:
        expected = json.loads(data)["files"]
    except (ValueError, KeyError, TypeError):
        return Integrity("failed", fp, ["manifiesto ilegible"])
    actual = hash_tree(root)
    problems = [f"modificado: {p}" for p, h in sorted(expected.items()) if p in actual and actual[p] != h]
    problems += [f"falta: {p}" for p in sorted(expected) if p not in actual]
    problems += [f"agregado: {p}" for p in sorted(actual) if p not in expected]
    if problems:
        return Integrity("failed", fp, problems)
    return Integrity("ok", fp, files=expected)


class RuntimeGuard:
    """Copia cada herramienta a RAM verificada contra el manifiesto antes de ejecutarla."""

    def __init__(self, root: Path, files: dict[str, str], install_root: Path | None = None, portable=None):
        self.root = root
        self.files = files
        self.install_root = install_root
        self.portable = portable  # portable.Pack o None (ADR 0023)

    def stage(self, tool_dir: Path, script: Path, binaries=(), source: bytes | None = None) -> tuple[Path, Path, Path]:
        """Devuelve (directorio temporal, script copiado, carpeta de la herramienta copiada).

        `binaries`: los que declara la herramienta. Los que la distro no tiene y la unidad sí
        se copian verificados a `MIIA/portable/` y `common.sh` los agrega al final del PATH.

        `source`: contenido de una herramienta propia (ADR 0029). No está en el manifiesto firmado:
        se escribe tal como se leyó al arrancar, no lo que haya ahora en la unidad."""
        tool_rel = f"tools/propias/{script.stem}" if source is not None \
            else tool_dir.resolve().relative_to(self.root.resolve()).as_posix()
        wanted = [p for p in self.files if p.startswith(tool_rel + "/") or p.startswith("tools/_lib/")]
        if source is None and not any(p.startswith(tool_rel + "/") for p in wanted):
            raise IntegrityError(f"{tool_rel} no está en el manifiesto firmado")
        base = Path(tempfile.mkdtemp(prefix="miia-tool-"))
        os.chmod(base, 0o700)
        runtime = base / "MIIA" / "runtime"
        try:
            for rel in wanted:
                data = (self.root / rel).read_bytes()
                if _sha256(data) != self.files[rel]:
                    raise IntegrityError(f"{rel} no coincide con el manifiesto firmado")
                dest = runtime / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            if source is not None:
                (runtime / tool_rel).mkdir(parents=True, exist_ok=True)
                (runtime / tool_rel / script.name).write_bytes(source)
            # Dónde está la carpeta MIIA de verdad, para lo que no es código (los paquetes de
            # escritorio guardados en la unidad). Antes se enlazaba `packages/` solo si ya
            # existía: la primera descarga quedaba en esta copia y se borraba (2026-12-10, Arch).
            # Va en un archivo porque sudo limpia las variables de entorno.
            if self.install_root is not None:
                (base / "MIIA" / "unidad").write_text(f"{self.install_root}\n", encoding="utf-8")
            if self.portable is not None:
                needed = self.portable.needed(binaries)
                if needed:
                    self.portable.stage(needed, base / "MIIA" / "portable")
        except BaseException:
            self.cleanup(base)
            raise
        staged_dir = runtime / tool_rel
        return base, staged_dir / script.name, staged_dir

    @staticmethod
    def cleanup(base: Path) -> None:
        shutil.rmtree(base, ignore_errors=True)
