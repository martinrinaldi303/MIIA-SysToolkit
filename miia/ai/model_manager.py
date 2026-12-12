"""Modelos y `llama-server` local (ADR 0006 y 0010).

- Catálogo `config/models.catalog.json`: binario y modelos con SHA-256, licencia y perfil.
- Perfil Lite/Medium/Advanced por RAM disponible (`MemAvailable`), nunca por la total.
- `LlamaServer`: arranque a pedido en 127.0.0.1, puerto libre, clave aleatoria, sin web UI
  y sin red; espera a `/health` y se detiene limpio. Los argumentos van siempre en lista.

Nada de esto es requisito: si falta el binario, el modelo o la RAM, `plan_model` devuelve
el motivo y MIIA sigue con el backend de reglas.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import stat
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from miia.core.paths import CATALOG_FILE, install_root, models_dir
from miia.core.schema import ValidationError, load_schema, validate
from miia.core.textsafe import sanitize_text

PROFILE_ORDER = ("lite", "medium", "advanced")
LOAD_RATE_BYTES_S = 8 * 1024 * 1024   # USB 2.0 conservador: ~8 MB/s
LOAD_TIMEOUT_BASE_S = 60.0
MAX_RESPONSE_BYTES = 256 * 1024
BIN_DIR = Path("bin") / "linux-x86_64"   # relativo a la carpeta MIIA de la unidad
ENTRY = "llama-server"
# Copias de bibliotecas del sistema que la unidad lleva por si la distro no las trae
# (OpenSSL 3 en distros que pasaron a OpenSSL 4, como Ubuntu 26.10). ADR 0022.
COMPAT_DIR = "compat"
# Donde las distros x86_64 dejan las bibliotecas del sistema (Debian/Ubuntu, Fedora, Arch).
SYSTEM_LIB_DIRS = (Path("/usr/lib/x86_64-linux-gnu"), Path("/lib/x86_64-linux-gnu"), Path("/usr/lib64"),
                   Path("/lib64"), Path("/usr/lib"), Path("/lib"))


class ModelError(Exception):
    """El modelo o el servidor no están disponibles; el motivo se le muestra al usuario."""


@dataclass(frozen=True)
class Profile:
    name: str
    min_available_mb: int
    max_file_mb: int
    ctx_size: int


@dataclass(frozen=True)
class ModelEntry:
    name: str
    file: str
    sha256: str
    size_bytes: int
    profile: str
    quantization: str
    license: str
    source_url: str


@dataclass(frozen=True)
class Catalog:
    llama_server: dict | None
    profiles: dict[str, Profile]
    models: tuple[ModelEntry, ...]


def load_catalog(path: Path = CATALOG_FILE) -> Catalog:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        validate(data, load_schema("model-catalog"))
    except (OSError, ValueError, ValidationError) as exc:
        raise ModelError(f"catálogo de modelos inválido ({path.name}): {exc}") from exc
    profiles = {name: Profile(name, **data["profiles"][name]) for name in PROFILE_ORDER}
    models = tuple(ModelEntry(**m) for m in data["models"])
    for m in models:
        if m.size_bytes > profiles[m.profile].max_file_mb * 1024 * 1024:
            raise ModelError(f"catálogo: {m.file} supera el tamaño máximo del perfil {m.profile}")
    server = data["llama_server"]
    if server is not None:
        names = [f["name"] for f in server["files"]]
        if ENTRY not in names or len(set(names)) != len(names):
            raise ModelError("catálogo: los archivos de llama-server no incluyen el ejecutable o se repiten")
        compat = [f["name"] for f in (server.get("compat_libs") or {}).get("files", [])]
        if len(set(compat)) != len(compat) or not set(compat) <= set(server["system_libs"]):
            raise ModelError("catálogo: las bibliotecas de respaldo se repiten o no reemplazan a una del sistema")
    return Catalog(server, profiles, models)


def select_profile(catalog: Catalog, mem_available_mb: int | None) -> Profile | None:
    """El perfil más alto cuyo mínimo de RAM disponible se cumple. Sin dato de RAM: ninguno."""
    if mem_available_mb is None:
        return None
    best = None
    for name in PROFILE_ORDER:
        profile = catalog.profiles[name]
        if mem_available_mb >= profile.min_available_mb:
            best = profile
    return best


@dataclass(frozen=True)
class Selection:
    profile: Profile
    model: ModelEntry
    model_path: Path
    server_dir: Path
    server_files: tuple[tuple[str, str], ...]   # (nombre, sha256) del release
    gpu_ready: bool = False                      # el sistema tiene las bibliotecas del backend de GPU
    compat: tuple[str, ...] = ()                 # bibliotecas de respaldo de la unidad que se usan

    @property
    def binary_path(self) -> Path:
        return self.server_dir / ENTRY

    @property
    def lib_paths(self) -> tuple[Path, ...]:
        return tuple(self.server_dir / name for name, _ in self.server_files if name != ENTRY)


def missing_system_libs(names, lib_dirs=SYSTEM_LIB_DIRS) -> list[str]:
    """Bibliotecas que el release no trae y la distro tampoco (libgomp, OpenSSL 3…)."""
    return [n for n in names if not any((d / n).exists() for d in lib_dirs)]


def plan_model(catalog: Catalog, context: dict, root: Path | None = None,
               models: Path | None = None, lib_dirs=SYSTEM_LIB_DIRS) -> tuple[Selection | None, str]:
    """Elige binario y modelo para este equipo, o explica por qué no hay IA local."""
    root = root if root is not None else install_root()
    models = models if models is not None else models_dir()
    if context["kernel"].get("machine") != "x86_64":
        return None, "la IA local por ahora solo tiene binario para x86_64"
    server = catalog.llama_server
    if server is None:
        return None, "todavía no hay binario llama-server en el catálogo (Fase 4, parte 2)"
    server_dir = root / BIN_DIR
    absent = [f["name"] for f in server["files"] if not (server_dir / f["name"]).is_file()]
    if absent:
        return None, f"faltan {len(absent)} archivos de llama-server en {BIN_DIR.as_posix()} (por ejemplo {absent[0]})"
    missing = missing_system_libs(server["system_libs"], lib_dirs)
    compat_files: tuple[tuple[str, str], ...] = ()
    if missing:
        compat = server.get("compat_libs")
        covered = {f["name"] for f in compat["files"]} if compat else set()
        if not set(missing) <= covered:
            return None, f"a este sistema le faltan bibliotecas que llama-server necesita: {', '.join(missing)}"
        # Van todas juntas (libssl y libcrypto son un par): nunca una del USB con otra de la distro.
        absent = [f["name"] for f in compat["files"] if not (server_dir / COMPAT_DIR / f["name"]).is_file()]
        if absent:
            return None, (f"a este sistema le faltan bibliotecas que llama-server necesita ({', '.join(missing)}) "
                          f"y la unidad no trae la copia de respaldo en {BIN_DIR.as_posix()}/{COMPAT_DIR}")
        compat_files = tuple((f"{COMPAT_DIR}/{f['name']}", f["sha256"]) for f in compat["files"])
    profile = select_profile(catalog, context["hardware"].get("mem_available_mb"))
    if profile is None:
        return None, "no hay RAM disponible suficiente para el perfil Lite"
    rank = PROFILE_ORDER.index(profile.name)
    candidates = [m for m in catalog.models
                  if PROFILE_ORDER.index(m.profile) <= rank and (models / m.file).is_file()]
    if not candidates:
        return None, f"no hay modelos instalados para el perfil {profile.name} en {models}"
    model = max(candidates, key=lambda m: (PROFILE_ORDER.index(m.profile), m.size_bytes))
    files = tuple((f["name"], f["sha256"]) for f in server["files"]) + compat_files
    gpu_libs = server.get("gpu_libs") or []
    gpu_ready = bool(gpu_libs) and not missing_system_libs(gpu_libs, lib_dirs)
    compat_names = tuple(Path(name).name for name, _ in compat_files)
    return (Selection(profile, model, models / model.file, server_dir, files, gpu_ready, compat_names),
            f"perfil {profile.name}")


# GPU (ADR 0016). Vulkan por software (llvmpipe/lavapipe, SwiftShader) es más lento que la CPU.
_DEVICE_RE = re.compile(r"^\s*(Vulkan[0-9]{1,2}):\s*(.+?)\s*\(([0-9]+) MiB,\s*([0-9]+) MiB free\)\s*$")
_SOFTWARE_GPU = ("llvmpipe", "lavapipe", "swiftshader", "software")
MIN_GPU_FREE_MB = 1024


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    total_mb: int
    free_mb: int


def parse_devices(text: str) -> list[Device]:
    """Lee la salida de `llama-server --list-devices`."""
    out = []
    for line in text.splitlines():
        m = _DEVICE_RE.match(line)
        if m:
            out.append(Device(m.group(1), sanitize_text(m.group(2))[:80], int(m.group(3)), int(m.group(4))))
    return out


def choose_device(devices: list[Device]) -> Device | None:
    usable = [d for d in devices if not any(s in d.name.lower() for s in _SOFTWARE_GPU)
              and d.free_mb >= MIN_GPU_FREE_MB]
    return max(usable, key=lambda d: d.free_mb) if usable else None


def sha256_file(path: Path, chunk: int = 1024 * 1024, progress=None) -> str:
    """SHA-256 de un archivo; `progress(leídos, total)` se llama en cada cuarto leído."""
    digest = hashlib.sha256()
    total = path.stat().st_size if progress else 0
    done, mark = 0, 1
    with open(path, "rb") as fh:
        while block := fh.read(chunk):
            digest.update(block)
            done += len(block)
            if progress and total and mark < 4 and done * 4 >= total * mark:
                progress(done, total)
                mark += 1
    return digest.hexdigest()


def server_threads(cpu_threads: int | None) -> int | None:
    """Hilos para llama-server: deja uno libre para el sistema y la TUI.

    Con todos los hilos ocupados, en la VM de prueba (4 vCPU, 2026-12-09) el kernel
    reportó `soft lockup` de 22 a 55 s y la terminal dejaba de responder.
    """
    if not cpu_threads:
        return None  # llama-server elige
    return cpu_threads - 1 if cpu_threads > 2 else cpu_threads


def verify(selection: Selection, progress=None) -> None:
    """Compara tamaño y SHA-256 con el catálogo. Lee el modelo entero: en USB 2.0 tarda.

    `progress(leídos, total)` informa el avance de la lectura del modelo.
    """
    if selection.model_path.stat().st_size != selection.model.size_bytes:
        raise ModelError(f"{selection.model.file}: el tamaño no coincide con el catálogo")
    for name, sha in selection.server_files:
        if sha256_file(selection.server_dir / name) != sha:
            raise ModelError(f"{BIN_DIR.as_posix()}/{name} no coincide con el hash del catálogo")
    if sha256_file(selection.model_path, progress=progress) != selection.model.sha256:
        raise ModelError(f"{selection.model.file}: el hash no coincide con el catálogo")


def _die_with_parent() -> None:
    """En Linux, el servidor recibe SIGTERM si MIIA muere por cualquier motivo (incluso
    SIGKILL), así no queda un llama-server huérfano ocupando la RAM."""
    try:
        import ctypes
        import signal
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(1, signal.SIGTERM, 0, 0, 0)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass  # otro sistema o sin libc: quedan los manejadores de señales de MIIA


STAGING_PREFIX = "miia-llama-"


def other_servers(proc: Path = Path("/proc"), own_pid: int | None = None) -> list[tuple[int, int]]:
    """`llama-server` de MIIA ya corriendo (otra terminal): lista de (pid, memoria en MB).

    Se reconocen por la copia privada que ejecuta MIIA (`/tmp/miia-llama-*/llama-server`).
    Dos modelos a la vez pueden agotar la RAM (2026-12-10: dos terminales, 14 GB)."""
    found = []
    try:
        entries = list(proc.iterdir())
    except OSError:
        return found
    for entry in entries:
        if not entry.name.isdigit() or int(entry.name) == own_pid:
            continue
        try:
            argv0 = (entry / "cmdline").read_bytes().split(b"\0", 1)[0].decode("utf-8", "replace")
        except OSError:
            continue
        if f"/{STAGING_PREFIX}" not in argv0 or not argv0.endswith("/llama-server"):
            continue
        rss_mb = 0
        try:
            for line in (entry / "status").read_text(encoding="ascii", errors="replace").splitlines():
                if line.startswith("VmRSS:"):
                    rss_mb = int(line.split()[1]) // 1024
        except (OSError, ValueError, IndexError):
            pass
        found.append((int(entry.name), rss_mb))
    return sorted(found)


def _free_port() -> int:
    """La documentación no aclara si `--port 0` funciona: el puerto lo elige el sistema acá."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# llama-server toma casi todas sus opciones también de variables de entorno (LLAMA_ARG_*):
# LLAMA_ARG_TOOLS o LLAMA_ARG_AGENT encenderían herramientas que ejecutan comandos o
# escriben archivos, y LD_PRELOAD o un proxy cambiarían lo que hace el proceso. Por eso
# no se filtra lo peligroso: se pasa solo una lista blanca (auditoría 2026-12-10).
_SERVER_ENV_KEEP = {"PATH", "HOME", "LANG", "LANGUAGE", "TZ", "TMPDIR",
                    "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}  # las cuatro últimas, para los tests en Windows


def server_env(libdir: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.upper() in _SERVER_ENV_KEEP or k.upper().startswith("LC_")}
    # Las bibliotecas compartidas del release viajan junto al binario copiado.
    env["LD_LIBRARY_PATH"] = str(libdir)
    # MIIA no usa TLS. Sin la configuración del sistema, OpenSSL no carga motores ni módulos,
    # y el OpenSSL 3 de respaldo no lee la configuración del OpenSSL 4 de la distro (ADR 0022).
    env["OPENSSL_CONF"] = os.devnull
    return env


class LlamaServer:
    """Un `llama-server` propio de esta sesión de MIIA, solo en 127.0.0.1."""

    def __init__(self, binary: Path, model: Path, ctx_size: int, *, libs=(), threads: int | None = None,
                 interpreter: list[str] | None = None, extra_args: list[str] | None = None,
                 load_timeout_s: float | None = None, gpu: bool = False):
        self.binary = binary
        self.libs = tuple(libs)
        self.model = model
        self.ctx_size = int(ctx_size)
        self.threads = threads
        self.interpreter = list(interpreter or [])   # solo para tests (servidor falso en Python)
        self.extra_args = list(extra_args or [])
        size = model.stat().st_size if model.exists() else 0
        self.load_timeout_s = load_timeout_s or LOAD_TIMEOUT_BASE_S + size / LOAD_RATE_BYTES_S
        self.port: int | None = None
        self.gpu = gpu                      # probar la GPU (si hay una utilizable)
        self.device: Device | None = None   # la GPU en uso; None = CPU
        self.gpu_note: str | None = None    # por qué quedó en CPU, si se intentó la GPU
        self._key = secrets.token_urlsafe(24)
        self._proc: subprocess.Popen | None = None
        self._workdir: Path | None = None
        self._log = None

    # --- ciclo de vida -------------------------------------------------------------------
    def argv(self, staged: Path) -> list[str]:
        args = [*self.interpreter, str(staged),
                "--host", "127.0.0.1", "--port", str(self.port),
                # La clave va en un archivo del directorio privado: en argv quedaría a la
                # vista de cualquier usuario en /proc/<pid>/cmdline.
                "--api-key-file", str(staged.parent / "api.key"), "--no-webui", "--offline",
                # Herramientas del propio servidor (shell, archivos, MCP): apagadas siempre.
                # Por defecto ya lo están, pero se dice explícito por si cambia el default.
                "--no-agent", "--no-ui-mcp-proxy",
                # Qwen3 piensa antes de responder; MIIA pide JSON directo y corto.
                "--reasoning", "off",
                "-m", str(self.model), "-c", str(self.ctx_size)]
        if self.device is not None:
            # 'auto': llama.cpp sube a la GPU las capas que entren en su memoria libre.
            args += ["--device", self.device.id, "-ngl", "auto"]
        else:
            args += ["--device", "none", "-ngl", "0"]
        if self.threads:
            args += ["-t", str(int(self.threads))]
        return args + self.extra_args

    def start(self) -> None:
        if self._proc is not None:
            return
        # exFAT sin bit de ejecución (y posiblemente noexec): se ejecuta una copia privada.
        self._workdir = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX))
        os.chmod(self._workdir, 0o700)
        staged = self._workdir / self.binary.name
        try:
            # Las bibliotecas van al lado: el release las busca con RUNPATH $ORIGIN.
            for lib in self.libs:
                shutil.copyfile(lib, self._workdir / lib.name)
            shutil.copyfile(self.binary, staged)
        except OSError as exc:
            self.stop()
            raise ModelError(f"no se pudo copiar llama-server a {self._workdir}: {exc}") from exc
        os.chmod(staged, stat.S_IRWXU)
        key_fd = os.open(self._workdir / "api.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(key_fd, "w", encoding="ascii") as fh:
            fh.write(self._key + "\n")
        if self.gpu and self.device is None:
            self.device = choose_device(self._list_devices(staged))
            if self.device is None and self.gpu_note is None:
                self.gpu_note = "no hay una GPU utilizable (Vulkan): se usa la CPU"
        self.port = _free_port()
        self._log = open(self._workdir / "server.log", "wb")
        kwargs = {"start_new_session": True, "preexec_fn": _die_with_parent} if os.name == "posix" else {}
        try:
            self._proc = subprocess.Popen(self.argv(staged), stdin=subprocess.DEVNULL, cwd=self._workdir,
                                          env=server_env(self._workdir),
                                          stdout=self._log, stderr=subprocess.STDOUT, **kwargs)
        except OSError as exc:
            self.stop()
            raise ModelError(f"no se pudo iniciar llama-server: {exc}") from exc
        # Prioridad baja: la inferencia no debe dejar sin CPU a la terminal ni al sistema.
        if hasattr(os, "setpriority"):
            try:
                os.setpriority(os.PRIO_PROCESS, self._proc.pid, 10)
            except OSError:
                pass
        try:
            self._wait_ready()
        except ModelError as exc:
            if self.device is None:
                raise
            # La GPU falló (driver, memoria): se reintenta en CPU, que es el mismo binario.
            self.gpu_note = f"la GPU {self.device.name} falló al cargar el modelo; se usa la CPU ({str(exc)[:160]})"
            self.device, self.gpu = None, False
            self.start()

    def _list_devices(self, staged: Path) -> list[Device]:
        try:
            out = subprocess.run([*self.interpreter, str(staged), "--list-devices"], stdin=subprocess.DEVNULL,
                                 capture_output=True, cwd=self._workdir, env=server_env(self._workdir),
                                 timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return []
        return parse_devices((out.stdout + out.stderr).decode("utf-8", "replace"))

    def _wait_ready(self) -> None:
        deadline = time.monotonic() + self.load_timeout_s
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                tail = self.log_tail()
                self.stop()
                raise ModelError(f"llama-server terminó al cargar (código {self._proc_code}): {tail}")
            try:
                status, _ = self._request("GET", "/health", None, timeout=2.0)
                if status == 200:
                    return
            except ModelError:
                pass
            time.sleep(0.25)
        self.stop()
        raise ModelError(f"llama-server no estuvo listo en {int(self.load_timeout_s)} s")

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    _proc_code: int | None = None

    def log_tail(self, limit: int = 400) -> str:
        if self._workdir is None:
            return ""
        try:
            data = (self._workdir / "server.log").read_bytes()[-limit:]
        except OSError:
            return ""
        return sanitize_text(data.decode("utf-8", "replace")).strip()

    def stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            self._proc_code = proc.returncode
        if self._log is not None:
            self._log.close()
            self._log = None
        if self._workdir is not None:
            shutil.rmtree(self._workdir, ignore_errors=True)
            self._workdir = None

    # --- HTTP ----------------------------------------------------------------------------
    def _request(self, method: str, path: str, body: dict | None, timeout: float) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        req.add_header("Authorization", f"Bearer {self._key}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(MAX_RESPONSE_BYTES + 1)
                status = resp.status
        except urllib.error.HTTPError as exc:
            # El motivo viene en el cuerpo (por ejemplo, un pedido más largo que el contexto).
            try:
                detail = json.loads(exc.read(4096).decode("utf-8", "replace"))
            except (OSError, ValueError):
                detail = {}
            finally:
                exc.close()
            return exc.code, detail if isinstance(detail, dict) else {}
        except (urllib.error.URLError, OSError) as exc:
            raise ModelError(f"sin respuesta de llama-server: {exc}") from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ModelError("respuesta de llama-server demasiado grande")
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, ValueError) as exc:
            raise ModelError("respuesta de llama-server no es JSON") from exc
        return status, payload if isinstance(payload, dict) else {}

    def chat(self, messages: list[dict], schema: dict, *, max_tokens: int = 256,
             timeout: float = 120.0) -> str:
        """Respuesta restringida por JSON Schema. Devuelve el texto generado (sin interpretar)."""
        if not self.running:
            raise ModelError("llama-server no está corriendo")
        body = {
            "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": {"schema": schema}},
            "max_tokens": max_tokens,
            "temperature": 0,
            "seed": 0,
        }
        status, payload = self._request("POST", "/v1/chat/completions", body, timeout=timeout)
        if status != 200:
            error = payload.get("error")
            reason = error.get("message") if isinstance(error, dict) else error
            reason = f": {sanitize_text(reason).strip()[:200]}" if isinstance(reason, str) and reason else ""
            raise ModelError(f"llama-server respondió {status}{reason}")
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelError("respuesta de llama-server sin choices[0].message.content") from exc
        if not isinstance(content, str):
            raise ModelError("el contenido generado no es texto")
        return content
