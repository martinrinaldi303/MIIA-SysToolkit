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


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class AuditLog:
    def __init__(self, path: Path | None, session_id: str):
        """`path=None` desactiva la escritura en disco (p. ej. modo sin datos)."""
        self.path = path
        self.session_id = session_id
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    def record(self, event: str, **fields: Any) -> dict:
        entry = {"ts": utc_now(), "session": self.session_id, "event": event, **fields}
        if self.path is not None:
            line = json.dumps(entry, ensure_ascii=False, sort_keys=True)
            # O_APPEND: cada línea se agrega completa, nunca se reescribe el archivo.
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry
