"""PDF como formato de **entrada** na linha de comando (``test_cli_pdf.py``
é a exportação em PDF, a saída). O despacho é o mesmo do TXT e do DOCX: a
extensão decide."""

import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.cli import EXIT_ERROR, EXIT_OK, main
from exercise_formatter.pipeline.messages import discarded_message
from exercise_formatter.pipeline.pipeline import run_file

PDF = Path(__file__).parent.parent / "fixtures" / "pdf"


def test_a_pdf_becomes_json_on_stdout(capsys):
    assert main([str(PDF / "test_basic.pdf")]) == EXIT_OK

    payload = json.loads(capsys.readouterr().out)
    assert payload["source_format"] == "pdf"
    assert [e["identifier"] for e in payload["exercises"]] == ["1", "2"]
    assert payload["discarded_page_elements"] == []


@pytest.mark.parametrize("name", ["prova.PDF", "prova.pdf.pdf"])
def test_only_the_last_extension_counts_and_case_does_not_matter(tmp_path, capsys, name):

    source = tmp_path / name
    shutil.copyfile(PDF / "test_basic.pdf", source)

    assert main([str(source)]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["exercise_count"] == 2


def test_the_discard_warning_goes_to_stderr_and_the_record_to_the_json(tmp_path, capsys):
    source = PDF / "test_repeated_elements.pdf"
    destination = tmp_path / "saida.json"

    assert main([str(source), "-o", str(destination)]) == EXIT_OK

    err = capsys.readouterr().err
    assert f"aviso: {discarded_message(run_file(source).discarded)}\n" in err
    payload = json.loads(destination.read_text(encoding="utf-8"))
    assert {e["kind"] for e in payload["discarded_page_elements"]} == {
        "header_footer",
        "page_number",
        "decorative_image",
    }


@pytest.mark.parametrize(
    "fixture,expected",
    [
        ("test_scanned.pdf", "OCR"),
        ("test_encrypted.pdf", "protegido por senha"),
    ],
)
def test_rejected_pdfs_are_a_friendly_error(capsys, fixture, expected):
    assert main([str(PDF / fixture)]) == EXIT_ERROR

    err = capsys.readouterr().err
    assert err.startswith("erro: ") and expected in err
    assert "Traceback" not in err


def test_a_pdf_can_be_exported_to_word(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "saida.docx"

    assert main([str(PDF / "test_masked_image.pdf"), "--output-docx", str(destination)]) == EXIT_OK
    assert destination.stat().st_size > 0
