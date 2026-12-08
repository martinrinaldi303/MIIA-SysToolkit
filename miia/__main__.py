"""Entrada: `python3 -I run_miia.py [opciones]` (desde el lanzador) o `python -m miia` (desarrollo)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from miia import __version__
from miia.core.audit import AuditLog
from miia.core.config import ConfigError, load_config
from miia.core.context_detector import capture_fixture, detect, host_fingerprint
from miia.core.paths import RUNTIME_ROOT, default_data_dir
from miia.core.probe import Probe
from miia.core.session import Session
from miia.core.tool_registry import RegistryError, load_registry


def default_config_path() -> Path:
    base = RUNTIME_ROOT.parent if RUNTIME_ROOT.name == "runtime" else RUNTIME_ROOT
    return base / "config" / "miia.toml"


def resolve_data_dir(config_dir: str, restrictive: bool) -> Path:
    if config_dir:
        return Path(config_dir)
    if restrictive:
        # Tails: nada se escribe en la unidad por defecto; los informes quedan en RAM.
        return Path(tempfile.gettempdir()) / "miia-data"
    return default_data_dir()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="miia", description="MIIA SysToolkit: asistente técnico portátil y offline.")
    parser.add_argument("--version", action="version", version=f"MIIA SysToolkit {__version__}")
    parser.add_argument("--config", type=Path, default=None, help="ruta a miia.toml")
    parser.add_argument("--detect", action="store_true", help="muestra el entorno detectado (JSON) y sale")
    parser.add_argument("--list-tools", action="store_true", help="lista herramientas y disponibilidad, y sale")
    parser.add_argument("--capture-fixture", metavar="DIR", help="copia los archivos de detección a DIR (para tests) y sale")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)
    # Consolas sin UTF-8 (consola de texto de una ISO, locale C): mejor un '?' que un
    # UnicodeEncodeError a mitad de una operación.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    try:
        config = load_config(args.config or default_config_path())
        registry = load_registry()
    except (ConfigError, RegistryError) as exc:
        print(f"[MIIA] error de configuración: {exc}", file=sys.stderr)
        return 2

    probe = Probe("/")
    if args.capture_fixture:
        copied = capture_fixture(probe, args.capture_fixture)
        print("\n".join(copied) if copied else "no se pudo leer ningún archivo")
        return 0

    bundle = os.environ.get("MIIA_BUNDLE") or str(RUNTIME_ROOT)
    detection = detect(probe, registry.required_binaries(), bundle=bundle)

    if args.detect:
        print(json.dumps(detection.context, ensure_ascii=False, indent=2))
        return 0
    if args.list_tools:
        for tool in sorted(registry.tools.values(), key=lambda t: t.id):
            av = registry.availability(tool, detection.context)
            print(f"{tool.id:32} {tool.risk} {av.status:13} {' '.join(av.missing)}")
        return 0

    from miia.interface.tui import App, Terminal, TerminalUI, use_color  # import diferido: solo el modo interactivo

    data_dir = resolve_data_dir(config.data_dir, detection.adapter.restrictive)
    term = Terminal(color=not args.no_color and use_color(config.color))
    ui = TerminalUI(term, detection.context["capabilities"]["binaries"].get("sudo"))
    session = Session(registry=registry, detection=detection, config=config, probe=probe,
                      audit=AuditLog(None, ""), ui=ui)
    try:
        session.audit = AuditLog(data_dir / "logs" / f"{session.session_id}.jsonl", session.session_id)
    except OSError as exc:
        term.warn(f"no se puede escribir la auditoría en {data_dir} ({exc}); se continúa sin registro en disco")
        session.audit = AuditLog(None, session.session_id)
    from miia.database.database_manager import open_store
    # Tails: por defecto nada se escribe en la unidad (ADR 0009); la memoria queda en RAM.
    temporary = "Tails no escribe en la unidad por defecto" if detection.adapter.restrictive else None
    session.store = open_store(data_dir, excluded=config.excluded, temporary_reason=temporary)
    session.start(host_fingerprint(probe), __version__)
    try:
        return App(session, term, data_dir).run()
    except KeyboardInterrupt:
        term.write("\nMIIA: interrumpido.")
        return 130
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
