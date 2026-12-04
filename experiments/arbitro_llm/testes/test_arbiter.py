"""Árbitro de blocos (``pipeline/arbitro.py``): só troca rótulos, só em blocos de confiança média e baixa, só com confiança do modelo acima do limiar,
e o texto nunca se perde, mesmo com um árbitro que decide ao acaso. PDFs mínimos gerados por código."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from arbitros import OracleArbiter, RandomArbiter  # noqa: E402

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from arbitro_llm.arbitro import (  # noqa: E402
    MANTER,
    ArbiterConfig,
    Decisao,
    FakeArbiter,
    NullArbiter,
    Pedido,
)
from arbitro_llm.leitura import run_pdf as run_file  # noqa: E402


@pytest.fixture()
def pdf(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for line in ("INSTITUTO EDUCACIONAL HORIZONTE", "AVALIACAO BIMESTRAL DE MATEMATICA"):
        page.insert_text((56, y), line, fontsize=12, fontname="hebo"); y += 16
    y += 20
    steps = ((1, "Calcule o valor da expressao numero um."), (2, "Calcule o valor da expressao numero dois."),
             (3, "Calcule o valor da expressao numero tres."), (2, "Descarte o que nao for essencial."))
    for number, text in steps:
        page.insert_text((56, y), f"{number}. {text}", fontsize=9, fontname="helv"); y += 30
    path = tmp_path / "prova.pdf"
    doc.save(path)
    return str(path)


def _snapshot(document):
    return (
        [(e.identifier, e.confidence.value, e.kind.value, e.raw_text, tuple(e.issues)) for e in document.exercises],
        [(s.title, tuple(s.issues)) for s in document.sections],
        (document.preamble.blocks[0].text, tuple(document.preamble.issues)) if document.preamble else None,
    )


def _covered_text(path, document):

    text = DocumentView(PdfExtractor(path).extract()).text
    spans = [(e.position.start_offset, e.position.end_offset) for e in document.exercises]
    spans += [(s.position.start_offset, s.position.end_offset) for s in document.sections]
    if document.preamble is not None:
        spans.append((document.preamble.position.start_offset, document.preamble.position.end_offset))
    missing = [i for i, ch in enumerate(text) if not ch.isspace() and not any(a <= i < b for a, b in spans)]
    return text, missing


def test_the_null_arbiter_reads_exactly_as_before(pdf):
    base = run_file(pdf)
    with_null = run_file(pdf, NullArbiter())

    assert _snapshot(with_null) == _snapshot(base)
    assert with_null.arbiter is None


def test_only_medium_and_low_blocks_reach_the_arbiter(pdf):
    arbiter = FakeArbiter()
    run_file(pdf, arbiter)

    confidences = {p.confianca for p in arbiter.pedidos}
    assert confidences <= {"media", "baixa"}
    exercise_requests = [p for p in arbiter.pedidos if p.ponto == "exercicio"]
    assert len(exercise_requests) == 2
    assert all(p.permitidos == ("exercicio", "passo_de_teoria", "continuacao") for p in exercise_requests)
    assert all(p.rotulo_atual == "exercicio" for p in exercise_requests)


def test_the_request_has_context_lines_and_layout(pdf):
    arbiter = FakeArbiter()
    run_file(pdf, arbiter, ArbiterConfig(contexto=1))

    request = next(p for p in arbiter.pedidos if "Descarte" in p.texto)
    assert request.contexto_antes == ("3. Calcule o valor da expressao numero tres.",)
    assert request.contexto_depois == ()
    assert set(request.layout) >= {"pagina", "titulo", "fonte_maior", "negrito", "primeiro_da_pagina", "posicao_no_documento"}


def test_a_change_above_the_threshold_drops_the_marker_and_leaves_an_issue(pdf):
    base = run_file(pdf)
    arbiter = FakeArbiter({"Descarte": Decisao("passo_de_teoria", 0.95)})
    document = run_file(pdf, arbiter)

    assert [e.identifier for e in base.exercises] == ["1", "2", "3", "2"]
    assert [e.identifier for e in document.exercises] == ["1", "2", "3"]
    assert "Descarte o que nao for essencial." in document.exercises[-1].raw_text
    issue = [i for i in document.exercises[-1].issues if i.startswith("arbitro_alterou")]
    assert issue and "exercicio" in issue[0] and "passo_de_teoria" in issue[0] and "0.95" in issue[0]
    assert document.exercises[-1].confidence.value != "high"
    change = document.arbiter.changes[0]
    assert (change.previous_label, change.new_label, change.model_confidence) == ("exercicio", "passo_de_teoria", 0.95)


@pytest.mark.parametrize(
    "decision",
    [
        Decisao("passo_de_teoria", 0.5),
        Decisao("manter", 1.0),
        Decisao("exercicio", 1.0),
        Decisao("secao", 1.0),
        Decisao("qualquer_coisa", 1.0),
    ],
)
def test_a_decision_that_does_not_count_changes_nothing(pdf, decision):
    base = run_file(pdf)
    document = run_file(pdf, FakeArbiter({"Descarte": decision}))

    assert _snapshot(document) == _snapshot(base)
    assert document.arbiter.changes == []


def test_the_threshold_is_configurable(pdf):
    document = run_file(pdf, FakeArbiter({"Descarte": Decisao("continuacao", 0.5)}), ArbiterConfig(limiar=0.4))

    assert [e.identifier for e in document.exercises] == ["1", "2", "3"]


def test_a_title_the_reader_refused_can_become_a_section(pdf):
    arbiter = FakeArbiter({"AVALIACAO BIMESTRAL": Decisao("secao", 0.99)})
    document = run_file(pdf, arbiter)

    assert [s.title for s in document.sections] == ["INSTITUTO EDUCACIONAL HORIZONTE AVALIACAO BIMESTRAL DE MATEMATICA"]
    assert any(i.startswith("arbitro_alterou") for i in document.sections[0].issues)
    assert document.preamble is None


def test_a_failing_arbiter_leaves_the_reading_as_it_was(pdf):
    class Broken:
        def decidir(self, pedido: Pedido) -> Decisao:
            raise RuntimeError("modelo indisponível")

    document, base = run_file(pdf, Broken()), run_file(pdf)

    assert [(e.identifier, e.raw_text) for e in document.exercises] == [(e.identifier, e.raw_text) for e in base.exercises]
    assert [s.title for s in document.sections] == [s.title for s in base.sections]
    assert document.arbiter.failures == document.arbiter.queried > 0 and document.arbiter.changes == []
    notices = [i for e in document.exercises for i in e.issues if i.startswith("arbitro_indisponivel")]
    assert len(notices) == 1 and "modelo indisponível" in notices[0]


def test_the_oracle_uses_the_gold_and_the_random_one_is_reproducible(pdf):
    gold = [{"role": "cover", "text": "INSTITUTO EDUCACIONAL HORIZONTE AVALIACAO BIMESTRAL DE MATEMATICA"},
            {"role": "exercise_start", "text": "1. Calcule o valor da expressao numero um."},
            {"role": "exercise_start", "text": "2. Calcule o valor da expressao numero dois."},
            {"role": "exercise_start", "text": "3. Calcule o valor da expressao numero tres."},
            {"role": "exercise_continuation", "text": "2. Descarte o que nao for essencial."}]
    document = run_file(pdf, OracleArbiter(gold))

    assert [e.identifier for e in document.exercises] == ["1", "2", "3"]
    first = _snapshot(run_file(pdf, RandomArbiter(7)))
    assert first == _snapshot(run_file(pdf, RandomArbiter(7)))


@pytest.mark.parametrize("seed", range(12))
def test_no_text_is_lost_with_a_random_arbiter(pdf, seed):

    document = run_file(pdf, RandomArbiter(seed))
    _text, missing = _covered_text(pdf, document)

    assert missing == []


def test_the_number_of_queries_has_a_ceiling_and_the_cut_is_reported(pdf):
    arbiter = FakeArbiter()
    document = run_file(pdf, arbiter, ArbiterConfig(max_consultas=1))

    assert len(arbiter.pedidos) == 1 and document.arbiter.queried == 1
    assert document.arbiter.truncated >= 1
    assert arbiter.pedidos[0].ponto != "titulo_recusado"


@pytest.fixture()
def chapter_pdf(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 60), "Lista de exercicios de matematica basica do comeco", fontsize=9, fontname="helv")
    page.insert_text((56, 100), "1 As quatro operacoes", fontsize=14, fontname="hebo")
    y = 130
    for item in range(1, 6):
        page.insert_text((56, y), f"1.{item} Calcule o valor da expressao numero {item}.", fontsize=9, fontname="helv"); y += 24
    path = tmp_path / "capitulo.pdf"
    doc.save(path)
    return str(path)


def test_a_refused_chapter_title_keeps_its_text_in_the_preamble(chapter_pdf):

    base = run_file(chapter_pdf)
    assert [s.title for s in base.sections] == ["1 As quatro operacoes"]
    refusing = FakeArbiter(lambda p: Decisao("preambulo", 1.0) if p.ponto == "secao" else Decisao(MANTER, 0.0))
    document = run_file(chapter_pdf, refusing)

    _text, missing = _covered_text(chapter_pdf, document)
    assert missing == []
    assert document.sections == []
    assert "1 As quatro operacoes" in " ".join(block.text for block in document.preamble.blocks)


@pytest.mark.parametrize("seed", range(12))
def test_no_text_is_lost_with_a_random_arbiter_on_a_chaptered_document(chapter_pdf, seed):
    _text, missing = _covered_text(chapter_pdf, run_file(chapter_pdf, RandomArbiter(seed)))

    assert missing == []
