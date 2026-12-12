"""Arranque del instalador desde el paquete de release (`python -I -B instalar.py`).

`-I` no agrega la carpeta del script a sys.path: se agregan acá las del paquete, absolutas.
"""

import sys
from pathlib import Path

if sys.version_info < (3, 12):
    sys.stderr.write("[MIIA] se requiere Python 3.12 o superior (encontrado %d.%d)\n" % sys.version_info[:2])
    sys.exit(2)

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "MIIA" / "runtime")]

from installer.__main__ import main  # noqa: E402

sys.exit(main(root=ROOT))
