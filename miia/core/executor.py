"""Ejecutor seguro → ExecutionResult (`schemas/execution-result.schema.json`).

Garantías:
- Solo ejecuta herramientas del registro, con argumentos ya validados.
- argv como lista, `shell=False`. Nunca `eval` ni interpolación de texto en un comando.
- Intérprete explícito (`bash script` / `python3 -I script`): no depende del bit de
  ejecución ni del shebang (la partición de Ventoy es exFAT, posiblemente noexec).
- Entorno mínimo (no hereda variables del usuario), stdin cerrado y directorio de
  trabajo en la carpeta de la herramienta.
- Timeout: mata al grupo de procesos completo, no solo al proceso hijo.
- Ctrl+C corta la herramienta, no MIIA. Si la herramienta modifica algo, primero avisa y
  hay que repetirlo: cortar una reparación a la mitad puede ser peor que esperarla.
- Salida acotada: se lee en streaming hasta `max_bytes`; el resto se descarta pero
  entra en el hash, así el informe indica que hubo truncado.
- Elevación solo con `sudo -n` y solo si la política lo indicó y el usuario aprobó.
- Con runtime firmado (ADR 0014), se ejecuta una copia en RAM verificada contra el
  manifiesto, no el archivo de la unidad.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from miia.core.arguments import render_argv
from miia.core.audit import utc_now
from miia.core.integrity import IntegrityError, RuntimeGuard
from miia.core.portable import PortableError
from miia.core.probe import SAFE_PATH
from miia.core.tool_registry import Tool

_STATUS_BY_EXIT = {0: "ok", 1: "error", 2: "invalid_args", 3: "missing_dependency",
                   4: "insufficient_privilege", 5: "unsupported"}
# Lo que dice `sudo -n` (con LANG=C/C.UTF-8) cuando no hay autorización vigente.
SUDO_NEEDS_PASSWORD = b"sudo: a password is required"


@dataclass(frozen=True)
class Interpreters:
    bash: str | None
    python: str = sys.executable  # el mismo Python que corre MIIA (versión ya verificada)
    sudo: str | None = None


def build_argv(tool: Tool, values: dict[str, str], interpreters: Interpreters, elevate: bool,
               script: Path | None = None) -> list[str]:
    entry = tool.manifest["entrypoint"]
    script = script or tool.script
    if entry["interpreter"] == "bash":
        if not interpreters.bash:
            raise FileNotFoundError("bash")
        base = [interpreters.bash, str(script)]
    else:
        base = [interpreters.python, "-I", str(script)]
    # Un script propio recibe sus datos directo como $1, $2… (ADR 0029).
    argv = base + ([] if tool.is_user else ["--"]) + render_argv(tool.manifest.get("argv", []), values)
    if elevate:
        if not interpreters.sudo:
            raise FileNotFoundError("sudo")
        # -n: nunca pedir contraseña dentro de una herramienta; la pre-autorización
        # (sudo -v) la hace la interfaz, con la terminal del usuario, antes de llegar acá.
        argv = [interpreters.sudo, "-n", "--"] + argv
    return argv


def detect_locale(setlocale=None) -> str:
    """C.UTF-8 si este sistema la tiene; si no, C. Puppy borra /usr/lib/locale y bash avisaba
    "cannot change locale" en cada herramienta (VM, 2026-12-10)."""
    if os.name == "nt":
        return "C.UTF-8"
    import locale
    setlocale = setlocale or locale.setlocale
    try:
        previous = setlocale(locale.LC_CTYPE)
        try:
            setlocale(locale.LC_CTYPE, "C.UTF-8")
        finally:
            setlocale(locale.LC_CTYPE, previous)
    except locale.Error:
        return "C"
    return "C.UTF-8"


CHILD_LOCALE = detect_locale()  # al importar, antes de que haya hilos


def _child_env(tool: Tool, tool_dir: Path | None = None) -> dict[str, str]:
    env = {
        "PATH": SAFE_PATH,
        "LANG": CHILD_LOCALE,
        "LC_ALL": CHILD_LOCALE,
        "MIIA_TOOL_DIR": str(tool_dir or tool.directory),
    }
    if os.name == "nt":  # solo para correr los tests en el host Windows
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")
        env["PATH"] = os.environ.get("PATH", "")
    return env


class _BoundedReader(threading.Thread):
    def __init__(self, stream, limit: int, on_line=None):
        super().__init__(daemon=True)
        self.on_line, self.partial = on_line, b""
        self.stream, self.limit = stream, limit
        self.buffer = bytearray()
        self.total = 0
        self.sha = hashlib.sha256()

    def run(self) -> None:
        # read1: entrega lo que haya sin esperar a llenar el bloque (para mostrarlo mientras corre).
        for chunk in iter(lambda: self.stream.read1(65536), b""):
            self.total += len(chunk)
            self.sha.update(chunk)
            room = self.limit - len(self.buffer)
            if room > 0:
                self.buffer += chunk[:room]
                if self.on_line is not None:
                    self._show(chunk[:room])
        if self.on_line is not None and self.partial:
            self._show(b"\n")
        self.stream.close()

    def _show(self, data: bytes) -> None:
        *lines, self.partial = (self.partial + data).split(b"\n")
        for line in lines:
            self.on_line(line.decode("utf-8", errors="replace").rstrip("\r"))


def _popen_kwargs(elevate: bool, posix: bool = os.name == "posix") -> dict:
    """Cómo se lanza la herramienta: siempre en un grupo de procesos propio, para matar todo en el timeout.

    Sin elevación, en una sesión nueva. Con elevación, en la misma sesión de la terminal de MIIA:
    sudo guarda la autorización por terminal y, en una sesión nueva, no la ve. En Fedora 45 live
    (liveuser sin contraseña y sin NOPASSWD) `sudo -v` autorizaba en la terminal, pero la
    herramienta, lanzada con sesión nueva, fallaba con "a password is required" (VM, 2026-12-11).
    """
    if not posix:
        return {}
    return {"process_group": 0} if elevate else {"start_new_session": True}


def _status(returncode: int, err: bytes, elevate: bool) -> str:
    if elevate and returncode == 1 and SUDO_NEEDS_PASSWORD in err:
        return "insufficient_privilege"  # sudo -n sin autorización: no llegó a correr la herramienta
    return _STATUS_BY_EXIT.get(returncode, "error")


def _signal_tree(proc: subprocess.Popen, name: str, sudo: str | None) -> None:
    if os.name != "posix":
        proc.kill()
        return
    if sudo:
        # Corre como root y MIIA no. Señalar desde acá no alcanza: sudo ignora el SIGTERM y con SIGKILL
        # muere él y deja viva la herramienta (Arch en VM, 2026-12-14). Con la misma autorización que la
        # lanzó, root corta el grupo entero. El grupo es el del hijo, que todavía no se recogió: su
        # número no se pudo reutilizar.
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            if subprocess.run([sudo, "-n", "--", "kill", f"-{name[3:]}", "--", f"-{proc.pid}"], check=False,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=10).returncode == 0:
                return
    with contextlib.suppress(OSError):
        os.killpg(proc.pid, getattr(signal, name))


def _stop(proc: subprocess.Popen, sudo: str | None, gently: bool) -> None:
    """Corta la herramienta y todo lo que lanzó. `gently`: primero deja que termine ella (SIGTERM)."""
    for name, wait in ((("SIGTERM", 5),) if gently else ()) + (("SIGKILL", 10),):
        _signal_tree(proc, name, sudo)
        with contextlib.suppress(subprocess.TimeoutExpired, KeyboardInterrupt):
            proc.wait(timeout=wait)
            return


def _wait(proc: subprocess.Popen, tool: Tool, notify) -> str | None:
    """Espera a la herramienta. Devuelve None si terminó, "timeout" o "cancelled" (Ctrl+C)."""
    end = time.monotonic() + tool.manifest["timeout_seconds"]
    warned = tool.risk not in ("R3", "R4")
    while True:
        try:
            proc.wait(timeout=max(0.0, end - time.monotonic()))
            return None
        except subprocess.TimeoutExpired:
            return "timeout"
        except KeyboardInterrupt:
            if warned:
                return "cancelled"
            warned = True
            notify(f"{tool.id} está modificando algo: cortarla a la mitad puede dejarlo mal. "
                   "Si querés cortarla igual, apretá Ctrl+C otra vez.")


def execute(tool: Tool, values: dict[str, str], *, plan_id: str, step: int, elevate: bool,
            interpreters: Interpreters, default_max_bytes: int, guard: RuntimeGuard | None = None,
            notify=lambda message: None, on_line=None) -> dict:
    """`on_line` recibe cada línea a medida que sale, solo si el manifiesto declara `output.live`."""
    max_bytes = tool.manifest["output"].get("max_bytes", default_max_bytes)
    started = utc_now()
    t0 = time.monotonic()

    def result(status: str, exit_code: int | None, argv: list[str], out: bytes = b"", err: bytes = b"",
               truncated: bool = False, sha: str | None = None) -> dict:
        res = {
            "plan_id": plan_id, "step": step, "tool_id": tool.id, "status": status,
            "exit_code": exit_code, "started_at": started,
            "duration_ms": int((time.monotonic() - t0) * 1000), "argv": argv, "elevated": elevate,
            "stdout": out.decode("utf-8", errors="replace"),
            "stderr": err.decode("utf-8", errors="replace"),
            "truncated": truncated, "stdout_sha256": sha or hashlib.sha256(out).hexdigest(),
        }
        if status == "ok" and not truncated and tool.manifest["output"]["format"] == "json":
            try:
                res["parsed"] = json.loads(res["stdout"])
            except json.JSONDecodeError:
                res["stderr"] += "\n[MIIA] la salida declarada como JSON no se pudo interpretar"
        return res

    if guard is None:
        return _run(tool, values, elevate, interpreters, max_bytes, result, tool.script, tool.directory, notify, on_line)
    try:
        deps = tool.manifest["dependencies"]
        base, script, tool_dir = guard.stage(tool.directory, tool.script,
                                             deps["binaries"] + deps.get("optional_binaries", []), tool.source)
    except (IntegrityError, PortableError, OSError) as exc:
        return result("error", None, [], err=f"[MIIA] no se ejecuta: {exc}".encode())
    try:
        return _run(tool, values, elevate, interpreters, max_bytes, result, script, tool_dir, notify, on_line)
    finally:
        guard.cleanup(base)


def _run(tool: Tool, values: dict[str, str], elevate: bool, interpreters: Interpreters, max_bytes: int,
         result, script: Path, tool_dir: Path, notify, on_line) -> dict:
    try:
        argv = build_argv(tool, values, interpreters, elevate, script)
    except FileNotFoundError as exc:
        return result("missing_dependency", None, [], err=f"no se encontró {exc.args[0]}".encode())

    popen_kwargs = _popen_kwargs(elevate)
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=tool_dir, env=_child_env(tool, tool_dir),
                                shell=False, **popen_kwargs)
    except OSError as exc:
        return result("error", None, argv, err=f"no se pudo iniciar: {exc}".encode())

    live = on_line if tool.manifest["output"].get("live") else None
    out_r = _BoundedReader(proc.stdout, max_bytes, live)
    err_r = _BoundedReader(proc.stderr, 65536)
    out_r.start()
    err_r.start()
    ended = _wait(proc, tool, notify)
    if ended is not None:
        _stop(proc, interpreters.sudo if elevate else None, gently=ended == "cancelled")
    out_r.join(timeout=5)
    err_r.join(timeout=5)

    truncated = out_r.total > len(out_r.buffer)
    out, err = bytes(out_r.buffer), bytes(err_r.buffer)
    sha = out_r.sha.hexdigest()
    if ended == "cancelled":
        err += "\n[MIIA] la cortaste con Ctrl+C".encode()
    if ended is not None:
        return result(ended, None, argv, out, err, truncated, sha)
    return result(_status(proc.returncode, err, elevate), proc.returncode, argv, out, err, truncated, sha)
