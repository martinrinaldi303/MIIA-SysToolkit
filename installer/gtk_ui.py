"""Las ventanas del instalador en Linux, con GTK 3 (ADR 0026).

Ubuntu, Mint y Kali ya traen `python3-gi` y GTK 3 (docs/compatibility-matrix.md). Las ventanas
corren como el usuario, porque Wayland no deja abrirlas como root, y el motor corre aparte con
`sudo` o `pkexec`. Se hablan por la entrada y la salida estándar del motor (`window.py`).

Igual que `ventanas.ps1`, acá no se decide nada: se dibuja la página y se devuelve lo elegido.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from miia import i18n

ICON = Path(__file__).with_name("miia.png")      # deploy/make_icon.py
NO_WINDOW = 3       # instalar.sh sigue en modo texto con este código
WAITING = "Esperando el permiso de administrador"
DENIED = ("Preparar un disco necesita permisos de administrador. No se tocó nada.\n\nAbrí de nuevo el instalador y "
          "aceptá el permiso. Si no te lo pide, probá desde una terminal, en la carpeta del instalador:\n\n"
          "sudo sh instalar.sh --texto")
CSS = b"""
.miia-side { background-color: #17253f; }
.miia-side label { color: #7686a4; }
.miia-side label.done { color: #a8bee2; }
.miia-side label.now { color: #ffffff; font-weight: bold; }
.miia-side label.logo { color: #ffffff; font-size: 150%; font-weight: bold; }
.miia-title { font-size: 150%; font-weight: bold; }
.miia-option { font-weight: bold; }
.miia-option, .miia-detail { padding: 0; margin: 0 0 0 6px; }
.miia-ok { color: #167a3e; }
.miia-warning { color: #965c00; }
.miia-error, .miia-danger { color: #c22b2b; }
"""


def engine_argv(root: Path, simulate: bool, uid: int, which=shutil.which, call=subprocess.call) -> list[str] | None:
    """Cómo abrir el motor: directo si ya se es root (o en simulación), `sudo` si no pide contraseña
    (así vienen las sesiones live) y si no `pkexec`, que la pide en su propia ventana."""
    # El permiso de administrador limpia el entorno: el idioma va como opción.
    base = [sys.executable, "-I", "-B", str(root / "instalar.py"), "--motor", "--idioma", i18n.language()]
    if simulate:
        return [*base, "--simular"]
    if uid == 0:
        return base
    sudo, pkexec = which("sudo"), which("pkexec")
    if sudo and call([sudo, "-n", "true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL) == 0:
        return [sudo, "-n", "--", *base]
    return [pkexec, *base] if pkexec else None


def load_gtk():
    """GTK 3 listo para usar, o None."""
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return None
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        return None
    return Gtk if Gtk.init_check()[0] else None


def run(root: Path, simulate: bool = False) -> int:
    if load_gtk() is None:
        return NO_WINDOW
    argv = engine_argv(root, simulate, os.geteuid())
    ui = build()(i18n.tr_installer(WAITING))
    if argv is None:
        ui.fail()
    else:
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        except OSError:
            ui.fail()
        else:
            ui.attach(proc)
    return ui.main()


def build():
    """La clase de la ventana. Adentro de una función para que el módulo se importe sin GTK."""
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

    def picture(size: int):
        """El ícono de MIIA, o None: sin él, la ventana se abre igual."""
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_size(str(ICON), size, size)
        except GLib.Error:
            return None

    class Ui:
        def __init__(self, waiting: str):
            self.proc = None
            self.page, self.seq, self.ended, self.heard, self.cancelling = {}, 0, False, False, False
            self.radios, self.rows, self.store, self.check, self.bar, self.folder = [], None, None, None, None, None
            provider = Gtk.CssProvider()
            provider.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.win = Gtk.Window(title="MIIA SysToolkit")
            self.win.set_default_size(880, 600)
            self.win.set_position(Gtk.WindowPosition.CENTER)
            icons = [p for p in map(picture, (16, 32, 48, 128)) if p]
            if icons:
                self.win.set_icon_list(icons)    # en Wayland el escritorio no lo usa
            self.win.connect("delete-event", self.on_delete)
            outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            self.side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.side.get_style_context().add_class("miia-side")
            self.side.set_size_request(190, -1)
            right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            right.pack_start(self.scroll, True, True, 0)
            right.pack_start(Gtk.Separator(), False, False, 0)
            footer = Gtk.Box(spacing=8, margin=12)
            self.stop_text = ""
            self.cancel, self.next, self.back = Gtk.Button(), Gtk.Button(), Gtk.Button()
            for button, name in ((self.cancel, None), (self.next, "next"), (self.back, "back")):
                button.set_size_request(110, -1)
                footer.pack_end(button, False, False, 0)
                if name:
                    button.connect("clicked", lambda _b, n=name: self.answer(n))
            self.cancel.connect("clicked", lambda _b: self.request_cancel())
            right.pack_start(footer, False, False, 0)
            outer.pack_start(self.side, False, False, 0)
            outer.pack_start(right, True, True, 0)
            self.win.add(outer)
            self.win.show_all()
            self.show_progress({"seq": 0, "title": waiting, "label": waiting, "percent": None, "detail": "",
                                "cancel": False})

        # --- canal con el motor ----------------------------------------------------------
        def attach(self, proc) -> None:
            self.proc = proc
            threading.Thread(target=self.read, daemon=True).start()

        def read(self) -> None:
            for line in self.proc.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                GLib.idle_add(self.handle, message)
            GLib.idle_add(self.engine_closed)

        def engine_closed(self) -> bool:
            if not self.heard:
                self.fail()         # no se obtuvo el permiso, o el motor no arrancó
            elif not self.ended:
                self.quit()
            return False

        def handle(self, m: dict) -> bool:
            self.heard = True
            kind = m.get("type")
            if kind == "page":
                self.cancelling = False
                self.show_page(m)
            elif kind == "progress":
                self.show_progress(m)
            elif kind == "log" and self.bar:
                log = self.bar["log"].get_buffer()
                log.insert(log.get_end_iter(), m["text"] + "\n")
                self.bar["log"].scroll_mark_onscreen(log.create_mark(None, log.get_end_iter(), False))
            elif kind == "close":
                self.quit()
            return False

        def send(self, data: dict) -> None:
            if self.proc is None:
                return
            try:
                self.proc.stdin.write(json.dumps({**data, "seq": self.seq}).encode("ascii") + b"\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                self.quit()

        def answer(self, name: str, **more) -> None:
            if self.page.get("final") and self.proc is None:
                self.quit()
                return
            data = {"event": name, **more}
            data.update({"choice": i for i, r in enumerate(self.radios) if r.get_active() and r.get_sensitive()})
            if self.store is not None:
                data["checked"] = [i for i, row in enumerate(self.store) if row[0]]
            if self.check is not None:
                data["check"] = self.check.get_active()
            self.next.set_sensitive(False)
            self.back.set_sensitive(False)
            self.send(data)

        def main(self) -> int:
            Gtk.main()
            if self.proc is None:
                return 1
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            return self.proc.wait()

        def quit(self) -> None:
            if not self.ended:
                self.ended = True
                Gtk.main_quit()

        def fail(self) -> None:
            self.proc = None
            self.show_page({"seq": 0, "steps": self.page.get("steps", []), "step": 0, "title": i18n.tr_installer("Falta el permiso"),
                            "text": i18n.tr_installer(DENIED), "kind": "error", "next": i18n.tr_installer("Cerrar"), "cancel": "", "final": True})

        # --- cancelar --------------------------------------------------------------------
        def request_cancel(self) -> None:
            if self.bar and not self.cancel.get_sensitive():
                return
            text = (self.stop_text
                    if self.bar else self.page.get("confirm_cancel"))
            if text:
                dialog = Gtk.MessageDialog(transient_for=self.win, modal=True, text=text,
                                           message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO)
                dialog.set_default_response(Gtk.ResponseType.NO)
                yes = dialog.run() == Gtk.ResponseType.YES
                dialog.destroy()
                if not yes:
                    return
            if self.bar:
                self.cancelling = True
                self.cancel.set_sensitive(False)
            self.answer("cancel")

        def on_delete(self, *_args) -> bool:
            if self.page.get("final") and not self.bar:
                self.answer("close")
            elif self.bar and not self.heard:
                self.quit()
            else:
                self.request_cancel()
            return True     # la ventana la cierra el motor

        # --- dibujo ----------------------------------------------------------------------
        def clear(self):
            old = self.scroll.get_child()
            if old:
                self.scroll.remove(old)
                old.destroy()
            self.radios, self.store, self.check, self.bar, self.summary = [], None, None, None, None
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=26)
            self.scroll.add(box)
            return box

        def label(self, box, text: str, style: str = "", dim: bool = False, after: int = 8):
            w = Gtk.Label(label=text, xalign=0, selectable=False, margin_bottom=after)
            w.set_line_wrap(True)
            w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            w.set_max_width_chars(80)
            for name in filter(None, (*style.split(), "dim-label" if dim else "")):
                w.get_style_context().add_class(name)
            box.pack_start(w, False, False, 0)
            return w

        def steps(self, names: list[str], current: int) -> None:
            for child in self.side.get_children():
                child.destroy()
            icon = picture(48)
            if icon:
                self.side.pack_start(Gtk.Image(pixbuf=icon, halign=Gtk.Align.START, margin_start=20, margin_top=24),
                                     False, False, 0)
            logo = Gtk.Label(label="MIIA\nSysToolkit", xalign=0, margin_start=20, margin_top=0 if icon else 24,
                             margin_bottom=24)
            logo.get_style_context().add_class("logo")
            self.side.pack_start(logo, False, False, 0)
            for i, name in enumerate(names):
                w = Gtk.Label(label=f"{i + 1}. {name}", xalign=0, margin_start=20)
                if i <= current:
                    w.get_style_context().add_class("now" if i == current else "done")
                self.side.pack_start(w, False, False, 0)
            self.side.show_all()

        def show_page(self, p: dict) -> None:
            self.page, self.seq = p, p["seq"]
            box = self.clear()
            self.steps(p["steps"], p["step"])
            kind = p.get("kind", "")
            self.label(box, p["title"], f"miia-title miia-{kind}" if kind else "miia-title", after=10)
            if p.get("text"):
                self.label(box, p["text"], after=12)
            if p.get("error"):
                self.label(box, p["error"], "miia-error", after=12)
            if "choice" in p:
                self.add_choices(box, p["choice"])
            if "files" in p:
                self.add_files(box, p["files"])
            if "check" in p:
                self.check = Gtk.CheckButton(label=p["check"])
                self.check.get_child().set_line_wrap(True)
                self.check.connect("toggled", lambda _w: self.update_next())
                box.pack_start(self.check, False, False, 6)
            if p.get("note"):
                self.label(box, p["note"], dim=True)
            box.show_all()
            self.next.set_label(p["next"])
            self.next.show()
            self.back.set_visible(bool(p.get("back")))
            self.back.set_label(p.get("back_text") or "")
            self.back.set_sensitive(True)
            self.cancel.set_label(p.get("cancel") or "")
            self.cancel.set_visible(bool(p.get("cancel")))
            self.cancel.set_sensitive(True)
            self.update_next()
            # En la página que borra, Enter no tiene que confirmar nada.
            (self.back if kind == "danger" else self.next).grab_focus()

        def add_choices(self, box, choice: dict) -> None:
            # Un grupo de GTK siempre tiene uno marcado: este, que no se ve, es "ninguno".
            group = Gtk.RadioButton()
            for i, o in enumerate(choice["options"]):
                # El detalle va adentro del botón: tocar cualquiera de los dos textos lo elige.
                r = Gtk.RadioButton.new_from_widget(group)
                inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                self.label(inside, o["label"], "miia-option", after=0)
                self.label(inside, o["detail"], "miia-detail", dim=True, after=0)
                r.add(inside)
                r.set_margin_bottom(12)
                r.set_sensitive(o.get("enabled", True))
                r.set_active(choice.get("selected") == i)
                r.connect("toggled", lambda _w: self.update_next())
                self.radios.append(r)
                box.pack_start(r, False, False, 0)
            self.no_choice = group      # que no se lo lleve el recolector

        def add_files(self, box, f: dict) -> None:
            buttons = Gtk.Box(spacing=8)
            for kind in ("add_files", "add_folder"):
                if kind not in f:
                    continue
                b = Gtk.Button(label=f[kind])
                b.connect("clicked", lambda _b, k=kind: self.pick(k))
                buttons.pack_start(b, False, False, 0)
            box.pack_start(buttons, False, False, 4)
            self.store = Gtk.ListStore(bool, str, str, str)
            for it in f["items"]:
                self.store.append([it["checked"], it["name"], it["size"], it["detail"]])
            view = Gtk.TreeView(model=self.store, tooltip_column=3)
            toggle = Gtk.CellRendererToggle()
            toggle.connect("toggled", self.on_toggle)
            view.append_column(Gtk.TreeViewColumn("", toggle, active=0))
            for n, title in enumerate(f["columns"], 1):
                cell = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END if n != 2 else Pango.EllipsizeMode.NONE)
                column = Gtk.TreeViewColumn(title, cell, text=n)
                column.set_expand(n != 2)
                view.append_column(column)
            frame = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN, min_content_height=170)
            frame.add(view)
            box.pack_start(frame, False, False, 0)
            self.summary = self.label(box, "", dim=True)

        def on_toggle(self, _cell, path) -> None:
            self.store[path][0] = not self.store[path][0]
            self.update_next()

        def pick(self, kind: str) -> None:
            f, folder = self.page["files"], kind == "add_folder"
            dialog = Gtk.FileChooserDialog(
                title=f["folder_title" if folder else "files_title"], transient_for=self.win, modal=True,
                action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN)
            dialog.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Elegir", Gtk.ResponseType.OK)
            dialog.set_default_response(Gtk.ResponseType.OK)
            dialog.set_select_multiple(not folder)
            if not folder:
                only = Gtk.FileFilter()
                only.set_name(f["filter_name"])
                for pattern in (*f["patterns"], *(p.upper() for p in f["patterns"])):
                    only.add_pattern(pattern)
                dialog.add_filter(only)
            start = self.folder or GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
            dialog.set_current_folder(start or GLib.get_home_dir())
            chosen = dialog.run() == Gtk.ResponseType.OK
            paths = dialog.get_filenames()
            self.folder = dialog.get_current_folder() or self.folder
            dialog.destroy()
            if chosen and paths:
                self.answer(kind, paths=paths)

        def update_next(self) -> None:
            ok = not self.radios or any(r.get_active() for r in self.radios)
            if "choice" in self.page and not self.radios:
                ok = False
            if self.check is not None:
                ok = ok and self.check.get_active()
            if self.store is not None:
                f = self.page["files"]
                chosen = [it["bytes"] for it, row in zip(f["items"], self.store, strict=True) if row[0]]
                total = sum(chosen)
                size = f"{total / 1e9:.1f} GB" if total >= 1e9 else f"{total / 1e6:.0f} MB"
                over = total > f["room"]
                text = f["summary"].replace("{n}", str(len(chosen))).replace("{size}", size)
                self.summary.set_text(text + (f"\n{f['too_much']}" if over else ""))
                ok = ok and not over
            self.next.set_sensitive(ok)

        def show_progress(self, m: dict) -> None:
            self.seq = m["seq"]
            if not self.bar:
                names = self.page.get("steps", [])
                box = self.clear()
                self.steps(names, len(names) - 1)
                title = self.label(box, m["title"], "miia-title", after=14)
                label = self.label(box, " ")
                bar = Gtk.ProgressBar()
                box.pack_start(bar, False, False, 4)
                detail = self.label(box, " ", dim=True)
                log = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                   left_margin=8, top_margin=6)
                frame = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN, min_content_height=230)
                frame.add(log)
                box.pack_start(frame, True, True, 0)
                box.show_all()
                self.bar = {"title": title, "label": label, "bar": bar, "detail": detail, "log": log, "pulse": False}
                self.next.hide()
                self.back.hide()
                self.cancel.set_label(m["cancel_text"])
                self.stop_text = m["confirm_stop"]
                self.cancel.show()
            b = self.bar
            b["title"].set_text(m["title"])
            b["label"].set_text(" " if m["label"] == m["title"] else m["label"])
            if m["percent"] is None:
                b["detail"].set_text(" ")
                if not b["pulse"]:
                    b["pulse"] = True
                    GLib.timeout_add(120, self.pulse, b)
            else:
                b["pulse"] = False
                b["bar"].set_fraction(m["percent"] / 100)
                b["detail"].set_text(f"{m['percent']} %   {m['detail']}".strip())
            self.cancel.set_sensitive(bool(m["cancel"]) and not self.cancelling)

        def pulse(self, b: dict) -> bool:
            if b is not self.bar or not b["pulse"]:
                return False
            b["bar"].pulse()
            return True

    return Ui
