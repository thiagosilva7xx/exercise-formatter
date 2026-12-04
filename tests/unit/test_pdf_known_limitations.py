"""Limitações conhecidas da leitura de PDF, fixadas em teste.

Como ``test_known_limitations.py`` (TXT): estes testes não descrevem o
comportamento desejável, e sim o **real e aceito** desta versão, medido nos
PDFs de validação. Existem para que a limitação seja explícita e para que
qualquer mudança apareça como falha de teste, e não como surpresa. Todas
estão no README, seção "Limitações conhecidas da leitura de PDF".
"""

from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import RichRawDocument
from exercise_formatter.domain.models import Confidence
from exercise_formatter.extraction.pdf_reflow import PdfLine, PdfSpan, reflow_lines
from exercise_formatter.parsing.docx_parser import parse_docx_document
from exercise_formatter.pipeline.pipeline import run_file

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf"


def _parse(*lines: str):
    paragraphs = reflow_lines([PdfLine(spans=(PdfSpan(text=line),)) for line in lines])
    return parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=paragraphs))


def test_an_answer_key_in_the_1_dot_b_format_becomes_new_exercises():

    document = run_file(FIXTURES / "test_answer_key.pdf")

    assert [e.identifier for e in document.exercises] == ["1", "2", "3", "1", "2", "3"]
    assert [e.statement.blocks[0].text for e in document.exercises[3:]] == ["B", "A", "C"]
    assert all(e.confidence == Confidence.LOW for e in document.exercises)
    assert "regride" in " ".join(document.exercises[3].issues)
    last = "".join(b.text for b in document.exercises[2].alternatives[-1].blocks)
    assert last == "Terceira opcao\nGabarito"


def test_the_answer_key_fixture_keeps_its_header_as_preamble():
    document = run_file(FIXTURES / "test_answer_key.pdf")

    assert document.preamble.blocks[0].text == "Lista de Geografia - 1o bimestre"


def test_hyphenation_at_a_line_break_is_not_undone():

    [paragraph] = reflow_lines([PdfLine(spans=(PdfSpan("Resolva o exer-"),)), PdfLine(spans=(PdfSpan("cício."),))])
    assert "".join(run.text for run in paragraph.runs) == "Resolva o exer- cício."


def test_a_continuation_header_splits_one_question_into_two_with_the_same_number():

    exercises, _ = _parse(
        "Exercício 2. (SIMUL 2025) I",
        "Lia quer colorir as letras da palavra ESCOLAR.",
        "(a) De quantas maneiras ela pode pintar o E?",
        "Exercício 2. (SIMUL 2025) II",
        "(b) De quantas maneiras ela pode pintar o S?",
        "(c) De quantas maneiras ela pode pintar o C?",
    )

    assert [e.identifier for e in exercises] == ["2", "2"]
    assert [[a.label for a in e.alternatives] for e in exercises] == [["A"], ["B", "C"]]


def test_a_short_hierarchical_sequence_is_not_recognized():

    exercises, preamble = _parse("1.1 Calcule de cabeça:", "a) 7 × 8", "b) 9 × 6", "1.2 Arme e efetue:", "a) 345 + 12")

    assert exercises == []
    assert preamble.blocks[0].text.startswith("1.1 Calcule")


def test_the_answer_key_fixture_matches_the_generator(tmp_path):
    import sys

    from exercise_formatter.extraction.pdf import PdfExtractor

    sys.path.insert(0, str(FIXTURES.parent))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_answer_key_document().save(regenerated)
    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(FIXTURES / "test_answer_key.pdf").extract().paragraphs
