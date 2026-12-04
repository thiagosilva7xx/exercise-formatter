"""O tipo da lista pelo título inteiro ("Gabarito comentado") e a "Resolução:" colada ao exercício.

O tipo vinha da última palavra do título, e "comentado" não contava: as soluções saíam como enunciados. A "Resolução:" colada logo
depois de cada exercício ficava dentro dele. Os PDFs são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.parsing.docx_parser import _title_mode  # noqa: E402
from exercise_formatter.domain.models import ExerciseKind  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

BODY = "Calcule o valor da expressao numero {} no plano cartesiano."


def _pdf(tmp_path, name, lines):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 80
    for text, bold, size in lines:
        page.insert_text((56, y), text, fontsize=size, fontname="hebo" if bold else "helv")
        y += 24
    path = tmp_path / name
    doc.save(path)
    return str(path)


@pytest.mark.parametrize(
    "title,kind",
    [
        ("Gabarito comentado", ExerciseKind.SOLUTION), ("Respostas", ExerciseKind.SOLUTION), ("Resolução dos exercícios", ExerciseKind.SOLUTION),
        ("Questões comentadas", ExerciseKind.SOLUTION), ("Soluções", ExerciseKind.SOLUTION), ("Exercícios", ExerciseKind.STATEMENT),
        ("Lista de questões", ExerciseKind.STATEMENT), ("Parte 2", None), ("Resposta: C", None),
    ],
)
def test_the_whole_title_decides_the_kind(title, kind):
    assert _title_mode(title) == kind


def test_a_commented_answer_key_makes_solutions_and_not_statements(tmp_path):
    lines = [("Lista de questoes", False, 11)] + [(f"{n}. {BODY.format(n)}", False, 11) for n in (1, 2, 3)]
    lines += [("Gabarito comentado", True, 15)] + [(f"{n}. Alternativa B. Aplicando a relacao, o resultado e {n}.", False, 11) for n in (1, 2, 3)]

    document = run_file(_pdf(tmp_path, "comentado.pdf", lines))

    kinds = [e.kind.value for e in document.exercises]
    assert kinds == ["statement"] * 3 + ["solution"] * 3
    assert not any("identificador duplicado" in i for e in document.exercises for i in e.issues)


def test_a_resolution_glued_after_each_exercise_is_a_solution_with_the_same_number(tmp_path):
    lines = [("Lista de questoes", False, 11)]
    for n in (1, 2, 3):
        lines += [(f"{n}. {BODY.format(n)}", False, 11), ("a) um   b) dois", False, 11), (f"Resolucao: a letra b, porque o resultado e {n}.", False, 11)]

    document = run_file(_pdf(tmp_path, "colada.pdf", lines))

    assert [(e.identifier, e.kind.value) for e in document.exercises] == [
        ("1", "statement"), ("1", "solution"), ("2", "statement"), ("2", "solution"), ("3", "statement"), ("3", "solution")]
    assert not any("Resolucao" in "".join(getattr(b, "text", "") for b in e.statement.blocks) for e in document.exercises if e.kind.value == "statement")


def test_a_per_item_answer_line_does_not_turn_the_rest_into_solutions(tmp_path):
    lines = [("Lista de questoes", False, 11)]
    for n in (1, 2, 3):
        lines += [(f"{n}. {BODY.format(n)}", False, 11), ("Resposta: C", True, 11)]

    document = run_file(_pdf(tmp_path, "resposta.pdf", lines))

    assert [e.kind.value for e in document.exercises] == ["statement"] * 3
