"""7B.3: o árbitro LLM real (GGUF, ``llama-server``) medido de ponta a ponta em train e val do corpus sintético, com e sem LLM.

Uso: ``python experiments/medicao/medir_llm.py [--partes val train] [--modelo <DADOS>/modelos/qwen15-Q4_K_M.gguf] [--rotulo q4] [--threads 12]`` (com ``PROVARQ_LLAMA_SERVER`` apontando para o servidor; ver
``experiments/arbitro_llm/empacotamento.md``). O test do corpus não é lido.

Para cada PDF: lê uma vez, consulta o LLM **uma vez** em cada bloco de confiança média ou baixa (teto de 120), grava a resposta (papel, rótulo, as duas confianças, tempo, exemplo do prompt) e **reaplica** as
respostas gravadas para cada versão da confiança e cada limiar da grade, sem perguntar de novo (``arbitros.CachedArbiter``). Para cada ajuste: F1 de exercícios, soluções e seções (``medir.py``), consultas, trocas, as que
**corrigiram** (o rótulo de antes estava errado e o de depois está certo) e as que **estragaram** (o inverso; ``medir.judge_changes``), e a taxa de dano.

Versões da confiança: ``pre`` (a do programa: produto das probabilidades dos tokens decisivos, antes da gramática) e ``renorm`` (a renormalizada sobre os candidatos: ``softmax`` das log-verossimilhanças de cada candidato,
``LlamaServerBackend.pontuar_candidatos``). Saídas: ``experiments/medicao/llm_<rotulo>_<parte>.json`` (o resumo por ajuste, sem texto de prova) e ``<DADOS>/corpus/resultados/llm/<rotulo>_<parte>.jsonl`` (o registro de cada decisão,
**com texto do corpus**: fica fora do repositório). **Independência:** o modelo treinou nos templates T01 a T28 (train); em train a medição é inflada para ele, e vale o val (T29 a T34).
"""

from __future__ import annotations

import os

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import medir  # noqa: E402
from arbitros import ROLE_TO_LABEL, CachedArbiter, OracleArbiter, group  # noqa: E402

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from arbitro_llm.arbitro import EFEITOS, ArbiterConfig, collect_requests  # noqa: E402
from arbitro_llm.assistente import abrir_assistente  # noqa: E402
from arbitro_llm.llm_arbitro import LLMArbiter  # noqa: E402
from arbitro_llm.leitura import document_from_rich  # noqa: E402

ROOT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
LOGS = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "resultados", "llm"))
GRADE = (0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999)
VERSOES = {"pre": "confianca", "renorm": "confianca_renormalizada"}
DEFAULT_MODEL = os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "modelos", "qwen15-Q4_K_M.gguf")


def accepted_ids(requests, decisions: dict, field: str, tau: float) -> frozenset:

    ids = set()
    for pedido in requests:
        item = decisions.get(pedido.id)
        if not item or item.get("rotulo") is None or item["rotulo"] == pedido.rotulo_atual or item["rotulo"] not in pedido.permitidos:
            continue
        confidence = item.get(field)
        if EFEITOS.get((pedido.ponto, item["rotulo"])) is not None and confidence is not None and confidence >= tau:
            ids.add(pedido.id)
    return frozenset(ids)


def summarize(rows: list[dict]) -> dict:
    columns = medir.metric_columns(medir.aggregate(rows))
    arbiter = Counter()
    for row in rows:
        arbiter.update(row.get("arbitro", {}))
    changes = arbiter["trocas"]
    return {"exercicios": columns["exercicios_f1"], "solucoes": columns["solucoes_f1"], "secoes": columns["secoes_f1"], **{k: arbiter[k] for k in medir.ARBITER_KEYS},
            "dano": round(arbiter["estragou"] / changes, 4) if changes else None}


def measure_part(part: str, arbiter_factory, label: str, limit: int | None = None) -> dict:
    LOGS.mkdir(parents=True, exist_ok=True)
    log = open(LOGS / f"{label}_{part}.jsonl", "w", encoding="utf-8", newline="\n")
    settings = {(version, tau): [] for version in VERSOES for tau in GRADE}
    baseline_rows, per_document = [], []
    gt_files = sorted((ROOT / part).glob("*.gt.json"))[:limit]
    for index, gt_path in enumerate(gt_files, 1):
        pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        t0 = time.perf_counter()
        rich = PdfExtractor(pdf).extract()
        t_extract = time.perf_counter() - t0
        t0 = time.perf_counter()
        parsed = parse_docx_document_full(rich)
        baseline = document_from_rich(rich)
        t_parse = time.perf_counter() - t0
        baseline_row = medir.measure_pdf(pdf, gt, document=baseline)
        baseline_rows.append(baseline_row)
        requests = collect_requests(DocumentView(rich), *parsed)[: ArbiterConfig().max_consultas]
        arbiter = arbiter_factory()
        decisions, t_llm = {}, 0.0
        backend = getattr(arbiter, "backend", None)
        started_before = backend is None or backend.tempo_de_subida is not None
        oracle = OracleArbiter(gt.get("blocks", []))
        for pedido in requests:
            arbiter.decidir(pedido)
            entry = arbiter.registro[-1] if arbiter.registro and arbiter.registro[-1]["id"] == pedido.id else None
            if entry is None:
                continue
            t_llm += entry["tempo_pergunta"]
            role = oracle.role_of(pedido.texto)
            gold = ROLE_TO_LABEL.get(role) if role else None
            entry["gold"] = gold
            entry["rotulo_atual"] = pedido.rotulo_atual
            entry["confianca_parser"] = pedido.confianca
            entry["certo_parser"] = None if gold is None else group(pedido.rotulo_atual) == group(gold)
            entry["certo_llm"] = None if gold is None or entry["rotulo"] is None else group(entry["rotulo"]) == group(gold)
            decisions[pedido.id] = entry
            log.write(json.dumps({"parte": part, "doc": pdf.stem, **{k: v for k, v in entry.items()}}, ensure_ascii=False) + "\n")
        log.flush()
        included = None if started_before else backend.tempo_de_subida
        if included:
            t_llm -= included
        per_document.append({"doc": pdf.stem, "consultas": len(decisions), "extracao": t_extract, "parser": t_parse, "llm": t_llm, "subida_incluida": included})
        memo = {frozenset(): baseline_row}
        for (version, tau), rows in settings.items():
            key = accepted_ids(requests, decisions, VERSOES[version], tau)
            if key not in memo:
                document = document_from_rich(rich, CachedArbiter(decisions, VERSOES[version]), ArbiterConfig(limiar=tau))
                memo[key] = medir.measure_pdf(pdf, gt, document=document)
            row = dict(memo[key])
            row["arbitro"] = dict(row.get("arbitro", {}), consultados=len(requests))
            rows.append(row)
        if index % 10 == 0 or index == len(gt_files):
            print(f"[{part}] {index}/{len(gt_files)} documentos; consultas até agora: {sum(d['consultas'] for d in per_document)}", flush=True)
    log.close()
    summary = {f"{version}@{tau}": summarize(rows) for (version, tau), rows in settings.items()}
    summary["sem_llm"] = summarize(baseline_rows)
    times = [d["llm"] + d["extracao"] + d["parser"] for d in per_document]
    return {"resumo": summary, "documentos": per_document, "tempo_por_documento_s": {
        "media": statistics.mean(times), "mediana": statistics.median(times), "max": max(times)}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--partes", nargs="+", default=["val", "train"])
    parser.add_argument("--modelo", default=DEFAULT_MODEL)
    parser.add_argument("--rotulo", default="q4", help="nome da execução nos arquivos (q4, q8...)")
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--limite", type=int, default=None, help="só os N primeiros documentos de cada parte (teste rápido)")
    parser.add_argument("--arbitro", choices=("llm", "tfidf"), default="llm", help="llm (o servidor) ou tfidf (o árbitro clássico de referência, 7B.5)")
    args = parser.parse_args(argv)
    if args.arbitro == "tfidf":
        sys.path.insert(0, str(HERE.parent.parent / "tools"))
        from arbitro_tfidf import TfidfArbiter, carregar

        model = carregar()
        for part in args.partes:
            result = measure_part(part, lambda: TfidfArbiter(model), args.rotulo, args.limite)
            result["modelo"] = "tfidf_baseline.json"
            (HERE / f"llm_{args.rotulo}_{part}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[{part}] pronto", flush=True)
        return 0
    assistente, motivo = abrir_assistente(args.modelo, timeout=120.0, timeout_inicio=240.0, threads=args.threads)
    if assistente is None:
        raise SystemExit(f"assistente indisponível: {motivo}")
    backend = assistente.backend
    assert backend.pid is None and backend.tempo_de_subida is None, "o servidor não pode subir antes da 1ª consulta"
    try:
        for part in args.partes:
            result = measure_part(part, lambda: LLMArbiter(backend, renormalizada=True), args.rotulo, args.limite)
            result["modelo"] = args.modelo
            result["subida_do_servidor_s"] = backend.tempo_de_subida
            (HERE / f"llm_{args.rotulo}_{part}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[{part}] pronto; subida do servidor: {backend.tempo_de_subida}", flush=True)
    finally:
        assistente.encerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
