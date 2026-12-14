"""Interfaz de terminal: REPL de línea (stdlib, sin curses), apta para consola de texto
(Clonezilla) y para terminal gráfica.

Todo texto que viene de herramientas se sanitiza antes de mostrarse: una salida
maliciosa no puede mover el cursor ni falsear un prompt de confirmación.
"""

from __future__ import annotations

import os
import shutil
import sys
import textwrap
from collections.abc import Callable
from pathlib import Path

from miia import __version__
from miia.ai.explainer import explainable
from miia.ai.intent_parser import REFUSED_REPLY, RulesBackend, is_refused
from miia.core import handoff as handoff_mod
from miia.core.inventory import MOUNT_ACTION, human_size
from miia.interface.presenters import PRESENTERS, present
from miia.core.context_detector import host_fingerprint
from miia.core.reporting import ReportError, build_report, write_report
from miia.core.paths import install_root
from miia.core.session import Session, preauthorize_sudo_interactive
from miia.core.textsafe import sanitize_text
from miia.core.tool_registry import Tool, summarize  # noqa: F401 (summarize se reexporta)
from miia import i18n
from miia.i18n import english, tr, tr_output
from miia.interface.ai_view import AiView
from miia.interface.memory_view import MemoryView
from miia.interface import smalltalk

PREVIEW_LINES = 25
# Lo más útil de un informe va al final, y en pantalla quedaba cortado (2026-12-13: la salud del
# NVMe mostraba los números y no qué quieren decir). Estas secciones se muestran siempre.
CONCLUSIONS = ("== Interpretación ==", "== Resumen ==", "== Diagnóstico ==", "== Conclusión ==")
CONCLUSION_LINES = 15

# Orden y nombre de cada área en /intenciones (prefijo del id de la intención).
AREAS = {
    "system": "Sistema y rendimiento",
    "hardware": "Hardware",
    "storage": "Discos y almacenamiento",
    "network": "Red",
    "security": "Seguridad",
    "forensics": "Forense",
    "recovery": "Recuperación y respaldo",
    "administration": "Servicios y errores",
    "propias": "Herramientas propias (las agregaste vos)",
}

HELP = """Comandos:
  /herramientas   lista las herramientas y si están disponibles en este entorno
  /intenciones    lista lo que MIIA sabe resolver y ejemplos de palabras clave
  /experto        elegir una herramienta a mano (/experto 23 va directo a la 23)
  /entorno        muestra el entorno detectado y la evidencia
  /historial      operaciones de esta sesión
  /persistencia   estado de la memoria persistente y sesiones anteriores
  /memoria        experiencias anteriores, feedback, soluciones y conocimiento (/memoria ayuda)
  /ia             IA local: estado, /ia iniciar, /ia detener
  /explicar       la IA explica el resultado de la última operación
  /informe        guarda el informe de la sesión (JSON + Markdown)
  /idioma         cambia el idioma: /idioma en, /idioma es
  /ayuda          esta ayuda
  /salir, /exit   terminar (también sirven salir o exit sin barra, y Ctrl+D)
  /apagar         cierra MIIA y apaga el equipo (/reiniciar lo reinicia)
O escribí lo que necesitás, por ejemplo: "quiero diagnosticar el almacenamiento".
Cuando MIIA necesita un disco, una carpeta montada o una placa de red, te muestra lo que
encontró en el equipo y elegís con el número. Ctrl+C corta una herramienta que está corriendo."""

# Salir: con o sin barra. En Arch (2026-12-10) "exit" sin barra se tomaba como un pedido y
# no había forma de salir sin apagar el equipo.
EXIT_WORDS = frozenset({"/salir", "/exit", "/quit", "/q", "salir", "exit", "quit", "logout"})


COMMANDS = frozenset({"/ayuda", "/herramientas", "/intenciones", "/experto", "/entorno", "/historial",
                      "/persistencia", "/memoria", "/ia", "/explicar", "/informe", "/idioma", "/apagar", "/reiniciar"})


def is_command(text: str) -> bool:
    """¿Es un comando de MIIA escrito donde se pedía otra cosa? Una ruta como /mnt/ventoy no."""
    first = english.canonical(text.strip().lower()).split(" ", 1)[0]
    return first in COMMANDS or (first.startswith("/") and is_exit(first))


def is_exit(line: str) -> bool:
    return line.strip().lower() in EXIT_WORDS


# /apagar y /reiniciar (también sin barra): MIIA se cierra bien y después apaga o reinicia.
POWER_WORDS = {"/apagar": "apagar", "apagar": "apagar", "poweroff": "apagar", "shutdown": "apagar",
               "/reiniciar": "reiniciar", "reiniciar": "reiniciar", "reboot": "reiniciar", "restart": "reiniciar"}


NOTHING_FOUND = {
    "block_device": "no encontré discos en este equipo",
    "ipv4_cidr": "no encontré una red local privada de /22 o más chica conectada a este equipo",
    "string": "no encontré placas de red en este equipo",
}


def preview(lines: list[str]) -> list[str]:
    """Lo que entra en pantalla: el principio y, si quedó afuera, la conclusión del informe."""
    if len(lines) <= PREVIEW_LINES:
        return lines
    start = max((i for i, ln in enumerate(lines) if ln.strip() in CONCLUSIONS), default=None)
    if start is None or start + 1 < PREVIEW_LINES - 3:
        return lines[:PREVIEW_LINES] + [f"... ({len(lines) - PREVIEW_LINES} líneas más en el informe)"]
    head, tail = min(PREVIEW_LINES, start), lines[start:start + CONCLUSION_LINES]
    hidden = len(lines) - head - len(tail)
    return lines[:head] + ([f"... ({hidden} líneas más en el informe)"] if hidden else []) + tail


class Terminal:
    """Adaptador de E/S: en los tests se reemplazan `read` y `write`."""

    def __init__(self, read: Callable[[str], str] = input, write: Callable[[str], None] = print,
                 color: bool = False):
        self.read, self.color = read, color
        self.raw = write                                # datos: tal cual
        self.write = lambda text: write(tr(text))       # mensajes de MIIA: en el idioma elegido (ADR 0031)
        self.pending: str | None = None  # comando escrito en medio de una pregunta: se atiende después

    def style(self, text: str, code: str) -> str:
        return f"\x1b[{code}m{text}\x1b[0m" if self.color else text

    def ok(self, text: str) -> None:
        self.raw(self.style("[+] ", "32") + tr(text))

    def warn(self, text: str) -> None:
        self.raw(self.style("[!] ", "33") + tr(text))

    def bad(self, text: str) -> None:
        self.raw(self.style("[-] ", "31") + tr(text))

    def ask(self, prompt: str) -> str | None:
        try:
            return self.read(tr(prompt)).strip()
        except EOFError:
            return None


def use_color(setting: str) -> bool:
    if setting == "always":
        return True
    if setting == "never" or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty() and os.environ.get("TERM", "dumb") != "dumb"


SYS_BLOCK = Path("/sys/class/block")


def describe_device(device: str, sys_block: Path = SYS_BLOCK) -> str:
    """Modelo y tamaño de un dispositivo, para que el nombre /dev/sdX (que puede cambiar
    entre arranques) no sea la única identificación antes de confirmar."""
    name = Path(device).name
    node = sys_block / name
    parts = []
    try:
        disk = node.resolve().parent if (node / "partition").exists() else node.resolve()
        model = (disk / "device" / "model").read_text(encoding="utf-8", errors="replace").strip()
        if model:
            parts.append(sanitize_text(model)[:40])
    except OSError:
        pass
    try:
        size = int((node / "size").read_text(encoding="ascii").strip()) * 512
        parts.append(human_size(size))
    except (OSError, ValueError):
        pass
    return f"{device} ({', '.join(parts)})" if parts else f"{device} (sin datos del dispositivo)"


def device_values(tool, values: dict) -> list[str]:
    return [values[p["name"]] for p in tool.manifest.get("parameters", [])
            if p["type"] == "block_device" and p["name"] in values]


class TerminalUI:
    """Implementa session.UserInterface sobre la terminal."""

    def __init__(self, term: Terminal, sudo_path: str | None):
        self.term = term
        self.sudo_path = sudo_path
        self.streamed = False  # ¿la salida ya se mostró mientras corría?

    def show_plan(self, plan, announce):
        t = self.term
        if announce:
            t.write(f"\nMIIA: {announce}")
        if not plan["steps"] and not plan["unavailable"]:
            t.warn("no hay pasos para ejecutar")
        for step in plan["steps"]:
            d = step["decision"]
            mark = {"allow": "auto", "confirm": "pide confirmación", "confirm_strong": "confirmación fuerte",
                    "deny": "DENEGADO"}[d["verdict"]]
            t.write(f"  {step['step']}. {step['tool_id']}  [{mark}] {d['reason']}")
        for un in plan["unavailable"]:
            t.warn(f"no disponible: {un['tool_id']}: {un['reason']}")

    def ask_param(self, tool: Tool, param: dict, error: str | None, options=None):
        t = self.term
        if t.pending:       # se pidió otra cosa: se cancela también lo que estaba preguntando antes
            return None
        if error:
            t.bad(error)
        desc = param.get("description", "")
        optional = "ask_if" in param  # opcional que se pregunta igual: Enter deja el valor por defecto
        t.write(f"{tool.id} {'pregunta' if optional else 'necesita'} '{param['name']}'" + (f": {desc}" if desc else ""))
        empty = f"Enter: {param['default'] if 'default' in param else 'ninguno'}" if optional else "vacío cancela"
        if optional:
            empty = sanitize_text(empty)
        real = [o for o in options or [] if not o.action]
        browsing = any(o.action and o.value != MOUNT_ACTION for o in options or [])  # dentro de una carpeta
        if options is not None and not real and not browsing:
            if param["type"] == "path":
                roots = ", ".join(param.get("allowed_roots", []))
                more = ": podés montar una ahora" if options else ": montalo primero"
                t.warn(f"no hay ningún disco montado en {roots}{more}")
            else:
                t.warn(NOTHING_FOUND.get(param["type"], "no encontré opciones en este equipo"))
        if not options:
            answer = t.ask(f"{'Valor' if options is None else 'Escribilo a mano'} ({empty}): ")
            if answer and self._left(tool, answer):
                return None
            return "" if optional and answer == "" else (answer or None)
        values = [sanitize_text(o.show or o.value) for o in real]
        width = min(max((len(v) for v in values), default=0), 28)
        for i, opt in enumerate(options, 1):
            label = sanitize_text(opt.label)
            if param["type"] == "enum" and i18n.language() == "en" and opt.value in english.CHOICES:
                label = f"({english.CHOICES[opt.value]})" + (f"  {label}" if label else "")
            if opt.action:
                t.write(f"  {i:2}. → {label}")
            else:
                t.write(f"  {i:2}. {sanitize_text(opt.show or opt.value):<{width}}" + (f"  {label}" if label else ""))
        typed = "" if param["type"] == "enum" else " o escribí otro valor"
        if param.get("path_kind") == "file":
            typed = " (una carpeta se abre) o escribí la ruta"
        while True:
            answer = t.ask(f"Elegí un número{typed} ({empty}): ")
            if answer is None:
                return None
            if not answer:
                return "" if optional else None
            if self._left(tool, answer):
                return None
            if not answer.isdigit():
                return english.choice(answer, param.get("choices", []))  # se valida igual que si viniera de la lista
            if 1 <= int(answer) <= len(options):
                return options[int(answer) - 1].value
            t.bad(f"elegí un número entre 1 y {len(options)}")

    def _left(self, tool: Tool, answer: str) -> bool:
        """Un comando en medio de una pregunta cancela y se atiende (2026-12-13, equipo real: «/experto»
        se tomaba como una ruta y daba error)."""
        if not is_command(answer):
            return False
        self.term.pending = answer
        self.term.write(f"MIIA: dejo {tool.id} y sigo con {sanitize_text(answer)}.")
        return True

    def live_line(self, text: str) -> None:
        """Una línea de una herramienta que todavía corre (`output.live`)."""
        self.streamed = True
        self.term.raw("    " + tr_output(sanitize_text(text)))

    def running(self, tool: Tool) -> None:
        if tool.manifest["timeout_seconds"] >= 300:
            self.term.write("    Puede tardar. Ctrl+C la corta y volvés a MIIA.")

    def confirm(self, tool, values, reason):
        shown = "".join(f" {k}={v}" for k, v in values.items())
        for dev in device_values(tool, values):
            self.term.write(f"    dispositivo: {describe_device(dev)}")
        if getattr(tool, "source", None) is not None:
            self.term.warn(f"{tool.script.name} es un script que agregaste vos: puede hacer cualquier cosa"
                           + (" como root" if tool.manifest["privilege"] == "root" else ""))
        answer = self.term.ask(f"¿Autorizás {tool.id}{shown}? ({reason}) [s/N]: ")
        return (answer or "").lower() in i18n.YES

    def confirm_strong(self, tool, values, reason):
        self.term.warn(f"OPERACIÓN DE ALTO RIESGO: {tool.id} — {reason}")
        # Se escribe el dispositivo afectado, sea cual sea el nombre del parámetro (antes
        # solo se miraba "device" y grub_repair, que usa "disk", pedía el id de la herramienta).
        devices = device_values(tool, values)
        for dev in devices:
            self.term.warn(f"  dispositivo afectado: {describe_device(dev)}")
        expected = devices[0] if devices else tool.id
        answer = self.term.ask(f"Para continuar escribí exactamente '{expected}': ")
        return answer == expected

    def preauthorize_sudo(self):
        self.term.warn("Este paso necesita root. Si sudo pide la contraseña, la recibe sudo: MIIA no la ve.")
        return preauthorize_sudo_interactive(self.sudo_path)

    def show_result(self, tool, result):
        status = result["status"]
        line = f"{tool.id}: {status} ({result['duration_ms']} ms)"
        (self.term.ok if status == "ok" else self.term.bad)(line)
        summary = summarize(tool, result)
        for key, value in summary:
            self.term.write(f"    {key}: {sanitize_text(str(value))}")
        if summary:
            lines = []
        elif result.get("parsed") is not None:
            show = tr if tool.id in PRESENTERS else str
            lines = [show(sanitize_text(ln)) for ln in present(tool.id, result["parsed"])]
        else:
            lines = sanitize_text(result["stdout"]).rstrip().splitlines()
        if lines and not self.streamed:
            for ln in preview(lines):
                self.term.raw("    " + tr_output(ln))
        err = sanitize_text(result["stderr"]).strip()
        if err and status != "ok":
            self.term.raw("    " + tr(tr_output(err.splitlines()[-1])))
        self.streamed = False
        if result["truncated"]:
            self.term.warn("la salida superó el límite y se truncó")

    def notify(self, message):
        self.term.warn(message)


class App:
    def __init__(self, session: Session, term: Terminal, data_dir: Path, integrity=None, user_problems=()):
        self.s = session
        self.t = term
        self.data_dir = data_dir
        self.integrity = integrity
        self.user_problems = user_problems  # herramientas propias que no se pueden usar (ADR 0029)
        self.rules = RulesBackend(session.registry.intents, english.KEYWORDS)
        self.report_saved = False
        self.memory_view = MemoryView(session, term)
        self.ai = AiView(session, term)
        # Comando a ejecutar después de cerrar MIIA (ADR 0019); lo lanza __main__.
        self.handoff: handoff_mod.Handoff | None = None
        self.leaving = False
        self.env = os.environ
        self.ask_language = False   # nadie eligió idioma todavía en esta unidad

    # --- pantallas ---------------------------------------------------------------------
    def integrity_line(self) -> None:
        check = self.integrity
        if check is None or check.status == "unsigned":
            return
        if check.status == "ok":
            self.t.ok(f"Firma del runtime: verificada · huella {check.fingerprint}")
            self.t.write("  (compará la huella con la que tenés anotada fuera del USB)")
            return
        self.t.warn("Firma del runtime: NO VERIFICADA. Solo se permiten lecturas sin privilegios.")
        for problem in check.problems[:5]:
            self.t.write(f"  - {sanitize_text(problem)}")
        if len(check.problems) > 5:
            self.t.write(f"  - y {len(check.problems) - 5} más")
        if check.fingerprint:
            self.t.write(f"  huella de la clave encontrada: {check.fingerprint}")

    def banner(self) -> None:
        ctx = self.s.context
        hw, boot = ctx["hardware"], ctx["boot"]
        reg = self.s.registry
        available = sum(1 for tl in reg.tools.values() if reg.availability(tl, ctx).status == "available")
        yn = {True: "sí", False: "no", None: "?"}
        self.t.write(self.t.style(f"MIIA SysToolkit v{__version__}", "1"))
        self.t.ok(f"Sistema detectado: {ctx['os']['name'] or 'desconocido'} (adaptador {ctx['adapter']})")
        self.t.ok(f"Kernel: {ctx['kernel']['release']} {ctx['kernel']['machine']}")
        self.t.ok(f"CPU: {hw['cpu_model'] or 'no detectada'} ({hw['cpu_threads'] or '?'} hilos)")
        self.t.ok(f"RAM: {hw['mem_total_mb'] or '?'} MB ({hw['mem_available_mb'] or '?'} MB disponibles)")
        self.t.ok(f"Live: {yn[boot['live']]} · Persistencia: {yn[boot['persistence']]} · Ventoy: {yn[boot['ventoy']]}")
        self.t.ok(f"Herramientas disponibles: {available}/{len(reg.tools)}")
        own = sum(t.is_user for t in reg.tools.values())
        if own:
            self.t.ok(f"Incluye {own} {'propia' if own == 1 else 'propias'} del usuario: MIIA no revisó qué hacen")
        for problem in self.user_problems:
            self.t.warn(f"Herramienta propia sin usar: {sanitize_text(problem)}")
        self.integrity_line()
        store = self.s.store
        if store is not None and store.status.mode == "persistent":
            self.t.ok("Base de datos: conectada · Memoria persistente: disponible")
        elif store is not None:
            self.t.warn(f"Memoria persistente: {store.status.describe()}")
        else:
            self.t.warn("Memoria persistente: no configurada")
        ok, line = self.ai.banner_line()
        (self.t.ok if ok else self.t.warn)(line)
        for lim in ctx.get("limitations", []):
            self.t.warn(lim)
        self.t.ok("Estado: operativo")

    def list_tools(self) -> list[Tool]:
        tools = self.s.registry.ordered()
        for i, tool in enumerate(tools, 1):
            av = self.s.registry.availability(tool, self.s.context)
            # Solo se marca lo que no se puede usar: «[disponible]» en cada una partía las líneas.
            state = "" if av.status == "available" else f"  [no disponible: {av.reason}]"
            self.t.write(f"  {i:2}. {tool.id:32} {tool.risk}  {tool.manifest['summary']['es']}{state}")
        return tools

    def list_intents(self) -> None:
        width = max(60, min(shutil.get_terminal_size((80, 24)).columns, 100)) - 1
        reg, ctx = self.s.registry, self.s.context
        groups: dict[str, list[tuple[str, dict]]] = {}
        for intent_id, entry in reg.intents.items():
            groups.setdefault(intent_id.split(".", 1)[0], []).append((intent_id, entry))
        order = [a for a in AREAS if a in groups] + sorted(a for a in groups if a not in AREAS)
        self.t.write("Lo que MIIA sabe resolver. Escribilo con tus palabras, por ejemplo:")
        for area in order:
            self.t.write("")
            self.t.raw(self.t.style(tr(AREAS.get(area, area.capitalize())), "1"))
            for intent_id, entry in sorted(groups[area], key=lambda ie: ie[1]["summary"]["es"]):
                tools = [reg.tools[t] for t in entry["tools"] if t in reg.tools]
                notes = []
                if any(t.risk != "R0" for t in tools):
                    notes.append("pide autorización")
                if tools and not any(reg.availability(t, ctx).status == "available" for t in tools):
                    notes.append("no disponible en este entorno")
                head = "  • " + tr(entry["summary"]["es"]) + (f" [{', '.join(tr(n) for n in notes)}]" if notes else "")
                self.t.raw(textwrap.fill(head, width, subsequent_indent="    "))
                in_english = i18n.language() == "en"
                words = english.KEYWORDS.get(intent_id, entry["keywords"]) if in_english else entry["keywords"]
                examples = [k for k in words if "*" not in k and " t " not in k]
                examples = (sorted(examples, key=lambda k: " " not in k) if in_english else examples)[:3]
                if examples:
                    line = ("    try: " + ", ".join(f'"{k}"' for k in examples) if in_english
                            else "    probá: " + ", ".join(f"«{k}»" for k in examples))
                    self.t.raw(textwrap.fill(line, width, subsequent_indent="           "))
        self.t.write("")
        self.t.write("Para elegir una herramienta a mano: /experto. Identificadores técnicos: /herramientas.")

    def expert(self, choice: str = "") -> None:
        tools = self.s.registry.ordered()
        if not choice:
            # Siempre con la lista: mostrarla solo la primera vez parecía una falla (2026-12-13, equipo
            # real). Quien ya sabe el número escribe «/experto 23» y no la ve.
            self.list_tools()
            self.t.write("  (la próxima, con el número vas directo: /experto 23)")
            choice = self.t.ask("Número de herramienta (vacío cancela): ") or ""
        for _ in range(3):
            if not choice:
                return
            if is_command(choice):
                self.t.pending = choice
                return
            if choice.isdigit() and 1 <= int(choice) <= len(tools):
                break
            self.t.bad(f"elegí un número entre 1 y {len(tools)}")
            choice = self.t.ask("Número de herramienta (vacío cancela): ") or ""
        else:
            return
        self.s.handle_tool(tools[int(choice) - 1].id)
        self.hint_explain()
        self.offer_desktop()

    def environment(self) -> None:
        ctx = self.s.context
        for ev in ctx["boot"]["evidence"]:
            self.t.write(f"  evidencia: {ev}")
        portable = set(ctx["capabilities"].get("portable", ()))
        missing = sorted(n for n, p in ctx["capabilities"]["binaries"].items() if not p and n not in portable)
        self.t.write(f"  gestor de paquetes: {ctx['capabilities']['package_manager'] or 'no detectado'}")
        self.t.write(f"  python: {ctx['capabilities']['python_version']}")
        self.t.write(f"  uid: {ctx['privileges']['uid']} · sudo sin contraseña: {ctx['privileges']['sudo_noninteractive']}")
        self.t.write(f"  binarios ausentes: {', '.join(missing) or 'ninguno'}")
        if portable:
            self.t.write(f"  los trae la unidad (la distro no): {', '.join(sorted(portable))}")

    def persistence(self) -> None:
        store = self.s.store
        if store is None:
            self.t.write("  memoria persistente: no configurada")
            return
        st = store.status
        self.t.write(f"  estado: {st.describe()}")
        self.t.write(f"  esquema: v{st.schema_version or '?'} · SQLite {st.sqlite_version or '?'}")
        counts = store.counts()
        if counts:
            self.t.write("  registros: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
        # La huella anónima del equipo: con ella se ve si dos distros reconocen el mismo
        # equipo (docs/prueba-pc-real.md).
        host = getattr(self.s, "host_id", None)
        if host:
            self.t.write(f"  equipo (huella anónima): {sanitize_text(host)}")
        for row in store.recent_sessions(5):
            mark = " (esta)" if row["id"] == self.s.session_id else ""
            where = sanitize_text(row["os_name"] or row["adapter"])
            other = " · otro equipo" if host and row.get("host_id") not in (None, host) else ""
            self.t.write(f"  sesión {row['id']}{mark}: {row['started_at']} · {where}"
                         f" · {row['status']} · {row['executions']} pasos{other}")

    def set_language(self, rest: str) -> None:
        code = i18n.find_language(rest)
        if code is None:
            self.t.warn("Idiomas: /idioma es (español) o /idioma en (English)")
            return
        i18n.set_language(code)
        self.t.ok(f"Idioma: {i18n.LANGUAGES[code]}")
        if self.s.config.runtime_trusted and not self.s.detection.adapter.restrictive:
            try:
                i18n.save(install_root() / "config", code)
            except OSError as exc:
                self.t.warn(f"no se pudo guardar el idioma en la unidad ({exc.strerror or exc}): vale solo para esta sesión")

    def history(self) -> None:
        if not self.s.entries:
            self.t.write("  (sin operaciones todavía)")
        for i, entry in enumerate(self.s.entries, 1):
            statuses = ", ".join(f"{r['tool_id']}={r['status']}" for r in entry["results"]) or "sin pasos"
            self.t.write(f"  {i}. {entry['plan']['intent']}: {statuses}")

    def save_report(self) -> None:
        if not self.s.entries:
            self.t.warn("todavía no hay operaciones para informar")
            return
        report = build_report(self.s.session_id, host_fingerprint(self.s.probe), self.s.context,
                              self.s.entries, redacted=self.s.config.redact)
        try:
            json_path, md_path = write_report(report, self.data_dir, self.s.config.excluded)
        except (OSError, ReportError) as exc:
            self.t.bad(f"no se pudo guardar el informe: {exc}")
            return
        self.report_saved = True
        self.t.ok(f"informe guardado: {md_path}")
        self.t.ok(f"datos: {json_path}")

    # --- bucle ---------------------------------------------------------------------------
    def capabilities(self) -> str:
        """Resumen de lo que MIIA puede hacer en ESTE entorno, por área (ADR 0012)."""
        reg, ctx = self.s.registry, self.s.context
        groups: dict[str, list[str]] = {}
        for intent_id, entry in reg.intents.items():
            tools = [reg.tools[t] for t in entry["tools"] if t in reg.tools]
            if any(reg.availability(t, ctx).status == "available" for t in tools):
                groups.setdefault(intent_id.split(".", 1)[0], []).append(entry["summary"]["es"].rstrip("."))
        lines = ["Soy MIIA, un asistente técnico que corre desde el USB, sin Internet. En este equipo puedo:"]
        for area in [a for a in AREAS if a in groups] + sorted(a for a in groups if a not in AREAS):
            examples = sorted(groups[area], key=len)[:2]
            lines.append(f"  • {AREAS.get(area, area.capitalize())}: {'; '.join(e[0].lower() + e[1:] for e in examples)}"
                         + (f" (y {len(groups[area]) - 2} más)" if len(groups[area]) > 2 else ""))
        lines.append("Pedímelo con tus palabras. Antes de ejecutar te muestro el plan y lo que necesite permiso lo pregunto.")
        lines.append("La lista completa está en /intenciones; lo que no hago, preguntame «qué no podés hacer».")
        return "\n".join(lines)

    def say(self, text: str) -> None:
        for i, line in enumerate(text.splitlines()):
            self.t.write(("MIIA: " if i == 0 else "") + line)

    def handle_text(self, text: str) -> None:
        # Charla (saludos, gracias, qué podés hacer): respuesta inmediata, sin modelo (ADR 0012).
        kind = smalltalk.classify(text)
        if kind == "commands":
            self.t.write(HELP)
            return
        if kind == "tools":
            self.expert()
            return
        if kind == "ai_help":
            self.say("la IA ya está activa. /ia muestra el estado y /ia detener la apaga." if self.ai.active
                     else smalltalk.AI_HELP)
            return
        if kind is not None:
            self.say(smalltalk.reply(kind, self.capabilities()))
            return
        # «resetear la compu» es /reiniciar dicho con otras palabras: también pide confirmación.
        action = smalltalk.power_request(text)
        if action is not None:
            self.power(action)
            return
        # Formatear o borrar: MIIA no lo hace, con o sin IA (el modelo lo mandaba a una
        # herramienta de solo lectura y las reglas al resumen de discos).
        if is_refused(text):
            self.say(REFUSED_REPLY)
            return
        intent = self.interpret(text)
        if intent["intent"] == "chat":
            self.s.audit.record("chat", source=intent["source"])
            for i, part in enumerate(intent["reply"].splitlines()):
                self.t.raw(("MIIA: " if i == 0 else "") + part)
            self.t.write("      (respuesta de la IA: puede equivocarse; no ejecuta nada)")
            if self.ai.rules_first:
                self.t.write("      Si querías que revise algo del equipo, pedímelo con otras palabras "
                             "o mirá /intenciones.")
            return
        if intent["intent"] == "none":
            self.t.write("MIIA: no encontré una tarea que coincida. Probá /intenciones o /experto.")
            return
        if intent["intent"] == "clarify":
            self.t.write(f"MIIA: {intent['question']}")
            return
        self.memory_view.offer_references(intent, text)
        self.s.handle_intent(intent, text)
        self.memory_view.after_run()
        self.hint_explain()
        self.offer_desktop()

    def interpret(self, text: str) -> dict:
        """Con la IA activa interpreta el modelo; si falla o no está, las reglas (ADR 0010).
        Con un modelo chico la tarea la eligen siempre las reglas (ADR 0025): la IA solo ve lo que
        no reconocen, y lo único que puede hacer es conversar (ADR 0027)."""
        if self.ai.rules_first:
            intent = self.by_rules(text)
            if intent["intent"] != "none":
                return intent
        return self.ai.parse(text) or self.by_rules(text)

    def by_rules(self, text: str) -> dict:
        intent = self.rules.parse(text)
        if intent["intent"] != "none":
            for typed, meant in self.rules.typos(text).items():
                self.t.write(f"MIIA: entendí «{meant}» donde escribiste «{typed}».")
        return intent

    def hint_explain(self) -> None:
        if self.ai.active and explainable(self.s.entries[-1] if self.s.entries else None):
            self.t.write("MIIA: escribí /explicar si querés que la IA te explique este resultado.")

    def offer_desktop(self) -> None:
        """Tras instalar un escritorio en el live, ofrece cerrar MIIA y abrirlo (ADR 0019)."""
        desktop = handoff_mod.installed_desktop(self.s.entries[-1] if self.s.entries else None)
        if desktop is None or not self.s.config.runtime_trusted:
            return
        ctx = self.s.context
        plan = handoff_mod.plan_desktop(desktop, self.s.probe, self.env, uid=ctx["privileges"]["uid"],
                                        sudo=ctx["capabilities"]["binaries"].get("sudo"))
        if plan is None:
            return
        self.t.write(f"MIIA: para que aparezca {handoff_mod.NAMES[desktop]} hay que {plan.description}.")
        if plan.warning:
            self.t.warn(plan.warning)
        answer = self.t.ask("¿Lo hago ahora? MIIA se cierra antes (te ofrece guardar el informe) [S/n]: ")
        if answer is not None and answer.lower() in ("n", "no"):
            self.t.write("MIIA: dale. Cuando quieras, salí con «salir» y seguí lo que dice el resultado.")
            return
        self.handoff, self.leaving = plan, True
        self.s.audit.record("handoff", argv=plan.argv, desktop=desktop)

    def power(self, action: str) -> None:
        ctx = self.s.context
        plan = handoff_mod.plan_power(action, self.s.probe, self.env, uid=ctx["privileges"]["uid"],
                                      sudo=ctx["capabilities"]["binaries"].get("sudo"))
        if plan is None:
            self.t.bad(f"no encontré cómo {handoff_mod.POWER[action][1]} desde acá: usá el menú del sistema")
            return
        if plan.warning:
            self.t.warn(plan.warning)
        answer = self.t.ask(f"¿{action.capitalize()} el equipo? MIIA se cierra antes (te ofrece guardar el informe) [s/N]: ")
        if (answer or "").lower() not in i18n.YES:
            self.t.write("MIIA: no hago nada.")
            return
        self.handoff, self.leaving = plan, True
        self.s.audit.record("handoff", argv=plan.argv, power=action)

    def run(self) -> int:
        try:
            return self._run()
        finally:
            self.ai.stop()  # nunca queda un llama-server huérfano, ni con Ctrl+C

    def _run(self) -> int:
        if self.ask_language:
            self.t.raw("English: /language en")
        self.banner()
        self.ai.offer()
        self.t.write("\nMIIA: ¿Qué necesitás hacer? (/ayuda para ver los comandos; salir para terminar)")
        commands = {
            "/ayuda": lambda: self.t.write(HELP),
            "/herramientas": self.list_tools,
            "/intenciones": self.list_intents,
            "/entorno": self.environment,
            "/historial": self.history,
            "/persistencia": self.persistence,
            "/informe": self.save_report,
            "/explicar": lambda: self.ai.explain(self.s.entries[-1] if self.s.entries else None),
        }
        while not self.leaving:
            line, self.t.pending = self.t.pending or self.t.ask("\nUsuario> "), None
            if line is None or is_exit(line):
                break
            if not line:
                continue
            word = english.canonical(line.strip().lower())
            if word in POWER_WORDS:
                self.power(POWER_WORDS[word])
                continue
            if line.startswith("/"):
                line = english.canonical(line)
                name, _, rest = line.partition(" ")
                name = name.lower()
                if name == "/memoria":
                    self.memory_view.command(rest)
                    continue
                if name == "/experto":
                    self.expert(rest.strip())
                    continue
                if name == "/idioma":
                    self.set_language(rest)
                    continue
                if name == "/ia":
                    self.ai.command(rest)
                    continue
                action = commands.get(name)
                if action is None:
                    self.t.bad("comando desconocido; /ayuda")
                else:
                    action()
                continue
            self.handle_text(line)
        if self.s.entries and not self.report_saved:
            answer = self.t.ask("¿Guardar el informe de la sesión antes de salir? [S/n]: ")
            if answer is None or answer.lower() not in ("n", "no"):
                self.save_report()
        if self.handoff is not None:
            self.t.write(f"MIIA: hasta luego. Ahora voy a {self.handoff.description}.")
        elif self.env.get("DISPLAY") or self.env.get("WAYLAND_DISPLAY"):
            self.t.write("MIIA: hasta luego.")
        else:
            self.t.write("MIIA: hasta luego. Volvés a la consola (para apagar el equipo: poweroff).")
        return 0
