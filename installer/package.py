"""El paquete de release: qué trae y si está entero (ADR 0024).

    MIIA-SysToolkit-X.Y.Z/
      Instalar-MIIA.exe, Instalar-alternativo.cmd, instalar.sh, instalar.py, LEEME.txt, LICENSE
      MANIFEST.json, MANIFEST.sig, firma.pub     firma de todo lo demás
      python/                                    Python embebible oficial (Windows)
      installer/, deploy/ventoy_config.py        este instalador
      MIIA/                                      lo que se copia a la unidad
      ventoy/miia_injection.tar.gz               el comando `miia`
      descargas/                                 Ventoy y modelos (se crea al bajar; sin firma)

La clave pública está fija acá. Quien modifique el zip puede modificar también esta línea:
contra eso solo sirve comparar el SHA-256 del zip con el publicado en el release.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from installer import InstallerError
from miia.core import ed25519, integrity

RELEASE_KEY = "cf83de3afbb9c329b5fc5d7dfc65c9de829b0f24e02d691e880b1cfa681338bf"
DOWNLOADS = "descargas"
downloads_dir: Path | None = None       # --descargas: el instalador de un solo archivo usa la que está al lado
INJECTION = "ventoy/miia_injection.tar.gz"
REQUIRED = ("MIIA/miia.sh", "MIIA/runtime/run_miia.py", "MIIA/runtime/" + integrity.MANIFEST_NAME,
            "MIIA/runtime/config/models.catalog.json", INJECTION)


@dataclass(frozen=True)
class Package:
    root: Path
    version: str
    fingerprint: str
    files: dict[str, str]          # ruta relativa -> sha256, del manifiesto firmado

    @property
    def downloads(self) -> Path:
        return downloads_dir or self.root / DOWNLOADS

    def under(self, prefix: str) -> list[str]:
        return sorted(p for p in self.files if p.startswith(prefix))


def hash_package(root: Path) -> dict[str, str]:
    """Todo menos `descargas/`, que se verifica archivo por archivo contra su propio hash."""
    out: dict[str, str] = {}
    for entry in sorted(root.iterdir()):
        if entry.is_dir():
            if entry.name not in (DOWNLOADS, "__pycache__"):
                # hash_tree omite los archivos de firma de la raíz que recibe, y el runtime
                # tiene los suyos más abajo: esos sí quedan cubiertos.
                out.update({f"{entry.name}/{rel}": h for rel, h in integrity.hash_tree(entry).items()})
        elif entry.name not in (integrity.MANIFEST_NAME, integrity.SIG_NAME, integrity.PUB_NAME):
            out[entry.name] = integrity._sha256(entry.read_bytes())
    return out


def sign(root: Path, secret: bytes, version: str) -> str:
    """Escribe la firma del paquete (la usa `deploy/make_release.py`). Devuelve la huella."""
    public = ed25519.public_key(secret)
    data = integrity.manifest_bytes(hash_package(root), version)
    (root / integrity.MANIFEST_NAME).write_bytes(data)
    (root / integrity.SIG_NAME).write_text(ed25519.sign(secret, data).hex() + "\n", encoding="ascii", newline="\n")
    (root / integrity.PUB_NAME).write_text(public.hex() + "\n", encoding="ascii", newline="\n")
    return integrity.fingerprint(public)


def load(root: Path, key: str = RELEASE_KEY) -> Package:
    """Verifica la firma y todos los archivos. Lanza InstallerError si algo no coincide."""
    public = bytes.fromhex(key)
    try:
        data = (root / integrity.MANIFEST_NAME).read_bytes()
        signature = bytes.fromhex((root / integrity.SIG_NAME).read_text(encoding="ascii").strip())
    except (OSError, ValueError) as exc:
        raise InstallerError("falta la firma del paquete. Descomprimí el zip completo del release y corré el "
                             "instalador desde ahí.") from exc
    if not ed25519.verify(public, data, signature):
        raise InstallerError("la firma del paquete no es válida: no lo uses. Bajalo de nuevo del release oficial.")
    try:
        doc = json.loads(data)
        files, version = dict(doc["files"]), str(doc["version"])
    except (ValueError, KeyError, TypeError) as exc:
        raise InstallerError("el manifiesto del paquete no se entiende") from exc
    actual = hash_package(root)
    problems = ([f"modificado: {p}" for p in sorted(files) if p in actual and actual[p] != files[p]]
                + [f"falta: {p}" for p in sorted(files) if p not in actual]
                + [f"agregado: {p}" for p in sorted(actual) if p not in files]
                + [f"falta: {p}" for p in REQUIRED if p not in files])
    if problems:
        shown = "\n  ".join(problems[:8]) + (f"\n  … y {len(problems) - 8} más" if len(problems) > 8 else "")
        raise InstallerError(f"el paquete no está entero o fue modificado:\n  {shown}\n"
                             "Volvé a descomprimir el zip en una carpeta vacía.")
    return Package(root, version, integrity.fingerprint(public), files)
