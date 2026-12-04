"""Título em negrito na primeira linha de um bloco ("RESOLUÇÕES" e a nota sob ele) e passos numerados dentro de uma resolução.

Na lista de questões selecionadas (PDF real de validação), "RESOLUÇÕES" e a nota "Resoluções disponíveis apenas..." vêm no mesmo bloco, e
cada resolução tem passos "2. Calcular o tempo": 57 / 27 em vez de 27 / 27. Os PDFs são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _ids(text):
    return [e.identifier for e in parse_exercises(text, segment_exercises(text))]


def test_steps_inside_a_long_sequence_of_another_style_are_not_exercises():
    text = "".join(f"QUESTÃO {n}\nResposta: A\nResolução:\n1. Ler o enunciado\n2. Calcular o tempo\n3. Converter\n" for n in range(1, 8))
    assert _ids(text) == [str(n) for n in range(1, 8)]


def test_a_short_document_with_two_styles_keeps_both():
    assert _ids("1. Primeira\nQUESTÃO 2\nSegunda\n3. Terceira\n") == ["1", "2", "3"]


def test_a_second_long_sequence_of_the_same_kind_is_kept():
    text = "".join(f"{n}. Item {n}\n" for n in range(1, 7)) + "".join(f"QUESTÃO {n}\nTexto\n" for n in range(1, 7))
    assert _ids(text) == [str(n) for n in range(1, 7)] * 2


def test_a_bold_title_in_the_first_line_of_a_block_with_a_note_opens_the_solutions(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for n in range(1, 4):
        page.insert_text((56, y), f"QUESTÃO {n}", fontsize=14, fontname="hebo"); y += 22
        page.insert_text((56, y), "Calcule o valor da expressao dada no enunciado desta questao.", fontsize=12, fontname="helv"); y += 40
    page.insert_text((56, y), "RESOLUÇÕES", fontsize=12, fontname="hebo"); y += 16
    page.insert_text((56, y), "Resolucoes disponiveis apenas para esta lista de exercicios.", fontsize=12, fontname="helv"); y += 40
    for n in range(1, 4):
        page.insert_text((56, y), f"QUESTÃO {n}", fontsize=14, fontname="hebo"); y += 22
        page.insert_text((56, y), "Resposta: D", fontsize=12, fontname="hebo"); y += 40
    doc.save(tmp_path / "resolucoes.pdf")

    document = run_file(str(tmp_path / "resolucoes.pdf"))

    assert [e.kind.value for e in document.exercises] == ["statement"] * 3 + ["solution"] * 3


def test_alternative_values_alone_on_a_line_are_not_exercises_in_a_question_sequence():

    text = "".join(f"QUESTÃO {n:02d}\nUm texto de apoio.\nA\n5.\nB\n6.\nC 6,3.\nD\n7.\nE 7,5.\n" for n in range(1, 7))
    assert _ids(text) == ["01", "02", "03", "04", "05", "06"]


def test_the_end_of_a_wrapped_exam_title_is_not_a_section(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for line in ("INSTITUTO EDUCACIONAL HORIZONTE", "AZUL - AVALIACAO BIMESTRAL DE", "MATEMATICA ENSINO MEDIO (8o Ano"):
        page.insert_text((56, y), line, fontsize=12, fontname="hebo"); y += 16
    y += 8
    page.insert_text((160, y), "EF)", fontsize=12, fontname="hebo"); y += 40
    for n in range(1, 4):
        page.insert_text((56, y), f"{n}. Calcule o valor da expressao numero {n} no plano cartesiano.", fontsize=9, fontname="helv"); y += 30
    doc.save(tmp_path / "titulo.pdf")

    document = run_file(str(tmp_path / "titulo.pdf"))

    assert [s.title for s in document.sections] == []
    assert len(document.exercises) == 3
