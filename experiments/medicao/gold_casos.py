"""Os casos reais rotulados, como a 7B.4 os lê: o registro das respostas do modelo (``reais_<rotulo>.jsonl``) com o rótulo humano trocado pelo ``rotulo_final`` do gold (``docs/gold_blocos_reais.csv``).

O registro foi gravado na 7B, quando o rótulo humano era só o do assistente; a revisão do autor mudou rótulos e tirou o R004, então o rótulo daqui vem **sempre do gold de hoje**, e as respostas do modelo continuam as gravadas (nada é perguntado de novo,
a não ser a um caso que ainda não tinha resposta: ``coletar_casos_faltantes.py``). Os 6 casos da etapa 6 (escolhidos por serem erros do parser) ficam com ``fonte = "etapa6"`` e **não entram nas taxas**.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))

from medir_llm import LOGS  # noqa: E402

GOLD = ROOT / "docs" / "gold_blocos_reais.csv"


def gold_da_folha() -> dict[tuple[str, str], dict]:

    rows = csv.DictReader(open(GOLD, encoding="utf-8-sig", newline=""))
    return {(r["pdf"], r["id"].split(":", 1)[1]): r for r in rows if r["id"]}


def entradas(rotulo: str = "q4") -> list[dict]:
    return [json.loads(line) for line in open(LOGS / f"reais_{rotulo}.jsonl", encoding="utf-8")]


def faltantes(rotulo: str = "q4") -> list[dict]:

    have = {(e["doc"], e["id"]) for e in entradas(rotulo)}
    return [row for key, row in gold_da_folha().items() if key not in have]


def carregar_casos(rotulo: str = "q4") -> list[dict]:

    gold = gold_da_folha()
    out = []
    for entry in entradas(rotulo):
        row = gold.get((entry["doc"], entry["id"]))
        if row is not None:
            entry.update({"humano": row["rotulo_final"], "fonte": "folha", "caso": row["id"], "rotulo_assistente": row["rotulo_assistente"], "rotulo_autor": row["rotulo_autor"],
                          "revisado": row["revisado_pelo_autor"] == "sim"})
        elif entry.get("fonte") == "etapa6":
            entry.update({"caso": "R6:" + entry["id"], "rotulo_assistente": entry["humano"], "rotulo_autor": "", "revisado": False})
        else:
            continue
        out.append(entry)
    return out


def adicionar_tfidf(casos: list[dict]) -> None:

    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "tools"))
    from arbitro_tfidf import TfidfArbiter, carregar

    from arbitro_llm.prompt_arbitro import rotulo_do_papel

    tfidf = TfidfArbiter(carregar())
    for caso in casos:
        exemplo = caso["exemplo"]
        probabilidades = tfidf.modelo.probs(exemplo)
        bruta = {c: probabilidades[c] for c in exemplo["candidates"]}
        papel = max(exemplo["candidates"], key=bruta.get)
        caso["tfidf"] = {"rotulo": rotulo_do_papel(caso["ponto"], papel), "confianca": bruta[papel], "confianca_renormalizada": bruta[papel] / sum(bruta.values()), "ponto": caso["ponto"],
                         "rotulo_atual": caso["rotulo_atual"]}
