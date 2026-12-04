"""Alternativas em grade (quatro por linha, com quebra interna) e a alternativa "f)".

No PDF de Geometria Analítica, as alternativas "a) por A(1, 2) e B(3, 6)  b) ...  c) ...  d) ..." ficam lado a lado, cada
uma quebrando em duas linhas, e "e)  f)" na linha de baixo: a fileira inteira virava uma fórmula em destaque (imagem), os
rótulos se perdiam, e o "f)" nem era reconhecido como alternativa. Os PDFs daqui são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

CELLS = [
    ("a)", 65, 638, ["por A(1, 2) e B(3, 6)"]),
    ("b)", 184, 638, ["por A(-1, 4) e", "B(2, -2)"]),
    ("c)", 303, 638, ["por A(0, 3) e B(5, 3)"]),
    ("d)", 422, 638, ["por A(2, -1) e", "B(2, 5)"]),
    ("e)", 65, 673, ["com t = 135 graus"]),
    ("f)", 184, 673, ["com t = 60 graus"]),
]


def _pdf(tmp_path) -> str:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((65, 620), "26. Determine o coeficiente angular da reta:", fontsize=11, fontname="helv")
    for label, x, y, lines in CELLS:
        page.insert_text((x, y), "\n".join([f"{label} {lines[0]}", *lines[1:]]), fontsize=11, fontname="helv")
    page.insert_text((65, 720), "27. Escreva a equacao reduzida da reta:", fontsize=11, fontname="helv")
    path = tmp_path / "grade.pdf"
    doc.save(path)
    return str(path)


def test_alternatives_in_a_grid_come_out_one_per_item_in_order_a_to_f(tmp_path):
    document = run_file(_pdf(tmp_path))

    exercise = next(e for e in document.exercises if e.identifier == "26")
    texts = ["".join(getattr(b, "text", "") for b in a.blocks).strip() for a in exercise.alternatives]
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D", "E", "F"]
    assert texts == [
        "por A(1, 2) e B(3, 6)", "por A(-1, 4) e B(2, -2)", "por A(0, 3) e B(5, 3)", "por A(2, -1) e B(2, 5)",
        "com t = 135 graus", "com t = 60 graus",
    ]
    assert [e.identifier for e in document.exercises] == ["26", "27"]
