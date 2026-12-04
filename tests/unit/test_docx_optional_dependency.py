"""``python-docx`` é uma dependência opcional (extra ``docx``).

Estes testes rodam mesmo sem a biblioteca instalada: o núcleo (TXT) não
pode exigi-la, e quem tenta usar DOCX sem ela precisa de um erro claro.
As checagens de import rodam em subprocesso para começar de um
interpretador limpo, sem ``docx`` já carregado.
"""

import subprocess
import sys
from pathlib import Path

import pytest

import exercise_formatter.extraction.docx as docx_extractor_module
import exercise_formatter.output.docx_writer as docx_writer_module
from exercise_formatter.extraction.docx import DocxExtractor
from exercise_formatter.output.docx_writer import write_docx
from exercise_formatter.pipeline.pipeline import run_docx

ROOT = Path(__file__).parent.parent.parent

SIMULATE_MISSING_DOCX = "import sys\nsys.modules['docx'] = None\n"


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




def test_extractor_raises_a_clear_import_error_without_python_docx(monkeypatch):
    monkeypatch.setattr(docx_extractor_module, "docx", None)

    with pytest.raises(ImportError) as error:
        DocxExtractor("qualquer.docx")

    message = str(error.value)
    assert "python-docx" in message
    assert "pip install" in message
    assert 'exercise-formatter[docx]' in message
    assert error.value.name == "docx"


def test_writer_raises_a_clear_import_error_without_python_docx(monkeypatch, tmp_path):

    from exercise_formatter.domain.models import ExerciseDocument

    monkeypatch.setattr(docx_writer_module, "docx", None)
    document = ExerciseDocument(source_path="x.txt", source_format="txt", exercises=[])

    with pytest.raises(ImportError) as error:
        write_docx(document, tmp_path / "saida.docx")

    message = str(error.value)
    assert "python-docx" in message
    assert "pip install" in message
    assert "exercise-formatter[docx]" in message
    assert error.value.name == "docx"
    assert not (tmp_path / "saida.docx").exists()


def test_writer_module_is_importable_without_python_docx():
    result = _run_python(
        SIMULATE_MISSING_DOCX
        + "import exercise_formatter.output.docx_writer as m\n"
        "assert m.docx is None\n"
        "assert m.ExamLayout().columns == 1\n"
        "assert m.alternative_label(0) == 'a)'\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_docx_pipeline_raises_the_same_clear_error_without_python_docx(monkeypatch):
    monkeypatch.setattr(docx_extractor_module, "docx", None)

    with pytest.raises(ImportError, match=r"pip install .*exercise-formatter\[docx\]"):
        run_docx("qualquer.docx")


def test_import_error_keeps_the_original_cause_when_there_is_one():
    result = _run_python(
        SIMULATE_MISSING_DOCX
        + "from exercise_formatter.extraction.docx import DocxExtractor\n"
        "try:\n"
        "    DocxExtractor('x.docx')\n"
        "except ImportError as e:\n"
        "    assert isinstance(e.__cause__, ImportError), repr(e.__cause__)\n"
        "    assert 'python-docx' in str(e)\n"
        "    print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_extraction_module_is_importable_without_python_docx():

    result = _run_python(
        SIMULATE_MISSING_DOCX
        + "import exercise_formatter.extraction.docx as m\n"
        "assert m.docx is None\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout




def test_txt_pipeline_still_works_without_python_docx():
    result = _run_python(
        SIMULATE_MISSING_DOCX
        + "from exercise_formatter.pipeline.pipeline import run\n"
        "doc = run('tests/fixtures/txt/numbered_dot.txt')\n"
        "assert len(doc.exercises) == 2, doc.exercises\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_cli_still_works_without_python_docx():
    result = _run_python(
        SIMULATE_MISSING_DOCX
        + "from exercise_formatter.cli import main\n"
        "code = main(['tests/fixtures/txt/numbered_dot.txt'])\n"
        "assert code == 0, code\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout




def test_docx_extractor_does_not_import_the_parsing_layer():

    result = _run_python(
        "import sys\n"
        "import exercise_formatter.extraction.docx\n"
        "carregados = [m for m in sys.modules if 'parsing' in m or 'pipeline' in m]\n"
        "assert not carregados, carregados\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_parsing_layer_does_not_import_the_extraction_layer():

    result = _run_python(
        "import sys\n"
        "import exercise_formatter.parsing.docx_parser\n"
        "carregados = [m for m in sys.modules if 'extraction' in m]\n"
        "assert not carregados, carregados\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_output_layer_does_not_import_extraction_parsing_or_pipeline():

    result = _run_python(
        "import sys\n"
        "import exercise_formatter.output.docx_writer\n"
        "proibidos = [m for m in sys.modules if 'extraction' in m or 'parsing' in m"
        " or 'pipeline' in m]\n"
        "assert not proibidos, proibidos\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_extraction_module_does_not_shadow_the_docx_library():

    pytest.importorskip("docx")

    result = _run_python(
        "from exercise_formatter.extraction import docx as modulo\n"
        "import docx as biblioteca\n"
        "assert modulo is not biblioteca\n"
        "assert modulo.docx is biblioteca\n"
        "assert hasattr(biblioteca, 'Document')\n"
        "assert hasattr(modulo, 'DocxExtractor')\n"
        "print('ok')\n"
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout
