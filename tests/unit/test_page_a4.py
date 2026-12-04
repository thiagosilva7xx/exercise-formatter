"""A página padrão da saída sem modelo é A4 (o padrão do ``python-docx`` é Letter); com modelo, a página é a do modelo."""

from __future__ import annotations

from pathlib import Path

import pytest

docx = pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from docx.oxml.ns import qn  # noqa: E402

from exercise_formatter.output.docx_writer import ExamItem, ExamLayout, write_docx, write_exam  # noqa: E402
from exercise_formatter.pipeline.model import ModelSource  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

TXT = Path(__file__).parent.parent / "fixtures" / "txt" / "prova_completa_dot.txt"

A4_WIDTH_TWIPS, A4_HEIGHT_TWIPS = 11906, 16838
MARGIN_2CM_TWIPS = 1134
LETTER = (12240, 15840)


def _page(path):
    properties = docx.Document(str(path)).element.body.find(qn("w:sectPr"))
    size, margins = properties.find(qn("w:pgSz")), properties.find(qn("w:pgMar"))
    return (
        (int(size.get(qn("w:w"))), int(size.get(qn("w:h")))),
        {side: int(margins.get(qn(f"w:{side}"))) for side in ("top", "bottom", "left", "right")},
    )


@pytest.fixture(scope="module")
def exam():
    return run_file(TXT)


@pytest.mark.parametrize("columns", [1, 2])
def test_without_a_model_the_page_is_a4_with_2cm_margins(tmp_path, exam, columns):
    path = tmp_path / "saida.docx"
    write_docx(exam, path, ExamLayout(columns=columns))

    size, margins = _page(path)
    assert size == (A4_WIDTH_TWIPS, A4_HEIGHT_TWIPS)
    assert set(margins.values()) == {MARGIN_2CM_TWIPS}
    cols = docx.Document(str(path)).element.body.find(qn("w:sectPr")).find(qn("w:cols"))
    assert cols.get(qn("w:num")) == str(columns)


def test_with_a_model_the_page_stays_the_models(tmp_path, exam):
    model = docx.Document()
    model.add_paragraph("PROVA")
    model.add_paragraph("Questão 01")
    model.add_paragraph("")
    model_path = tmp_path / "modelo.docx"
    model.save(str(model_path))
    out = tmp_path / "saida.docx"

    write_exam([ExamItem(exam, e) for e in exam.exercises], out, model=ModelSource(model_path))

    size, margins = _page(out)
    assert size == LETTER
    assert set(margins.values()) != {MARGIN_2CM_TWIPS}
