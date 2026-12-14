"""El canal entre el motor del instalador y las ventanas (ADR 0026).

El motor escribe y las ventanas contestan, en dos flujos de texto: una línea JSON por mensaje.

- Motor → ventana: `page` (espera respuesta), `progress`, `log` y `close`.
- Ventana → motor: `ready` al abrirse y después eventos con el `seq` de la página que los
  originó. Un evento de una página vieja (un doble clic) se descarta.

Las ventanas no deciden nada: muestran la página y devuelven qué se eligió. Acá se valida que
la respuesta sea una de las opciones ofrecidas; el motor puede estar corriendo como root.
"""

from __future__ import annotations

import json
import queue
import threading
import time

from miia import i18n
from installer import Cancelled, InstallerError

EVENTS = ("next", "back", "cancel", "close", "add_files", "add_folder")
MAX_LINE = 1 << 20
MAX_PATHS = 200
_EOF = object()


class WindowError(Exception):
    """No se pudo abrir la ventana: hay que seguir en modo texto."""


def check_event(event: dict, page: dict) -> dict:
    """El evento, reducido a lo que la página permite. Lanza InstallerError si no corresponde."""
    def bad(why: str) -> InstallerError:
        return InstallerError(f"la ventana respondió algo inesperado ({why})")
    kind = event.get("event")
    if kind not in EVENTS:
        raise bad("evento")
    out = {"event": kind}
    options = page.get("choice", {}).get("options", [])
    choice = event.get("choice")
    if options and choice is not None:
        if type(choice) is not int or not 0 <= choice < len(options) or not options[choice].get("enabled", True):
            raise bad("opción")
        out["choice"] = choice
    if "files" in page:
        checked, count = event.get("checked", []), len(page["files"]["items"])
        if not isinstance(checked, list) or any(type(i) is not int or not 0 <= i < count for i in checked):
            raise bad("lista")
        out["checked"] = sorted(set(checked))
        if kind in ("add_files", "add_folder") and kind not in page["files"]:
            raise bad("evento")
        if kind in ("add_files", "add_folder"):
            paths = event.get("paths", [])
            if not isinstance(paths, list) or len(paths) > MAX_PATHS \
                    or any(not isinstance(p, str) or not p or len(p) > 4096 or "\0" in p for p in paths):
                raise bad("rutas")
            out["paths"] = paths
    elif kind in ("add_files", "add_folder"):
        raise bad("evento")
    if kind == "next":
        if options and "choice" not in out:
            raise bad("sin elegir")
        if "check" in page:
            if event.get("check") is not True:
                raise bad("sin confirmar")
            out["check"] = True
    return out


STOP = "¿Cancelar la instalación? Si ya empezó a escribir en el disco, la unidad queda incompleta."

# Lo que se lee de cada página. Los nombres de archivos (items[].name) no se tocan.
_TEXTS = ("title", "text", "error", "note", "next", "cancel", "back_text", "cancel_text", "confirm_stop", "confirm_cancel", "check", "label", "detail", "size",
          "summary", "too_much", "add_files", "add_folder", "files_title", "folder_title", "filter_name", "steps", "columns")


def localized(value, shown: bool = False):
    """El mensaje para la ventana, en el idioma elegido (ADR 0031)."""
    if isinstance(value, dict):
        return {k: localized(v, k in _TEXTS) for k, v in value.items()}
    if isinstance(value, list):
        return [localized(v, shown) for v in value]
    return i18n.tr_installer(value) if shown and isinstance(value, str) else value


class Window:
    """Lado del motor. `reader` y `writer`: flujos binarios."""

    def __init__(self, reader, writer, clock=time.monotonic):
        self._writer, self._clock = writer, clock
        self._events: queue.Queue = queue.Queue()
        self._seq, self._last, self._gone = 0, 0.0, False
        self._cancelled = False
        self.cancellable = True
        self.title = ""
        threading.Thread(target=self._read, args=(reader,), daemon=True).start()

    def _read(self, reader) -> None:
        try:
            while line := reader.readline(MAX_LINE):
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict):
                    self._events.put(event)
            reader.close()
        except (OSError, ValueError):
            pass
        self._events.put(_EOF)

    def _send(self, message: dict) -> None:
        if self._gone:
            return
        try:
            self._writer.write(json.dumps(localized(message), ensure_ascii=True).encode("ascii") + b"\n")
            self._writer.flush()
        except (OSError, ValueError):
            self._gone = True       # cerraron la ventana; se nota al esperar una respuesta

    def wait_ready(self, timeout: float) -> None:
        try:
            event = self._events.get(timeout=timeout)
        except queue.Empty as exc:
            raise WindowError("la ventana no respondió") from exc
        if event is _EOF or event.get("event") != "ready":
            raise WindowError("la ventana se cerró al abrirse")

    def show(self, page: dict, refresh=None, every: float = 3.0) -> dict | None:
        """Muestra una página y espera la respuesta.

        `refresh()`: se llama cada `every` segundos; si devuelve True, la página quedó vieja y se
        devuelve None para que la armen de nuevo."""
        self._seq += 1
        self._send({"type": "page", "seq": self._seq, **page})
        while True:
            try:
                event = self._events.get(timeout=every if refresh else None)
            except queue.Empty:
                if refresh():
                    return None
                continue
            if event is _EOF:
                self._events.put(_EOF)
                self._gone = True
                raise Cancelled
            if event.get("seq") != self._seq:
                continue
            return check_event(event, page)

    def close(self) -> None:
        self._send({"type": "close"})

    # --- lo que usa Engine ---------------------------------------------------------------
    def say(self, text: str = "") -> None:
        if text.strip():
            self._send({"type": "log", "text": text.strip("\n")})

    def stage(self, title: str, cancellable: bool = True) -> None:
        """Empieza un paso largo. Con `cancellable=False` no se corta hasta que termine."""
        self.title, self.cancellable, self._last = title, cancellable, 0.0
        self._report(title, None, "")
        self.check_cancel()

    def progress(self, label: str, done: int, total: int) -> None:
        from miia.core.inventory import human_size
        self.check_cancel()
        now = self._clock()
        if done < total and now - self._last < 0.2:
            return
        self._last = now
        percent = 100 if not total else min(100, done * 100 // total)
        self._report(label, percent, f"{human_size(done)} de {human_size(total)}" if total > 100 else "")

    def _report(self, label: str, percent: int | None, detail: str) -> None:
        self._send({"type": "progress", "seq": self._seq, "title": self.title, "label": label, "percent": percent,
                    "detail": detail, "cancel": self.cancellable, "cancel_text": "Cancelar", "confirm_stop": STOP})

    def check_cancel(self) -> None:
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                break
            if event is _EOF:
                self._events.put(_EOF)
                self._gone = self._cancelled = True
                break
            if event.get("event") == "cancel" and event.get("seq") == self._seq:
                self._cancelled = True
        if self._cancelled and self.cancellable:
            self._cancelled = False
            raise Cancelled
