"""Rótulo de alternativa sozinho na linha: numa tabela de alternativas, a célula tem o "a)" num parágrafo e o
conteúdo (uma imagem, uma tabela) no seguinte. Valem como alternativas só quando formam a sequência A, B, C... completa
(3 ou mais, a partir de A); um "B)" solto no meio do texto continua sendo texto."""

from __future__ import annotations

import pytest

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text):
    return parse_exercises(text, segment_exercises(text))


def test_labels_alone_on_their_lines_in_sequence_are_alternatives():
    text = "1. Assinale a tabela correta.\na)\nP V\nb)\nD B\nc)\n55 39\nd)\n51 40\ne)\n50 37\n"

    [exercise] = _parse(text)

    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D", "E"]
    assert [a.blocks[0].text for a in exercise.alternatives] == ["P V", "D B", "55 39", "51 40", "50 37"]
    assert exercise.statement.blocks[0].text == "Assinale a tabela correta."
    assert exercise.confidence.value == "high"


def test_lone_and_ordinary_labels_together_complete_the_sequence():
    text = "1. Qual é o valor?\na)\n10\nb) 20\nc)\n30\nd) 40\n"

    [exercise] = _parse(text)

    assert [(a.label, a.blocks[0].text) for a in exercise.alternatives] == [("A", "10"), ("B", "20"), ("C", "30"), ("D", "40")]


@pytest.mark.parametrize("text", [
    "1. O valor, em cm, vale a A)\nB)\nC)\nD)\nE)\n",
    "1. Considere os pontos\nA)\ne\nC)\ndo plano. Qual é a distância?\n",
    "1. Marque a opção\na)\nb)\n",
])
def test_lone_labels_that_do_not_form_the_whole_sequence_stay_as_text(text):
    [exercise] = _parse(text)

    assert exercise.alternatives == []


def test_ordinary_alternatives_are_read_as_before():
    text = "1. Quanto é 2 + 2?\na) 3\nb) 4\nc) 5\n(B)\n"

    [exercise] = _parse(text)

    assert [(a.label, a.blocks[0].text) for a in exercise.alternatives] == [("A", "3"), ("B", "4"), ("C", "5\n(B)")]


def test_a_table_of_alternatives_in_a_docx_keeps_its_images_inside_each_alternative(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.pipeline.pipeline import run_file

    document = docx.Document()
    document.add_paragraph("1. Assinale a alternativa que representa o número.")
    table = document.add_table(rows=1, cols=5)
    for letter, cell in zip("abcde", table.rows[0].cells):
        cell.text = f"{letter})"
        cell.add_paragraph(f"figura {letter}")
    document.add_paragraph("2. Quanto é 2 + 2?")
    path = tmp_path / "tabela.docx"
    document.save(path)

    result = run_file(path)

    assert [len(e.alternatives) for e in result.exercises] == [5, 0]
    assert [a.blocks[0].text for a in result.exercises[0].alternatives] == [f"figura {x}" for x in "abcde"]
