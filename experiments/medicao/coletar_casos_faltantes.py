"""Pergunta ao modelo SÓ os casos do gold que ainda não têm resposta gravada em ``reais_<rotulo>.jsonl`` (os que a revisão do autor acrescentou), com o mesmo modelo, o mesmo servidor e a mesma configuração da 7B.4.

Uso: ``python experiments/medicao/coletar_casos_faltantes.py [--rotulo q4] [--modelo <DADOS>/modelos/qwen15-Q4_K_M.gguf] [--sem-perguntar]``. Faz uma cópia do registro (``.bak_8D``) e acrescenta as respostas ao fim. O τ **não** é usado aqui (a coleta guarda a resposta crua; o τ só entra na análise, e é o da 7B).
O servidor é o ``llama-server`` do WSL, como em ``experiments/arbitro_llm/empacotamento.md`` (a variável ``PROVARQ_LLAMA_SERVER`` só vale neste processo, se ainda não estiver definida). Só o processo filho que ele inicia é encerrado.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_casos  # noqa: E402
import gold_real  # noqa: E402
from medir_llm import LOGS  # noqa: E402

from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from arbitro_llm.arbitro import ArbiterConfig, collect_requests  # noqa: E402
from arbitro_llm.assistente import abrir_assistente  # noqa: E402
from arbitro_llm.llm_arbitro import LLMArbiter  # noqa: E402

DEFAULT_MODEL = os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "modelos", "qwen15-Q4_K_M.gguf")
DEFAULT_COMMAND = ("wsl.exe -d Ubuntu-22.04 -- /home/USUARIO/provarq-llm/llama.cpp/build/bin/llama-server -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1 --no-webui")
ALL = (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rotulo", default="q4")
    parser.add_argument("--modelo", default=DEFAULT_MODEL)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--sem-perguntar", action="store_true", help="só lista os casos sem resposta")
    args = parser.parse_args(argv)
    missing = gold_casos.faltantes(args.rotulo)
    print(f"{len(missing)} caso(s) sem resposta gravada: {[r['id'] for r in missing]}")
    if not missing or args.sem_perguntar:
        return 0
    os.environ.setdefault("PROVARQ_LLAMA_SERVER", DEFAULT_COMMAND)
    log_path = LOGS / f"reais_{args.rotulo}.jsonl"
    shutil.copyfile(log_path, log_path.with_suffix(".jsonl.bak_8D"))
    paths = {p.name: p for p in gold_real.pdf_files()}
    assistente, motivo = abrir_assistente(args.modelo, timeout=120.0, timeout_inicio=240.0, threads=args.threads)
    if assistente is None:
        raise SystemExit(f"assistente indisponível: {motivo}")
    try:
        with open(log_path, "a", encoding="utf-8", newline="\n") as log:
            for pdf in sorted({r["pdf"] for r in missing}):
                rich = PdfExtractor(paths[pdf]).extract()
                parsed = parse_docx_document_full(rich)
                view = DocumentView(rich)
                everything = collect_requests(view, *parsed, levels=ALL)
                ambiguous = collect_requests(view, *parsed)
                ambiguous.sort(key=lambda p: p.ponto == "titulo_recusado")
                ambiguous = {p.id for p in ambiguous[: ArbiterConfig().max_consultas]}
                axes = view.axes(parsed[0])
                arbiter = LLMArbiter(assistente.backend, renormalizada=True)
                for row in [r for r in missing if r["pdf"] == pdf]:
                    pedido_id = row["id"].split(":", 1)[1]
                    pedido = next((p for p in everything if p.id == pedido_id), None)
                    if pedido is None:
                        print(f"  {row['id']}: o pedido não existe mais na leitura atual")
                        continue
                    arbiter.decidir(pedido)
                    if not arbiter.registro or arbiter.registro[-1]["id"] != pedido.id:
                        print(f"  {row['id']}: a consulta falhou (o bloco fica como está)")
                        continue
                    entry = arbiter.registro[-1]
                    entry.update({
                        "doc": pdf, "rotulo_atual": pedido.rotulo_atual, "confianca_parser": pedido.confianca, "consultado_pelo_programa": pedido.id in ambiguous,
                        "humano": row["rotulo_final"], "fonte": "folha",
                        "eixos": (lambda a: {"leitura": a.leitura, "estrutura": a.estrutura, "sinais": list(a.sinais)})(axes[pedido.inicio]) if pedido.ponto in ("exercicio", "solucao") and pedido.inicio in axes else None,
                    })
                    log.write(json.dumps(entry, ensure_ascii=False) + "\n")
                    log.flush()
                    print(f"  {row['id']}: LLM {entry['rotulo']!r} (confiança {entry['confianca']:.3f}), parser {pedido.rotulo_atual!r}, humano {row['rotulo_final']!r}")
    finally:
        assistente.encerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
