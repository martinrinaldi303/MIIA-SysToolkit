"""Registro de auditoría append-only (JSON Lines), uno por sesión.

Guarda qué se pidió, qué se decidió y qué se ejecutó; de la salida solo guarda el
hash y el tamaño (la salida completa va al informe, con redacción).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from miia.core.textsafe import redact


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class AuditLog:
    def __init__(self, path: Path | None, session_id: str):
        """`path=None` desactiva la escritura en disco (p. ej. modo sin datos)."""
        self.path = path
        self.session_id = session_id
        self._warning: str | None = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    def pop_warning(self) -> str | None:
        """Aviso pendiente (una sola vez) si la auditoría dejó de escribirse en disco."""
        warning, self._warning = self._warning, None
        return warning

    def record(self, event: str, **fields: Any) -> dict:
        # Los valores pasan por la misma redacción que los informes: MAC, números de serie,
        # WWN y UUID no quedan en claro en el registro (auditoría 2026-12-10).
        entry = {"ts": utc_now(), "session": self.session_id, "event": event, **redact(fields)}
        if self.path is not None:
            line = json.dumps(entry, ensure_ascii=False, sort_keys=True)
            try:
                # O_APPEND: cada línea se agrega completa, nunca se reescribe el archivo.
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                with os.fdopen(fd, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError as exc:
                # Unidad desconectada o llena: la sesión sigue sin auditoría en disco, con aviso.
                self._warning = (f"no se pudo escribir la auditoría en {self.path} ({exc}); "
                                 "lo que sigue de esta sesión no queda registrado en disco")
                self.path = None
        return entry
