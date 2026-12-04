"""O prompt do árbitro (``pipeline/prompt_arbitro.py``) é idêntico ao do treino (formato v1 de ``<DADOS>\\modelos\\formato_prompt.py``) e o mapa entre os rótulos do parser e os 17 papéis é explícito."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from arbitro_llm.arbitro import PONTOS, EFEITOS, Pedido
from arbitro_llm.prompt_arbitro import (
    CANDIDATOS,
    ROLES,
    exemplo_do_pedido,
    gramatica_gbnf,
    montar_exemplo,
    montar_prompt,
    papel_do_rotulo,
    papeis_do_ponto,
    prompt_do_pedido,
    rotulo_do_papel,
    truncar,
)

REFERENCIA = Path(__file__).resolve().parents[1] / "fixtures" / "llm" / "prompts_referencia.json"
EXEMPLOS = json.loads(REFERENCIA.read_text(encoding="utf-8"))["exemplos"]


def test_there_are_twenty_reference_prompts():
    assert len(EXEMPLOS) == 20


@pytest.mark.parametrize("exemplo", EXEMPLOS, ids=[f"id{e['id']}" for e in EXEMPLOS])
def test_each_reference_prompt_is_identical_byte_by_byte(exemplo):
    ex = {k: exemplo[k] for k in ("ctx_before", "target", "ctx_after", "candidates")}
    prompt = montar_prompt(ex).encode("utf-8")

    assert prompt == exemplo["prompt"].encode("utf-8")
    assert hashlib.sha256(prompt).hexdigest() == exemplo["prompt_sha256"]
    assert gramatica_gbnf(ex["candidates"]) == exemplo["gbnf"]
    assert exemplo["rotulo_esperado"] in ex["candidates"]


def test_the_text_of_each_block_is_cut_to_280_characters_keeping_start_and_end():
    longo = "A" * 200 + " meio " + "B" * 200
    cortado = truncar(longo)

    assert len(cortado) < len(longo) and cortado.startswith("AAAA") and cortado.endswith("BBBB") and " … " in cortado
    assert truncar("  um   texto\n curto  ") == "um texto curto" and truncar("x" * 280) == "x" * 280
    ex = montar_exemplo([None, longo], longo, [longo, None], ["header", "cover"])
    assert ex["ctx_before"][0] is None and ex["ctx_before"][1] == cortado and ex["target"] == cortado and ex["ctx_after"][1] is None


def test_an_empty_neighbor_is_written_as_vazio():
    prompt = montar_prompt(montar_exemplo([None, None], "Folha 1", [None, None], ["page_number", "noise"]))

    assert "[-2] (vazio)\n[-1] (vazio)\nBloco alvo:\nFolha 1\nContexto seguinte:\n[+1] (vazio)\n[+2] (vazio)\nCandidatos: page_number, noise\n" in prompt
    assert prompt.startswith("<|im_start|>system\n") and prompt.endswith("<|im_start|>assistant\n")




def test_every_decision_point_has_two_to_five_valid_roles_and_each_allowed_label_has_a_role():
    assert set(CANDIDATOS) == set(PONTOS)
    for ponto, pares in CANDIDATOS.items():
        papeis = [papel for papel, _ in pares]
        assert 2 <= len(papeis) <= 5 and len(set(papeis)) == len(papeis) and set(papeis) <= set(ROLES)
        rotulos = {rotulo for _, rotulo in pares}
        assert rotulos == set(PONTOS[ponto]), f"{ponto}: todo rótulo permitido tem um papel, e nenhum papel quer dizer um rótulo fora do conjunto"


def test_the_current_label_of_the_parser_is_always_a_candidate():
    atuais = {"exercicio": ["exercicio"], "solucao": ["solucao"], "secao": ["secao"], "titulo_recusado": ["preambulo", "continuacao"]}
    for ponto, rotulos in atuais.items():
        for rotulo in rotulos:
            assert papel_do_rotulo(ponto, rotulo) in papeis_do_ponto(ponto)


def test_the_answer_goes_back_to_the_parser_label_and_every_effect_has_a_role():
    assert rotulo_do_papel("exercicio", "exercise_start") == "exercicio" and rotulo_do_papel("exercicio", "section_body") == "passo_de_teoria"
    assert rotulo_do_papel("secao", "cover") == "titulo_do_documento" and rotulo_do_papel("titulo_recusado", "cover") == "preambulo"
    assert rotulo_do_papel("solucao", "exercise_start") is None
    for (ponto, rotulo), _efeito in EFEITOS.items():
        assert any(r == rotulo for _, r in CANDIDATOS[ponto]), f"o efeito {ponto}/{rotulo} não tem papel"


def test_a_request_becomes_the_training_prompt():
    pedido = Pedido(
        id="exercicio@10", ponto="exercicio", texto="2. Descarte o que não for essencial.", contexto_antes=(), contexto_depois=(), rotulo_atual="exercicio",
        confianca="baixa", permitidos=PONTOS["exercicio"], inicio=10, bloco="2. Descarte o que não for essencial.",
        blocos_antes=(None, "1. Calcule."), blocos_depois=("Gabarito",),
    )
    prompt, candidatos = prompt_do_pedido(pedido)
    ex = exemplo_do_pedido(pedido)

    assert candidatos == ["exercise_start", "exercise_continuation", "section_body"]
    assert ex["ctx_before"] == [None, "1. Calcule."] and ex["ctx_after"] == ["Gabarito", None]
    assert "Contexto anterior:\n[-2] (vazio)\n[-1] 1. Calcule.\nBloco alvo:\n2. Descarte o que não for essencial.\nContexto seguinte:\n[+1] Gabarito\n[+2] (vazio)\n" in prompt
    assert "Candidatos: exercise_start, exercise_continuation, section_body\n" in prompt


def test_the_request_of_a_real_document_carries_two_neighbors_on_each_side(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import PdfExtractor
    from arbitro_llm.visao import DocumentView

    from exercise_formatter.parsing.docx_parser import parse_docx_document_full
    from arbitro_llm.arbitro import collect_requests
    from exercise_formatter.domain.models import Confidence

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for number, text in ((1, "Calcule o valor da expressao numero um."), (2, "Calcule o valor da expressao numero dois."), (3, "Calcule o valor da expressao numero tres."), (2, "Descarte o que nao for essencial.")):
        page.insert_text((56, y), f"{number}. {text}", fontsize=9, fontname="helv"); y += 30
    path = tmp_path / "prova.pdf"
    doc.save(path)
    rich = PdfExtractor(path).extract()
    parsed = parse_docx_document_full(rich)
    pedidos = collect_requests(DocumentView(rich), *parsed, levels=(Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW))
    ultimo = next(p for p in pedidos if "Descarte" in p.texto and p.ponto == "exercicio")

    assert ultimo.bloco.startswith("2. Descarte") and ultimo.blocos_depois == (None, None)
    assert [b and b[:2] for b in ultimo.blocos_antes] == ["2.", "3."]
    primeiro = next(p for p in pedidos if p.texto.startswith("1. Calcule"))
    assert primeiro.blocos_antes == (None, None) and [b[:2] for b in primeiro.blocos_depois] == ["2.", "3."]
