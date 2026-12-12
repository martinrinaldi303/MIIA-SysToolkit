"""Dibuja el ícono de MIIA: `installer/miia.ico` (Windows) y `installer/miia.png` (GTK).

Solo stdlib, así el ícono se puede rehacer sin programas de dibujo. Es una «M» hecha como una
red: cinco nodos y cuatro uniones, con el nodo del medio encendido. Cada tamaño se dibuja
aparte: en los chicos (barra de título) el trazo es más grueso y van menos nodos, porque
achicar el grande deja una mancha.

Uso: python deploy/make_icon.py        (los dos archivos se versionan)
"""

from __future__ import annotations

import math
import struct
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)      # 100 % a 250 % de escala, y el Explorador
PNG_FROM = 256                                      # Windows Forms no dibuja los PNG de un .ico

TOP, BOTTOM = (64, 156, 255), (22, 48, 122)         # fondo, de arriba a la izquierda a abajo a la derecha
WHITE, SPARK = (255, 255, 255), (255, 200, 72)
NODES = ((0.255, 0.735), (0.255, 0.285), (0.5, 0.575), (0.745, 0.285), (0.745, 0.735))


def _segment(x: float, y: float, a: tuple, b: tuple) -> float:
    """Distancia de un punto a un segmento."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def _inside_tile(x: float, y: float, margin: float, radius: float) -> bool:
    qx, qy = abs(x - 0.5) - (0.5 - margin - radius), abs(y - 0.5) - (0.5 - margin - radius)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) <= radius


def _color(x: float, y: float, size: int) -> tuple[int, int, int] | None:
    """Color del dibujo en un punto (0 a 1), o None si es transparente."""
    small = size <= 24
    if not _inside_tile(x, y, 0.0 if small else 0.025, 0.2 if small else 0.225):
        return None
    t = min(1.0, max(0.0, (x * 0.45 + y * 0.85) / 1.3))
    ground = tuple(TOP[i] + (BOTTOM[i] - TOP[i]) * t for i in range(3))
    middle = math.hypot(x - NODES[2][0], y - NODES[2][1])
    if middle <= (0.125 if small else 0.092):
        return SPARK
    if middle <= (0.125 if small else 0.128):
        return ground                                # un aire entre el nodo encendido y las uniones
    stroke = 0.075 if small else 0.056 if size <= 48 else 0.046
    if any(_segment(x, y, a, b) <= stroke for a, b in zip(NODES, NODES[1:])):
        return WHITE
    if not small and any(math.hypot(x - n[0], y - n[1]) <= 0.078 for n in NODES):
        return WHITE
    return ground


def render(size: int) -> list[list[tuple[int, int, int, int]]]:
    """Píxeles RGBA por fila. Cada píxel promedia una grilla de puntos, para que no queden escalones."""
    grid = 8 if size <= 64 else 4
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            hits = [c for sy in range(grid) for sx in range(grid)
                    if (c := _color((px + (sx + 0.5) / grid) / size, (py + (sy + 0.5) / grid) / size, size))]
            if hits:
                row.append((*(round(sum(c[i] for c in hits) / len(hits)) for i in range(3)),
                            round(255 * len(hits) / (grid * grid))))
            else:
                row.append((0, 0, 0, 0))
        rows.append(row)
    return rows


def png(rows: list) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\0" + b"".join(bytes(p) for p in row) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def bmp(rows: list) -> bytes:
    """Imagen de 32 bits como la guarda un .ico: de abajo hacia arriba, BGRA, y la máscara vieja de 1 bit."""
    size = len(rows)
    color = b"".join(bytes((b, g, r, a)) for row in reversed(rows) for r, g, b, a in row)
    stride = (size + 31) // 32 * 4
    mask = b"".join(int("".join("0" if p[3] else "1" for p in row).ljust(stride * 8, "0"), 2).to_bytes(stride, "big")
                    for row in reversed(rows))
    return struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(color) + len(mask), 0, 0, 0, 0) + color + mask


def ico(images: dict[int, bytes]) -> bytes:
    head, body, offset = struct.pack("<HHH", 0, 1, len(images)), b"", 6 + 16 * len(images)
    for size, data in sorted(images.items()):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    return head + body


def main() -> int:
    drawn = {size: render(size) for size in SIZES}
    out = REPO / "installer"
    (out / "miia.ico").write_bytes(ico({s: png(r) if s >= PNG_FROM else bmp(r) for s, r in drawn.items()}))
    (out / "miia.png").write_bytes(png(drawn[256]))
    print(f"listo: {out / 'miia.ico'} ({', '.join(map(str, SIZES))} px) y miia.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
