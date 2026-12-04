"""As predições da 7B em CSV, uma linha por caso e por árbitro (nulo, LLM Q4_K_M, TF-IDF), a partir dos registros que já existem; **não roda o modelo de novo**.

Uso: ``python experiments/medicao/exportar_predicoes_7b.py [--saida <DADOS>/corpus/resultados/predicoes_7B.csv]``. Fonte: ``<DADOS>/corpus/resultados/llm/reais_q4.jsonl`` (as respostas do LLM nos casos reais rotulados, gravadas por ``coletar_reais_llm.py``; cada registro traz o exemplo do prompt) e o
TF-IDF (``tools/arbitro_tfidf.py``, recalculado sobre o mesmo exemplo: Python puro, ~3 ms). Os casos são os rotulados: 199 da folha de rotulagem (gold revisado) e 6 da etapa 6.

Colunas: ``caso`` (o id da folha, ``R012:exercicio@123``; ``R6:`` nos da etapa 6), ``pdf``, ``ponto`` (de decisão), ``rotulo_humano``, ``rotulo_parser``, ``confianca_parser`` (alta/media/baixa), ``arbitro`` (``nulo``, ``llm_q4_k_m``, ``tfidf``),
``rotulo_previsto`` (o do árbitro **sem limiar**, no vocabulário do parser; no nulo, o do parser), ``papel_previsto`` (o papel do GT que o modelo respondeu), ``confianca_antes_da_gramatica`` (a do programa: produto das probabilidades dos tokens decisivos no LLM; no TF-IDF, a
probabilidade do candidato entre os 17 papéis), ``confianca_renormalizada`` (``softmax`` sobre os candidatos), ``prob_por_candidato`` (JSON: por papel candidato, a renormalizada e, no LLM, a verossimilhança ``exp(log-verossimilhança)`` da sequência; no TF-IDF, a de 17 papéis), ``candidatos`` (os papéis, separados por ``|``) e
``rotulo_final_tau_0_5`` (o rótulo depois de aplicar o τ = 0,5 da 7B, versão ``pre``: o que o programa faria com o assistente ligado).
O rótulo humano é o ``rotulo_final`` do gold (o do autor nos 50 casos que ele revisou em 14/11/2026, o do assistente nos outros), e as duas colunas de origem ficam ao lado (``rotulo_assistente``, ``rotulo_autor``, ``revisado_pelo_autor``); veja ``gold_casos.py``. Sem texto de prova nas linhas (só ids, rótulos e números).
"""

from __future__ import annotations

import os

import argparse
import csv
import json
import math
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
from analisar_reais_llm import final_label  # noqa: E402

from arbitro_llm.prompt_arbitro import rotulo_do_papel  # noqa: E402

TAU = 0.5
FIELDS = ["caso", "pdf", "ponto", "rotulo_humano", "rotulo_assistente", "rotulo_autor", "revisado_pelo_autor", "rotulo_parser", "confianca_parser", "arbitro", "rotulo_previsto", "papel_previsto", "confianca_antes_da_gramatica",
          "confianca_renormalizada", "prob_por_candidato", "candidatos", "rotulo_final_tau_0_5"]


def rows_for(entry: dict, case: str, tfidf) -> list[dict]:
    base = {"caso": case, "pdf": entry["doc"], "ponto": entry["ponto"], "rotulo_humano": entry["humano"], "rotulo_assistente": entry["rotulo_assistente"], "rotulo_autor": entry["rotulo_autor"],
            "revisado_pelo_autor": "sim" if entry["revisado"] else "nao", "rotulo_parser": entry["rotulo_atual"], "confianca_parser": entry["confianca_parser"]}
    candidates = entry["exemplo"]["candidates"]
    out = [{**base, "arbitro": "nulo", "rotulo_previsto": entry["rotulo_atual"], "papel_previsto": "", "confianca_antes_da_gramatica": "", "confianca_renormalizada": "", "prob_por_candidato": "",
            "candidatos": "|".join(candidates), "rotulo_final_tau_0_5": entry["rotulo_atual"]}]
    points = entry.get("pontos") or {}
    top = max(points.values()) if points else 0.0
    total = sum(math.exp(v - top) for v in points.values()) or 1.0
    out.append({**base, "arbitro": "llm_q4_k_m", "rotulo_previsto": entry["rotulo"] or "", "papel_previsto": entry["papel"], "confianca_antes_da_gramatica": entry.get("confianca"),
                "confianca_renormalizada": entry.get("confianca_renormalizada"),
                "prob_por_candidato": json.dumps({c: {"renormalizada": math.exp(points[c] - top) / total, "verossimilhanca": math.exp(points[c])} for c in candidates if c in points}, ensure_ascii=False),
                "candidatos": "|".join(candidates), "rotulo_final_tau_0_5": final_label(entry, "confianca", TAU)})
    probabilities = tfidf.modelo.probs(entry["exemplo"])
    raw = {c: probabilities[c] for c in candidates}
    best = max(candidates, key=raw.get)
    label = rotulo_do_papel(entry["ponto"], best)
    tf = {"ponto": entry["ponto"], "rotulo_atual": entry["rotulo_atual"], "rotulo": label, "confianca": raw[best]}
    out.append({**base, "arbitro": "tfidf", "rotulo_previsto": label or "", "papel_previsto": best, "confianca_antes_da_gramatica": raw[best], "confianca_renormalizada": raw[best] / sum(raw.values()),
                "prob_por_candidato": json.dumps({c: {"renormalizada": raw[c] / sum(raw.values()), "prob_17_papeis": raw[c]} for c in candidates}, ensure_ascii=False),
                "candidatos": "|".join(candidates), "rotulo_final_tau_0_5": final_label(tf, "confianca", TAU)})
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", default=os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "resultados", "predicoes_7B.csv"))
    args = parser.parse_args(argv)
    from arbitro_tfidf import TfidfArbiter, carregar

    tfidf = TfidfArbiter(carregar())
    cases = gold_casos.carregar_casos("q4")
    rows = []
    for entry in cases:
        rows += rows_for(entry, entry["caso"], tfidf)
    with open(args.saida, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter=";", lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(cases)} casos x 3 árbitros = {len(rows)} linhas em {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
