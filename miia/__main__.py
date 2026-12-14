"""Entrada: `python3 -I run_miia.py [opciones]` (desde el lanzador) o `python -m miia` (desarrollo)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from miia import __version__, i18n
from miia.core.audit import AuditLog
from miia.core.config import ConfigError, load_config
from miia.core.context_detector import capture_fixture, detect, host_fingerprint
from miia.core import user_tools
from miia.core.paths import RUNTIME_ROOT, default_data_dir, install_root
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


def eval_intents(backend: str, registry, context: dict) -> int:
    from miia.ai import evaluation
    from miia.ai.intent_parser import RulesBackend
    cases = evaluation.load_cases()
    if backend == "rules":
        report = evaluation.evaluate(RulesBackend(registry.intents).parse, cases)
    else:
        from miia.ai import model_manager as mm
        from miia.ai.llm_backend import LlmBackend, LlmError, allowed_intents
        try:
            selection, reason = mm.plan_model(mm.load_catalog(), context)
            if selection is None:
                print(f"[MIIA] IA local no disponible: {reason}", file=sys.stderr)
                return 1
            print(f"[MIIA] verificando y cargando {selection.model.name} (perfil {selection.profile.name})…")
            mm.verify(selection)
            server = mm.LlamaServer(selection.binary_path, selection.model_path, selection.profile.ctx_size, libs=selection.lib_paths,
                                    threads=mm.server_threads(context["hardware"].get("cpu_threads")),
                                    gpu=selection.gpu_ready)
            server.start()
            print(f"[MIIA] dispositivo: {server.device.name if server.device else 'CPU'}"
                  + (f" ({server.gpu_note})" if server.gpu_note else ""))
        except (mm.ModelError, OSError) as exc:
            print(f"[MIIA] no se pudo iniciar la IA local: {exc}", file=sys.stderr)
            return 1
        try:
            import time
            llm = LlmBackend(server, registry, context)
            started = time.monotonic()
            try:
                llm.warm_up()
            except LlmError as exc:
                print(f"[MIIA] la IA local no respondió al prepararla: {exc}", file=sys.stderr)
                return 1
            print(f"[MIIA] preparación del modelo: {time.monotonic() - started:.0f} s")
            started = time.monotonic()
            report = evaluation.evaluate(lambda text: llm.parse(text, []), cases,
                                         available=set(allowed_intents(registry, context)), errors=(LlmError,))
            print(f"[MIIA] {len(cases)} pedidos en {time.monotonic() - started:.0f} s "
                  f"({(time.monotonic() - started) / len(cases):.1f} s por pedido)")
        finally:
            server.stop()
    print("\n".join(report.lines()))
    return 0



def _portable_pack(context: dict, probe):
    """Programas que la distro no tiene y la unidad sí (ADR 0023); los anota en el contexto."""
    from miia.core import portable
    from miia.core.paths import install_root
    try:
        catalog = portable.load_catalog()
    except portable.PortableError as exc:
        print(f"[MIIA] aviso: {exc}; no se usan los programas de la unidad", file=sys.stderr)
        return None
    root = portable.pack_root(install_root())
    glibc = portable.glibc_version()
    if not root.is_dir():
        return None
    if glibc is None or glibc < catalog.min_glibc:
        print(f"[MIIA] aviso: los programas de la unidad piden glibc {'.'.join(map(str, catalog.min_glibc))}; "
              "esta distro no la tiene y no se usan", file=sys.stderr)
        return None
    missing = [n for n, p in context["capabilities"]["binaries"].items() if not p]
    usable = portable.available(catalog, root, missing, probe.which)
    context["capabilities"]["portable"] = usable
    return portable.Pack(catalog, root, frozenset(usable), probe.which)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="miia", description="MIIA SysToolkit: asistente técnico portátil y offline.")
    parser.add_argument("--version", action="version", version=f"MIIA SysToolkit {__version__}")
    parser.add_argument("--config", type=Path, default=None, help="ruta a miia.toml")
    parser.add_argument("--detect", action="store_true", help="muestra el entorno detectado (JSON) y sale")
    parser.add_argument("--list-tools", action="store_true", help="lista herramientas y disponibilidad, y sale")
    parser.add_argument("--capture-fixture", metavar="DIR", help="copia los archivos de detección a DIR (para tests) y sale")
    parser.add_argument("--eval-intents", choices=("rules", "llm"),
                        help="mide un intérprete con eval/intents.eval.json y sale (llm arranca el modelo)")
    parser.add_argument("--idioma", "--lang", choices=tuple(i18n.LANGUAGES), help="es o en; si no, el guardado en la unidad")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)
    saved = i18n.load(install_root() / "config")
    i18n.set_language(args.idioma or saved or i18n.DEFAULT)
    # Consolas sin UTF-8 (consola de texto de una ISO, locale C): mejor un '?' que un
    # UnicodeEncodeError a mitad de una operación.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    try:
        config = load_config(args.config or default_config_path())
        registry = load_registry()
        user_problems = user_tools.register(install_root() / user_tools.FOLDER, registry)
    except (ConfigError, RegistryError) as exc:
        print(i18n.tr(f"[MIIA] error de configuración: {exc}"), file=sys.stderr)
        return 2

    probe = Probe("/")
    if args.capture_fixture:
        copied = capture_fixture(probe, args.capture_fixture)
        print("\n".join(copied) if copied else "no se pudo leer ningún archivo")
        return 0

    bundle = os.environ.get("MIIA_BUNDLE") or str(RUNTIME_ROOT)
    detection = detect(probe, registry.required_binaries(), bundle=bundle)
    pack = _portable_pack(detection.context, probe)

    if args.detect:
        print(json.dumps(detection.context, ensure_ascii=False, indent=2))
        return 0
    if args.list_tools:
        for tool in registry.ordered():
            av = registry.availability(tool, detection.context)
            print(f"{tool.id:32} {tool.risk} {av.status:13} {' '.join(av.missing)}")
        return 0

    if args.eval_intents:
        return eval_intents(args.eval_intents, registry, detection.context)

    from miia.interface.tui import App, Terminal, TerminalUI, use_color  # import diferido: solo el modo interactivo

    # Firma del runtime (ADR 0014): en la unidad es obligatoria. Si falla, solo lecturas sin
    # privilegios; si pasa, cada herramienta corre desde una copia verificada en RAM.
    import dataclasses

    from miia.core import integrity
    check = integrity.check(RUNTIME_ROOT, required=integrity.is_bundle(RUNTIME_ROOT))
    if not check.trusted:
        config = dataclasses.replace(config, runtime_trusted=False)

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
    if check.status == "ok":
        session.guard = integrity.RuntimeGuard(RUNTIME_ROOT, check.files, install_root(), pack)
    else:
        detection.context["capabilities"]["portable"] = []  # sin copia verificada no se usan
    session.store = open_store(data_dir, excluded=config.excluded, temporary_reason=temporary)
    session.start(host_fingerprint(probe), __version__)
    _exit_on_hangup()
    app = App(session, term, data_dir, check, user_problems=user_problems)
    app.ask_language = not (args.idioma or saved)
    try:
        code = app.run()
    except KeyboardInterrupt:
        term.write("\nMIIA: interrumpido.")
        return 130
    finally:
        session.close()
    if app.handoff is not None:
        # Con MIIA ya cerrada (IA detenida, base cerrada): abrir el escritorio (ADR 0019).
        from miia.core.handoff import launch
        return launch(app.handoff, term.bad)
    return code


def _exit_on_hangup() -> None:
    """Cerrar la ventana de la terminal manda SIGHUP; por defecto Python muere sin correr
    los `finally` y el llama-server quedaba vivo (Kali en VM, 2026-12-09). Se convierte en
    una salida normal para que se detenga el servidor y se cierre la base."""
    import signal

    def leave(signum, frame):
        raise SystemExit(128 + signum)

    for name in ("SIGHUP", "SIGTERM"):
        sig = getattr(signal, name, None)
        if sig is not None:
            signal.signal(sig, leave)


if __name__ == "__main__":
    sys.exit(main())
