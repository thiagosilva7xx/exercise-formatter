"""Calibração da confiança: três regras que rebaixavam sem motivo (ver ``experiments/medicao/calibracao.md``).

(a) "identificador duplicado" só vale dentro do mesmo tipo: o enunciado 3 e a solução 3 não são duplicados;
(b) "numeração regride ou repete" não vale quando um título de seção ou de gabarito explica o recomeço;
(c) "trecho em fonte matemática" é um aviso por exercício, com a contagem, e sozinho deixa o item em média.
Os PDFs são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from test_numbered_section_titles import _answer_key_pdf  # noqa: E402

from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _issues(document, fragment):
    return [(e.identifier, e.kind.value) for e in document.exercises if any(fragment in i for i in e.issues)]


def _pdf(tmp_path, name, lines):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 80
    for text, bold, size in lines:
        page.insert_text((56, y), text, fontsize=size, fontname="hebo" if bold else "helv")
        y += 26
    path = tmp_path / name
    doc.save(path)
    return str(path)


BODY = "Calcule o valor da expressao numero {} no plano cartesiano."


def test_a_statement_and_its_solution_with_the_same_number_are_not_duplicates(tmp_path):
    document = run_file(_answer_key_pdf(tmp_path))

    assert [e.kind.value for e in document.exercises].count("solution") == 6
    assert _issues(document, "identificador duplicado") == []
    assert all(e.confidence == Confidence.HIGH for e in document.exercises if e.kind.value == "statement")


def test_a_real_duplicate_inside_the_same_kind_is_still_flagged(tmp_path):
    path = _pdf(tmp_path, "dup.pdf", [(f"{n}. {BODY.format(n)}", False, 11) for n in (1, 2, 2, 3)])

    document = run_file(path)

    assert sorted(_issues(document, "identificador duplicado")) == [("2", "statement"), ("2", "statement")]
    assert all(e.confidence == Confidence.LOW for e in document.exercises if e.identifier == "2")


def test_a_numbering_restart_explained_by_a_section_title_is_not_flagged(tmp_path):
    lines = [("Lista de questoes de geometria", False, 11), (f"1. {BODY.format(1)}", False, 11), (f"2. {BODY.format(2)}", False, 11),
             ("Parte B - Mais questoes", True, 15), (f"1. {BODY.format(3)}", False, 11), (f"2. {BODY.format(4)}", False, 11)]
    document = run_file(_pdf(tmp_path, "secoes.pdf", lines))

    assert len(document.sections) == 1
    assert _issues(document, "numeração regride ou repete") == []
    assert _issues(document, "identificador duplicado") == []


def test_a_numbering_restart_without_any_title_is_still_flagged(tmp_path):
    lines = [(f"{n}. {BODY.format(n)}", False, 11) for n in (1, 2, 1, 2)]

    document = run_file(_pdf(tmp_path, "sem_titulo.pdf", lines))

    assert _issues(document, "numeração regride ou repete") != []


def test_several_math_font_runs_make_one_warning_with_the_count_and_keep_the_item_in_medium():
    from exercise_formatter.domain.document import RichRawDocument
    from exercise_formatter.extraction.pdf import _text_block_lines
    from exercise_formatter.extraction.pdf_reflow import reflow_lines
    from exercise_formatter.parsing.docx_parser import parse_docx_document

    def block(*spans):
        return {"lines": [{"spans": [{"text": t, "font": f} for t, f in spans]}]}

    lines = _text_block_lines(block(("1. Calcule ", "DejaVuSerif"), ("x", "CambriaMath"), (" e ", "DejaVuSerif"), ("y", "CambriaMath"),
                                    (" e ", "DejaVuSerif"), ("z", "CambriaMath")))
    lines += _text_block_lines(block(("a) um", "DejaVuSerif"))) + _text_block_lines(block(("b) dois", "DejaVuSerif")))
    [exercise], _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=reflow_lines(lines)))

    math = [i for i in exercise.issues if "em fonte matemática" in i]
    assert len(math) == 1 and math[0].startswith("3 trecho(s) em fonte matemática")
    assert exercise.confidence == Confidence.MEDIUM
