"""Respostas de gabarito em formatos sem marcador comum ("1-D:", "1-B •", "Seção 1 - Questão 1:", "1 d)"), só dentro do gabarito.

Valem como solução apenas **depois do título do gabarito** e como sequência (1, 2, 3...); no corpo de um enunciado, um "1-D" nunca vira solução.
Os PDFs são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

BODY = "Calcule o valor da expressao numero {} no plano cartesiano."
FORMATS = {
    "hifen_letra_dois_pontos": "{n}-D: Questao {n}: Alternativa D. Aplicando a relacao dada.",
    "hifen_letra_ponto": "{n}-B. Questao {n}: Alternativa B. Aplicando a relacao dada.",
    "secao_questao": "Secao 1 - Questao {n}: Alternativa A. Aplicando a relacao dada.",
    "numero_letra_parentese": "{n} d) Aplicando a relacao dada, o resultado e {n}.",
}


def _pdf(tmp_path, answers, title="Gabarito", body_extra=None):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for n in range(1, 5):
        page.insert_text((56, y), f"{n}. {BODY.format(n)}", fontsize=11, fontname="helv"); y += 24
        if body_extra and n == 2:
            page.insert_text((56, y), body_extra, fontsize=11, fontname="helv"); y += 24
    y += 30
    if title:
        page.insert_text((56, y), title, fontsize=15, fontname="hebo"); y += 40
    for n in range(1, 5):
        page.insert_text((56, y), answers.format(n=n), fontsize=11, fontname="helv"); y += 30
    path = tmp_path / "gabarito.pdf"
    doc.save(path)
    return str(path)


@pytest.mark.parametrize("name", FORMATS)
def test_each_answer_format_is_a_solution_inside_the_answer_key(tmp_path, name):
    document = run_file(_pdf(tmp_path, FORMATS[name]))

    assert [(e.identifier, e.kind.value) for e in document.exercises] == [(str(n), "statement") for n in range(1, 5)] + [
        (str(n), "solution") for n in range(1, 5)
    ]


@pytest.mark.parametrize("name", FORMATS)
def test_the_same_lines_without_an_answer_key_title_are_not_solutions(tmp_path, name):
    document = run_file(_pdf(tmp_path, FORMATS[name], title=None))

    assert not [e for e in document.exercises if e.kind.value == "solution"]
    assert [e.identifier for e in document.exercises] == ["1", "2", "3", "4"]


def test_an_answer_like_line_in_the_body_of_a_statement_is_not_a_solution(tmp_path):
    document = run_file(_pdf(tmp_path, FORMATS["hifen_letra_dois_pontos"], body_extra="Use 1-D: a reta de apoio no plano."))

    assert [e.kind.value for e in document.exercises].count("solution") == 4
    assert [e.identifier for e in document.exercises if e.kind.value == "statement"] == ["1", "2", "3", "4"]


def test_a_single_answer_in_the_key_is_not_enough(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 70), "1. Calcule o valor da expressao numero um no plano cartesiano.", fontsize=11, fontname="helv")
    page.insert_text((56, 130), "Gabarito", fontsize=15, fontname="hebo")
    page.insert_text((56, 170), "7-D: uma resposta solta", fontsize=11, fontname="helv")
    doc.save(tmp_path / "solta.pdf")

    assert [e.kind.value for e in run_file(str(tmp_path / "solta.pdf")).exercises] == ["statement"]


def test_the_middle_dot_format_matches():
    from exercise_formatter.parsing.docx_parser import _ANSWER_FORMATS

    assert _ANSWER_FORMATS[0].match("1-B • Questão 1: Alternativa B.")
    assert _ANSWER_FORMATS[0].match("12 - d: texto")
    assert not _ANSWER_FORMATS[0].match("1-D2 texto")


def test_the_pipe_format_matches():
    from exercise_formatter.parsing.docx_parser import _ANSWER_FORMATS

    assert _ANSWER_FORMATS[0].match("1-B | Questão 1: Alternativa B.")
    assert not _ANSWER_FORMATS[0].match("1-B texto")
