"""Numeração capítulo.item ("1.1", "1.2", "2.1"...) e título de capítulo ("1 As quatro operações").

A Matemática Básica, um PDF real de validação, numera cada exercício como capítulo.item, com o rótulo num bloco só dele, e o gabarito
repete os rótulos ("1.1 a) 56 b) 54"). Só vale como marcador uma sequência (o item cresce de um em um; o capítulo novo recomeça no 1).
"""

from __future__ import annotations

import pytest

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _ids(text):
    return [e.identifier for e in parse_exercises(text, segment_exercises(text))]


def test_a_chapter_dot_item_sequence_is_the_numbering_and_common_markers_inside_it_are_not():
    text = "Intro\n1. Exemplo: 8 / 5 = 1\n" + "".join(f"1.{n}\nCalcule o item {n}.\na) 1\nb) 2\n" for n in (1, 2, 3)) \
        + "".join(f"2.{n}\nResolva o item {n}.\n" for n in (1, 2, 3))

    assert _ids(text) == ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3"]


def test_the_sequence_may_restart_at_one_one_like_a_gabarito():
    text = "".join(f"1.{n} Calcule o item {n}.\n" for n in (1, 2)) + "".join(f"2.{n} Resolva {n}.\n" for n in (1, 2)) \
        + "Gabarito\n" + "".join(f"1.{n} a) 5\n" for n in (1, 2)) + "".join(f"2.{n} a) 6\n" for n in (1, 2))
    assert _ids(text) == ["1.1", "1.2", "2.1", "2.2", "1.1", "1.2", "2.1", "2.2"]


def test_decimals_at_the_start_of_a_line_are_not_markers():
    assert _ids("Constantes:\n3.14 e o valor de pi\n2.71 e o numero de Euler\n1.5 kg de farinha\n") == []
    assert _ids("1. Calcule 3.14 vezes 2.\n2. Some 1.5 e 2.5.\n") == ["1", "2"]


def test_a_pdf_with_chapters_and_dotted_exercises_has_sections_exercises_and_solutions(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60

    def line(x, text, size=10.9, bold=False):
        nonlocal y
        page.insert_text((x, y), text, fontsize=size, fontname="hebo" if bold else "helv")

    line(56, "Lista de exercicios de matematica basica", 11); y += 30
    for chapter, title in ((1, "As quatro operacoes"), (2, "Expressoes numericas")):
        y += 30
        line(56, f"{chapter} {title}", 14, True); y += 30
        line(56, "Revisao rapida: some, subtraia, multiplique e divida com calma.", 10.9); y += 24
        for item in (1, 2, 3):
            line(40, f"{chapter}.{item}", 8, True)
            line(70, f"Calcule o valor do item {item}:"); y += 26
    y += 30
    line(56, "3 Gabarito", 12, True); y += 30
    for chapter in (1, 2):
        for item in (1, 2, 3):
            line(40, f"{chapter}.{item} a) 56 b) 54"); y += 16
    path = tmp_path / "capitulos.pdf"
    doc.save(path)

    document = run_file(str(path))

    kinds = [(e.identifier, e.kind.value) for e in document.exercises]
    assert kinds == [(f"{c}.{i}", "statement") for c in (1, 2) for i in (1, 2, 3)] + [(f"{c}.{i}", "solution") for c in (1, 2) for i in (1, 2, 3)]
    assert [s.title for s in document.sections][:2] == ["1 As quatro operacoes", "2 Expressoes numericas"]
