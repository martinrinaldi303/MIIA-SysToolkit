"""Arranque del runtime. El lanzador lo ejecuta con `python3 -I run_miia.py`.

`-I` (modo aislado) ignora PYTHONPATH, PYTHONHOME y el site de usuario, y no agrega
el directorio actual a sys.path: una sesión live con variables o archivos
manipulados no puede inyectar módulos. Por eso la ruta del paquete se agrega aquí,
de forma explícita y absoluta.
"""

import sys
from pathlib import Path

if sys.version_info < (3, 12):
    sys.stderr.write("[MIIA] se requiere Python 3.12 o superior (encontrado %d.%d)\n" % sys.version_info[:2])
    sys.exit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))

from miia.__main__ import main  # noqa: E402

sys.exit(main())
