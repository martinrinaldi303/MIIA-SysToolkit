"""Que la barra de tareas de Windows muestre MIIA y no PowerShell (ADR 0026).

La ventana corre en `powershell.exe`, y Windows agrupa los botones por programa: aunque la
ventana tenga su ícono, el botón muestra el de PowerShell. Con una identidad propia
(`System.AppUserModel.ID`) es una aplicación aparte y usa el ícono de la ventana.

Lo hace el motor, desde afuera: `ventanas.ps1` solo dibuja y no llama a funciones de Windows.
Es un detalle visual, así que cualquier falla se ignora.
"""

from __future__ import annotations

import ctypes
import uuid

APP_ID = "MIIA.SysToolkit.Instalador"
STORE_IID = "886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"          # IPropertyStore
ID_KEY = ("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3", 5)        # PKEY_AppUserModel_ID
VT_LPWSTR = 31
RELEASE, SET_VALUE, COMMIT = 2, 6, 7                        # posiciones en la tabla de IPropertyStore


class _Guid(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]

    @classmethod
    def of(cls, text: str) -> "_Guid":
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


class _Key(ctypes.Structure):
    _fields_ = [("format", _Guid), ("pid", ctypes.c_uint32)]


class _Value(ctypes.Structure):        # PROPVARIANT con un texto
    _fields_ = [("kind", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3),
                ("text", ctypes.c_wchar_p), ("rest", ctypes.c_void_p)]


def _windows_of(pid: int) -> list[int]:
    """Ventanas a la vista de un proceso."""
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32")
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    found = []

    def check(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumWindows(callback(check), 0)
    return found


def _set_app_id(hwnd: int, app_id: str) -> None:
    from ctypes import wintypes
    get_store = ctypes.WinDLL("shell32").SHGetPropertyStoreForWindow
    get_store.argtypes = [wintypes.HWND, ctypes.POINTER(_Guid), ctypes.POINTER(ctypes.c_void_p)]
    get_store.restype = ctypes.HRESULT                      # un código de error se vuelve OSError
    store = ctypes.c_void_p()
    get_store(hwnd, ctypes.byref(_Guid.of(STORE_IID)), ctypes.byref(store))
    table = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents

    def method(index: int, restype, *argtypes):
        return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(table[index])
    try:
        key, value = _Key(_Guid.of(ID_KEY[0]), ID_KEY[1]), _Value(kind=VT_LPWSTR, text=app_id)
        method(SET_VALUE, ctypes.HRESULT, ctypes.POINTER(_Key), ctypes.POINTER(_Value))(
            store, ctypes.byref(key), ctypes.byref(value))
        method(COMMIT, ctypes.HRESULT)(store)
    finally:
        method(RELEASE, ctypes.c_ulong)(store)


def own_button(pid: int, app_id: str = APP_ID) -> bool:
    """Le da identidad propia a las ventanas de ese proceso. False si no se pudo."""
    try:
        ole32 = ctypes.WinDLL("ole32")
        started = ole32.CoInitialize(None) >= 0
        try:
            windows = _windows_of(pid)
            for hwnd in windows:
                _set_app_id(hwnd, app_id)
        finally:
            if started:
                ole32.CoUninitialize()
    except (OSError, AttributeError):       # fuera de Windows no existe WinDLL
        return False
    return bool(windows)
