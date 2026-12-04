"""Ida e volta pelo Word: reler o ``.docx`` que o programa gera reproduz as contagens da primeira leitura.

O leitor de DOCX não tinha título de seção nem gabarito (só o de PDF tem): o Word de saída guardava "Gabarito" e os títulos como
parágrafos comuns, e as soluções e os títulos numerados voltavam como exercícios. Agora a saída escreve o título de seção com um
estilo próprio (``SECTION_TITLE_STYLE``), que o leitor reconhece. Os PDFs vêm de ``test_numbered_section_titles``.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")
docx = pytest.importorskip("docx")

from test_numbered_section_titles import _answer_key_pdf, _sections_pdf  # noqa: E402

from exercise_formatter.domain.models import SECTION_TITLE_STYLE  # noqa: E402
from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _counts(document):
    kinds = [e.kind.value for e in document.exercises]
    return len(kinds) - kinds.count("solution"), kinds.count("solution"), len(document.sections)


def _round_trip(pdf, tmp_path):
    first = run_file(str(pdf))
    target = tmp_path / "saida.docx"
    write_docx(first, target)
    return first, run_file(str(target)), target


def test_numbered_sections_survive_the_round_trip(tmp_path):
    first, again, _target = _round_trip(_sections_pdf(tmp_path), tmp_path)
    assert _counts(first) == (4, 0, 4) == _counts(again)


def test_the_answer_key_survives_the_round_trip(tmp_path):
    first, again, _target = _round_trip(_answer_key_pdf(tmp_path), tmp_path)
    assert _counts(first) == (6, 6, 3)
    assert _counts(again) == _counts(first)


def test_the_section_title_is_written_with_its_own_style(tmp_path):
    _first, _again, target = _round_trip(_sections_pdf(tmp_path), tmp_path)
    styled = [p.text for p in docx.Document(str(target)).paragraphs if p.style.name == SECTION_TITLE_STYLE]
    assert "1. Primeira secao numerada" in "".join(styled) or any(t.startswith("1. ") for t in styled)


def test_a_title_in_another_style_of_a_foreign_docx_is_not_a_section(tmp_path):
    document = docx.Document()
    document.add_heading("Gabarito", level=1)
    document.add_paragraph("1. Calcule o valor da expressao dada.")
    document.add_paragraph("a) um")
    path = tmp_path / "estranho.docx"
    document.save(str(path))

    result = run_file(str(path))

    assert _counts(result) == (1, 0, 0)
