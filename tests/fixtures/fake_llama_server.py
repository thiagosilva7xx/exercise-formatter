"""Servidor HTTP falso (só stdlib) que imita o ``llama-server`` o bastante para testar ``pipeline/llm.LlamaServerBackend``: ``GET /health`` e ``POST /completion``.

Roda como processo filho: ``python fake_llama_server.py --port N --modo MODO``. Modos de ``/completion``: ``ok`` (o rótulo de ``--rotulo``, ou o primeiro que não é "manter", com as
probabilidades no formato antigo do llama-server), ``ok_novo`` (o mesmo, no formato novo, com ``logprob``), ``sem_probs``, ``lento`` (demora 3 s), ``json_invalido``, ``fora_do_permitido`` (um
rótulo que não está na gramática) e ``queda`` (o processo morre no meio da pergunta). ``--demora-inicio S`` faz o ``/health`` responder 503 por S segundos; ``--latencia S`` faz cada pergunta demorar S segundos; ``--log ARQUIVO`` grava cada pedido
``/completion`` (uma linha de JSON).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

args: argparse.Namespace


def opcoes_da_gramatica(gramatica: str) -> list[str]:
    return re.findall(r'"((?:[^"\\]|\\.)*)"', gramatica)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a) -> None:
        pass

    def _responder(self, status: int, corpo: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            return self._responder(404, b"{}")
        pronto = time.monotonic() - INICIO >= args.demora_inicio
        self._responder(200 if pronto else 503, json.dumps({"status": "ok" if pronto else "loading model"}).encode())

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/completion":
            return self._responder(404, b"{}")
        pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
        if args.log:
            with open(args.log, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(pedido) + "\n")
        if args.modo == "queda":
            os._exit(3)
        if args.latencia:
            time.sleep(args.latencia)
        if args.modo == "lento":
            time.sleep(3)
        if args.modo == "json_invalido":
            return self._responder(200, b"isto nao e json")
        opcoes = opcoes_da_gramatica(pedido.get("grammar", ""))
        rotulo = args.rotulo or next((o for o in opcoes if o != "manter"), "manter")
        if args.so_se_contem and args.so_se_contem not in pedido.get("prompt", ""):
            rotulo = opcoes[0] if opcoes else "manter"
        if args.modo == "fora_do_permitido":
            rotulo = "inventado"
        corpo = {"content": rotulo, "stop": True}
        if args.modo not in ("sem_probs", "fora_do_permitido"):
            primeiro, resto = rotulo[:3], rotulo[3:]
            if args.modo == "ok_novo":
                corpo["completion_probabilities"] = [
                    {"id": 1, "token": primeiro, "logprob": math.log(args.prob), "top_logprobs": [{"token": primeiro, "logprob": math.log(args.prob)}]},
                    {"id": 2, "token": resto, "logprob": math.log(0.5), "top_logprobs": []},
                ]
            else:
                corpo["completion_probabilities"] = [
                    {"content": primeiro, "probs": [{"tok_str": primeiro, "prob": args.prob}, {"tok_str": "x", "prob": 0.01}]},
                    {"content": resto, "probs": [{"tok_str": resto, "prob": 0.5}]},
                ]
        self._responder(200, json.dumps(corpo).encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--modo", default="ok")
    parser.add_argument("--rotulo", default="")
    parser.add_argument("--prob", type=float, default=0.97)
    parser.add_argument("--demora-inicio", type=float, default=0.0)
    parser.add_argument("--log", default="")
    parser.add_argument("--latencia", type=float, default=0.0, help="segundos que cada /completion demora (a medição de tempo usa)")
    parser.add_argument("--so-se-contem", default="", help="só responde o rótulo se o prompt tem este texto; senão, manter")
    args = parser.parse_args()
    INICIO = time.monotonic()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    server.serve_forever()
