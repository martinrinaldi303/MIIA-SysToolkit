"""El recorrido del instalador: elegir el disco, bajar, confirmar, instalar.

`Engine` es lo que se hace; `Installer` agrega las preguntas en modo texto, y
`wizard.Wizard` las hace con ventanas (ADR 0026). Los pasos son los mismos.

Orden pensado para que un error no deje a medias: todo lo que se baja o se puede comprobar va
**antes** de borrar. Justo antes de borrar se releen los discos (`disks.same_disk`).
"""

from __future__ import annotations

import contextlib
import signal
import sys
import tempfile
import time
from pathlib import Path

from installer import Cancelled, InstallerError, isos, setup_drive, ventoy
from installer.disks import DATA_LABEL, Disk, same_disk
from installer.download import fetch
from installer.package import Package
from miia import i18n
from miia.core import user_tools
from miia.core.inventory import human_size

KEEP, KEEP_AND_UPDATE, ERASE = "conservar", "actualizar", "borrar"


class Console:
    def __init__(self):
        self._last = 0.0

    def say(self, text: str = "") -> None:
        print(i18n.tr_installer(text), flush=True)

    def ask(self, prompt: str) -> str:
        try:
            return input(i18n.tr_installer(prompt)).strip()
        except EOFError as exc:
            raise Cancelled from exc

    def progress(self, label: str, done: int, total: int) -> None:
        now = time.monotonic()
        if done < total and now - self._last < 0.5:
            return
        self._last = now
        percent = 100 if not total else min(100, done * 100 // total)
        size = f" ({human_size(done)} de {human_size(total)})" if total > 100 else ""
        label, size = i18n.tr_installer(label), i18n.tr_installer(size)
        sys.stdout.write(f"\r  {label}: {percent} %{size}   " + ("\n" if done >= total else ""))
        sys.stdout.flush()


@contextlib.contextmanager
def uninterrupted():
    """Ctrl+C no corta a Ventoy mientras particiona (el hijo hereda la señal ignorada)."""
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


class Engine:
    """Lo que se hace, sin las preguntas. `console` necesita `say` y `progress`."""

    def __init__(self, console, system, pkg: Package, catalog, fetch=fetch, simulate: bool = False):
        self.ui, self.system, self.pkg, self.catalog = console, system, pkg, catalog
        self.fetch, self.simulate = fetch, simulate
        self.touched = False        # ya se escribió algo en el disco
        self.root: Path | None = None
        self.language: str | None = None    # idioma elegido: queda guardado en la unidad

    def save_language(self) -> None:
        if self.language:
            try:
                i18n.save(self.root / "MIIA" / "config", self.language)
            except OSError:
                pass        # MIIA abre en español y se cambia con /idioma

    @staticmethod
    def contents(disk: Disk) -> str:
        if not disk.partitions:
            return "sin particiones"
        # Todas las letras: en Windows parecen unidades separadas y son el mismo disco.
        parts = "; ".join(f"partición {p.number}: {human_size(p.size)}"
                          + (f" {p.fstype}" if p.fstype else "") + (f" «{p.label}»" if p.label else "")
                          + (f" {' '.join(p.mounts)}" if p.mounts else "") for p in disk.partitions)
        return ("ya tiene Ventoy; " if disk.data_partition else "") + parts

    # --- pasos ---------------------------------------------------------------------------
    def download(self, asset, label: str) -> Path:
        return self.fetch(asset, self.pkg.downloads, lambda done: self.ui.progress(label, done, asset.size))

    def check_capacity(self, disk: Disk, entry) -> None:
        need = setup_drive.runtime_size(self.pkg) + sum(i.size for i in setup_drive.items(self.pkg))
        need += (entry.size_bytes if entry else 0) + setup_drive.MARGIN * 2
        if need > disk.size:
            raise InstallerError(f"el disco es chico: hacen falta {human_size(need)}")

    def ventoy_step(self, disk: Disk, mode: str, archive: Path) -> Disk:
        with tempfile.TemporaryDirectory(prefix="miia-ventoy-", ignore_cleanup_errors=True) as tmp:
            folder = ventoy.extract(archive, Path(tmp))
            disk = same_disk(disk, self.system.list_disks())
            update = mode == KEEP_AND_UPDATE
            self.ui.say(f"\n{'Actualizando' if update else 'Instalando'} Ventoy {ventoy.VERSION}. "
                        "En un pendrive lento puede tardar varios minutos. No desenchufes el disco…")
            self.touched = True
            with uninterrupted():
                self.system.run_ventoy(folder, disk, update, lambda p: self.ui.progress("Ventoy", p, 100))
        self.ui.say("  Esperando a que el sistema vuelva a reconocer el disco…")
        disk = self.system.wait_for_ventoy(disk)
        self.ui.say("  Ventoy quedó instalado.")
        if disk.boot_is_exposed:
            try:
                hidden = self.system.hide_boot(disk)
            except InstallerError as exc:
                self.ui.say(f"  [!] {exc}")
                hidden = False
            self.ui.say("  La partición de arranque volvió a quedar oculta." if hidden else
                        "  [!] La partición de arranque (32 MB) sigue a la vista, como si fuera otro pendrive: "
                        "no la formatees ni guardes nada ahí.")
            disk = self.system.wait_for_ventoy(disk)
        return disk

    def present_models(self, root: Path | None) -> list:
        """Los modelos del catálogo que ya están en la unidad (por tamaño; el hash se mira al instalar)."""
        present = []
        for m in self.catalog.models if root is not None else ():
            try:
                present += [m] if (root / "MIIA" / "models" / m.file).stat().st_size == m.size_bytes else []
            except OSError:
                pass
        return present

    @staticmethod
    def fits(disk: Disk, entry) -> bool:
        return entry.size_bytes < disk.size * 0.8

    def look_inside(self, disk: Disk, mode: str) -> Path | None:
        """Dónde mirar qué hay ya en la unidad. Solo monta si no se va a tocar Ventoy: si se va a
        actualizar o reparar, sirve lo que el sistema ya tenga montado."""
        if mode == KEEP and not self.simulate:
            self.root = self.system.mount(disk)
        data = disk.data_partition
        return self.root or (Path(data.mounts[0]) if mode != ERASE and data and data.mounts else None)

    def downloads(self, mode: str, entry, seen: Path | None) -> tuple[Path | None, Path | None]:
        """Ventoy y el modelo, si hacen falta. Va antes de borrar nada."""
        self.system.keep_awake()
        archive = None
        if mode != KEEP:
            archive = self.download(self.system.ventoy_asset, f"Ventoy {ventoy.VERSION}")
        model = None
        if entry and not (seen and setup_drive.has_model(seen, entry)):
            model = self.download(setup_drive.model_asset(entry), entry.name)
        return archive, model

    def apply(self, disk: Disk, mode: str, archive: Path | None, model: Path | None, entry) -> None:
        if mode != KEEP:
            disk = self.ventoy_step(disk, mode, archive)
            self.root = self.system.mount(disk)
        self.touched = True
        self.ui.say("\nCopiando MIIA a la unidad (en un USB 2.0 puede tardar varios minutos)…")
        setup_drive.install(self.root, self.pkg, model, entry, ventoy.VERSION if mode != KEEP else None,
                            self.ui.say, lambda done, total: self.ui.progress("Copia", done, total))

    def close(self) -> None:
        if self.root is not None:
            root, self.root = self.root, None
            self.system.finish(root)


class Installer(Engine):
    """Modo texto."""

    # --- preguntas -----------------------------------------------------------------------
    def choose(self, prompt: str, count: int, default: int | None = None) -> int:
        while True:
            text = self.ui.ask(prompt)
            if text.lower() in ("salir", "exit", "q"):
                raise Cancelled
            if not text and default is not None:
                return default
            if text.isascii() and text.isdigit() and 1 <= int(text) <= count:
                return int(text)
            self.ui.say(f"  Escribí un número del 1 al {count}, o «salir».")

    def choose_disk(self) -> Disk:
        while True:
            found = self.system.list_disks()
            offered = [d for d in found if not d.blocked]
            rejected = [d for d in found if d.blocked]
            self.ui.say()
            if rejected:
                self.ui.say("Discos que no se tocan:")
                for d in rejected:
                    self.ui.say(f"   -  {d.describe()}: {d.blocked}")
            if offered:
                self.ui.say("Discos USB que se pueden preparar:")
                for n, d in enumerate(offered, 1):
                    self.ui.say(f"  {n}. {d.describe()}  [{d.id if d.id.startswith('/') else 'disco ' + d.id}]")
                    self.ui.say(f"       {self.contents(d)}")
                n = self.choose(f"Elegí un disco (1-{len(offered)}, «salir» para terminar): ", len(offered))
                return offered[n - 1]
            self.ui.say("No encontré ningún disco USB que se pueda preparar.")
            if self.ui.ask("Enchufá uno y apretá Enter para volver a buscar («salir» para terminar): ").lower() \
                    in ("salir", "exit", "q"):
                raise Cancelled

    def choose_mode(self, disk: Disk) -> str:
        data = disk.data_partition
        if not data:
            self.ui.say("\nEste disco no tiene Ventoy. Instalarlo BORRA todo lo que haya en el disco.")
            return ERASE
        if data.label != DATA_LABEL:
            self.ui.say(f"\nEl disco tiene Ventoy, pero su partición se llama «{data.label}» y MIIA la busca como "
                        f"«{DATA_LABEL}». Cambiale el nombre a {DATA_LABEL} y volvé a correr el instalador, o "
                        "empezá de cero.")
            if self.choose("  1. Salir sin tocar nada\n  2. Empezar de cero: BORRA TODO el disco\nOpción [1]: ",
                           2, 1) == 1:
                raise Cancelled
            return ERASE
        if disk.boot_is_broken:
            where = " ".join(disk.boot_partition.mounts) or "VTOYEFI"
            self.ui.say(f"\nEste disco tiene Ventoy, pero su partición de arranque ({where}, de 32 MB) fue formateada: "
                        "así no arranca. Tus archivos están en la otra partición.")
            self.ui.say(f"  1. Repararlo: reinstalar el arranque con Ventoy {ventoy.VERSION} y poner MIIA. "
                        "No borra tus archivos.")
            self.ui.say("  2. Empezar de cero: BORRA TODO el disco.")
            return {1: KEEP_AND_UPDATE, 2: ERASE}[self.choose("Opción [1]: ", 2, 1)]
        self.ui.say("\nEste disco ya tiene Ventoy. ¿Qué hago?")
        self.ui.say("  1. Instalar o actualizar MIIA. No borra nada: quedan tus ISO y tus archivos.")
        self.ui.say(f"  2. Lo mismo, y además actualizar Ventoy a la versión {ventoy.VERSION} (tampoco borra tus archivos).")
        self.ui.say("  3. Empezar de cero: BORRA TODO el disco.")
        return {1: KEEP, 2: KEEP_AND_UPDATE, 3: ERASE}[self.choose("Opción [1]: ", 3, 1)]

    def choose_model(self, disk: Disk, root: Path | None):
        """Devuelve la entrada del catálogo, o None (sin IA, o dejar la que ya está)."""
        models = self.catalog.models
        present = self.present_models(root)
        self.ui.say("\nIA local (opcional). Sin IA, MIIA funciona igual, con reglas.")
        if present:
            self.ui.say("  Ya está en la unidad: " + ", ".join(m.name for m in present))
        self.ui.say("  1. " + ("No agregar otro modelo" if present else "Sin IA"))
        for n, m in enumerate(models, 2):
            ram = self.catalog.profiles[m.profile].min_available_mb / 1000
            self.ui.say(f"  {n}. {m.name}: {human_size(m.size_bytes)}; para equipos con {ram:g} GB de RAM libre o más")
        default = 1 if present else next((n for n, m in enumerate(models, 2) if m.profile == "medium"), 1)
        while True:
            n = self.choose(f"Modelo [{default}]: ", len(models) + 1, default)
            entry = None if n == 1 else models[n - 2]
            if entry is None or self.fits(disk, entry):
                return entry
            self.ui.say("  Ese modelo no entra en este disco.")

    def confirm_erase(self, disk: Disk) -> None:
        self.ui.say("\n" + "!" * 72)
        self.ui.say(f"  Se va a BORRAR TODO lo que hay en: {disk.describe()}")
        self.ui.say(f"  Ahora tiene: {self.contents(disk)}")
        self.ui.say("  No se puede deshacer.")
        self.ui.say("!" * 72)
        typed = self.ui.ask(f"Para confirmar, escribí el nombre del disco ({disk.confirm_text}): ")
        if " ".join(typed.split()).casefold() != disk.confirm_text.casefold():
            self.ui.say("No coincide: no se tocó nada.")
            raise Cancelled

    def run(self) -> None:
        self.ui.say(f"Instalador de MIIA SysToolkit {self.pkg.version}")
        self.ui.say(f"Paquete verificado. Huella de la firma: {self.pkg.fingerprint}")
        self.ui.say("(compará la huella con la publicada en la página del proyecto)")
        disk = self.choose_disk()
        mode = self.choose_mode(disk)
        seen = self.look_inside(disk, mode)
        entry = self.choose_model(disk, seen)
        self.check_capacity(disk, entry)
        if self.simulate:
            self.ui.say(f"\nSimulación: modo «{mode}» en {disk.describe()}, "
                        f"{'sin modelo nuevo' if entry is None else 'con ' + entry.name}. No se bajó ni escribió nada.")
            return
        archive, model = self.downloads(mode, entry, seen)
        if mode == ERASE:
            self.confirm_erase(disk)
        self.apply(disk, mode, archive, model, entry)
        self.save_language()
        try:
            self.iso_step()
        except (Cancelled, KeyboardInterrupt):
            self.ui.say("\n  Sin más ISO. MIIA ya quedó instalada.")
        else:
            with contextlib.suppress(Cancelled, KeyboardInterrupt):
                self.tools_step()
        self.ui.say("\nTerminando de escribir…")
        self.close()
        self.goodbye()

    def iso_step(self) -> None:
        here = isos.on_drive(self.root)
        self.ui.say("\nISO en la unidad:" if here else "\nTodavía no hay ninguna ISO en la unidad.")
        for rel in here:
            self.ui.say(f"  - {rel}: {isos.status(rel)}")
        self.ui.say("Podés copiar ISO ahora, o después arrastrándolas a la unidad como cualquier archivo.")
        while text := self.ui.ask("Ruta de una ISO para copiar (Enter para terminar): "):
            if text.lower() in ("salir", "exit", "q"):
                return
            source = Path(text.strip("\"'")).expanduser()
            try:
                dest = isos.copy_to_drive(source, self.root,
                                          lambda done, total: self.ui.progress(source.name, done, total))
                self.ui.say(f"  {dest.name}: {isos.status(dest.name)}")
            except InstallerError as exc:
                self.ui.say(f"  [!] {exc}")

    def tools_step(self) -> None:
        """Scripts del usuario (ADR 0029)."""
        own, problems = setup_drive.own_tools(self.root)
        self.ui.say("\nHerramientas tuyas (opcional): scripts .sh o .py con el encabezado de «ejemplos».")
        for t in own:
            self.ui.say(f"  - {t.filename}: {t.manifest['summary']['es']}")
        for problem in problems:
            self.ui.say(f"  [!] {problem}")
        self.ui.say("MIIA no puede revisar qué hacen: agregá solo los tuyos o los de alguien de confianza.")
        while text := self.ui.ask("Ruta de un script para agregar (Enter para terminar): "):
            if text.lower() in ("salir", "exit", "q"):
                return
            try:
                new = user_tools.read(Path(text.strip("\"'")).expanduser())
                own = [t for t in own if t.id != new.id] + [new]
                setup_drive.save_own_tools(self.root, own)
                self.ui.say(f"  {new.filename}: agregada ({new.manifest['summary']['es']})")
            except (InstallerError, user_tools.UserToolError) as exc:
                self.ui.say(f"  [!] {exc}")

    def goodbye(self) -> None:
        self.ui.say("\nListo. La unidad quedó preparada.")
        self.ui.say("  1. Copiá las ISO que quieras a la unidad, si todavía no lo hiciste.")
        self.ui.say("  2. Expulsala de forma segura y arrancá el equipo desde ella.")
        self.ui.say("  3. En la distro, abrí una terminal y escribí: miia")
        self.ui.say("Con Secure Boot, la primera vez Ventoy pide registrar su clave: "
                    "https://www.ventoy.net/en/doc_secure.html")
