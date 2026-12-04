"""Árbitros só para medição e teste: ``RandomArbiter`` (o piso e o teste do invariante de zero perda) e ``OracleArbiter`` (o teto: usa o gabarito do
corpus sintético). **Nenhum dos dois vai no produto** (o pacote ``exercise_formatter`` só tem ``NullArbiter`` e ``FakeArbiter``).

``ROLE_TO_LABEL`` é a tabela de equivalência entre os 17 papéis do gabarito (``docs/formato_gt.md``) e os rótulos internos do árbitro
(``arbitro_llm.arbitro.ROTULOS``); a mesma tabela vai no README de ``tools/exportar_casos_ambiguos.py``.
"""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from arbitro_llm.arbitro import MANTER, Decisao, Pedido  # noqa: E402

import medir  # noqa: E402

ROLE_TO_LABEL = {
    "exercise_start": "exercicio",
    "solution_start": "solucao",
    "section_title": "secao",
    "subject_heading": "secao",
    "answer_key_heading": "secao",
    "answer_key_subheading": "secao",
    "cover": "titulo_do_documento",
    "section_body": "continuacao",
    "shared_text": "continuacao",
    "exercise_continuation": "continuacao",
    "solution_continuation": "continuacao",
    "alternative": "continuacao",
    "figure_caption": "continuacao",
    "header": "preambulo",
    "footer": "preambulo",
    "page_number": "preambulo",
    "noise": "preambulo",
}


def group(label: str) -> str:

    return {"exercicio": "E", "solucao": "S", "secao": "T"}.get(label, "X")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


SHORT_TEXT = 12


def block_matches(text: str, wanted: str) -> bool:

    if text == wanted:
        return True
    return len(wanted) >= SHORT_TEXT and (text.startswith(wanted[:25]) or wanted in text)


class RandomArbiter:
    """Escolhe um rótulo qualquer do conjunto permitido (``manter`` incluído), com confiança 1,0: o pior modelo possível, que passa de qualquer
    limiar. A escolha depende só da semente e do bloco (a ordem das consultas não importa)."""

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed

    def decidir(self, pedido: Pedido) -> Decisao:
        rng = random.Random(f"{self.seed}:{pedido.id}")
        return Decisao(rng.choice([MANTER, *pedido.permitidos]), 1.0)


class OracleArbiter:
    """Diz o rótulo certo de cada bloco, pelo gabarito do documento (``blocks`` do ``.gt.json``): o bloco é o do gabarito de mesmo texto (ou o que o
    contém, para um fragmento de título, ou que começa o texto de um exercício). Se o rótulo certo não é um dos permitidos, ``manter``. Dá o teto
    de ganho de qualquer modelo; só vale onde há gabarito por bloco (train e val)."""

    def __init__(self, gt_blocks: list[dict]) -> None:
        self.blocks = [(block["role"], _norm(block.get("text", ""))) for block in gt_blocks]

    def role_of(self, text: str) -> str | None:
        target = _norm(text)
        if not target:
            return None
        for role, block in self.blocks:
            if block and (block == target or medir.similar(target, block) >= medir.SIMILARITY):
                return role
        if len(target) >= 3:
            for role, block in self.blocks:
                if target in block:
                    return role
        for role, block in self.blocks:
            if len(block) >= 20 and target.startswith(block[:40]):
                return role
        return None

    def decidir(self, pedido: Pedido) -> Decisao:
        role = self.role_of(pedido.texto)
        label = ROLE_TO_LABEL.get(role) if role else None
        if label is not None and label in pedido.permitidos:
            return Decisao(label, 1.0)
        return Decisao(MANTER, 1.0)


class OracleCSVArbiter:
    """O oráculo dos PDFs reais: só conhece os blocos errados de ``docs/gold_blocos_reais.csv`` (``rows`` é a lista de linhas daquele PDF) e responde o rótulo certo
    deles; nos outros blocos, ``manter``. Não há gabarito por bloco nos reais, então este é o único teto que dá para medir lá."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows = [(_norm(row["texto_curto"]), row["rotulo_correto"]) for row in rows]

    def label_of(self, text: str) -> str | None:
        target = _norm(text)
        return next((label for wanted, label in self.rows if block_matches(target, wanted)), None)

    def decidir(self, pedido: Pedido) -> Decisao:
        label = self.label_of(pedido.texto)
        if label is not None and label in pedido.permitidos:
            return Decisao(label, 1.0)
        return Decisao(MANTER, 1.0)


class CachedArbiter:
    """Reaplica decisões já gravadas (a resposta do modelo, de um TF-IDF...) sem perguntar de novo: ``decisoes`` é ``{id do pedido: {"rotulo", <campo da confiança>}}``. Quem decide se a troca vale é o limiar de
    ``ArbiterConfig``; assim a medição varre os limiares com uma só passada pelo modelo. O pedido sem decisão gravada, ou sem rótulo, é ``manter``."""

    def __init__(self, decisoes: dict[str, dict], campo: str = "confianca") -> None:
        self.decisoes = decisoes
        self.campo = campo

    def decidir(self, pedido: Pedido) -> Decisao:
        item = self.decisoes.get(pedido.id)
        if item is None or item.get("rotulo") is None:
            return Decisao(MANTER, 0.0)
        confianca = item.get(self.campo)
        return Decisao(item["rotulo"], float(confianca) if confianca is not None else 0.0)
