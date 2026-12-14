"""El instalador con ventanas: qué se muestra en cada paso y qué se hace con lo elegido (ADR 0026).

No sabe nada de ventanas: arma páginas y recibe respuestas (`window.Window`). Las dibujan
`ventanas.ps1` en Windows y `gtk_ui.py` en Linux. Nada se escribe: todo se elige.

Primero se pregunta todo y después se trabaja. Hasta la página de confirmación no se bajó ni se
escribió nada, y se puede volver atrás.
"""

from __future__ import annotations

import shutil
import tempfile
import traceback
from dataclasses import dataclass
from pathlib import Path

from installer import Cancelled, InstallerError, isos, package, setup_drive, ventoy
from installer.disks import DATA_LABEL, same_disk
from installer.flow import ERASE, KEEP, KEEP_AND_UPDATE, Engine
from miia.ai.model_manager import ModelError, load_catalog
from miia import i18n
from miia.core import user_tools
from miia.core.inventory import human_size

STEPS = ("Bienvenida", "Disco", "IA", "ISO", "Herramientas", "Confirmar", "Instalar")
NEXT, BACK, SKIP = "seguir", "volver", "saltear"
SECURE_BOOT = ("Con Secure Boot, la primera vez Ventoy pide registrar su clave: "
               "https://www.ventoy.net/en/doc_secure.html")
QUIT_EARLY = "¿Salir del instalador? Todavía no se tocó nada."


@dataclass
class Pick:
    path: Path
    size: int
    checked: bool = True


def page(step: int, title: str, text: str = "", **extra) -> dict:
    return {"steps": list(STEPS), "step": step, "title": title, "text": text,
            "back": step > 0, "back_text": "< Atrás", "next": "Siguiente", "cancel": "Cancelar", "confirm_cancel": QUIT_EARLY, **extra}


def final(title: str, text: str, kind: str = "ok") -> dict:
    return {"steps": list(STEPS), "step": len(STEPS) - 1, "title": title, "text": text, "kind": kind,
            "back": False, "next": "Cerrar", "cancel": "", "final": True}


class Wizard(Engine):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.disk = self.mode = self.entry = self.seen = None
        self.picks: list[Pick] = []
        self.own: list[tuple[user_tools.UserTool, bool]] = []     # herramientas propias y si van
        self.own_found: list[user_tools.UserTool] = []            # las que ya tenía la unidad elegida
        self.own_for = None                                       # de qué disco y modo son
        self.warnings: list[str] = []

    def run(self) -> None:
        pages = (self.welcome, self.disk_page, self.mode_page, self.model_page, self.isos_page, self.tools_page, self.confirm_page)
        i, direction = 0, 1
        while i < len(pages):
            result = pages[i]()
            direction = {NEXT: 1, BACK: -1, SKIP: direction}[result]
            i += direction
        if self.simulate:
            self.ui.show(final("Simulación terminada", "No se bajó ni se escribió nada."))
            return
        self.work()

    def ask(self, content: dict, refresh=None) -> dict | None:
        event = self.ui.show(content, refresh) if refresh else self.ui.show(content)
        if event is not None and event["event"] in ("cancel", "close"):
            raise Cancelled
        return event

    # --- páginas -------------------------------------------------------------------------
    def welcome(self) -> str:
        codes = list(i18n.LANGUAGES)
        event = self.ask(page(0, "Instalador de MIIA SysToolkit",
                      "Este asistente prepara un pendrive, un SSD o un disco externo USB con Ventoy y MIIA.\n\n"
                      "Vas a elegir el disco, la IA y las ISO. No hay que escribir nada: alcanza con elegir y "
                      "apretar «Siguiente». Hasta que confirmes, no se toca ningún disco.\n\n"
                      "Conectá ahora el disco que quieras preparar.\n\n"
                      "Elegí el idioma / Choose your language:",
                      choice={"selected": codes.index(i18n.language()),
                              "options": [{"label": i18n.LANGUAGES[c], "detail": ""} for c in codes]},
                      note=f"MIIA {self.pkg.version} · paquete verificado\nHuella de la firma: "
                           f"{self.pkg.fingerprint}\nComparala con la publicada en la página del proyecto."))
        self.language = codes[event["choice"]]
        i18n.set_language(self.language)
        return NEXT

    def disk_page(self) -> str:
        found, error = self.system.list_disks(), ""
        chosen = self.disk.identity if self.disk else None
        while True:
            offered = [d for d in found if not d.blocked]
            rejected = [f"{d.describe()}: {d.blocked}" for d in found if d.blocked]
            selected = next((i for i, d in enumerate(offered) if d.identity == chosen), None)
            if selected is None and len(offered) == 1:
                selected = 0
            text = ("Solo aparecen los discos USB. La lista se actualiza sola." if offered else
                    "No hay ningún disco USB que se pueda preparar. Conectá uno: va a aparecer solo en unos segundos.")
            latest = []

            def changed() -> bool:
                latest[:] = [self.system.list_disks()]
                return latest[0] != found
            event = self.ask(page(
                1, "¿Qué disco querés preparar?", text, error=error,
                choice={"selected": selected, "options": [{"label": d.describe(), "detail": self.contents(d)}
                                                          for d in offered]},
                note=("No se pueden usar:\n" + "\n".join(rejected)) if rejected else ""), changed)
            if event is None:
                found, error = latest[0], ""
                continue
            if event["event"] == "back":
                return BACK
            if "choice" not in event:
                continue
            disk = offered[event["choice"]]
            try:
                self.disk, self.mode = same_disk(disk, self.system.list_disks()), None
                return NEXT
            except InstallerError as exc:
                found, error = self.system.list_disks(), str(exc)

    def mode_page(self) -> str:
        disk = self.disk
        data = disk.data_partition
        if not data:
            self.mode, self.seen = ERASE, None
            return SKIP
        erase = ("Empezar de cero", "BORRA TODO lo que hay en el disco e instala Ventoy y MIIA.", ERASE)
        if data.label != DATA_LABEL:
            text = (f"El disco tiene Ventoy, pero su partición se llama «{data.label}» y MIIA la busca como "
                    f"«{DATA_LABEL}». Para no perder tus archivos, cancelá, cambiale el nombre a {DATA_LABEL} y abrí "
                    "de nuevo el instalador.")
            options = [erase]
        elif disk.boot_is_broken:
            where = " ".join(disk.boot_partition.mounts) or "VTOYEFI"
            text = (f"Este disco tiene Ventoy, pero su partición de arranque ({where}, de 32 MB) fue formateada: así no "
                    "arranca. Tus archivos están en la otra partición.")
            options = [("Repararlo (recomendado)", f"Reinstala el arranque con Ventoy {ventoy.VERSION} y pone MIIA. "
                        "No borra tus archivos.", KEEP_AND_UPDATE), erase]
        else:
            text = "Este disco ya tiene Ventoy."
            options = [("Instalar o actualizar MIIA (recomendado)", "No borra nada: quedan tus ISO y tus archivos.", KEEP),
                       ("Actualizar también Ventoy", f"Lo mismo, y además pasa Ventoy a la versión {ventoy.VERSION}. "
                        "Tampoco borra tus archivos.", KEEP_AND_UPDATE), erase]
        selected = next((i for i, o in enumerate(options) if o[2] == self.mode),
                        0 if options[0][2] != ERASE else None)
        error = ""
        while True:
            self.close()        # si se volvió atrás, soltar lo que se había montado
            event = self.ask(page(1, "¿Qué hacemos con este disco?", f"{disk.describe()}\n{text}", error=error,
                                  choice={"selected": selected, "options": [{"label": o[0], "detail": o[1]}
                                                                            for o in options]}))
            if event["event"] == "back":
                return BACK
            selected = event["choice"]
            try:
                self.mode = options[selected][2]
                self.seen = self.look_inside(disk, self.mode)
                return NEXT
            except InstallerError as exc:
                error = str(exc)

    def model_page(self) -> str:
        models = self.catalog.models
        present = self.present_models(self.seen)
        room = self.room(None)
        options = [{"label": "No agregar otro modelo" if present else "Sin IA",
                    "detail": ("Ya está en la unidad: " + ", ".join(m.name for m in present)) if present
                    else "MIIA funciona igual, con reglas. La podés agregar después."}]
        for m in models:
            ram = self.catalog.profiles[m.profile].min_available_mb / 1000
            detail = f"{human_size(m.size_bytes)} · para equipos con {ram:g} GB de RAM libre o más"
            why = "ya está en la unidad" if m in present else "" if self.fits(self.disk, m) and m.size_bytes <= room \
                else "no entra en este disco"
            options.append({"label": m.name, "detail": f"{detail} · {why}" if why else detail, "enabled": not why})
        by_profile = {m.profile: i for i, m in enumerate(models, 1) if options[i].get("enabled", True)}
        default = 0 if present else by_profile.get("medium", by_profile.get("lite", 0))
        if self.entry in models and options[models.index(self.entry) + 1].get("enabled", True):
            default = models.index(self.entry) + 1
        event = self.ask(page(2, "¿Agregamos la IA local?",
                              "Es opcional y corre sin Internet, dentro del equipo. Si el modelo no está en la carpeta "
                              "«descargas», se baja durante la instalación.",
                              choice={"selected": default, "options": options}))
        if event["event"] == "back":
            # Sin Ventoy no hubo página de modo: se vuelve al disco.
            return BACK
        self.entry = models[event["choice"] - 1] if event["choice"] else None
        try:
            self.check_capacity(self.disk, self.entry)
        except InstallerError as exc:
            self.ask(page(2, "No hay lugar", "", error=str(exc), next="Volver", back=False))
            self.entry = None
            return self.model_page()
        return NEXT

    def room(self, entry) -> int:
        """Lugar que queda después de copiar MIIA y el modelo `entry`. Es una cuenta previa: al copiar
        se mira de nuevo."""
        need = setup_drive.MARGIN * 2
        wanted = [(i.rel, i.size) for i in setup_drive.items(self.pkg)]
        wanted += [(f"MIIA/models/{entry.file}", entry.size_bytes)] if entry else []
        if self.seen is None:
            data = self.disk.data_partition if self.mode != ERASE else None
            return (data.size if data else self.disk.size) - need - setup_drive.runtime_size(self.pkg) \
                - sum(size for _, size in wanted)
        for rel, size in wanted:
            try:
                here = (self.seen / rel).stat().st_size == size
            except OSError:
                here = False
            need += 0 if here else size
        return shutil.disk_usage(self.seen).free - need - setup_drive.runtime_size(self.pkg)

    def add(self, paths: list[str], here: list[str]) -> str:
        """Agrega ISO a la lista. Devuelve qué no se pudo agregar."""
        problems, added = [], []
        mounts = [m for p in self.disk.partitions for m in p.mounts]
        names = {p.path.name.casefold() for p in self.picks}
        for path in map(Path, paths):
            try:
                if path.suffix.lower() not in (".iso", ".img") or not path.is_file():
                    problems.append(f"{path.name} no es una ISO")
                elif path.name.casefold() in names:
                    continue
                elif path.name in here:
                    problems.append(f"{path.name} ya está en la unidad")
                elif any(path.is_relative_to(m) for m in mounts):
                    problems.append(f"{path.name} está en el disco que se va a "
                                    f"{'borrar' if self.mode == ERASE else 'preparar'}: copiala antes a otro lado")
                else:
                    added.append(Pick(path, path.stat().st_size))
                    names.add(path.name.casefold())
            except OSError as exc:
                problems.append(f"no se puede leer {path.name}: {exc.strerror or exc}")
        if sum(p.size for p in self.picks if p.checked) + sum(p.size for p in added) > self.room(self.entry) and len(added) > 1:
            for p in added:
                p.checked = False
            problems.append("no entran todas: tildá las que quieras copiar")
        self.picks += added
        return "; ".join(problems)

    def isos_page(self) -> str:
        here = isos.on_drive(self.seen) if self.seen else []
        self.picks = [p for p in self.picks if p.path.name not in here]
        error = ""
        while True:
            room = max(0, self.room(self.entry))
            text = ("Elegí las ISO que ya tengas en este equipo. También las podés agregar después, copiándolas a la "
                    "unidad como cualquier archivo.")
            note = ("Ya están en la unidad:\n" + "\n".join(f"{r}: {isos.status(r)}" for r in here)) if here else ""
            event = self.ask(page(3, "¿Qué ISO copiamos?", text, note=note, error=error, files={
                "items": [{"name": p.path.name, "size": human_size(p.size), "detail": isos.status(p.path.name),
                           "bytes": p.size, "checked": p.checked} for p in self.picks],
                "columns": ["ISO", "Tamaño", "Con MIIA"], "room": room,
                "summary": "Elegidas: {n} ({size}) · Lugar en la unidad: " + human_size(room),
                "too_much": "No entran: destildá alguna.",
                "add_files": "Agregar ISO…", "add_folder": "Agregar una carpeta…",
                "files_title": "Elegí una o varias ISO", "folder_title": "Elegí la carpeta donde tenés las ISO",
                "filter_name": "Imágenes ISO", "patterns": ["*.iso", "*.img"]}))
            for i, p in enumerate(self.picks):
                p.checked = i in event["checked"]
            error = ""
            if event["event"] == "back":
                return BACK
            if event["event"] == "add_files":
                error = self.add(event["paths"], here)
            elif event["event"] == "add_folder":
                inside = []
                for folder in map(Path, event["paths"]):
                    try:
                        inside += sorted(str(f) for f in folder.iterdir() if f.suffix.lower() in (".iso", ".img"))
                    except OSError as exc:
                        error = f"no se puede leer {folder}: {exc.strerror or exc}"
                error = self.add(inside, here) if inside else error or "En esa carpeta no hay ninguna ISO."
            elif sum(p.size for p in self.picks if p.checked) > room:
                error = "No entran todas en la unidad: destildá alguna."
            else:
                return NEXT

    def tools_page(self) -> str:
        """Scripts del usuario (ADR 0029). Se leen para mostrar qué dicen que hacen; no se ejecutan."""
        found, problems = setup_drive.own_tools(self.seen)
        if self.own_for != (self.disk.identity, self.mode):
            # Otra unidad: quedan las que agregó el usuario, no las que tenía la anterior. Si no, al
            # volver atrás y cambiar de disco se borraban las del segundo.
            old = {t.sha256 for t in self.own_found}
            added = [(t, on) for t, on in self.own if t.sha256 not in old]
            self.own = [(t, True) for t in found if t.id not in {a.id for a, _ in added}] + added
            self.own_found, self.own_for = found, (self.disk.identity, self.mode)
        self.own_before = [t.sha256 for t in found]
        error = "; ".join(problems)
        while True:
            event = self.ask(page(
                4, "¿Agregamos herramientas tuyas?",
                "Es opcional. Podés sumar tus propios scripts (.sh o .py) y pedírselos a MIIA o a la IA como a cualquier "
                "otra herramienta. Cada uno lleva unas líneas al principio que dicen qué hace: hay un ejemplo en "
                "la documentación del proyecto (docs/usage.md).\n\n"
                "MIIA no puede revisar qué hace un script: agregá solo los tuyos o los de alguien de confianza. "
                "Siempre va a pedir autorización antes de usarlos.", error=error, files={
                    "items": [{"name": t.filename, "size": "root" if t.manifest["privilege"] == "root" else "usuario",
                               "detail": t.manifest["summary"]["es"], "bytes": len(t.data), "checked": on}
                              for t, on in self.own],
                    "columns": ["Archivo", "Permiso", "Qué dice que hace"], "room": user_tools.MAX_BYTES * 100,
                    "summary": "Elegidas: {n}. Si destildás una que ya estaba, se saca de la unidad.", "too_much": "",
                    "add_files": "Agregar scripts…", "files_title": "Elegí uno o varios scripts",
                    "filter_name": "Scripts (.sh, .py)", "patterns": ["*.sh", "*.py"]}))
            self.own = [(t, i in event["checked"]) for i, (t, _) in enumerate(self.own)]
            if event["event"] == "back":
                return BACK
            if event["event"] != "add_files":
                if sum(on for _, on in self.own) > user_tools.MAX_TOOLS:
                    error = f"Se pueden agregar hasta {user_tools.MAX_TOOLS}: destildá alguna."
                    continue
                return NEXT
            problems = []
            for path in map(Path, event["paths"]):
                try:
                    new = user_tools.read(path)
                except user_tools.UserToolError as exc:
                    problems.append(f"{path.name}: {exc}")
                    continue
                # Con el mismo nombre, la nueva reemplaza a la anterior.
                self.own = [(t, on) for t, on in self.own if t.id != new.id] + [(new, True)]
            error = "; ".join(problems)

    def confirm_page(self) -> str:
        disk, chosen = self.disk, [p for p in self.picks if p.checked]
        own = [t for t, on in self.own if on]
        what = {KEEP: "Instalar o actualizar MIIA, sin borrar nada.",
                KEEP_AND_UPDATE: f"Instalar Ventoy {ventoy.VERSION} y MIIA, sin borrar tus archivos.",
                ERASE: f"BORRAR TODO e instalar Ventoy {ventoy.VERSION} y MIIA."}[self.mode]
        lines = [f"Disco: {disk.describe()}", f"Qué se hace: {what}",
                 f"IA: {self.entry.name if self.entry else 'no se agrega ningún modelo'}",
                 "ISO: " + (", ".join(p.path.name for p in chosen) if chosen else "ninguna por ahora")]
        if own:
            lines.append("Herramientas tuyas: " + ", ".join(t.filename for t in own))
        removed = [t.filename for t in self.own_found if t.id not in {o.id for o in own}]
        if removed and self.mode != ERASE:
            lines.append("Se sacan de la unidad tus herramientas: " + ", ".join(removed))
        assets = ([self.system.ventoy_asset] if self.mode != KEEP else []) \
            + ([setup_drive.model_asset(self.entry)] if self.entry else [])
        missing = [a for a in assets if not (self.pkg.downloads / a.name).is_file()]
        if missing:
            lines.append("Se baja de Internet: " + ", ".join(f"{a.name} ({human_size(a.size)})" for a in missing))
        extra = {}
        if self.mode == ERASE:
            extra = {"kind": "danger", "next": "Borrar e instalar",
                     "error": f"Se va a borrar todo lo que hay en {disk.describe()}. No se puede deshacer.\n"
                              f"Ahora tiene: {self.contents(disk)}",
                     "check": f"Entiendo: se borra todo lo que hay en {disk.describe()}"}
        event = self.ask(page(5, "Todo listo para empezar", "\n".join(lines), **{"next": "Instalar", **extra}))
        return BACK if event["event"] == "back" else NEXT

    # --- el trabajo ----------------------------------------------------------------------
    def ventoy_step(self, disk, mode, archive):
        self.ui.stage("Instalando Ventoy. No desenchufes el disco.", cancellable=False)
        disk = super().ventoy_step(disk, mode, archive)
        self.ui.stage("Copiando MIIA a la unidad")
        return disk

    def work(self) -> None:
        self.ui.stage("Preparando los archivos")
        archive, model = self.downloads(self.mode, self.entry, self.seen)
        if self.mode != KEEP:
            # Lo que se haya montado para mirar no sirve más: Ventoy cambia la partición.
            self.close()
        else:
            self.ui.stage("Copiando MIIA a la unidad")
        self.apply(self.disk, self.mode, archive, model, self.entry)
        self.save_language()
        own = [t for t, on in self.own if on]
        if self.seen is None and self.mode != ERASE:
            # No se pudo mirar la unidad antes (se actualizó Ventoy): lo que ya tenía se conserva.
            ids = {t.id for t in own}
            kept = [t for t in setup_drive.own_tools(self.root)[0] if t.id not in ids] if own else []
            own += kept
        if [t.sha256 for t in own] != self.own_before or self.mode == ERASE:
            try:
                setup_drive.save_own_tools(self.root, own)
                for t in own:
                    self.ui.say(f"Herramienta propia: {t.filename}")
            except InstallerError as exc:
                self.warnings.append(str(exc))
        for p in [p for p in self.picks if p.checked]:
            self.ui.stage(f"Copiando {p.path.name}")
            try:
                isos.copy_to_drive(p.path, self.root, lambda done, total, n=p.path.name: self.ui.progress(n, done, total))
                self.ui.say(f"{p.path.name}: copiada ({isos.status(p.path.name)})")
            except InstallerError as exc:
                self.warnings.append(str(exc))
                self.ui.say(f"[!] {exc}")
        self.ui.stage("Terminando de escribir. No desenchufes el disco.", cancellable=False)
        self.close()
        text = ("1. Expulsá la unidad de forma segura.\n2. Arrancá el equipo desde ella.\n"
                "3. En la distro, abrí una terminal y escribí: miia\n\n"
                "Para agregar otra ISO, copiala a la unidad como cualquier archivo.\n" + SECURE_BOOT)
        if self.warnings:
            text = "MIIA quedó instalada, pero:\n- " + "\n- ".join(self.warnings) + "\n\n" + text
        self.ui.show(final("Listo. La unidad quedó preparada.", text, "warning" if self.warnings else "ok"))


def session(ui, system, root: Path, simulate: bool = False, make=Wizard, key: str = package.RELEASE_KEY) -> int:
    """Todo el asistente, del paquete a la última página. El error, si hay, se muestra en la ventana."""
    engine, code, ending = None, 0, None
    try:
        if not simulate and not system.is_admin():
            raise InstallerError(f"Preparar un disco necesita permisos de administrador. {system.admin_hint}")
        ui.stage("Verificando el paquete")
        pkg = package.load(root, key)
        catalog = load_catalog(root / "MIIA" / "runtime" / "config" / "models.catalog.json")
        engine = make(ui, system, pkg, catalog, simulate=simulate)
        engine.run()
    except Cancelled:
        code = 130
        if engine and engine.touched:
            ending = final("Instalación cancelada", "La unidad quedó incompleta. Para terminarla, abrí de nuevo el "
                           "instalador y elegí el mismo disco.", "warning")
    except (InstallerError, ModelError) as exc:
        code = 1
        ending = final("No se pudo terminar", f"{exc}\n\n" + (
            "La unidad quedó incompleta: abrí de nuevo el instalador y elegí el mismo disco."
            if engine and engine.touched else "No se escribió nada en el disco."), "error")
    except Exception:       # noqa: BLE001 - sin consola, un error sin mostrar se pierde
        code = 1
        ending = final("Error inesperado", "Se guardó el detalle en:\n" + _save_error(traceback.format_exc()), "error")
    if engine:
        try:
            engine.close()
        except InstallerError as exc:
            code = code or 1
            ending = ending or final("No se pudo terminar", str(exc), "error")
    if ending:
        try:
            ui.show(ending)
        except Cancelled:
            pass
    ui.close()
    return code


def _save_error(text: str) -> str:
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", prefix="miia-instalador-", suffix=".txt",
                                         delete=False) as fh:
            fh.write(text)
        return fh.name
    except OSError:
        return text[-1500:]
