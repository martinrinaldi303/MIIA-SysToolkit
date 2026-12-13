"""Registro de herramientas (ADR 0003): carga y valida `tools/**/tool.json` y `tools/intents.json`.

Además de la validación por schema, se aplican chequeos semánticos que un JSON Schema
no puede expresar: ids únicos, script real dentro del directorio de la herramienta,
referencias de argv a parámetros existentes y coherencia con el catálogo de intenciones.
Un manifiesto inválido detiene la carga: no se ejecuta nada de un registro inconsistente.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from miia.core.paths import TOOLS_DIR, is_within
from miia.core.schema import ValidationError, load_schema, validate


class RegistryError(Exception):
    pass


@dataclass(frozen=True)
class Tool:
    manifest: dict
    directory: Path
    script: Path
    source: bytes | None = None   # herramienta propia (ADR 0029): lo que se leyó y se ejecuta

    @property
    def is_user(self) -> bool:
        return self.manifest.get("origin") == "user"

    @property
    def id(self) -> str:
        return self.manifest["id"]

    @property
    def risk(self) -> str:
        return self.manifest["risk"]

    @property
    def parameters(self) -> list[dict]:
        return self.manifest["parameters"]


@dataclass(frozen=True)
class Availability:
    status: str  # available | missing_deps | unsupported
    missing: tuple[str, ...] = ()
    reason: str = ""


@dataclass
class Registry:
    tools: dict[str, Tool] = field(default_factory=dict)
    intents: dict[str, dict] = field(default_factory=dict)

    def ordered(self) -> list[Tool]:
        """Como se numeran en pantalla: las propias van al final, para no correr los números de las demás."""
        return sorted(self.tools.values(), key=lambda t: (t.is_user, t.id))

    def required_binaries(self) -> set[str]:
        names: set[str] = set()
        for tool in self.tools.values():
            deps = tool.manifest["dependencies"]
            names.update(deps["binaries"])
            names.update(deps.get("optional_binaries", []))
        return names

    def availability(self, tool: Tool, context: dict) -> Availability:
        envs = tool.manifest.get("supported_environments")
        if envs and context["adapter"] not in envs:
            return Availability("unsupported", reason=f"no soportada en el entorno '{context['adapter']}'")
        if tool.manifest["entrypoint"]["interpreter"] == "bash" and not context["capabilities"]["binaries"].get("bash"):
            return Availability("missing_deps", ("bash",), "falta el intérprete bash")
        binaries = context["capabilities"]["binaries"]
        portable = set(context["capabilities"].get("portable", ()))  # ADR 0023
        missing = tuple(b for b in tool.manifest["dependencies"]["binaries"]
                        if not binaries.get(b) and b not in portable)
        if missing:
            return Availability("missing_deps", missing, "faltan dependencias: " + ", ".join(missing))
        return Availability("available")


def _lookup(data, path: str):
    for part in path.split("."):
        if not isinstance(data, dict) or part not in data:
            return _MISSING
        data = data[part]
    return data


_MISSING = object()


def summarize(tool: Tool, result: dict) -> list[tuple[str, object]]:
    """Resumen de una salida JSON según `output.summary` del manifiesto (rutas con puntos).

    Ejemplo verificado en VM: smartctl sobre un disco virtual devuelve 60 líneas de
    encabezado; lo que importa es `smart_support.available: False`.
    """
    parsed = result.get("parsed")
    paths = tool.manifest["output"].get("summary", [])
    if parsed is None or not paths:
        return []
    out = []
    for path in paths:
        value = _lookup(parsed, path)
        if value is not _MISSING and not isinstance(value, (dict, list)):
            out.append((path, value))
    return out


def _check_manifest(manifest: dict, directory: Path) -> Path:
    errors: list[str] = []
    if "origin" in manifest:
        errors.append("origin es solo para las herramientas propias del usuario")
    script = (directory / manifest["entrypoint"]["script"]).resolve()
    if not script.is_file() or not is_within(script, directory.resolve()):
        errors.append(f"el script {manifest['entrypoint']['script']} no existe dentro de {directory.name}")
    names = [p["name"] for p in manifest["parameters"]]
    if len(names) != len(set(names)):
        errors.append("nombres de parámetros duplicados")
    for p in manifest["parameters"]:
        if p["type"] == "enum" and not p.get("choices"):
            errors.append(f"parámetro enum '{p['name']}' sin choices")
        if p["type"] == "string" and not p.get("pattern"):
            errors.append(f"parámetro string '{p['name']}' sin pattern")
        if p["type"] == "path" and not p.get("allowed_roots"):
            errors.append(f"parámetro path '{p['name']}' sin allowed_roots")
        suggest = p.get("suggest")
        suggest_types = {"disk": "block_device", "partition": "block_device", "nvme": "block_device", "interface": "string",
                         "gateway": "ipv4_interface"}
        if suggest and p["type"] != suggest_types[suggest]:
            errors.append(f"parámetro '{p['name']}': suggest {suggest} solo vale para {suggest_types[suggest]}")
        if p.get("mount_mode") and p["type"] != "path":
            errors.append(f"parámetro '{p['name']}': mount_mode solo vale para path")
        position = {q["name"]: i for i, q in enumerate(manifest["parameters"])}
        by_name = {q["name"]: q for q in manifest["parameters"]}
        here = position[p["name"]]
        if "other_disk_than" in p:
            other = by_name.get(p["other_disk_than"])
            if p["type"] != "path" or other is None or other["type"] not in ("block_device", "path") or other is p:
                errors.append(f"parámetro '{p['name']}': other_disk_than debe ser un path y referir a otro block_device o path")
        if "required_if" in p and "ask_if" in p:
            errors.append(f"parámetro '{p['name']}': required_if y ask_if no van juntos")
        for rule in ("required_if", "ask_if"):
            if rule in p and p["required"]:
                errors.append(f"parámetro '{p['name']}': {rule} solo en opcionales")
            if rule == "required_if" and rule in p and "default" in p:
                errors.append(f"parámetro '{p['name']}': required_if solo en opcionales sin default")
            for key, allowed in p.get(rule, {}).items():
                other = by_name.get(key)
                # La condición se pregunta antes: tiene que ser un enum anterior en la lista.
                if other is None or other["type"] != "enum" or position[key] >= here:
                    errors.append(f"parámetro '{p['name']}': {rule} debe referir a un parámetro enum anterior")
                elif not set(allowed) <= set(other.get("choices", [])):
                    errors.append(f"parámetro '{p['name']}': {rule} usa valores que '{key}' no tiene")
    for token in manifest.get("argv", []):
        if token.startswith("{") and token[1:-1] not in names:
            errors.append(f"argv referencia un parámetro inexistente: {token}")
    if manifest["risk"] == "R4" and manifest["privilege"] != "root":
        # Una operación destructiva que no requiere root es sospechosa de estar mal clasificada.
        errors.append("R4 debe declarar privilege: root")
    if errors:
        raise RegistryError(f"{directory}: " + "; ".join(errors))
    return script


def load_registry(tools_dir: Path = TOOLS_DIR) -> Registry:
    registry = Registry()
    manifest_schema = load_schema("tool-manifest")
    for path in sorted(tools_dir.glob("*/*/tool.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
            validate(manifest, manifest_schema)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise RegistryError(f"{path}: {exc}") from exc
        script = _check_manifest(manifest, path.parent)
        if manifest["id"] in registry.tools:
            raise RegistryError(f"id de herramienta duplicado: {manifest['id']}")
        registry.tools[manifest["id"]] = Tool(manifest=manifest, directory=path.parent, script=script)

    catalog_path = tools_dir / "intents.json"
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        validate(catalog, load_schema("intent-catalog"))
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise RegistryError(f"{catalog_path}: {exc}") from exc
    for entry in catalog["intents"]:
        if entry["id"] in registry.intents:
            raise RegistryError(f"intención duplicada: {entry['id']}")
        for tool_id in entry["tools"]:
            tool = registry.tools.get(tool_id)
            if tool is None:
                raise RegistryError(f"la intención {entry['id']} usa una herramienta inexistente: {tool_id}")
            if entry["id"] not in tool.manifest["intents"]:
                raise RegistryError(f"{tool_id} no declara la intención {entry['id']} en su manifiesto")
        registry.intents[entry["id"]] = entry
    for tool in registry.tools.values():
        for intent_id in tool.manifest["intents"]:
            if intent_id not in registry.intents:
                raise RegistryError(f"{tool.id} declara la intención {intent_id}, que no está en el catálogo")
    return registry
