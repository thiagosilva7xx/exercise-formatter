"""O "◦" (U+25E6) do LaTeX colado a um número vira "°" na saída em Word; o JSON guarda o original."""

from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.output.docx_writer import ExamItem, _degree_sign, write_exam  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

BULLET = "◦"


def test_the_bullet_glued_to_a_digit_becomes_the_degree_sign():
    assert _degree_sign(f"com 135{BULLET} e 60{BULLET}.") == "com 135° e 60°."
    assert _degree_sign(f"um {BULLET} solto e a{BULLET}b") == f"um {BULLET} solto e a{BULLET}b"
    assert _degree_sign(BULLET, previous="7") == "°"


def test_the_word_output_shows_the_degree_sign_and_the_json_keeps_the_original(tmp_path):
    source = tmp_path / "prova.txt"
    source.write_text(f"1. O angulo mede 135{BULLET} e o outro, 60{BULLET}; um ponto {BULLET} solto.\na) um\nb) dois\n", encoding="utf-8")
    document = run_file(str(source))
    target = tmp_path / "saida.docx"

    write_exam([ExamItem(document, e) for e in document.exercises], target)

    text = "\n".join(p.text for p in docx.Document(str(target)).paragraphs)
    assert "135°" in text and "60°" in text and f"ponto {BULLET} solto" in text
    assert f"135{BULLET}" in str(document_to_dict(document))
