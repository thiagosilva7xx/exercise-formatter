"""``PyMuPDF`` é uma dependência opcional (extra ``pdfin``).

Mesmo padrão de ``test_docx_optional_dependency.py``: estes testes rodam
mesmo sem a biblioteca instalada (o núcleo, TXT, não pode exigi-la), e as
checagens de import rodam em subprocesso para começar de um interpretador
limpo, sem ``pymupdf`` já carregado.
"""

import subprocess
import sys
from pathlib import Path

import pytest

import exercise_formatter.extraction.pdf as pdf_extractor_module
from exercise_formatter.extraction.pdf import PdfExtractor

ROOT = Path(__file__).parent.parent.parent

SIMULATE_MISSING_PYMUPDF = "import sys\nsys.modules['pymupdf'] = None\n"


def _run_python(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""},
        timeout=60,
    )


def test_extractor_raises_a_clear_import_error_without_pymupdf(monkeypatch):
    monkeypatch.setattr(pdf_extractor_module, "pymupdf", None)

    with pytest.raises(ImportError) as error:
        PdfExtractor("qualquer.pdf")

    message = str(error.value)
    assert "PyMuPDF" in message
    assert "pip install" in message
    assert "exercise-formatter[pdfin]" in message
    assert error.value.name == "pymupdf"


def test_extraction_module_is_importable_without_pymupdf():

    result = _run_python(
        SIMULATE_MISSING_PYMUPDF
        + "import exercise_formatter.extraction.pdf as m\n"
        "assert m.pymupdf is None\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_import_error_keeps_the_original_cause_when_there_is_one():
    result = _run_python(
        SIMULATE_MISSING_PYMUPDF
        + "from exercise_formatter.extraction.pdf import PdfExtractor\n"
        "try:\n"
        "    PdfExtractor('x.pdf')\n"
        "except ImportError as e:\n"
        "    assert isinstance(e.__cause__, ImportError), repr(e.__cause__)\n"
        "    assert 'PyMuPDF' in str(e)\n"
        "    print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_messages_module_still_works_without_pymupdf():

    result = _run_python(
        SIMULATE_MISSING_PYMUPDF
        + "from exercise_formatter.pipeline.messages import EXPECTED_ERRORS\n"
        "from exercise_formatter.extraction.pdf import PdfReadError, ScannedPdfError\n"
        "assert PdfReadError in EXPECTED_ERRORS\n"
        "assert ScannedPdfError in EXPECTED_ERRORS\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_txt_pipeline_still_works_without_pymupdf():
    result = _run_python(
        SIMULATE_MISSING_PYMUPDF
        + "from exercise_formatter.pipeline.pipeline import run\n"
        "doc = run('tests/fixtures/txt/numbered_dot.txt')\n"
        "assert len(doc.exercises) == 2, doc.exercises\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_pdf_extraction_does_not_import_the_parsing_layer():
    result = _run_python(
        "import sys\n"
        "import exercise_formatter.extraction.pdf\n"
        "carregados = [m for m in sys.modules if 'parsing' in m or 'pipeline' in m]\n"
        "assert not carregados, carregados\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout
