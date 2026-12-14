"""Charla de todos los días: saludos, agradecimientos y "¿qué podés hacer?" (ADR 0012).

Antes, "gracias" se interpretaba como pedido y MIIA contestaba "no encontré una tarea"
(2026-12-10, equipo real). Estas respuestas no pasan por el modelo: son inmediatas,
funcionan sin IA y nunca ejecutan nada. Solo se reconocen mensajes cortos que son
charla y nada más; "gracias, ahora revisá el disco" sigue siendo un pedido.
"""

from __future__ import annotations

from miia.ai.intent_parser import normalize

MAX_WORDS = 7

_GREETING = {"hola", "buenas", "buen", "buenos", "dia", "dias", "tardes", "noches", "hey", "hello", "hi",
             "good", "morning", "afternoon", "evening", "there", "how", "are", "que", "tal", "como", "andas", "estas", "va", "todo", "bien", "miia", "che"}
_THANKS = {"gracias", "muchas", "mil", "genial", "perfecto", "joya", "barbaro", "buenisimo", "excelente",
           "ok", "dale", "listo", "thanks", "thank", "you", "very", "much", "great", "perfect", "bueno", "de", "nada", "bro", "capo", "miia"}
_BYE = {"goodbye", "see", "later", "chau", "adios", "nos", "vemos", "hasta", "luego", "bye", "me", "voy", "miia"}
_CAN = ("que podes hacer", "que sabes hacer", "que haces", "para que servis", "que puedo pedirte",
        "que puedo pedir", "como funcionas", "quien sos", "que sos", "what can you do", "who are you", "what are you", "what do you do", "how do you work",
        "what can i ask",
        "en que me podes ayudar", "en que me ayudas")
# Lo que puede acompañar a esas frases sin ser un pedido. «Qué podés hacer para ver si tengo virus»
# las contiene, pero pide algo: mostraba la presentación de MIIA (2026-12-12, equipo real).
_CAN_EXTRA = {"hola", "buenas", "che", "miia", "vos", "por", "mi", "me", "con", "en", "de", "a", "la", "el", "este",
              "esta", "compu", "computadora", "pc", "equipo", "maquina", "exactamente", "bueno", "y", "todo", "aca",
              "entonces", "ahora", "ayudarme", "for", "this", "please", "gracias", "decime", "contame", "cosas", "mas"}
# «Cómo activo la IA» y «me das los comandos» (2026-12-12 y 13): todas las palabras de la lista.
_AI = {"ia", "ai", "inteligencia", "artificial"}
_AI_ON = {"activo", "activar", "activa", "activala", "prendo", "prender", "prende", "enciendo", "encender", "inicio",
          "iniciar", "inicia", "arranco", "arrancar", "cargo", "cargar", "uso", "usar", "habilito", "habilitar",
          "start", "enable", "activate", "turn", "on", "use", "load"}
_AI_EXTRA = {"como", "la", "el", "de", "miia", "hago", "para", "puedo", "quiero", "se", "que", "comando", "es", "local",
             "necesito", "hay", "how", "do", "i", "the", "to", "con", "modelo"}
_COMMANDS_EXTRA = {"me", "das", "da", "dame", "los", "las", "tus", "lista", "de", "la", "que", "cuales", "son", "hay",
                   "tenes", "mostrame", "mostra", "decime", "pasame", "podes", "pasar", "dar", "ver", "quiero",
                   "miia", "disponibles", "todos", "por", "favor", "ayuda", "the", "show", "list", "what", "are"}
# «Mostrame todas las herramientas» (2026-12-13): es /experto, no un pedido para la IA.
_TOOLS = {"herramientas", "herramienta", "tools"}
_TOOLS_EXTRA = _COMMANDS_EXTRA | {"todas", "mostrar", "mustrame", "muestrame", "muestra", "listar", "listame", "menu",
                                  "completa", "otra", "vez", "el", "a", "all", "me", "elegir", "puedo", "usar"}
# "¿Cómo salgo?" (Martín, 2026-12-10: que diga también /apagar y /reiniciar). Solo si todas las
# palabras son de esta lista: "cómo cierro el puerto 22" sigue siendo un pedido.
_EXIT_ACTIONS = {"salgo", "salir", "sale", "salis", "cierro", "cerrar", "cierra", "termino", "terminar",
                 "apago", "apagar", "apaga", "reinicio", "reiniciar", "reinicia", "reseteo", "resetear",
                 "resetea", "exit", "quit", "leave", "shut", "shutdown", "reboot", "restart", "reset"}
_EXIT_ASK = {"como", "hago", "hacer", "puedo", "quiero", "necesito", "donde", "comando", "how", "where",
             "want"}
_EXIT_WORDS = _EXIT_ACTIONS | _EXIT_ASK | {
    "se", "para", "que", "cual", "es", "uso", "usar", "linux", "tengo", "hay", "de", "del", "el", "la", "lo", "esto", "aca", "ahora", "miia",
    "programa", "compu", "computadora", "pc", "equipo", "maquina", "notebook", "sistema", "sesion", "y",
    "o", "esta", "boton", "do", "i", "to", "can", "the", "this", "out", "of", "get", "down", "computer",
    "program", "app", "is"}
MAX_EXIT_WORDS = 10

# Orden de apagar o reiniciar el equipo dicha con otras palabras (Martín, 2026-12-12: «resetear la
# compu»). Solo si TODAS las palabras son de estas listas: «reiniciá la red», «no apagues la compu»
# y «resetear la compu de fábrica» no entran. Igual que /apagar, la TUI pide confirmación.
_POWER_ACTIONS = {
    "apagar": {"apagar", "apaga", "apagame", "apagala", "apagalo", "poweroff", "shutdown"},
    "reiniciar": {"reiniciar", "reinicia", "reiniciame", "reiniciala", "reinicialo", "resetear", "resetea",
                  "reseteame", "reseteala", "resetealo", "reset", "reboot", "restart"}}
_MACHINE = {"compu", "computadora", "computador", "pc", "equipo", "maquina", "notebook", "laptop", "ordenador",
            "sistema", "computer", "machine", "system"}
_ARTICLES = {"el", "la", "los", "este", "esta", "mi", "the", "this", "my"}
_POLITE = {"ahora", "ya", "por", "favor", "porfa", "che", "miia", "please", "now"}
# La pregunta con una palabra de más o mal escrita: «que comando de lixuz uso para resetear la compu».
_HOW = {"como", "comando", "how"}

_CANNOT = ("que no podes hacer", "que no haces", "que no sabes hacer", "cuales son tus limites",
           "tus limites", "limitaciones", "que no puedo pedirte", "what can t you do", "what can you not do",
           "what don t you do", "your limits", "your limitations")

LIMITS = """Lo que MIIA no hace:
  • No ejecuta comandos inventados: solo herramientas revisadas de su catálogo, y te muestra el plan antes.
  • No borra archivos de nadie ni formatea discos.
  • Lo destructivo (reinstalar GRUB) está apagado por defecto y solo se usa desde /experto, con confirmación fuerte.
  • No usa Internet: todo, incluida la IA, corre en este equipo.
  • No adivina: si un dato no se puede saber, lo dice.
  • Los cambios de red o de sistema valen solo para esta sesión live: se pierden al reiniciar.
  • La IA puede equivocarse: explica y sugiere, pero no decide qué se ejecuta."""


AI_HELP = ("para activar la IA escribí /ia iniciar. Tarda unos minutos en verificar y cargar el modelo. "
           "Con /ia ves el estado, y si no se puede usar, el motivo.")

EXIT_HELP = """Para salir:
  • salir (o /exit): cierra MIIA y volvés a la terminal. Antes te ofrezco guardar el informe.
  • /apagar: cierra MIIA y apaga el equipo.
  • /reiniciar: cierra MIIA y reinicia el equipo.
Para apagar o reiniciar te pido confirmación, y MIIA se cierra bien antes (no hace falta el botón)."""


def _phrase(tokens: list[str]) -> str:
    return " ".join(tokens)


def _power_on_machine(tokens: list[str]) -> bool:
    """¿La acción recae sobre el equipo? «resetear la compu» sí; «apagar el wifi de la compu» no."""
    actions = set().union(*_POWER_ACTIONS.values()) | {"apago", "reinicio", "reseteo"}
    for i, token in enumerate(tokens):
        if token in actions:
            rest = [t for t in tokens[i + 1:] if t not in _ARTICLES]
            if rest and rest[0] in _MACHINE:
                return True
    return False


def power_request(text: str) -> str | None:
    """«reiniciá la compu» → reiniciar; «apagar el equipo» → apagar; None si no es exactamente eso."""
    joined = " ".join(normalize(text))
    for said, word in (("shut down", "shutdown"), ("turn off", "shutdown"), ("power off", "poweroff")):
        joined = joined.replace(said, word)
    words = set(joined.split())
    asked = [action for action, forms in _POWER_ACTIONS.items() if words & forms]
    if len(asked) != 1 or ("miia" in words and not words & _MACHINE):    # «reiniciar miia» es el programa
        return None
    return asked[0] if words <= _POWER_ACTIONS[asked[0]] | _MACHINE | _ARTICLES | _POLITE else None


def classify(text: str) -> str | None:
    """greeting | thanks | bye | exit_help | capabilities | limits | ai_help | commands | tools | None (no es charla)."""
    tokens = normalize(text)
    if not tokens:
        return None
    phrase = _phrase(tokens)
    if any(p in phrase for p in _CANNOT):
        return "limits"
    words = set(tokens)
    if any(p in phrase and words <= set(p.split()) | _CAN_EXTRA for p in _CAN):
        return "capabilities"
    if words == {"help"}:
        return "commands"
    if words & _AI and words & _AI_ON and words <= _AI | _AI_ON | _AI_EXTRA:
        return "ai_help"
    if words & {"comandos", "commands"} and words <= {"comandos", "commands"} | _COMMANDS_EXTRA:
        return "commands"
    if words & _TOOLS and words <= _TOOLS | _TOOLS_EXTRA:
        return "tools"
    if len(tokens) <= MAX_EXIT_WORDS and words <= _EXIT_WORDS and words & _EXIT_ACTIONS and words & _EXIT_ASK:
        return "exit_help"
    if len(tokens) <= MAX_EXIT_WORDS and words & _HOW and _power_on_machine(tokens):
        unknown = words - _EXIT_WORDS - _MACHINE - _ARTICLES
        if len(unknown) <= 1 and all(len(w) > 3 for w in unknown):    # «no», «sin» cambian el sentido
            return "exit_help"
    if len(tokens) > MAX_WORDS:
        return None
    if words <= _THANKS and words & {"gracias", "thanks", "thank", "great", "perfect", "genial", "perfecto", "joya", "barbaro",
                                     "buenisimo", "excelente", "capo"}:
        return "thanks"
    if words <= _BYE and words & {"chau", "adios", "bye", "goodbye", "later", "luego", "vemos", "voy"}:
        return "bye"
    if words <= _GREETING and words & {"morning", "afternoon", "evening", "hola", "buenas", "buen", "buenos", "hey", "hello", "hi", "tal", "andas"}:
        return "greeting"
    return None


def reply(kind: str, capabilities: str) -> str:
    if kind == "greeting":
        return ("¡Hola! Soy MIIA, tu asistente técnico offline. Contame qué le pasa al equipo "
                "(por ejemplo «revisá el disco» o «no tengo internet»), o preguntame «qué podés hacer».")
    if kind == "thanks":
        return "¡De nada! Si necesitás algo más, decime. Con /explicar la IA te explica el último resultado."
    if kind == "bye":
        return ("¡Hasta luego! Para cerrar MIIA escribí salir (o /exit); ahí te ofrezco guardar el informe de la sesión. "
                "Para apagar el equipo, /apagar.")
    if kind == "exit_help":
        return EXIT_HELP
    if kind == "capabilities":
        return capabilities
    return LIMITS
