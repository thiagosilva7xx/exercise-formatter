"""As regras da medição do LLM (``experiments/medicao``): a escolha do τ só pelo val, a troca que vale, o intervalo de Wilson e a reaplicação de decisões gravadas."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))

from analisar_reais_llm import final_label, frac, metricas, wilson  # noqa: E402
from arbitros import CachedArbiter  # noqa: E402
from medir_llm import accepted_ids  # noqa: E402
from relatorio_llm import escolher_tau  # noqa: E402

from arbitro_llm.arbitro import PONTOS, Decisao, Pedido  # noqa: E402


def pedido(id_="exercicio@1", ponto="exercicio", atual="exercicio") -> Pedido:
    return Pedido(id=id_, ponto=ponto, texto="x", contexto_antes=(), contexto_depois=(), rotulo_atual=atual, confianca="baixa", permitidos=PONTOS[ponto], inicio=1)


def resumo(ajustes: dict) -> dict:
    base = {"exercicios": "1.0000", "solucoes": "1.0000", "secoes": "0.9000", "consultados": 10, "trocas": 0, "corrigiu": 0, "estragou": 0, "sem_gabarito": 0, "dano": None}
    out = {"sem_llm": dict(base)}
    for chave, valores in ajustes.items():
        out[chave] = {**base, **valores}
    return out


def test_tau_is_the_one_with_most_corrections_and_no_damage_on_the_val():
    r = resumo({"pre@0.5": {"corrigiu": 3, "estragou": 1, "trocas": 4}, "pre@0.9": {"corrigiu": 2, "trocas": 2, "secoes": "0.9500"}, "pre@0.99": {"corrigiu": 2, "trocas": 2, "secoes": "0.9500"},
                "renorm@0.9": {"corrigiu": 1, "trocas": 1, "secoes": "0.9300"}})

    assert escolher_tau(r) == ("pre", 0.99)


def test_tau_is_none_when_no_setting_corrects_without_damage():
    assert escolher_tau(resumo({"pre@0.9": {"corrigiu": 0, "trocas": 0}, "pre@0.5": {"corrigiu": 2, "estragou": 1, "trocas": 3}})) is None
    assert escolher_tau(resumo({"pre@0.9": {"corrigiu": 2, "trocas": 2, "exercicios": "0.9900"}})) is None


def test_a_change_counts_only_with_effect_a_different_label_and_enough_confidence():
    base = {"ponto": "exercicio", "rotulo_atual": "exercicio", "rotulo": "passo_de_teoria", "confianca": 0.95}

    assert final_label(base, "confianca", 0.9) == "passo_de_teoria"
    assert final_label(base, "confianca", 0.99) == "exercicio"
    assert final_label(base, "confianca", None) == "passo_de_teoria"
    assert final_label({**base, "rotulo": "exercicio"}, "confianca", None) == "exercicio"
    assert final_label({**base, "ponto": "titulo_recusado", "rotulo_atual": "preambulo", "rotulo": "continuacao"}, "confianca", None) == "preambulo"
    assert final_label({**base, "rotulo": None}, "confianca", None) == "exercicio"


def test_corrections_and_damages_are_counted_by_group():
    casos = [
        {"ponto": "exercicio", "rotulo_atual": "exercicio", "humano": "passo_de_teoria", "rotulo": "passo_de_teoria", "confianca": 0.99},
        {"ponto": "exercicio", "rotulo_atual": "exercicio", "humano": "exercicio", "rotulo": "passo_de_teoria", "confianca": 0.99},
        {"ponto": "exercicio", "rotulo_atual": "exercicio", "humano": "exercicio", "rotulo": "exercicio", "confianca": 0.99},
        {"ponto": "titulo_recusado", "rotulo_atual": "preambulo", "humano": "continuacao", "rotulo": "continuacao", "confianca": 0.99},
    ]

    m = metricas(casos, lambda c: final_label(c, "confianca", 0.9))

    assert (m["n"], m["parser"], m["arbitro"], m["correcoes"], m["danos"], m["trocas"]) == (4, 3, 3, 1, 1, 2)


def test_wilson_interval():
    low, high = wilson(0, 10)
    assert low == 0.0 and 0.25 < high < 0.35
    low, high = wilson(50, 100)
    assert 0.40 < low < 0.41 and 0.59 < high < 0.60
    assert wilson(0, 0) == (0.0, 1.0)
    assert frac(180, 194).startswith("180/194 = 93%")


def test_recorded_decisions_are_replayed_and_the_threshold_decides_which_apply():
    decisoes = {
        "exercicio@1": {"rotulo": "passo_de_teoria", "confianca": 0.95, "confianca_renormalizada": 0.7},
        "exercicio@2": {"rotulo": "exercicio", "confianca": 0.99},
        "exercicio@3": {"rotulo": None, "confianca": 0.99},
    }
    pedidos = [pedido("exercicio@1"), pedido("exercicio@2"), pedido("exercicio@3"), pedido("exercicio@4")]

    assert accepted_ids(pedidos, decisoes, "confianca", 0.9) == frozenset({"exercicio@1"})
    assert accepted_ids(pedidos, decisoes, "confianca", 0.99) == frozenset()
    assert accepted_ids(pedidos, decisoes, "confianca_renormalizada", 0.9) == frozenset()
    assert CachedArbiter(decisoes).decidir(pedido("exercicio@1")) == Decisao("passo_de_teoria", 0.95)
    assert CachedArbiter(decisoes, "confianca_renormalizada").decidir(pedido("exercicio@1")).confianca_do_modelo == pytest.approx(0.7)
    assert CachedArbiter(decisoes).decidir(pedido("exercicio@4")).rotulo == "manter" and CachedArbiter(decisoes).decidir(pedido("exercicio@3")).rotulo == "manter"
