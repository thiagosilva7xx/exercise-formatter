"""7B.4 (coleta): o árbitro LLM nos 17 PDFs reais. Pergunta ao modelo (uma vez) em cada bloco que importa e grava tudo; a análise (``analisar_reais_llm.py``) só lê o registro.

Uso: ``python experiments/medicao/coletar_reais_llm.py --tau 0.9 --versao pre [--rotulo q4] [--modelo ...]`` (com ``PROVARQ_LLAMA_SERVER``). O ``--tau`` e a ``--versao`` da confiança vêm do **val** (``llm_medicao.md``): aqui eles só são **aplicados**, nunca
ajustados. (Os rótulos vêm do gold revisado, por ``gold_casos.py``; o registro da 7B e a coleta não mudam.) Os blocos consultados são: os 194 casos decididos da folha de rotulagem (a folha de rotulagem da semente 20261108, rotulada pelo assistente; os ``nao_sei`` ficam de fora), os 6 casos antigos de ``docs/gold_blocos_reais.csv`` (etapa 6) e todos os blocos
de confiança média ou baixa (teto de 120 por documento, como no programa). **Os rótulos reais servem só para avaliação**: nada daqui entra em treino, calibração, ajuste de prompt ou regra.

Para cada documento também: a guarda dos 17 PDFs com o LLM ligado no ``--tau`` fixo (contagens de exercícios, soluções e seções contra ``gold_real.csv``), e o tempo. O registro (com texto de provas) fica em ``<DADOS>/corpus/resultados/llm/reais_<rotulo>.jsonl``, fora do repositório.
"""

from __future__ import annotations

import os

import argparse
import csv
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_real  # noqa: E402
import medir  # noqa: E402
from arbitros import CachedArbiter, block_matches, group  # noqa: E402
from medir_llm import LOGS, VERSOES  # noqa: E402

from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from arbitro_llm.arbitro import ArbiterConfig, collect_requests  # noqa: E402
from arbitro_llm.assistente import abrir_assistente  # noqa: E402
from arbitro_llm.llm_arbitro import LLMArbiter  # noqa: E402
from arbitro_llm.leitura import document_from_rich  # noqa: E402

SHEET_FOLDER = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "rotulagem"))
SHEET = next(SHEET_FOLDER.glob("folha_rotulagem_semente20261108_rotulada_*.csv"), SHEET_FOLDER / "folha_rotulagem_semente20261108_rotulada.csv")
GOLD = ROOT / "docs" / "gold_blocos_reais.csv"
DEFAULT_MODEL = os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "modelos", "qwen15-Q4_K_M.gguf")
ALL = (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW)


def read_labels() -> tuple[dict[tuple[str, str], dict], list[dict]]:

    from importar_gold_blocos import read_sheet

    labels = {}
    for row in read_sheet(SHEET):
        human = row["rotulo_humano"].strip()
        if human != "nao_sei":
            labels[(row["pdf"], row["id"].split(":", 1)[1])] = {"humano": human, "parser": row["rotulo_parser"].strip(), "fonte": "folha"}
    old = [r for r in csv.DictReader(open(GOLD, encoding="utf-8-sig", newline="")) if (r.get("origem") or "").startswith("etapa 6") or "origem" not in r]
    return labels, old


def counts_of(document) -> tuple[str, str, str]:
    kinds = [e.kind.value for e in document.exercises]
    content, _aux = medir.split_sections([s.title for s in document.sections])
    return str(len(kinds) - kinds.count("solution")), str(kinds.count("solution")), str(len(content))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tau", type=float, required=True)
    parser.add_argument("--versao", choices=tuple(VERSOES), default="pre")
    parser.add_argument("--rotulo", default="q4")
    parser.add_argument("--modelo", default=DEFAULT_MODEL)
    parser.add_argument("--threads", type=int, default=12)
    args = parser.parse_args(argv)
    labels, old_rows = read_labels()
    expected = {r["pdf"]: r for r in gold_real.read_rows().values() if r["status"] == "ok"}
    status = {name: row["status"] for name, row in gold_real.read_rows().items()}
    assistente, motivo = abrir_assistente(args.modelo, timeout=120.0, timeout_inicio=240.0, threads=args.threads)
    if assistente is None:
        raise SystemExit(f"assistente indisponível: {motivo}")
    backend = assistente.backend
    LOGS.mkdir(parents=True, exist_ok=True)
    log = open(LOGS / f"reais_{args.rotulo}.jsonl", "w", encoding="utf-8", newline="\n")
    summary = {"tau": args.tau, "versao": args.versao, "documentos": []}
    try:
        for path in gold_real.pdf_files():
            if status.get(path.name) == "sem_texto":
                continue
            started = time.perf_counter()
            rich = PdfExtractor(path).extract()
            t_extract = time.perf_counter() - started
            parsed = parse_docx_document_full(rich)
            view = DocumentView(rich)
            everything = collect_requests(view, *parsed, levels=ALL)
            ambiguous = collect_requests(view, *parsed)
            ambiguous.sort(key=lambda p: p.ponto == "titulo_recusado")
            ambiguous = ambiguous[: ArbiterConfig().max_consultas]
            wanted = {p.id for p in ambiguous}
            wanted |= {p.id for p in everything if (path.name, p.id) in labels}
            old_ids = {}
            for row in old_rows:
                if row["pdf"] == path.name:
                    match = next((p.id for p in everything if block_matches(" ".join(p.texto.casefold().split()), " ".join(row["texto_curto"].casefold().split()))), None)
                    if match:
                        old_ids[match] = {"humano": row["rotulo_correto"], "parser": row["rotulo_parser"], "fonte": "etapa6"}
                        wanted.add(match)
            axes = view.axes(parsed[0])
            arbiter = LLMArbiter(backend, renormalizada=True)
            decisions, t_llm = {}, 0.0
            started_before = backend.tempo_de_subida is not None
            for pedido in everything:
                if pedido.id not in wanted:
                    continue
                arbiter.decidir(pedido)
                if not arbiter.registro or arbiter.registro[-1]["id"] != pedido.id:
                    continue
                entry = arbiter.registro[-1]
                t_llm += entry["tempo_pergunta"]
                label = labels.get((path.name, pedido.id)) or old_ids.get(pedido.id)
                entry.update({
                    "doc": path.name, "rotulo_atual": pedido.rotulo_atual, "confianca_parser": pedido.confianca, "consultado_pelo_programa": pedido.id in {p.id for p in ambiguous},
                    "humano": label["humano"] if label else None, "fonte": label["fonte"] if label else None,
                    "eixos": (lambda a: {"leitura": a.leitura, "estrutura": a.estrutura, "sinais": list(a.sinais)})(axes[pedido.inicio]) if pedido.ponto in ("exercicio", "solucao") and pedido.inicio in axes else None,
                })
                decisions[pedido.id] = entry
                log.write(json.dumps(entry, ensure_ascii=False) + "\n")
            log.flush()
            included = None if started_before else backend.tempo_de_subida
            if included:
                t_llm -= included
            baseline = document_from_rich(rich)
            with_llm = document_from_rich(rich, CachedArbiter(decisions, VERSOES[args.versao]), ArbiterConfig(limiar=args.tau))
            row = expected.get(path.name)
            want = (row["ex_esperado"], row["sol_esperado"], row["secoes_esperado"]) if row else None
            item = {
                "doc": path.name, "consultas": len(decisions), "do_programa": len(ambiguous), "extracao": t_extract, "llm": t_llm, "subida_incluida": included,
                "contagens_sem": counts_of(baseline), "contagens_com": counts_of(with_llm), "esperado": want, "trocas": len(with_llm.arbiter.changes) if with_llm.arbiter else 0,
                "secoes_com_aux_sem": len(baseline.sections), "secoes_com_aux_com": len(with_llm.sections),
            }
            summary["documentos"].append(item)
            print(f"{path.name[:44]:44} consultas {item['consultas']:4} trocas {item['trocas']:2} sem {item['contagens_sem']} com {item['contagens_com']} esperado {want}", flush=True)
    finally:
        log.close()
        assistente.encerrar()
    summary["subida_do_servidor_s"] = backend.tempo_de_subida
    (HERE / f"llm_reais_{args.rotulo}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
