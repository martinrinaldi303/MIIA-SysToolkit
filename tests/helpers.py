"""Utilidades compartidas por los tests."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from miia.core.config import load_config
from miia.core.tool_registry import Tool

FIXTURES = Path(__file__).parent / "fixtures"
ROOTS = FIXTURES / "roots"

_BASE_CONTEXT = {
    "schema_version": 1,
    "adapter": "debian_live",
    "os": {"id": "kali", "name": "Kali GNU/Linux Rolling", "version_id": "2026.3", "id_like": ["debian"]},
    "kernel": {"release": "6.16.0", "machine": "x86_64"},
    "boot": {"live": True, "persistence": False, "ventoy": True, "ventoy_mount": None, "evidence": []},
    "privileges": {"uid": 1000, "is_root": False, "sudo_noninteractive": True},
    "hardware": {"cpu_model": None, "cpu_threads": 4, "cpu_flags": [], "mem_total_mb": 8000,
                 "mem_available_mb": 6000, "gpus": []},
    "capabilities": {"binaries": {}, "package_manager": "apt", "python_version": "3.14.7", "network_online": None},
    "limitations": [],
}


def make_context(binaries: dict | None = None, all_binaries: bool = False, **overrides) -> dict:
    """Contexto válido para tests. `all_binaries=True` marca como presente todo lo que pidan las herramientas."""
    ctx = copy.deepcopy(_BASE_CONTEXT)
    if all_binaries:
        from miia.core.tool_registry import load_registry
        names = load_registry().required_binaries() | {"bash", "sudo"}
        ctx["capabilities"]["binaries"] = {n: f"/usr/bin/{n}" for n in names}
    if binaries:
        ctx["capabilities"]["binaries"].update(binaries)
    for path, value in overrides.items():
        section, key = path.split("__")
        ctx[section][key] = value
    return ctx


def default_config(**kw):
    cfg = load_config(None)
    return cfg.__class__(**{**cfg.__dict__, **kw})


def python_tool(directory: Path, tool_id: str, code: str, *, risk="R0", privilege="user",
                parameters=None, argv=None, timeout=10, fmt="text", max_bytes=None) -> Tool:
    """Crea una herramienta falsa en Python (corre igual en Windows y Linux)."""
    directory.mkdir(parents=True, exist_ok=True)
    script = directory / "run.py"
    script.write_text(code, encoding="utf-8")
    output = {"format": fmt}
    if max_bytes:
        output["max_bytes"] = max_bytes
    manifest = {
        "schema_version": 1, "id": tool_id, "intents": [tool_id],
        "summary": {"es": "prueba", "en": "test"}, "domain": "system", "risk": risk,
        "privilege": privilege, "entrypoint": {"interpreter": "python3", "script": "run.py"},
        "parameters": parameters or [], "dependencies": {"binaries": []},
        "timeout_seconds": timeout, "output": output, "argv": argv or [],
    }
    (directory / "tool.json").write_text(json.dumps(manifest), encoding="utf-8")
    return Tool(manifest=manifest, directory=directory, script=script)


PYTHON = sys.executable
