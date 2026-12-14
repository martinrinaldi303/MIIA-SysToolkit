"""Orquestador: Intent → Plan → política → parámetros → confirmación → ejecución → auditoría/memoria.

Es el único camino hacia `executor.execute`. La interfaz (TUI o tests) solo aporta
las interacciones a través de `UserInterface`; no puede saltear la política.
"""

from __future__ import annotations

import hashlib
import secrets
import subprocess
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from miia.core.arguments import ArgumentError, condition_met, validate_args
from miia.core.audit import AuditLog, utc_now
from miia.core.config import Config
from miia.core.context_detector import Detection
from miia.core.executor import Interpreters, execute
from miia.core.integrity import RuntimeGuard
from miia.core.inventory import (MORE_ACTION, MOUNT_ACTION, UP_ACTION, Option, browse_options,
                                 device_mountpoint, mount_table, options_for, value_problem)
from miia.core.planner import PlanError, plan_for_intent, plan_for_tool
from miia.core.policy_engine import CONFIRM, CONFIRM_STRONG, DENY
from miia.core.probe import Probe
from miia.core.tool_registry import Registry, Tool

if TYPE_CHECKING:
    from miia.database.database_manager import Store
    from miia.memory.memory_manager import MemoryManager

MAX_PARAM_ATTEMPTS = 3  # respuestas inválidas por herramienta
MAX_QUESTIONS = 30     # tope de vueltas, para que nunca quede en un ciclo
MAX_BROWSE = 300       # ídem, al recorrer carpetas para elegir un archivo
MOUNT_TOOL = "storage.mount"
NO_MOUNT_OFFER = {"storage.mount", "storage.unmount"}


class UserInterface(Protocol):
    def show_plan(self, plan: dict, announce: str | None) -> None: ...
    # options: lo que se encontró en el equipo para elegir con un número (None: no hay lista).
    def ask_param(self, tool: Tool, param: dict, error: str | None,
                  options: list[Option] | None) -> str | None: ...
    def confirm(self, tool: Tool, values: dict[str, str], reason: str) -> bool: ...
    def confirm_strong(self, tool: Tool, values: dict[str, str], reason: str) -> bool: ...
    def preauthorize_sudo(self) -> bool: ...
    def show_result(self, tool: Tool, result: dict) -> None: ...
    def notify(self, message: str) -> None: ...


def _not_run(plan_id: str, step: int, tool_id: str, status: str, reason: str) -> dict:
    """ExecutionResult para un paso que no llegó a ejecutarse (denegado, cancelado...)."""
    return {"plan_id": plan_id, "step": step, "tool_id": tool_id, "status": status,
            "exit_code": None, "started_at": utc_now(), "duration_ms": 0, "argv": [],
            "elevated": False, "stdout": "", "stderr": reason, "truncated": False,
            "stdout_sha256": hashlib.sha256(b"").hexdigest()}


@dataclass
class Session:
    registry: Registry
    detection: Detection
    config: Config
    probe: Probe
    audit: AuditLog
    ui: UserInterface
    session_id: str = field(default_factory=lambda: secrets.token_hex(6))
    entries: list[dict] = field(default_factory=list)
    sudo_ready: bool = False
    # Memoria persistente (ADR 0009). None = sin base (p. ej. tests que no la usan).
    store: Store | None = None
    host_id: str | None = None
    last_experience_id: int | None = None
    # Runtime firmado (ADR 0014): cada herramienta corre desde una copia verificada en RAM.
    guard: RuntimeGuard | None = None
    _memory: MemoryManager | None = field(default=None, repr=False)
    _mounting: bool = field(default=False, repr=False)

    @property
    def context(self) -> dict:
        return self.detection.context

    @property
    def memory(self) -> MemoryManager | None:
        if self.store is None:
            return None
        if self._memory is None or self._memory.store is not self.store:
            from miia.memory.memory_manager import MemoryManager
            self._memory = MemoryManager(self.store, self.config.excluded)
        return self._memory

    def _interpreters(self) -> Interpreters:
        binaries = self.context["capabilities"]["binaries"]
        return Interpreters(bash=binaries.get("bash"), sudo=binaries.get("sudo"))

    def _block_device_exists(self, device: str) -> bool:
        name = device.rsplit("/", 1)[-1]
        return self.probe.exists(f"/sys/class/block/{name}")

    def _dir_exists(self, path: str) -> bool:
        # Las sondas de los tests (FakeProbe) pueden no tener is_dir: ahí no se verifica.
        is_dir = getattr(self.probe, "is_dir", None)
        return is_dir(path) if is_dir is not None else True

    def _file_exists(self, path: str) -> bool:
        is_file = getattr(self.probe, "is_file", None)
        return is_file(path) if is_file is not None else True

    # --- ciclo de vida y memoria -----------------------------------------------------
    def start(self, host_id: str, miia_version: str) -> None:
        """Registra el entorno, las herramientas disponibles y abre la sesión en la base."""
        self.host_id = host_id
        if self.store is None:
            return
        tools = [(tool, self.registry.availability(tool, self.context))
                 for tool in sorted(self.registry.tools.values(), key=lambda tl: tl.id)]
        self._store_call(self.store.begin_session, self.session_id, self.context, host_id, miia_version, tools)

    def close(self) -> None:
        if self.store is None:
            return
        self._store_call(self.store.end_session, self.session_id)
        self.store.close()

    def _store_call(self, fn, *args):
        """La memoria nunca interrumpe una operación: un dato rechazado se audita y un
        problema de la unidad deja el almacén degradado (con aviso, una sola vez)."""
        from miia.database.database_manager import StoreRejected
        try:
            value = fn(*args)
        except StoreRejected as exc:
            self.audit.record("store_rejected", error=str(exc))
            value = None
        warning = self.store.pop_warning() if self.store is not None else None
        if warning:
            self.audit.record("store_warning", message=warning)
            self.ui.notify(warning)
        self.notify_audit_warning()
        return value

    def notify_audit_warning(self) -> None:
        warning = self.audit.pop_warning()
        if warning:
            self.ui.notify(warning)

    # --- entradas -------------------------------------------------------------------
    def handle_intent(self, intent: dict, request: str | None) -> dict | None:
        self.audit.record("intent", intent=intent)
        try:
            plan = plan_for_intent(intent, self.registry, self.context, self.config)
        except PlanError as exc:
            self.ui.notify(str(exc))
            self.audit.record("plan_error", error=str(exc))
            return None
        announce = self.registry.intents[intent["intent"]].get("announce")
        return self._run_plan(plan, intent, request, announce)

    def handle_tool(self, tool_id: str, args: dict | None = None) -> dict | None:
        intent = {"intent": tool_id, "args": dict(args or {}), "source": "manual", "confidence": 1.0}
        self.audit.record("intent", intent=intent)
        try:
            plan = plan_for_tool(tool_id, intent["args"], self.registry, self.context, self.config)
        except PlanError as exc:
            self.ui.notify(str(exc))
            return None
        return self._run_plan(plan, intent, None, None)

    # --- ejecución de un plan ----------------------------------------------------------
    def _resolve_values(self, tool: Tool, args: dict) -> dict[str, str] | None:
        raw = dict(args)
        asked = set(raw)  # lo que vino en la intención no se vuelve a preguntar
        error: str | None = None
        invalid = questions = steps = 0
        folder: dict[str, tuple[str, int]] = {}  # parámetro de archivo → (carpeta abierta, página)
        while questions < MAX_QUESTIONS and steps < MAX_BROWSE:
            questions += 1
            try:
                values, missing = validate_args(tool.parameters, raw,
                                                block_device_exists=self._block_device_exists,
                                                excluded=self.config.excluded,
                                                dir_exists=self._dir_exists,
                                                file_exists=self._file_exists)
                problems = [f"{p['name']}: {why}" for p in tool.parameters if p["name"] in raw
                            and (why := value_problem(p, raw[p["name"]], values, tool.parameters, self.probe))]
                if problems:
                    raise ArgumentError(problems)
            except ArgumentError as exc:
                # Se descarta el valor inválido y se vuelve a preguntar.
                error = "; ".join(exc.errors)
                bad = [p["name"] for p in tool.parameters if any(e.startswith(p["name"] + ":") for e in exc.errors)]
                invalid += 1
                if not bad or invalid > MAX_PARAM_ATTEMPTS:
                    self.ui.notify(error if not bad else "demasiados intentos con valores inválidos")
                    return None
                for name in bad:
                    raw.pop(name, None)
                    asked.discard(name)
                continue
            # En el orden del manifiesto: los obligatorios que faltan y los opcionales que se
            # preguntan igual (ask_if), así lo que decide una condición se pregunta antes.
            pending = [p for p in tool.parameters if p["name"] in missing or (
                "ask_if" in p and p["name"] not in asked and condition_met(p["ask_if"], values))]
            if not pending:
                return values
            param = pending[0]
            name = param["name"]
            answer = self.ui.ask_param(tool, param, error, self._options(tool, param, values, folder.get(name)))
            error = None
            if answer is None:
                return None
            if param.get("path_kind") == "file" and self._browse(param, answer, folder):
                questions -= 1
                steps += 1
                continue
            if answer == MOUNT_ACTION and param["type"] == "path" and self._can_mount(tool):
                # La partición que se acaba de montar es la que se quería usar: se elige sola. Volver a
                # mostrar la lista hacía montarla una y otra vez (2026-12-13, equipo real).
                mounted = self._mount_for(param)
                if mounted and not (param.get("path_kind") == "file" and self._browse(param, mounted, folder)):
                    asked.add(name)
                    raw[name] = mounted
                continue
            asked.add(param["name"])
            if answer == "":
                if param["name"] in missing:
                    return None  # vacío en un obligatorio: cancela
                continue  # opcional: queda el valor por defecto
            raw[param["name"]] = answer
        self.ui.notify("demasiadas preguntas sin terminar de completar los parámetros")
        return None

    def _browse(self, param: dict, answer: str, folder: dict[str, tuple[str, int]]) -> bool:
        """Elegir una carpeta cuando hace falta un archivo la abre, en vez de dar error (2026-12-13,
        equipo real: la lista solo ofrecía carpetas y ninguna servía). La carpeta pasa por la misma
        validación que cualquier ruta: raíces permitidas, exclusiones y enlaces."""
        name = param["name"]
        here = folder.get(name)
        if here is not None and answer == MORE_ACTION:
            folder[name] = (here[0], here[1] + 1)
            return True
        if here is not None and answer == UP_ACTION:
            parent = here[0].rsplit("/", 1)[0]
            # Arriba del punto de montaje se vuelve a la lista de discos.
            if not parent or here[0] in {mp for _, mp, _ in mount_table(self.probe)}:
                folder.pop(name)
                return True
            answer = parent
        is_dir = getattr(self.probe, "is_dir", None)
        if not answer.startswith("/") or is_dir is None:
            return False
        try:
            values, _ = validate_args([{**param, "path_kind": "dir"}], {name: answer},
                                      block_device_exists=self._block_device_exists,
                                      excluded=self.config.excluded, dir_exists=is_dir)
        except ArgumentError:
            if answer == (here[0].rsplit("/", 1)[0] if here else None):
                folder.pop(name)
                return True
            return False
        folder[name] = (values[name], 0)
        return True

    def _options(self, tool: Tool, param: dict, values: dict[str, str],
                 browsing: tuple[str, int] | None = None) -> list[Option] | None:
        if browsing is not None:
            return browse_options(self.probe, browsing[0], browsing[1], self.config.excluded)
        options = options_for(param, self.probe, values, tool.parameters)
        if param["type"] == "path" and options is not None and self._can_mount(tool):
            options = [*options, Option(MOUNT_ACTION, "montar una partición ahora", action=True)]
        return options

    def _can_mount(self, tool: Tool) -> bool:
        mount = self.registry.tools.get(MOUNT_TOOL)
        return (mount is not None and tool.id not in NO_MOUNT_OFFER and not self._mounting
                and self.registry.availability(mount, self.context).status == "available")

    def _mount_for(self, param: dict) -> str | None:
        """Monta una partición en medio de otra operación. Devuelve dónde quedó, o None si no se montó."""
        self._mounting = True
        try:
            entry = self.handle_tool(MOUNT_TOOL, {"mode": param["mount_mode"]} if param.get("mount_mode") else {})
        finally:
            self._mounting = False
        done = entry["results"][0] if entry and entry["results"] else None
        if done is None or done["status"] != "ok" or "--device" not in done["argv"][:-1]:
            return None
        return device_mountpoint(self.probe, done["argv"][done["argv"].index("--device") + 1])

    def _run_plan(self, plan: dict, intent: dict, request: str | None, announce: str | None) -> dict:
        self.audit.record("plan", plan=plan)
        self.ui.show_plan(plan, announce)
        results = []
        steps = []
        self.last_experience_id = None
        for step in plan["steps"]:
            tool = self.registry.tools[step["tool_id"]]
            decision = step["decision"]
            n, pid = step["step"], plan["plan_id"]

            if decision["verdict"] == DENY:
                res = _not_run(pid, n, tool.id, "denied", decision["reason"])
            else:
                values = self._resolve_values(tool, step["args"])
                if values is None:
                    res = _not_run(pid, n, tool.id, "cancelled", "no se completaron los datos: no se ejecutó nada")
                elif decision["verdict"] == CONFIRM and not self.ui.confirm(tool, values, decision["reason"]):
                    res = _not_run(pid, n, tool.id, "cancelled", "el usuario no autorizó el paso")
                elif decision["verdict"] == CONFIRM_STRONG and not self.ui.confirm_strong(tool, values, decision["reason"]):
                    res = _not_run(pid, n, tool.id, "cancelled", "confirmación fuerte no superada")
                elif decision.get("elevate") and not self._ensure_sudo():
                    res = _not_run(pid, n, tool.id, "insufficient_privilege", "no se obtuvo autorización de sudo")
                else:
                    self.audit.record("approved", plan_id=pid, step=n, tool_id=tool.id, values=values,
                                      verdict=decision["verdict"])
                    getattr(self.ui, "running", lambda _tool: None)(tool)
                    res = execute(tool, values, plan_id=pid, step=n, elevate=bool(decision.get("elevate")),
                                  interpreters=self._interpreters(), guard=self.guard,
                                  default_max_bytes=self.config.default_max_bytes, notify=self.ui.notify,
                                  on_line=getattr(self.ui, "live_line", None))
            self.audit.record("result", plan_id=pid, step=n, tool_id=tool.id, status=res["status"],
                              exit_code=res["exit_code"], argv=res["argv"], elevated=res["elevated"],
                              stdout_sha256=res["stdout_sha256"], truncated=res["truncated"])
            self.ui.show_result(tool, res)
            exec_id = None
            if self.store is not None:
                exec_id = self._store_call(self.store.record_execution, self.session_id, intent, request, tool, res)
            steps.append((tool, res, exec_id))
            results.append(res)
        entry = {"request": request, "intent": intent, "plan": plan, "results": results}
        self.entries.append(entry)
        self._remember(intent, request, steps)
        return entry

    def _remember(self, intent: dict, request: str | None, steps: list) -> None:
        """Guarda lo ocurrido como experiencia observada (memoria episódica)."""
        memory = self.memory
        if memory is None:
            return
        from miia.memory.experience_collector import Step
        summary = self.registry.intents.get(intent["intent"], {}).get("summary", {}).get("es")
        self.last_experience_id = self._store_call(
            memory.remember, self.session_id, intent, request, summary, [Step(*s) for s in steps])
        if self.last_experience_id is not None:
            self.audit.record("experience", diagnostic_id=self.last_experience_id)

    def _ensure_sudo(self) -> bool:
        """Autorización de sudo vigente justo antes de un paso con root.

        sudo guarda la autorización por terminal y vence (5 minutos por defecto), así que lo que
        dijo la detección al arrancar puede no valer más (Fedora 45 live, 2026-12-11). Se prueba
        `sudo -n true` en el momento, desde la misma terminal que va a usar la herramienta; si no
        alcanza, `sudo -v` con la terminal del usuario. En Fedora live autoriza sin preguntar,
        porque liveuser no tiene contraseña.
        """
        sudo = self._interpreters().sudo
        rc = self.probe.run([sudo, "-n", "true"], timeout=10.0) if sudo else None
        if rc == 0:
            return True
        if rc is None and (self.context["privileges"]["sudo_noninteractive"] or self.sudo_ready):
            return True  # no se pudo probar (sondeo sin comandos): vale lo detectado o lo ya autorizado
        self.sudo_ready = self.ui.preauthorize_sudo()
        return self.sudo_ready


def preauthorize_sudo_interactive(sudo: str | None) -> bool:
    """`sudo -v` con la terminal del usuario: la contraseña la recibe sudo, nunca MIIA."""
    if not sudo:
        return False
    try:
        return subprocess.run([sudo, "-v"], check=False).returncode == 0
    except OSError:
        return False
