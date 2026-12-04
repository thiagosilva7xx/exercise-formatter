"""Marcadores "Q1." e "(1)": reconhecidos como exercício só em sequência crescente, com texto na linha e sem maioria de marcadores comuns.

O corpus de medição tem oito estilos de numeração; "Q1." e "(1)" não eram reconhecidos (10 templates com F1 0). Num PDF ou DOCX real,
porém, "(1)" no começo de uma linha também é o número de uma equação, e uma sublista "(1) (2) (3)" é parte de um enunciado.
"""

from __future__ import annotations

import pytest

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises

BODY = "Calcule o valor da expressao numero {} no plano cartesiano."


def _ids(text: str) -> list[str]:
    return [e.identifier for e in parse_exercises(text, segment_exercises(text))]


@pytest.mark.parametrize(
    "marker",
    ["{n}.", "{n})", "{n:02d}.", "Questão {n} –", "QUESTÃO {n:02d} —", "Q{n}.", "({n})", "{n:02d} -"],
)
def test_each_of_the_eight_numbering_styles_is_recognized(marker):
    text = "".join(f"{marker.format(n=n)} {BODY.format(n)}\na) um\nb) dois\n" for n in (1, 2, 3, 4))

    assert _ids(text) == ["1", "2", "3", "4"] or _ids(text) == ["01", "02", "03", "04"]


def test_numbering_by_section_that_restarts_at_one_is_a_sequence():
    text = "".join(f"({n}) {BODY.format(n)}\n" for n in (1, 2, 3, 1, 2, 3))
    assert _ids(text) == ["1", "2", "3", "1", "2", "3"]


def test_an_equation_number_alone_on_its_line_is_not_a_marker():
    text = "".join(f"{n}. {BODY.format(n)}\nx + y = z\n({n})\n" for n in (1, 2, 3, 4))
    assert _ids(text) == ["1", "2", "3", "4"]


def test_a_sublist_inside_common_markers_is_not_a_set_of_exercises():
    text = "".join(f"{n}. Resolva os itens:\n(1) primeiro item\n(2) segundo item\n(3) terceiro item\n" for n in (1, 2, 3, 4))
    assert _ids(text) == ["1", "2", "3", "4"]


def test_q_in_a_formula_is_not_a_marker():
    text = "Considere a carga:\nQ1 = 3x\nQ2 = 4x\nQ3 = 5x\n"
    assert _ids(text) == []


def test_a_single_weak_marker_is_not_an_exercise():
    assert _ids("Introducao.\n(1) um item solto no texto\nFim.\n") == []


def test_an_n_paren_alone_on_its_line_is_the_end_of_a_fraction_and_not_an_exercise():
    text = "1) Calcule a razao:\n2\n3)\ne depois some.\n2) Outro exercicio qualquer.\n"
    assert _ids(text) == ["1", "2"]


def test_the_round_trip_of_a_pdf_with_fraction_ends_keeps_the_count(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 80
    for number in (1, 2, 3):
        page.insert_text((56, y), f"{number}. {BODY.format(number)}", fontsize=11, fontname="helv")
        page.insert_text((56, y + 20), "A razao vale (1/2 + 1/3", fontsize=11, fontname="helv")
        page.insert_text((56, y + 40), "7)", fontsize=11, fontname="helv")
        y += 80
    doc.save(tmp_path / "fracao.pdf")
    first = run_file(str(tmp_path / "fracao.pdf"))
    write_docx(first, tmp_path / "saida.docx")

    assert len(run_file(str(tmp_path / "saida.docx")).exercises) == len(first.exercises) == 3


@pytest.mark.parametrize("sign", ["≤", "≥", "-", "−", "–", "+", "="])
def test_a_number_after_a_line_ending_in_an_operator_is_not_an_exercise(sign):
    text = f"1. Calcule o valor da expressao no intervalo 0 {sign}\n11.\nc) Expresse a medida final\n2. Outro enunciado qualquer\n"

    assert _ids(text) == ["1", "2"]


def test_a_line_not_ending_in_an_operator_does_not_block_the_next_marker():
    text = "1. Resolva a equacao\n2. Outra equacao\n3. Mais uma equacao\n"

    assert _ids(text) == ["1", "2", "3"]


@pytest.mark.parametrize("label", ["Questão 2", "QUESTÃO 2\tIFRN", "Exercício 2"])
def test_a_labelled_question_after_a_line_ending_in_an_operator_is_still_an_exercise(label):
    text = f"Questão 1\nLeia o texto.\nFonte: http://www.exemplo.gov.br/noticias/\n\n{label}\nQuanto é 2 + 2?\nQuestão 3\nE 3 + 3?\n".replace(
        "Questão 1", "Exercício 1" if label.startswith("Exerc") else "Questão 1"
    ).replace("Questão 3", "Exercício 3" if label.startswith("Exerc") else "Questão 3")

    assert _ids(text) == ["1", "2", "3"]
