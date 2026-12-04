"""Árbitro clássico de referência (7B.5): o TF-IDF de caracteres 2 a 5 com regressão logística, treinado no mesmo GT sintético do LLM, em Python puro (``tfidf_predict.py``). **Fora do pacote**: serve para responder se o LLM faz
algo que um TF-IDF não faz, com custo muito menor. Usa o **mesmo prompt de entrada** (texto do bloco e do contexto, sem layout) e os **mesmos candidatos** do LLM; escolhe o de maior probabilidade.

Duas confianças, como no LLM: ``confianca`` (a probabilidade do candidato na distribuição de 17 papéis) e ``confianca_renormalizada`` (renormalizada sobre os candidatos do ponto de decisão).
O modelo (``tfidf_baseline.json``, 44 MB) e ``tfidf_predict.py`` ficam em ``<DADOS>/modelos`` (``--tfidf-pasta``): não são do repositório.
"""

from __future__ import annotations

import os

import importlib.util
import time
from pathlib import Path

from arbitro_llm.arbitro import MANTER, Decisao, Pedido
from arbitro_llm.prompt_arbitro import exemplo_do_pedido, rotulo_do_papel

PASTA = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "modelos"))


def carregar(pasta: Path = PASTA):

    spec = importlib.util.spec_from_file_location("tfidf_predict", pasta / "tfidf_predict.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.TfidfBaseline(str(pasta / "tfidf_baseline.json"))


class TfidfArbiter:
    """O árbitro sobre o TF-IDF. ``registro`` guarda cada resposta no mesmo formato do ``LLMArbiter`` (a medição reaplica limiares sem recalcular)."""

    backend = None

    def __init__(self, modelo=None) -> None:
        self.modelo = modelo or carregar()
        self.registro: list[dict] = []

    def decidir(self, pedido: Pedido) -> Decisao:
        inicio = time.perf_counter()
        exemplo = exemplo_do_pedido(pedido)
        candidatos = exemplo["candidates"]
        probabilidades = self.modelo.probs(exemplo)
        bruta = {c: probabilidades[c] for c in candidatos}
        papel = max(candidatos, key=bruta.get)
        rotulo = rotulo_do_papel(pedido.ponto, papel)
        renormalizada = bruta[papel] / sum(bruta.values())
        tempo = time.perf_counter() - inicio
        self.registro.append({"id": pedido.id, "ponto": pedido.ponto, "papel": papel, "rotulo": rotulo, "confianca": bruta[papel], "confianca_renormalizada": renormalizada,
                              "tempo": tempo, "tempo_pergunta": tempo, "tempo_de_subida": None, "exemplo": exemplo})
        return Decisao(rotulo if rotulo is not None else MANTER, renormalizada)
