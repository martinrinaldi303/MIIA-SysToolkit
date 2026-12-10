"""Imitación mínima de `llama-server` para los tests (no es llama.cpp).

Acepta los argumentos que pasa `LlamaServer` y además:
  --fake-loading N   responde 503 en /health las primeras N veces
  --fake-reply FILE  JSON {"<texto en el pedido>": "<contenido a devolver>", "*": "<por defecto>"}
  --fake-exit        termina enseguida con código 3 (falla de carga)
Exige `Authorization: Bearer <api-key>` y `response_format.type == json_schema`.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


# GPU falsa (ADR 0016): los tests pasan como "biblioteca" un fake_gpu.txt con las líneas de
# --list-devices, y un fake_gpu_fails para que la carga en GPU falle. Ambos quedan en el cwd.
if "--list-devices" in sys.argv:
    print("Available devices:")
    if os.path.exists("fake_gpu.txt"):
        print(open("fake_gpu.txt", encoding="utf-8").read())
    sys.exit(0)
assert ("--device" in sys.argv) and ("-ngl" in sys.argv), "siempre se dice dónde corre el modelo"
if arg("--device") != "none" and os.path.exists("fake_gpu_fails"):
    print("ggml_vulkan: device lost")
    sys.exit(4)

if "--fake-exit" in sys.argv:
    print("error: failed to load model")
    sys.exit(3)

PORT = int(arg("--port"))
KEY = open(arg("--api-key-file"), encoding="ascii").read().strip() if arg("--api-key-file") else None
assert "--api-key" not in sys.argv, "la clave no va en argv"
LOADING = [int(arg("--fake-loading", "0"))]
REPLIES = {}
if arg("--fake-reply"):
    with open(arg("--fake-reply"), encoding="utf-8") as fh:
        REPLIES = json.load(fh)
assert arg("--host") == "127.0.0.1", "debe escuchar solo en 127.0.0.1"
assert "--no-webui" in sys.argv and "--offline" in sys.argv
assert "--no-agent" in sys.argv and "--no-ui-mcp-proxy" in sys.argv and "--tools" not in sys.argv
assert not [k for k in os.environ if k.upper().startswith(("LLAMA_", "GGML_", "HF_", "LD_PRELOAD", "HTTP"))], "entorno heredado"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        return self.headers.get("Authorization") == f"Bearer {KEY}"

    def do_GET(self):
        if self.path != "/health":
            return self.send_json(404, {})
        if LOADING[0] > 0:
            LOADING[0] -= 1
            return self.send_json(503, {"error": {"code": 503, "message": "Loading model"}})
        self.send_json(200, {"status": "ok"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_json(404, {})
        if not self.authorized():
            return self.send_json(401, {"error": "unauthorized"})
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if req.get("response_format", {}).get("type") != "json_schema":
            return self.send_json(400, {"error": "falta response_format"})
        user = req["messages"][-1]["content"]
        content = REPLIES.get("*", '{"intent": "none", "args": {}}')
        for needle, reply in REPLIES.items():
            if needle != "*" and needle in user:
                content = reply
                break
        self.send_json(200, {"choices": [{"message": {"role": "assistant", "content": content}}]})


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
