"""Herramientas propias del usuario (ADR 0029).

Cada una es un archivo `.sh` o `.py` con un encabezado de comentarios:

    # miia-descripcion: Qué hace, en una línea
    # miia-palabras: respaldar fotos, copia de fotos
    # miia-root: no
    # miia-usa: rsync
    # miia-minutos: 30
    # miia-pide: carpeta origen Carpeta con las fotos

Obligatorios: descripcion y palabras. Los datos de `miia-pide` llegan al script como $1, $2…
en el orden en que están escritos. Este módulo solo lee el archivo: nunca lo ejecuta.

En la unidad van en `MIIA/herramientas-propias/`, con `indice.json` (nombre → SHA-256).
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from miia.ai.intent_parser import normalize
from miia.core.schema import load_schema, validate
from miia.core.textsafe import sanitize_text
from miia.core.tool_registry import Registry, Tool

FOLDER = "herramientas-propias"
INDEX = "indice.json"
AREA = "propias"
MAX_TOOLS = 12
MAX_BYTES = 256 * 1024
MAX_PARAMS = 6
SUFFIXES = {".sh": "bash", ".py": "python3"}
ROOTS = ["/mnt", "/media", "/run/media"]

_HEADER = re.compile(r"^#\s*miia-([a-z]+)\s*:\s*(.*?)\s*$")
_FIELDS = {"descripcion", "palabras", "root", "usa", "minutos", "pide"}
_NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
_PARAM = re.compile(r"^[a-z][a-z0-9_]{0,20}$")
_PROGRAM = re.compile(r"^[A-Za-z0-9._+-]{1,40}$")
# Va a la pantalla y al prompt del modelo: sin signos que sirvan para simular un delimitador.
_TEXT = re.compile(r"^[\w .,;:()/%+°¿?¡!'\"-]+$")
KINDS = {
    "disco": {"type": "block_device", "suggest": "disk"},
    "particion": {"type": "block_device", "suggest": "partition"},
    "carpeta": {"type": "path", "allowed_roots": ROOTS},
    "archivo": {"type": "path", "allowed_roots": ROOTS, "path_kind": "file"},
    "placa": {"type": "string", "suggest": "interface", "pattern": r"^[A-Za-z0-9._-]{1,15}$"},
    "equipo": {"type": "hostname"},
    "texto": {"type": "string", "pattern": r"^[\w .,:@/+-]{1,100}$"},
}


class UserToolError(Exception):
    """El archivo no sirve como herramienta; el texto dice qué corregir."""


@dataclass(frozen=True)
class UserTool:
    filename: str
    data: bytes
    manifest: dict
    intent: dict

    @property
    def id(self) -> str:
        return self.manifest["id"]

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def _text(label: str, value: str, limit: int) -> str:
    if not value:
        raise UserToolError(f"falta el texto de «{label}»")
    if len(value) > limit:
        raise UserToolError(f"«{label}» es muy largo: hasta {limit} caracteres")
    if not _TEXT.match(value) or sanitize_text(value) != value:
        raise UserToolError(f"«{label}» tiene caracteres que no se aceptan")
    return value


def _headers(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            break                       # el encabezado son los comentarios del principio
        if m := _HEADER.match(line):
            if m[1] not in _FIELDS:
                raise UserToolError(f"no conozco «miia-{m[1]}». Se puede usar: "
                                    + ", ".join(f"miia-{f}" for f in sorted(_FIELDS)))
            found.setdefault(m[1], []).append(m[2])
    for name, values in found.items():
        if name != "pide" and len(values) > 1:
            raise UserToolError(f"«miia-{name}» está repetido")
    for name in ("descripcion", "palabras"):
        if name not in found:
            raise UserToolError(f"falta la línea «# miia-{name}: …» al principio del archivo")
    return found


def _parameters(lines: list[str]) -> list[dict]:
    out = []
    for line in lines:
        kind, _, rest = line.partition(" ")
        name, _, description = rest.strip().partition(" ")
        if kind not in KINDS:
            raise UserToolError(f"«miia-pide: {line}»: el tipo tiene que ser " + ", ".join(KINDS))
        if not _PARAM.match(name):
            raise UserToolError(f"«miia-pide: {line}»: el nombre va en minúsculas, sin espacios ni tildes")
        if name in (p["name"] for p in out):
            raise UserToolError(f"«miia-pide»: el dato «{name}» está repetido")
        out.append({"name": name, "required": True,
                    "description": _text("miia-pide", description.strip() or name, 120), **KINDS[kind]})
    if len(out) > MAX_PARAMS:
        raise UserToolError(f"pide demasiados datos: hasta {MAX_PARAMS}")
    return out


def parse(filename: str, data: bytes) -> UserTool:
    """El archivo, como herramienta. Lo que se guarda y se ejecuta es `UserTool.data`."""
    path = Path(filename)
    interpreter = SUFFIXES.get(path.suffix.lower())
    if interpreter is None:
        raise UserToolError("tiene que ser un archivo .sh o .py")
    slug = "_".join(normalize(path.stem))
    if not _NAME.match(slug):
        raise UserToolError("el nombre del archivo tiene que empezar con una letra y tener entre 2 y 31")
    if len(data) > MAX_BYTES:
        raise UserToolError(f"pesa más de {MAX_BYTES // 1024} kB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UserToolError("no es un archivo de texto UTF-8") from exc
    if "\0" in text:
        raise UserToolError("no es un archivo de texto")
    # Editado en Windows llega con CRLF, y bash falla con eso.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    fields = _headers(text)
    if interpreter == "python3":
        try:
            ast.parse(text)
        except (SyntaxError, ValueError) as exc:
            raise UserToolError(f"el código Python tiene un error: {exc}") from exc

    summary = _text("miia-descripcion", fields["descripcion"][0], 160)
    phrases = [" ".join(normalize(p)) for p in fields["palabras"][0].split(",")]
    keywords = list(dict.fromkeys(p for p in phrases if len(p) >= 3))[:12]
    if not keywords:
        raise UserToolError("«miia-palabras» necesita al menos una palabra de 3 letras o más")
    root = fields.get("root", ["no"])[0].lower()
    if root not in ("si", "sí", "no"):
        raise UserToolError("«miia-root» tiene que ser si o no")
    programs = [p.strip() for p in fields.get("usa", [""])[0].split(",") if p.strip()]
    if any(not _PROGRAM.match(p) for p in programs):
        raise UserToolError("«miia-usa» es una lista de programas separados por comas")
    minutes = fields.get("minutos", ["10"])[0]
    if not re.fullmatch(r"[0-9]{1,3}", minutes) or not 1 <= int(minutes) <= 720:
        raise UserToolError("«miia-minutos» tiene que ser un número entre 1 y 720")
    params = _parameters(fields.get("pide", []))

    tool_id = f"{AREA}.{slug}"
    both = {"es": summary, "en": summary}
    manifest = {
        "schema_version": 1, "id": tool_id, "intents": [tool_id], "origin": "user", "summary": both,
        "domain": "system", "risk": "R3", "privilege": "user" if root == "no" else "root",
        "entrypoint": {"interpreter": interpreter, "script": slug + path.suffix.lower()},
        "parameters": params, "argv": [f"{{{p['name']}}}" for p in params],
        "dependencies": {"binaries": programs}, "timeout_seconds": int(minutes) * 60, "output": {"format": "text"},
    }
    validate(manifest, load_schema("tool-manifest"))
    intent = {"id": tool_id, "summary": both, "tools": [tool_id], "keywords": keywords,
              "announce": f"Voy a usar una herramienta tuya: {summary}"}
    return UserTool(slug + path.suffix.lower(), text.encode("utf-8"), manifest, intent)


def read(path: Path) -> UserTool:
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    except OSError as exc:
        raise UserToolError(f"no se puede leer: {exc.strerror or exc}") from exc
    return parse(path.name, data)


def _index(folder: Path) -> dict[str, str]:
    try:
        doc = json.loads((folder / INDEX).read_text(encoding="utf-8"))
        entries = doc["herramientas"]
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in entries.items()):
            raise ValueError
        return entries
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise UserToolError(f"no se puede leer {INDEX}: agregá de nuevo las herramientas con el instalador") from exc


def installed(folder: Path) -> tuple[list[UserTool], list[str]]:
    """Las que se pueden usar y, por cada una que no, el motivo."""
    if not folder.is_dir():
        return [], []
    try:
        index = _index(folder)
    except UserToolError as exc:
        return [], [str(exc)]
    tools, problems = [], []
    for name in sorted(index)[:MAX_TOOLS]:
        if Path(name).name != name or "\\" in name:
            problems.append("el índice tiene un nombre inválido")
            continue
        try:
            tool = read(folder / name)
            if tool.sha256 != index[name] or tool.filename != name:
                raise UserToolError("cambió desde que la agregaste. Agregala de nuevo con el instalador")
            tools.append(tool)
        except UserToolError as exc:
            problems.append(f"{name}: {exc}")
    if len(index) > MAX_TOOLS:
        problems.append(f"se usan hasta {MAX_TOOLS}: hay más")
    loose = sorted(p.name for p in folder.iterdir() if p.suffix.lower() in SUFFIXES and p.name not in index)
    problems += [f"{n}: no se agregó con el instalador" for n in loose[:MAX_TOOLS]]
    return tools, problems


def register(folder: Path, registry: Registry) -> list[str]:
    """Suma las herramientas propias al registro. Devuelve los avisos."""
    tools, problems = installed(folder)
    for tool in tools:
        if tool.id in registry.tools or tool.id in registry.intents:
            problems.append(f"{tool.filename}: ya hay otra herramienta con ese nombre")
            continue
        registry.tools[tool.id] = Tool(manifest=tool.manifest, directory=folder, script=folder / tool.filename,
                                       source=tool.data)
        registry.intents[tool.id] = tool.intent
    return problems


def save(folder: Path, tools: list[UserTool]) -> None:
    """Deja en la carpeta exactamente estas herramientas. El índice se escribe al final."""
    names = {t.filename for t in tools}
    if len(tools) > MAX_TOOLS:
        raise UserToolError(f"se pueden agregar hasta {MAX_TOOLS}")
    if len(names) != len(tools) or len({t.id for t in tools}) != len(tools):
        raise UserToolError("hay dos herramientas con el mismo nombre")
    if not tools and not folder.is_dir():
        return
    folder.mkdir(parents=True, exist_ok=True)
    try:
        old = set(_index(folder))
    except UserToolError:
        old = set()
    files = {t.filename: t.data for t in tools}
    index = {"schema_version": 1, "herramientas": {t.filename: t.sha256 for t in tools}}
    files[INDEX] = (json.dumps(index, indent=1, sort_keys=True) + "\n").encode()
    for name, data in files.items():
        part = folder / (name + ".parcial")
        part.write_bytes(data)
        part.replace(folder / name)
    # Solo se borra lo que figuraba en el índice: un archivo que dejó el usuario no se toca.
    for name in old - names:
        if Path(name).name == name and Path(name).suffix in SUFFIXES:
            (folder / name).unlink(missing_ok=True)
