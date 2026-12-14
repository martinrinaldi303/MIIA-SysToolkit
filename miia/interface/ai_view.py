"""`/ia` en la TUI: estado, arranque a pedido y caída a reglas (ADR 0010).

La IA es opcional. Mientras no esté activa, o si falla, el texto lo interpreta el
backend de reglas, como en el MVP. Arrancarla verifica los hashes del catálogo (lee el
modelo entero, lento desde USB 2.0) y levanta `llama-server` solo en 127.0.0.1.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from miia.ai import model_manager as mm
from miia.ai import explainer
from miia.ai.llm_backend import LlmBackend, LlmError

AI_HELP = """/ia             estado de la IA local (modelo, perfil, motivo si no está)
/ia iniciar     verifica el modelo y arranca llama-server (unos minutos desde la unidad)
/ia detener     detiene el servidor; MIIA sigue con reglas
/explicar       la IA explica el resultado de la última operación"""

# Perfiles de modelo que no alcanzan para elegir la tarea entre medio centenar: la eligen
# siempre las reglas (ADR 0025) y la IA solo conversa y explica (ADR 0027).
RULES_FIRST = ("lite",)


class AiView:
    def __init__(self, session, term, *, catalog_loader=mm.load_catalog, server_factory=mm.LlamaServer,
                 root=None, models=None, proc_root=Path("/proc")):
        self.s = session
        self._proc_root = proc_root
        self.t = term
        self._load_catalog = catalog_loader
        self._server_factory = server_factory
        self._root, self._models = root, models
        self.server = None
        self.backend: LlmBackend | None = None
        self.selection: mm.Selection | None = None

    # --- estado ------------------------------------------------------------------------
    def plan(self) -> tuple[mm.Selection | None, str]:
        try:
            catalog = self._load_catalog()
        except mm.ModelError as exc:
            return None, str(exc)
        return mm.plan_model(catalog, self.s.context, self._root, self._models)

    @property
    def active(self) -> bool:
        return self.backend is not None and self.server is not None and self.server.running

    @property
    def rules_first(self) -> bool:
        """Con un modelo chico, la tarea la eligen las reglas (ADR 0025). Cuenta el modelo en
        uso y no la RAM: un equipo grande con solo el Lite instalado también usa el Lite."""
        return self.active and self.selection.model.profile in RULES_FIRST

    def banner_line(self) -> tuple[bool, str]:
        if self.active:
            return True, (f"IA local: activa ({self.selection.model.name}, perfil {self.selection.profile.name}, "
                          f"{self._device_text(self.server)})")
        selection, reason = self.plan()
        if selection is None:
            return False, f"IA local: no disponible ({reason}); se usan reglas y modo experto"
        compat = f", con {' y '.join(selection.compat)} de la unidad" if selection.compat else ""
        return False, (f"IA local: disponible ({selection.model.name}, perfil {selection.profile.name}{compat}); "
                       "se activa con /ia iniciar")

    # --- comandos ----------------------------------------------------------------------
    def command(self, args: str) -> None:
        sub = args.strip().lower()
        if sub in ("", "estado"):
            ok, line = self.banner_line()
            (self.t.ok if ok else self.t.warn)(line)
        elif sub == "iniciar":
            self.start()
        elif sub == "detener":
            self.stop()
            self.t.ok("IA local detenida; sigo con reglas")
        elif sub == "ayuda":
            self.t.write(AI_HELP)
        else:
            self.t.bad("subcomando desconocido; /ia ayuda")

    def start(self) -> None:
        if self.active:
            self.t.ok("la IA local ya está activa")
            return
        selection, reason = self.plan()
        if selection is None:
            self.t.warn(f"no se puede iniciar la IA local: {reason}")
            return
        if not self._confirm_alone():
            return
        size_mb = selection.model.size_bytes // (1024 * 1024)
        began = step = time.monotonic()

        def lap() -> str:
            nonlocal step
            now = time.monotonic()
            took, step = now - step, now
            return f"{took:.0f} s"

        def progress(done: int, total: int) -> None:
            self.t.write(f"     {100 * done // total}%")

        self.t.write(f"MIIA: 1/3 verifico {selection.model.name} ({size_mb} MB) contra el catálogo…")
        try:
            mm.verify(selection, progress=progress)
            self.t.write(f"     verificado ({lap()})")
            threads = mm.server_threads(self.s.context["hardware"].get("cpu_threads"))
            server = self._server_factory(selection.binary_path, selection.model_path, selection.profile.ctx_size, libs=selection.lib_paths,
                                          threads=threads, gpu=selection.gpu_ready)
            self.t.write("MIIA: 2/3 cargo el modelo en memoria…")
            server.start()
            self.t.write(f"     cargado ({lap()}) · {self._device_text(server)}")
            if getattr(server, "gpu_note", None):
                self.t.write(f"     {server.gpu_note}")
        except (mm.ModelError, OSError) as exc:
            self.t.bad(f"no se pudo iniciar la IA local: {exc}")
            return
        backend = LlmBackend(server, self.s.registry, self.s.context,
                             chat_only=selection.model.profile in RULES_FIRST)
        self.t.write("MIIA: 3/3 preparo el modelo (la primera respuesta es la más lenta)…")
        try:
            backend.warm_up()
        except LlmError as exc:
            server.stop()
            self.t.bad(f"la IA local no respondió al prepararla ({exc}); sigo con reglas")
            return
        self.t.write(f"     listo ({lap()}; total {time.monotonic() - began:.0f} s)")
        self.server, self.selection = server, selection
        self.backend = backend
        m = selection.model
        if self.s.store is not None:
            self.s._store_call(self.s.store.record_model, self.s.session_id, m.name, m.file, m.sha256,
                               m.profile, m.quantization, m.license)
        self.s.audit.record("ai_started", model=m.file, sha256=m.sha256, profile=selection.profile.name,
                            device=self._device_text(server))
        self.t.ok(f"IA local activa: {m.name} (perfil {selection.profile.name}, {self._device_text(server)})")
        if self.rules_first:
            self.t.write("     Es un modelo chico: la tarea la eligen las reglas. La IA conversa y hace /explicar, "
                         "pero no elige tareas.")

    @staticmethod
    def _device_text(server) -> str:
        device = getattr(server, "device", None)
        if device is None:
            return "en CPU"
        return f"en GPU: {device.name}"

    def _confirm_alone(self) -> bool:
        """Si otra MIIA (otra terminal) ya tiene su IA cargada, avisar antes de cargar otra."""
        others = mm.other_servers(self._proc_root, own_pid=os.getpid())
        if not others:
            return True
        total = sum(mb for _, mb in others)
        self.t.warn(f"ya hay {len(others)} IA de MIIA corriendo (otra terminal), usando {total} MB de RAM. "
                    "Cargar otra puede dejar el equipo sin memoria.")
        answer = self.t.ask("¿Cargo otra igual? Lo recomendable es usar la otra terminal. [s/N]: ")
        if (answer or "").strip().lower() in ("s", "si", "sí", "y", "yes"):
            return True
        self.t.write("MIIA: no cargo otra IA; sigo con reglas (podés usar la otra terminal)")
        return False

    def offer(self) -> None:
        """Al arrancar: si hay un modelo usable, ofrece activarlo sin tener que saber /ia."""
        if self.active:
            return
        selection, _ = self.plan()
        if selection is None:
            return
        answer = self.t.ask(f"\n¿Activo la IA local ({selection.model.name})? Tarda unos minutos; "
                            "mientras tanto no se puede escribir. [S/n]: ")
        if answer is None or answer.strip().lower() in ("", "s", "si", "sí", "y", "yes"):
            self.start()
        else:
            self.t.write("MIIA: sigo con reglas; la activás cuando quieras con /ia iniciar")

    def stop(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.s.audit.record("ai_stopped")
        self.server = self.backend = self.selection = None

    # --- explicación de resultados (ADR 0011) ---------------------------------------------
    def explain(self, entry: dict | None) -> None:
        if not explainer.explainable(entry):
            last = entry["results"][-1]["status"] if entry and entry["results"] else None
            self.t.warn({"cancelled": "la última operación se canceló: no hay un resultado para explicar",
                         "denied": "la última operación no se ejecutó: no hay un resultado para explicar",
                         }.get(last, "todavía no hay un resultado para explicar"))
            return
        if not self.active:
            self.t.warn("la explicación la hace la IA local: activala con /ia iniciar")
            return
        self.t.write("MIIA: la IA está leyendo el resultado… (en un equipo lento puede tardar varios minutos)")
        try:
            text, nxt = explainer.explain(self.server, self.s.registry, self.backend.allowed, entry,
                                          ctx_size=self.selection.profile.ctx_size)
        except LlmError as exc:
            self.s.audit.record("llm_error", error=str(exc)[:300], during="explain")
            if "timed out" in str(exc):
                self.t.warn("la IA no llegó a explicarlo en 5 minutos: este equipo es muy lento para esto. "
                            "El resultado completo está arriba y en /informe")
            else:
                self.t.warn(f"la IA local no pudo explicar el resultado ({exc})")
            if not self.server.running:
                self.stop()
            return
        self.s.audit.record("explained", tools=[r["tool_id"] for r in entry["results"]], next=nxt)
        self.t.write("\nExplicación de la IA (puede equivocarse; no ejecuta nada):")
        for line in text.splitlines():
            self.t.write("  " + line)
        if nxt:
            self.t.write("Para seguir, podés pedir:")
            for intent_id in nxt:
                self.t.write(f"  • {self.s.registry.intents[intent_id]['summary']['es']}")

    # --- interpretación ------------------------------------------------------------------
    def references(self, text: str) -> list[str]:
        """Experiencias relacionadas como contexto NO confiable para el modelo."""
        memory = self.s.memory
        if memory is None:
            return []
        experiences, _ = memory.recall(intent=None, request=text, context=self.s.context,
                                       host_id=self.s.host_id, session_id=self.s.session_id)
        refs = []
        for exp in experiences:
            line = f"Pedido: {exp.problem}. Intención: {exp.intent}. Observado: {exp.summary}."
            verified = [s["description"] for s in exp.solutions if s.get("state") == "verified"]
            if verified:
                line += f" Solución verificada por el usuario: {verified[0]}."
            refs.append(line)
        return refs

    def parse(self, text: str) -> dict | None:
        """Intent del modelo, o None si hay que caer a reglas (ya avisado)."""
        if not self.active:
            return None
        # En equipos lentos el modelo tarda; se avisa para que nadie escriba encima.
        self.t.write("MIIA: pensando…")
        try:
            # El modelo chico solo conversa: los recuerdos son de tareas y lo confunden.
            intent = self.backend.parse(text, None if self.backend.chat_only else self.references(text))
        except LlmError as exc:
            self.s.audit.record("llm_error", error=str(exc)[:300])
            self.t.warn(f"la IA local no dio una respuesta válida ({exc}); uso reglas")
            if not self.server.running:
                self.stop()
            return None
        return intent
