r"""Arma las entradas de inyección de MIIA en `ventoy/ventoy.json` de la unidad.

    python deploy/ventoy_config.py D:\              # muestra el resultado, no escribe
    python deploy/ventoy_config.py D:\ --escribir   # escribe (guarda el anterior en ventoy.json.anterior)

Ventoy declara la inyección por imagen, con la ruta exacta: si el usuario cambia una ISO por
una versión nueva, MIIA desaparece de esa distro sin aviso. Para evitarlo (2026-12-10):

- **Comodín:** según la documentación de Ventoy, `image` admite `*`, que vale exactamente un
  carácter y solo en el nombre del archivo. Cada dígito del nombre se cambia por `*`:
  `archlinux-2026.12.01-x86_64.iso` cubre cualquier Arch mensual. En Ubuntu se agrega la
  variante con versión de punto (26.04 y 26.04.1 tienen largos distintos).
- **Carpeta (`parent`):** toda ISO dentro de `/MIIA-ISO` recibe la inyección. Ahí van solo
  ISO en las que MIIA se probó: Ventoy no distingue, y en las demás no se sabe qué hace.

Solo se declaran las familias probadas o en prueba con MIIA (Kali, Arch, Fedora Workstation,
Mint y Ubuntu desktop). Las entradas que no usan el archivo de MIIA y el resto de la
configuración del usuario se conservan tal cual.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ARCHIVE = "/ventoy/miia_injection.tar.gz"
FOLDER = "/MIIA-ISO"
FAMILIES = {
    "Kali": re.compile(r"^kali-linux-[0-9.]+-live-amd64\.iso$"),
    "Arch": re.compile(r"^archlinux-[0-9.]+-x86_64\.iso$"),
    "Fedora": re.compile(r"^Fedora-Workstation-Live-[0-9.-]+\.x86_64\.iso$"),
    "Mint": re.compile(r"^linuxmint-[0-9.]+-(cinnamon|mate|xfce)-64bit\.iso$"),
    "Ubuntu": re.compile(r"^ubuntu-[0-9.]+-desktop-amd64\.iso$"),
}
UBUNTU_VERSION = re.compile(r"^ubuntu-(\d\d\.\d\d)(\.\d+)?-")


def family(name: str) -> str | None:
    return next((fam for fam, rx in FAMILIES.items() if rx.match(name)), None)


def wildcard(name: str) -> str:
    """Cada dígito, un `*` (en Ventoy un `*` vale exactamente un carácter)."""
    return re.sub(r"\d", "*", name)


def patterns(name: str) -> list[str]:
    """Comodines para una ISO de una familia conocida; vacío si no es de las probadas."""
    if family(name) is None:
        return []
    out = [wildcard(name)]
    m = UBUNTU_VERSION.match(name)
    if m:  # 26.04 y 26.04.1: se cubren los dos largos
        rest = name[m.end() - 1:]
        out = [wildcard(f"ubuntu-{m.group(1)}{rest}"), wildcard(f"ubuntu-{m.group(1)}.1{rest}")]
    return out


def ventoy_match(pattern: str, name: str) -> bool:
    """Cómo compara Ventoy un nombre con comodines: mismo largo, `*` = un carácter."""
    return len(pattern) == len(name) and all(p == "*" or p == c for p, c in zip(pattern, name))


def entries_for(iso_names) -> list[dict]:
    """Primero el nombre exacto de cada ISO probada que ya está (anda en cualquier versión de
    Ventoy), después los comodines (para las versiones nuevas) y al final la carpeta."""
    exact = sorted(n for n in iso_names if family(n) is not None)
    seen: list[str] = []
    for name in exact:
        for pat in patterns(name):
            if pat not in seen:
                seen.append(pat)
    out = [{"image": "/" + name, "archive": ARCHIVE} for name in exact]
    out += [{"image": "/" + pat, "archive": ARCHIVE} for pat in seen]
    out.append({"parent": FOLDER, "archive": ARCHIVE})
    return out


def merge(existing: dict | None, iso_names) -> dict:
    """Reemplaza solo las entradas de MIIA; lo demás del usuario queda igual."""
    data = dict(existing or {})
    current = data.get("injection", [])
    if not isinstance(current, list):
        raise ValueError("ventoy.json: \"injection\" no es una lista; revisalo a mano")
    mine = [e for e in current if not (isinstance(e, dict) and e.get("archive") == ARCHIVE)]
    data["injection"] = mine + entries_for(iso_names)
    return data


def check(data: dict) -> None:
    """Lo que pide Ventoy: JSON válido con un objeto afuera, comodines solo en el nombre."""
    text = json.dumps(data, ensure_ascii=False, indent=4)
    if not isinstance(json.loads(text), dict):
        raise ValueError("ventoy.json tiene que ser un objeto")
    for e in data.get("injection", []):
        image = e.get("image", "") if isinstance(e, dict) else ""
        if "*" in image.rpartition("/")[0]:
            raise ValueError(f"comodín en la carpeta, Ventoy no lo admite: {image}")
        if isinstance(e, dict) and e.get("parent", "").endswith("/"):
            raise ValueError(f"parent no puede terminar en /: {e['parent']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("drive", type=Path, help="raíz de la partición de Ventoy (por ejemplo D:\\)")
    ap.add_argument("--escribir", action="store_true", help="escribir ventoy/ventoy.json (si no, solo muestra)")
    args = ap.parse_args(argv)

    root = args.drive
    if not (root / "ventoy").is_dir() and not args.escribir:
        print(f"aviso: {root} no tiene carpeta ventoy/; ¿es la partición de Ventoy?", file=sys.stderr)
    isos = [p.name for p in root.glob("*.iso")] + [f"{FOLDER[1:]}/{p.name}" for p in (root / FOLDER[1:]).glob("*.iso")]
    config = root / "ventoy" / "ventoy.json"
    existing = json.loads(config.read_text(encoding="utf-8-sig")) if config.is_file() else None
    data = merge(existing, [n for n in isos if "/" not in n])
    check(data)
    text = json.dumps(data, ensure_ascii=False, indent=4) + "\n"

    for name in sorted(isos):
        pats = [e["image"] for e in data["injection"] if "image" in e and ventoy_match(e["image"][1:], name)]
        how = "carpeta MIIA-ISO" if "/" in name else (pats[0] if pats else "sin MIIA (no probada)")
        print(f"  {name}: {how}")
    if not args.escribir:
        print(text)
        return 0
    if config.is_file():
        (config.parent / "ventoy.json.anterior").write_bytes(config.read_bytes())
    config.parent.mkdir(exist_ok=True)
    (root / FOLDER[1:]).mkdir(exist_ok=True)
    config.write_bytes(text.encode("utf-8"))
    json.loads(config.read_text(encoding="utf-8"))
    print(f"escrito {config} (el anterior quedó en ventoy.json.anterior) y creada la carpeta {FOLDER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
