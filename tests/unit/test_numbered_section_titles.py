"""Título de seção numerado ("1. Plano cartesiano e ponto") não é exercício, e o gabarito em colunas vira soluções.

No PDF de validação "Geometria Analítica", oito títulos "N. Título", em fonte de título, viravam exercícios e deslocavam a
numeração; e o gabarito, em duas colunas, com subtítulos "N · Título", virava exercícios novos. Os PDFs daqui são mínimos e
gerados por código.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import ExerciseKind  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _title(page, y, text):
    page.insert_text((56, y), text, fontsize=15, fontname="hebo")


def _body(page, y, text):
    page.insert_text((56, y), text, fontsize=11, fontname="helv")


def _sections_pdf(tmp_path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    _title(page, 70, "Geometria analitica")
    y = 110
    plan = [("1. Plano cartesiano e ponto", [1, 2]), ("2. Distancia entre dois pontos", [3, 4])]
    for title, numbers in plan:
        _title(page, y, title)
        _body(page, y + 22, "Plano cartesiano: dois eixos perpendiculares, x e y, que se cruzam na origem do plano.")
        _title(page, y + 50, "Exercicios")
        y += 80
        for number in numbers:
            _body(page, y, f"{number}. Determine o valor da expressao numero {number} no plano.")
            y += 30
        y += 20
    path = tmp_path / "secoes_numeradas.pdf"
    doc.save(path)
    return path


def test_numbered_section_titles_are_sections_and_the_exercises_keep_their_numbers(tmp_path):
    document = run_file(_sections_pdf(tmp_path))

    assert [e.identifier for e in document.exercises] == ["1", "2", "3", "4"]
    titles = [s.title for s in document.sections]
    assert "1. Plano cartesiano e ponto" in titles and "2. Distancia entre dois pontos" in titles
    assert not any("Plano cartesiano e ponto" in "".join(getattr(b, "text", "") for b in e.statement.blocks)
                   for e in document.exercises)
    assert all(e.kind == ExerciseKind.STATEMENT for e in document.exercises)


def test_a_bold_marker_in_the_body_font_is_still_an_exercise(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    _title(page, 70, "Lista de exercicios")
    page.insert_text((56, 110), "1. Primeiro", fontsize=11, fontname="hebo")
    page.insert_text((56, 130), "Calcule o valor da expressao dada no enunciado da questao.", fontsize=11, fontname="helv")
    page.insert_text((56, 160), "2. Segundo", fontsize=11, fontname="hebo")
    page.insert_text((56, 180), "Calcule outro valor da expressao dada no enunciado.", fontsize=11, fontname="helv")
    path = tmp_path / "negrito.pdf"
    doc.save(path)

    assert [e.identifier for e in run_file(path).exercises] == ["1", "2"]


def _answer_key_pdf(tmp_path, extra_answer=False) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    _title(page, 70, "Lista")
    y = 110
    for number in range(1, 7):
        _body(page, y, f"{number}. Determine o valor da expressao numero {number} no plano.")
        y += 30
    page = doc.new_page(width=595, height=842)
    _title(page, 70, "Gabarito")
    page.insert_text((56, 110), "1 · Parte um", fontsize=12, fontname="hebo")
    page.insert_text((320, 110), "2 · Problemas", fontsize=12, fontname="hebo")
    for index in range(3):
        _body(page, 135 + 25 * index, f"{index + 1}. resposta {index + 1}: x = {index + 1}")
    for index in range(3):
        page.insert_text((320, 135 + 25 * index), f"{index + 4}. resposta {index + 4}: x = {index + 4}", fontsize=11, fontname="helv")
    if extra_answer:
        page.insert_text((320, 135 + 75), "9. resposta 9: x = 9", fontsize=11, fontname="helv")
    path = tmp_path / "gabarito.pdf"
    doc.save(path)
    return path


def test_the_answer_key_in_two_columns_is_solutions_matched_by_number(tmp_path):
    document = run_file(_answer_key_pdf(tmp_path))

    statements = [e.identifier for e in document.exercises if e.kind == ExerciseKind.STATEMENT]
    solutions = [e.identifier for e in document.exercises if e.kind == ExerciseKind.SOLUTION]
    assert statements == ["1", "2", "3", "4", "5", "6"]
    assert solutions == ["1", "2", "3", "4", "5", "6"]
    assert not any("solução sem exercício" in issue for e in document.exercises for issue in e.issues)


def test_an_answer_without_an_exercise_gets_an_issue_and_stays_a_solution(tmp_path):
    document = run_file(_answer_key_pdf(tmp_path, extra_answer=True))

    nine = next(e for e in document.exercises if e.identifier == "9")
    assert nine.kind == ExerciseKind.SOLUTION
    assert any("solução sem exercício de mesmo número" in issue for issue in nine.issues)


def test_a_large_numbered_heading_in_a_plain_font_is_a_section_in_a_theory_document(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for number, title in ((1, "Divisibilidade e MDC"), (2, "Congruencias"), (3, "Inversos modulares")):
        page.insert_text((56, y), f"{number}. {title}", fontsize=15, fontname="helv"); y += 34
        page.insert_text((56, y), "Sejam a e b inteiros. Diz-se que a divide b quando existe c inteiro com b igual a a vezes c.", fontsize=11, fontname="helv"); y += 60
    doc.save(tmp_path / "teoria.pdf")

    document = run_file(str(tmp_path / "teoria.pdf"))

    assert document.exercises == []
    assert [s.title for s in document.sections] == ["1. Divisibilidade e MDC", "2. Congruencias", "3. Inversos modulares"]


def test_a_large_plain_line_ending_in_a_period_or_with_several_lines_is_not_a_title(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 70), "1. Calcule o valor da expressao dada no enunciado desta questao.", fontsize=15, fontname="helv")
    page.insert_text((56, 120), "2. Resolva a equacao do segundo grau indicada com muito cuidado", fontsize=15, fontname="helv")
    page.insert_text((56, 170), "a) um   b) dois", fontsize=11, fontname="helv")
    doc.save(tmp_path / "grande.pdf")

    document = run_file(str(tmp_path / "grande.pdf"))

    assert [e.identifier for e in document.exercises] == ["1", "2"]
