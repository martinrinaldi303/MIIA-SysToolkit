"""Abre las ventanas en Windows (ADR 0026).

Windows ya trae PowerShell 5.1 con Windows Forms; el Python embebible no trae `tkinter`. El
motor corre acá y las ventanas (`ventanas.ps1`) en otro proceso. Se hablan por dos
canalizaciones anónimas y no por la entrada estándar: PowerShell se la queda cuando está
redirigida.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from installer import systems, taskbar, wizard
from installer.window import Window, WindowError

SCRIPT = Path(__file__).with_name("ventanas.ps1")
OPEN_TIMEOUT_S = 40.0       # el primer arranque de PowerShell puede ser lento


def argv(script: Path, read_handle: int, write_handle: int) -> list[str]:
    root = os.environ.get("SystemRoot", r"C:\Windows")
    exe = os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return [exe, "-NoProfile", "-Sta", "-ExecutionPolicy", "Bypass", "-File", str(script),
            "-InHandle", str(read_handle), "-OutHandle", str(write_handle)]


def open_window(script: Path = SCRIPT) -> tuple[Window, subprocess.Popen]:
    import msvcrt
    to_read, to_write = os.pipe()           # motor → ventana
    from_read, from_write = os.pipe()       # ventana → motor
    handles = [msvcrt.get_osfhandle(to_read), msvcrt.get_osfhandle(from_write)]
    try:
        for handle in handles:
            os.set_handle_inheritable(handle, True)
        info = subprocess.STARTUPINFO()
        info.lpAttributeList = {"handle_list": list(handles)}     # hereda solo estos dos
        # Sin esto, Windows agranda la ventana como una imagen y las letras salen borrosas.
        env = {**os.environ, "__COMPAT_LAYER": "HighDpiAware"}
        proc = subprocess.Popen(argv(script, *handles), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, env=env, startupinfo=info,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError as exc:
        os.close(to_write)
        os.close(from_read)
        raise WindowError(str(exc)) from exc
    finally:
        os.close(to_read)
        os.close(from_write)
    window = Window(os.fdopen(from_read, "rb"), os.fdopen(to_write, "wb"))
    try:
        window.wait_ready(OPEN_TIMEOUT_S)
    except WindowError:
        proc.kill()
        raise
    taskbar.own_button(proc.pid)
    return window, proc


def text_mode(root: Path, simulate: bool) -> int:
    """Plan B: una consola nueva con las mismas preguntas, con los permisos que ya se tienen."""
    exe = Path(sys.executable).with_name("python.exe")
    args = [str(exe), "-I", "-B", str(root / "instalar.py"), "--pausa"] + (["--simular"] if simulate else [])
    return subprocess.call(args, creationflags=subprocess.CREATE_NEW_CONSOLE)


def run(root: Path, simulate: bool = False) -> int:
    try:
        window, proc = open_window()
    except WindowError:
        return text_mode(root, simulate)
    code = wizard.session(window, systems.current(root), root, simulate)
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()
    return code
