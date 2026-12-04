"""O árbitro sobre um motor de inferência (``arbitro_llm/llm_arbitro.py``), com o motor de mentira: o papel que ele pede, a tradução para o rótulo do parser e o padrão seguro sem modelo."""

from __future__ import annotations

import pytest

from arbitro_llm.arbitro import MANTER, PONTOS, Decisao, Pedido
from arbitro_llm.llm_arbitro import LLMArbiter

from exercise_formatter.pipeline.llm import FakeBackend, LlamaCppBackend, LlamaCppConfig


def pedido() -> Pedido:
    return Pedido(id="exercicio@10", ponto="exercicio", texto="1. Descarte o que não for essencial.", contexto_antes=("Teoria",),
                  contexto_depois=(), rotulo_atual="exercicio", confianca="baixa", permitidos=PONTOS["exercicio"], inicio=10,
                  layout={"pagina": 1}, bloco="1. Descarte o que não for essencial.", blocos_antes=(None, "Teoria"), blocos_depois=(None, None))


def test_without_model_or_binary_the_arbiter_over_the_backend_keeps_the_label(tmp_path):
    backend = LlamaCppBackend(LlamaCppConfig(str(tmp_path / "llama-cli.exe"), str(tmp_path / "modelo.gguf")))

    decision = LLMArbiter(backend).decidir(pedido())

    assert (decision.rotulo, decision.confianca_do_modelo) == (MANTER, 0.0) and decision.aviso


def test_the_arbiter_over_a_backend_asks_for_a_role_and_translates_it_to_the_parser_label():
    backend = FakeBackend(lambda prompt, opcoes: "section_body")
    arbiter = LLMArbiter(backend)

    assert arbiter.decidir(pedido()) == Decisao("passo_de_teoria", 0.0)
    backend.ultima_confianca = 0.97
    assert arbiter.decidir(pedido()) == Decisao("passo_de_teoria", 0.97)
    assert backend.chamadas[0]["opcoes"] == ["exercise_start", "exercise_continuation", "section_body"]
    prompt = backend.chamadas[0]["prompt"]
    assert "Bloco alvo:\n1. Descarte o que não for essencial.\n" in prompt and "[-1] Teoria\n" in prompt and prompt.endswith("<|im_start|>assistant\n")
    assert LLMArbiter(FakeBackend(lambda p, o: "exercise_start")).decidir(pedido()).rotulo == "exercicio"
    assert [r["papel"] for r in arbiter.registro] == ["section_body", "section_body"] and arbiter.registro[1]["confianca"] == 0.97
