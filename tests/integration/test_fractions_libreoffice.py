"""Teste de fumaça: a fração nativa do Word (OMML ``m:f``) sai do LibreOffice de verdade como fração
empilhada no PDF. Só roda onde há um ``soffice`` utilizável (PATH, instalação padrão, ou a cópia reduzida
do projeto em ``build/libreoffice``); sem ele é pulado, e a lógica fica coberta por ``test_pdf_fractions.py``."""

from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("docx")

from exercise_formatter.output.docx_writer import ExamItem, ExamLayout  # noqa: E402
from exercise_formatter.output.pdf_writer import find_soffice, write_exam_pdf  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
PROJECT_COPY = ROOT / "build" / "libreoffice" / "program" / "soffice.exe"
SOFFICE = find_soffice(frozen=False) or (PROJECT_COPY if PROJECT_COPY.is_file() else None)
pytestmark = pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não encontrado")


def test_the_native_fraction_renders_stacked_in_the_pdf(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tests" / "unit"))
    from test_pdf_fractions import _pdf

    document = run_file(_pdf(tmp_path))
    output = tmp_path / "saida.pdf"
    write_exam_pdf([ExamItem(source=document, exercise=e) for e in document.exercises], output, ExamLayout(), soffice=SOFFICE)

    page = pymupdf.open(output)[0]
    words = {(w[4], round(w[0]), round(w[1])) for w in page.get_text("words")}
    text = page.get_text()
    assert "/" not in text
    four = [w for w in page.get_text("words") if w[4] == "4"]
    ten = [w for w in page.get_text("words") if w[4] == "10"]
    assert four and ten and words
    assert any(abs((f[0] + f[2]) / 2 - (t[0] + t[2]) / 2) < 6 and t[1] > f[1] for f in four for t in ten)
