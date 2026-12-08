"""Comandos `/memoria` de la TUI y la oferta de experiencias anteriores.

Todo lo que viene de la base se muestra sanitizado: lo guardado proviene de pedidos,
salidas de herramientas y documentos, que son datos no confiables.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from miia.core.textsafe import sanitize_text
from miia.memory.memory_manager import USER_ERRORS, Experience, KnowledgeHit

if TYPE_CHECKING:
    from miia.core.session import Session
    from miia.interface.tui import Terminal

MEMORY_HELP = """Memoria persistente (/memoria <subcomando>):
  (vacío)              experiencias recientes de todas las sesiones y distros
  ver N                detalle de la experiencia #N y su evidencia
  buscar TEXTO         busca en experiencias y conocimiento
  confirmar N          el diagnóstico #N era correcto
  rechazar N           el diagnóstico #N era incorrecto (deja de ofrecerse)
  corregir N           anotar qué estaba mal en el diagnóstico #N
  solucion N           anotar una solución para la experiencia #N
  funciono S           la solución S funcionó: pasa a verificada y a conocimiento validado
  nofunciono S         la solución S no funcionó
  conocimiento         lista el conocimiento (validado, referencia, notas)
  leer K               muestra el conocimiento K
  nota                 agrega una nota (no validada)
  importar RUTA        importa un documento de texto como referencia
  olvidar K            borra el conocimiento K
  borrar-sesion ID     borra una sesión anterior y todo lo que se registró en ella"""

_REVIEW = {"confirmed": "confirmada", "corrected": "corregida", "unreviewed": "sin revisar",
           "rejected": "rechazada"}
_STATE = {"recommended": "recomendada", "executed": "aplicada", "verified": "VERIFICADA", "rejected": "no funcionó"}
_TRUST = {"validated": "validado", "reference": "referencia", "unvalidated": "nota sin validar"}


def _s(text) -> str:
    return sanitize_text(str(text)) if text is not None else ""


class MemoryView:
    def __init__(self, session: Session, term: Terminal):
        self.s = session
        self.t = term

    @property
    def memory(self):
        mem = self.s.memory
        return mem if mem is not None and mem.available else None

    # --- presentación -----------------------------------------------------------------
    def _line(self, exp: Experience) -> str:
        where = _s(exp.os_name or exp.adapter)
        verified = " · con solución verificada" if exp.verified_solutions else ""
        return (f"  #{exp.diagnostic_id} {exp.created_at[:10]} · {where} · {_s(exp.intent or '?')}"
                f" · {_REVIEW[exp.review]}{verified}: {_s(exp.problem)[:80]}")

    def show_experience(self, exp: Experience, evidence: list[dict] | None = None) -> None:
        self.t.write(f"  Experiencia #{exp.diagnostic_id} ({_REVIEW[exp.review]}) · {exp.created_at} · "
                     f"{_s(exp.os_name or exp.adapter)} · sesión {exp.session_id}")
        self.t.write(f"  Problema: {_s(exp.problem)}")
        self.t.write("  Lo observado:")
        for line in _s(exp.summary).splitlines():
            self.t.write(f"    {line}")
        if exp.correction:
            self.t.write(f"  Corrección del usuario: {_s(exp.correction)}")
        for sol in exp.solutions:
            self.t.write(f"  Solución {sol['id']} [{_STATE[sol['state']]}]: {_s(sol['description'])}")
        for ev in evidence or []:
            self.t.write(f"  evidencia: paso #{ev['execution_id']} {ev['tool_id']} → {ev['status']} ({ev['started_at']})")

    def _knowledge_line(self, hit: KnowledgeHit | dict) -> str:
        if isinstance(hit, KnowledgeHit):
            kid, title, trust = hit.knowledge_id, hit.title, hit.trust
        else:
            kid, title, trust = hit["id"], hit["title"], hit["trust"]
        return f"  K{kid} [{_TRUST[trust]}] {_s(title)[:90]}"

    # --- oferta antes de ejecutar --------------------------------------------------------
    def offer_references(self, intent: dict, request: str) -> None:
        """"Encontré un diagnóstico anterior relacionado, ¿lo uso como referencia?"."""
        mem = self.memory
        if mem is None:
            return
        exps, hits = mem.recall(intent=intent["intent"], request=request, context=self.s.context,
                                host_id=self.s.host_id, session_id=self.s.session_id)
        warning = self.s.store.pop_warning() if self.s.store is not None else None
        if warning:
            self.t.warn(warning)
        if not exps and not hits:
            return
        if exps:
            n = len(exps)
            self.t.write(f"MIIA: encontré {'una experiencia anterior relacionada' if n == 1 else f'{n} experiencias anteriores relacionadas'}:")
            for exp in exps:
                self.t.write(self._line(exp))
        if hits:
            self.t.write("MIIA: también hay conocimiento guardado sobre esto:")
            for hit in hits:
                self.t.write(self._knowledge_line(hit))
        answer = self.t.ask("¿Querés verlo como referencia antes de seguir? [s/N]: ")
        if not answer or answer.lower() not in ("s", "si", "sí"):
            return
        for exp in exps:
            self.show_experience(exp)
        for hit in hits:
            self.t.write(self._knowledge_line(hit))
            for line in _s(hit.body).splitlines()[:12]:
                self.t.write(f"    {line}")

    def after_run(self) -> None:
        exp_id = self.s.last_experience_id
        if exp_id is None:
            return
        self.t.ok(f"Guardé la experiencia #{exp_id} en la memoria. Si sabés qué lo resolvió: /memoria solucion {exp_id}")

    # --- comandos -----------------------------------------------------------------------
    def command(self, args: str) -> None:
        mem = self.memory
        if mem is None:
            status = self.s.store.status.describe() if self.s.store is not None else "no configurada"
            self.t.warn(f"memoria persistente {status}")
            return
        sub, _, rest = args.strip().partition(" ")
        rest = rest.strip()
        handlers = {
            "": self._recent, "lista": self._recent, "ver": self._show, "buscar": self._search,
            "confirmar": lambda r: self._review(r, "confirmed"), "rechazar": lambda r: self._review(r, "rejected"),
            "corregir": lambda r: self._review(r, "correction"), "solucion": self._solution, "solución": self._solution,
            "funciono": lambda r: self._result(r, True), "funcionó": lambda r: self._result(r, True),
            "nofunciono": lambda r: self._result(r, False), "nofuncionó": lambda r: self._result(r, False),
            "conocimiento": self._knowledge, "leer": self._read, "nota": self._note, "importar": self._import,
            "olvidar": self._forget, "borrar-sesion": self._delete_session, "borrar-sesión": self._delete_session,
            "ayuda": lambda r: self.t.write(MEMORY_HELP),
        }
        handler = handlers.get(sub.lower())
        if handler is None:
            self.t.bad("subcomando desconocido")
            self.t.write(MEMORY_HELP)
            return
        try:
            handler(rest)
        except USER_ERRORS as exc:
            self.t.bad(str(exc))
        warning = self.s.store.pop_warning() if self.s.store is not None else None
        if warning:
            self.t.warn(warning)

    def _number(self, text: str, prefix: str = "") -> int | None:
        value = text.strip().lstrip("#").removeprefix(prefix).removeprefix(prefix.lower())
        if not value.isdigit():
            self.t.bad("falta el número")
            return None
        return int(value)

    def _recent(self, _rest: str) -> None:
        exps = self.memory.recent_experiences(10)
        if not exps:
            self.t.write("  (todavía no hay experiencias guardadas)")
        for exp in exps:
            self.t.write(self._line(exp))
        self.t.write("  /memoria ayuda muestra todos los subcomandos")

    def _show(self, rest: str) -> None:
        n = self._number(rest)
        if n is None:
            return
        exp, evidence = self.memory.experience(n)
        if exp is None:
            self.t.bad(f"no existe la experiencia #{n}")
            return
        self.show_experience(exp, evidence)

    def _search(self, rest: str) -> None:
        if not rest:
            self.t.bad("falta el texto a buscar")
            return
        exps, hits = self.memory.search(rest)
        for exp in exps:
            self.t.write(self._line(exp))
        for hit in hits:
            self.t.write(self._knowledge_line(hit))
        if not exps and not hits:
            self.t.write("  sin resultados")

    def _review(self, rest: str, verdict: str) -> None:
        n = self._number(rest)
        if n is None:
            return
        comment = None
        if verdict == "correction":
            comment = self.t.ask("¿Qué estaba mal? ")
            if not comment:
                return
        if self.memory.review(self.s.session_id, n, verdict, comment) is not None:
            self.t.ok("anotado")

    def _solution(self, rest: str) -> None:
        n = self._number(rest)
        if n is None:
            return
        text = self.t.ask("Describí la solución: ")
        if not text:
            return
        applied = self.t.ask("¿Ya la aplicaste? [s/N]: ")
        executed = bool(applied) and applied.lower() in ("s", "si", "sí")
        sid = self.memory.add_solution(n, text, executed=executed)
        if sid is not None:
            self.t.ok(f"solución {sid} anotada. Cuando sepas si funcionó: /memoria funciono {sid} o /memoria nofunciono {sid}")

    def _result(self, rest: str, worked: bool) -> None:
        n = self._number(rest)
        if n is None:
            return
        comment = self.t.ask("Comentario (opcional): ") or None
        kid = self.memory.report_solution(self.s.session_id, n, worked, comment)
        if worked and kid is not None:
            self.t.ok(f"solución {n} verificada; quedó como conocimiento validado K{kid}")
        elif not worked:
            self.t.ok(f"solución {n} marcada como que no funcionó")

    def _knowledge(self, _rest: str) -> None:
        items = self.memory.knowledge()
        if not items:
            self.t.write("  (sin conocimiento guardado)")
        for item in items:
            self.t.write(self._knowledge_line(item))

    def _read(self, rest: str) -> None:
        n = self._number(rest, "K")
        if n is None:
            return
        item = self.memory.knowledge_item(n)
        if item is None:
            self.t.bad(f"no existe K{n}")
            return
        self.t.write(self._knowledge_line(item))
        for line in _s(item["body"]).splitlines():
            self.t.write(f"    {line}")

    def _note(self, _rest: str) -> None:
        title = self.t.ask("Título: ")
        if not title:
            return
        body = self.t.ask("Texto: ")
        if not body:
            return
        kid = self.memory.add_note(title, body)
        if kid is not None:
            self.t.ok(f"nota guardada como K{kid} (sin validar)")

    def _import(self, rest: str) -> None:
        if not rest:
            self.t.bad("falta la ruta del documento")
            return
        kid = self.memory.import_document(rest)
        if kid is not None:
            self.t.ok(f"documento importado como K{kid} (referencia)")

    def _forget(self, rest: str) -> None:
        n = self._number(rest, "K")
        if n is None:
            return
        answer = self.t.ask(f"¿Borrar K{n} de la memoria? No se puede deshacer. [s/N]: ")
        if answer and answer.lower() in ("s", "si", "sí"):
            self.t.ok("borrado" if self.memory.delete_knowledge(n) else f"no existe K{n}")

    def _delete_session(self, rest: str) -> None:
        sid = rest.strip()
        if not sid:
            self.t.bad("falta el id de sesión (lo muestra /persistencia)")
            return
        if sid == self.s.session_id:
            self.t.bad("no se puede borrar la sesión en curso")
            return
        answer = self.t.ask(f"¿Borrar la sesión {sid} con sus ejecuciones, experiencias y soluciones? "
                            "No se puede deshacer. [s/N]: ")
        if answer and answer.lower() in ("s", "si", "sí"):
            self.t.ok("sesión borrada" if self.memory.delete_session(sid) else f"no existe la sesión {sid}")
