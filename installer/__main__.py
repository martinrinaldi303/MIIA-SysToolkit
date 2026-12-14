"""Entrada del instalador: `instalar.py` en el paquete, `python -m installer` en el repo."""

from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from miia import i18n
from miia.i18n import tr_installer as tr
from installer import Cancelled, InstallerError, package, systems
from installer.flow import Console, Installer
from miia.ai.model_manager import ModelError, load_catalog


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="instalar", description="Prepara un disco USB con Ventoy y MIIA SysToolkit.")
    parser.add_argument("--listar", action="store_true", help="mostrar los discos y salir, sin tocar nada")
    parser.add_argument("--simular", action="store_true", help="hacer las preguntas sin bajar ni escribir nada")
    parser.add_argument("--ventanas", action="store_true", help="usar el asistente con ventanas (sale con 3 si no hay "
                        "dónde abrirlas)")
    parser.add_argument("--texto", action="store_true", help="hacer las preguntas en la terminal (es lo normal sin "
                        "--ventanas)")
    parser.add_argument("--motor", action="store_true", help=argparse.SUPPRESS)   # lo usan las ventanas en Linux
    parser.add_argument("--pausa", action="store_true", help=argparse.SUPPRESS)   # no cerrar la consola al terminar
    parser.add_argument("--idioma", "--lang", choices=tuple(i18n.LANGUAGES), help="es o en")
    parser.add_argument("--descargas", type=Path, help=argparse.SUPPRESS)        # lo usa el instalador de un solo archivo
    args = parser.parse_args(argv)
    if args.descargas and args.descargas.is_dir():
        package.downloads_dir = args.descargas.resolve()
    i18n.set_language(args.idioma or systems.system_language())
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = root or Path(__file__).resolve().parents[1]
    if args.ventanas:
        if sys.platform == "win32":
            from installer import windows_ui as ui
        else:
            from installer import gtk_ui as ui
        return ui.run(root, args.simular)
    if args.motor:
        return engine_main(root, args.simular)
    code = text_main(root, args)
    if args.pausa:
        with contextlib.suppress(EOFError, KeyboardInterrupt):
            input(tr("\nApretá Enter para cerrar."))
    return code


def engine_main(root: Path, simulate: bool) -> int:
    """El motor para las ventanas de Linux: habla JSON por la entrada y la salida estándar."""
    import os
    from installer import wizard
    from installer.window import Window
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)       # un print perdido no puede mezclarse con los mensajes
    return wizard.session(Window(sys.stdin.buffer, out), systems.current(root), root, simulate)


def text_main(root: Path, args) -> int:
    installer = None
    try:
        system = systems.current(root)
        if args.listar:
            for d in system.list_disks():
                print(f"{d.describe()} [{d.id}]: {tr(d.blocked or 'se puede preparar')}\n    {tr(Installer.contents(d))}")
            return 0
        if not args.simular and not system.is_admin():
            print(tr(f"Preparar un disco necesita permisos de administrador. {system.admin_hint}"), file=sys.stderr)
            return 2
        print(tr("Verificando el paquete…"), flush=True)
        pkg = package.load(root)
        catalog = load_catalog(root / "MIIA" / "runtime" / "config" / "models.catalog.json")
        installer = Installer(Console(), system, pkg, catalog, simulate=args.simular)
        installer.language = args.idioma
        installer.run()
        return 0
    except (InstallerError, ModelError) as exc:
        print(f"\n[!] {tr(str(exc))}", file=sys.stderr)
        code = 1
    except (Cancelled, KeyboardInterrupt):
        if installer and installer.touched:
            print(tr("\nCancelado a mitad de camino: la unidad quedó incompleta. Volvé a correr el instalador."))
        else:
            print(tr("\nCancelado. No se escribió nada en el disco."))
        code = 130
    if installer:
        try:
            installer.close()
        except InstallerError as exc:
            print(f"[!] {tr(str(exc))}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
