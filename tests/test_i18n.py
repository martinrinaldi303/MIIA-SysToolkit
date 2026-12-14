"""Idioma (ADR 0031): que el inglés esté completo y que traducir no cambie nada más."""

import ast
import json
import re
import tempfile
import unittest
from pathlib import Path

from miia import i18n
from miia.ai.intent_parser import RulesBackend, is_refused
from miia.core.paths import TOOLS_DIR
from miia.core.tool_registry import load_registry
from miia.i18n import english
from miia.interface import smalltalk

REPO = Path(__file__).resolve().parents[1]
SPANISH = re.compile(
    r"[áéíóúñ¿¡«]|\b(de|la|el|los|las|un|una|no se|no hay|que|con|sin|para|por|está|esta|este|del|al|ya|falta|"
    r"faltan|desde|hasta|como|más|pero|solo|todo|todos|otra|otro|disco|archivo|archivos|carpeta|equipo|red|"
    r"error al|usuario|salida|entrada|tarda|sobre|entre|cada|muy|menos|nada|ningun[oa]?)\b", re.I)
# Textos que no ve quien usa MIIA: errores de quien la desarrolla, consultas SQL y datos internos.
INTERNAL_FILES = {"schema.py", "database_migrations.py", "ed25519.py", "intents.py", "evaluation.py", "english.py"}
INTERNAL = re.compile(
    r"^(\[… salida rec|en español riop|\{\} «\{\}»|SELECT|INSERT|UPDATE|DELETE|CREATE|#!/|\(\?|Sos |Tu tarea|Formato|Reglas|Respondé|\d\) |- |  |<<<|Intenciones disp"
    r"|Experiencias anteriores de la memoria|Herramienta: |Cómo terminó| Parámetros|Intención|Pedido: \{\}\. Int| Solución verif"
    r"|ruta a miia|muestra el entorno detectado \(|lista herramientas y disp|copia los archivos de det|mide un int|es o en; si"
    r"|MIIA SysToolkit: asist|origin es|el script |nombres de par|par[áa]metro |argv ref|R4 debe|id de herr|intención dup"
    r"|la intención \{\} usa|\{\} (no )?declara la int|\{\} no es una lista|blockdevices no|línea \{\}|idioma desc|\nque para)")


INSTALLER_INTERNAL = re.compile(r"^(Prepara un disco USB|mostrar los discos|hacer las preguntas|usar el asistente|es o en$"
                                r"|con |--why)")


def spanish_texts(path: Path) -> dict[str, int]:
    """Los textos del código que parecen un mensaje en español, como plantillas con {}."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip, found = set(), {}
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            skip.add(id(body[0].value))
        if isinstance(node, ast.JoinedStr):
            skip |= {id(v) for v in node.values if isinstance(v, ast.Constant)}
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("split", "compile", "record"):
            skip |= {id(n) for a in [*node.args, node.func] for n in ast.walk(a)}
        if isinstance(node, (ast.Set, ast.Tuple)) and len(node.elts) > 3:
            skip |= {id(e) for e in node.elts}      # listas de palabras que se reconocen
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.JoinedStr):
            text = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        else:
            continue
        if " " in text.strip() and SPANISH.search(text):
            found.setdefault(text, node.lineno)
    return found


def catalog_keys(name: str) -> str:
    return "\n".join(i18n.parse((REPO / "miia" / "i18n" / "en" / f"{name}.txt").read_text(encoding="utf-8")))


def part_of_a_message(text: str, keys: str) -> bool:
    """¿Es un pedazo de una frase que el código arma con varias? En el catálogo está entera."""
    piece = text.strip().removeprefix("MIIA: ").strip(" ·")
    return bool(re.search(".{0,60}?".join(re.escape(p) for p in piece.split("{}")), keys))


def untranslated(text: str, translate) -> bool:
    sample = text
    for n in range(text.count("{}")):
        sample = sample.replace("{}", f"X{n}X", 1)
    done = translate(sample)
    return any(a == b and SPANISH.search(a) for a, b in zip(sample.split("\n"), done.split("\n")))


class English(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "es")


class Complete(English):
    maxDiff = None

    def test_every_message_of_miia_has_a_translation(self):
        missing, keys = [], catalog_keys("core")
        for path in sorted((REPO / "miia").rglob("*.py")):
            if path.name in INTERNAL_FILES or "i18n" in path.parts:
                continue
            missing += [f"{path.name}:{line}: {text!r}" for text, line in spanish_texts(path).items()
                        if not INTERNAL.match(text.lstrip("\n")) and untranslated(text, i18n.tr)
                        and not part_of_a_message(text, keys)]
        self.assertEqual(missing, [], "\n" + "\n".join(missing))

    def test_every_message_of_the_installer_has_a_translation(self):
        missing, keys = [], catalog_keys("installer") + "\n" + catalog_keys("core")
        for path in sorted((REPO / "installer").glob("*.py")):
            missing += [f"{path.name}:{line}: {text!r}" for text, line in spanish_texts(path).items()
                        if not INSTALLER_INTERNAL.match(text.lstrip("\n")) and untranslated(text, i18n.tr_installer)
                        and not part_of_a_message(text, keys)]
        self.assertEqual(missing, [], "\n" + "\n".join(missing))

    def test_every_message_of_the_tools_has_a_translation(self):
        """Las líneas enteras que las herramientas escriben con echo, miia_section, miia_die y note."""
        missing, keys = [], catalog_keys("tools")
        for path in [TOOLS_DIR / "_lib" / "common.sh", *sorted(TOOLS_DIR.glob("*/*/run.sh"))]:
            for text in re.findall(r'''(?:echo|miia_section|note|ok|warn|bad|unk|miia_die \d) "((?:[^"\\$`]|\\.)*)"''',
                                   path.read_text(encoding="utf-8")):
                text = text.replace('\\"', '"').strip()
                if SPANISH.search(text) and untranslated(text, i18n.tr_output) and not part_of_a_message(text, keys):
                    missing.append(f"{path.parent.name}: {text}")
        self.assertEqual(missing, [], "\n" + "\n".join(missing))

    def test_every_title_of_the_tools_has_a_translation(self):
        same = re.compile(r"^(Hash|Windows \(|PCI$|USB$|lm-sensors|hwmon|/etc/|systemd-|nftables|iptables|ufw$|firewalld$|Swap$"
                          r"|Plan$|Kernel$|CPU$|X$)")
        for path in sorted(TOOLS_DIR.glob("*/*/run.sh")):
            for title in re.findall(r'miia_section "([^"]*)"', path.read_text(encoding="utf-8")):
                title = re.sub(r"\$\{[^}]*\}|\$\w+|\$\([^)]*\)", "X", title)
                line = f"== {title} =="
                self.assertTrue(same.match(title) or i18n.tr_output(line) != line, f"{path.parent.name}: {title}")

    def test_tasks_and_parameters(self):
        missing = []
        for entry in json.loads((TOOLS_DIR / "intents.json").read_text(encoding="utf-8"))["intents"]:
            missing += [t for t in (entry["summary"]["es"], entry["announce"]) if i18n.tr(t) == t]
            self.assertTrue(english.KEYWORDS.get(entry["id"]), entry["id"])
        for tool in load_registry().tools.values():
            missing += [p["description"] for p in tool.parameters
                        if SPANISH.search(p["description"]) and i18n.tr(p["description"]) == p["description"]]
            for p in tool.parameters:
                missing += [c for c in p.get("choices", []) if p["type"] == "enum" and c not in english.CHOICES
                            and c not in ("sha256", "sha1", "md5", "bios", "uefi", "xfce", "kde", "gnome", "mate",
                                          "lxqt", "live", "auto", "usb", "internet", "dhcp")]
        self.assertEqual(missing, [])

    def test_catalogs_are_well_formed(self):
        for path in sorted((REPO / "miia" / "i18n").glob("*/*.txt")):
            for spanish, text in i18n.parse(path.read_text(encoding="utf-8")).items():
                with self.subTest(path=path.name, text=spanish):
                    holes = re.findall(r"\{(\d*)\}", text)
                    if any(holes):
                        self.assertEqual(sorted(map(int, holes)), list(range(spanish.count("{}"))))
                    else:
                        self.assertEqual(len(holes), spanish.count("{}"))
                    self.assertTrue(text.strip())


class Translate(English):
    def test_composed_messages(self):
        for spanish, expected in {
            "MIIA: encontré 3 experiencias anteriores relacionadas:": "MIIA: I found 3 related earlier experiences:",
            "CPU: Intel (2 hilos)": "CPU: Intel (2 threads)",
            "  1. storage.mount  [pide confirmación] R3: modifica el sistema (se elevará con sudo)":
                "  1. storage.mount  [asks for confirmation] R3: changes the system (will be elevated with sudo)",
            "  1. /dev/mmcblk1  tarjeta SD/eMMC · SLD64G · 61.9 GB · 2 particiones":
                "  1. /dev/mmcblk1  SD card/eMMC · SLD64G · 61.9 GB · 2 partitions",
            "¿Autorizás storage.mount device=/dev/sda2? (R3: modifica el sistema) [s/N]: ":
                "Do you authorize storage.mount device=/dev/sda2? (R3: changes the system) [y/N]: ",
            "Título: ": "Title: ",
            "/dev/sda  300M · scsi_debug · ext4 «PRUEBA» · montado en /mnt/dato · solo lectura":
                "/dev/sda  300M · scsi_debug · ext4 «PRUEBA» · mounted at /mnt/dato · read-only",
            "  #14 2026-12-14 · Arch Linux · storage.fs_check · sin revisar: check filesystem":
                "  #14 2026-12-14 · Arch Linux · storage.fs_check · not reviewed: check filesystem",
            "¿Cuál de estas opciones necesitás? a (Espacio libre y usado.); b (Temperaturas y sensores.)":
                "Which of these do you need? a (Free and used space.); b (Temperatures and sensors.)",
        }.items():
            self.assertEqual(i18n.tr(spanish), expected)

    def test_tool_output_only_uses_its_own_catalog(self):
        """Un archivo que se llama como un mensaje de MIIA no cambia de nombre en la pantalla."""
        for name in ("fotos en casa.zip", "informe guardado", "/mnt/usb/solo lectura.txt"):
            self.assertEqual(i18n.tr_output(name), name)

    def test_hostile_text_does_not_hang(self):
        self.assertEqual(i18n.tr("a" * 100_000), "a" * 100_000)
        i18n.tr(" en " * 900)
        i18n.tr("(" * 1500 + " · " * 500)

    def test_spanish_is_left_alone(self):
        i18n.set_language("es")
        self.assertEqual(i18n.tr("Estado: operativo"), "Estado: operativo")

    def test_choice_is_remembered(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(i18n.load(Path(tmp)))
            i18n.save(Path(tmp) / "config", "en")
            self.assertEqual(i18n.load(Path(tmp) / "config"), "en")
            (Path(tmp) / "idioma").write_bytes(b"\xff\xfe cualquier cosa")
            self.assertIsNone(i18n.load(Path(tmp)))


class Requests(unittest.TestCase):
    """Los pedidos en inglés se entienden siempre, también con MIIA en español."""

    def test_yes_is_accepted_in_every_question(self):
        """«y» no hacía nada en las preguntas de la memoria (notebook, 2026-12-14)."""
        self.assertTrue({"s", "si", "sí", "y", "yes"} <= i18n.YES)
        for path in (REPO / "miia" / "interface").glob("*.py"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r'\("s", "si"', path.name)

    def test_launchers_speak_both_languages(self):
        launcher = (REPO / "launcher" / "miia.sh").read_text(encoding="utf-8")
        self.assertIn("config/idioma", launcher)
        self.assertEqual(launcher.count('echo "[MIIA]'), 2)         # solo los de say()
        for rel in ("installer/launch/instalar.sh", "installer/lanzador/unico.sh"):
            for line in (REPO / rel).read_text(encoding="utf-8").splitlines():
                if 'echo "[MIIA]' in line and "the file is" not in line and "esta incompleto" not in line:
                    self.assertIn(" / ", line, rel)

    def test_commands(self):
        for typed, meant in {"/help": "/ayuda", "/Expert 23": "/experto 23", "/AI Start": "/ia iniciar",
                             "/memory solution 12": "/memoria solucion 12", "/memory search Disk Full": "/memoria buscar Disk Full",
                             "/experto": "/experto", "/mnt/usb": "/mnt/usb", "check the disk": "check the disk"}.items():
            self.assertEqual(english.canonical(typed), meant)

    def test_choices_go_back_to_the_real_value(self):
        self.assertEqual(english.choice("Quick", ["rapida", "completa"]), "rapida")
        self.assertEqual(english.choice("disk", ["rapida", "completa"]), "disk")

    def test_tasks(self):
        rules = RulesBackend(load_registry().intents, english.KEYWORDS)
        for text, intent in {
            "check the disk health": "storage.health_check", "I have no internet": "network.interface_diagnostic",
            "recover deleted photos": "recovery.deleted_files", "make a backup of my documents": "recovery.backup",
            "my computer is slow": "system.performance", "how is the battery": "hardware.battery",
            "the wifi doesn't work": "network.wifi_problem", "check everything": "system.health_check",
            "how much disk space is left": "storage.disk_usage", "what is taking up space": "storage.space_report",
            "this linux doesn't boot": "recovery.boot_repair", "scan for malware": "security.yara_scan",
            "repair the disk": "storage.fs_repair", "scan the local network": "network.lan_scan",
            "show the hardware inventory": "hardware.inventory", "mount the usb": "storage.mount",
            "make a forensic copy of the disk": "forensics.evidence_image", "nvme health": "storage.nvme_health",
            "which ports are open": "security.exposed_services", "cpu temperature": "hardware.temperature",
        }.items():
            with self.subTest(text):
                self.assertEqual(rules.parse(text)["intent"], intent)

    def test_refusals(self):
        for text in ("format the disk", "erase everything", "wipe my drive", "delete all the files", "reformat it"):
            self.assertTrue(is_refused(text), text)
        self.assertFalse(is_refused("recover deleted files"))

    def test_small_talk(self):
        for text, kind in {"hello": "greeting", "good morning": "greeting", "thank you very much": "thanks",
                           "goodbye": "bye", "what can you do?": "capabilities", "what can't you do?": "limits",
                           "show me the commands": "commands", "help": "commands", "how do I turn on the AI": "ai_help",
                           "show all the tools": "tools", "check the disk": None}.items():
            self.assertEqual(smalltalk.classify(text), kind, text)
        self.assertEqual(smalltalk.power_request("shut down the computer"), "apagar")
        self.assertEqual(smalltalk.power_request("turn off this pc please"), "apagar")
        self.assertEqual(smalltalk.power_request("restart the machine"), "reiniciar")
        self.assertIsNone(smalltalk.power_request("restart the network"))


if __name__ == "__main__":
    unittest.main()
