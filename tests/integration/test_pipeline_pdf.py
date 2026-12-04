"""``run_pdf`` e o despacho por extensão: o que a extração produz chega
inteiro ao ``ExerciseDocument`` — imagens, elementos retirados, formato."""

from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor
from exercise_formatter.pipeline.pipeline import run_file, run_pdf

PDF = Path(__file__).parent.parent / "fixtures" / "pdf"


def test_run_file_routes_pdf_to_run_pdf(monkeypatch):
    import exercise_formatter.pipeline.pipeline as pipeline

    calls = []
    monkeypatch.setattr(pipeline, "run_pdf", lambda path: calls.append(path) or "pdf")
    assert run_file("prova.PDF") == "pdf"
    assert calls == ["prova.PDF"]


def test_run_pdf_carries_images_and_discarded_elements():
    path = PDF / "test_repeated_elements.pdf"
    document = run_pdf(path)
    extracted = PdfExtractor(path).extract()

    assert document.source_format == "pdf"
    assert document.source_path == str(path)
    assert document.images == extracted.images and document.images
    assert document.discarded == extracted.discarded and document.discarded
    assert [e.identifier for e in document.exercises] == ["1", "2", "3", "4"]


def test_run_pdf_keeps_the_preamble():
    document = run_pdf(PDF / "test_answer_key.pdf")

    assert document.preamble is not None
    assert document.preamble.blocks[0].text == "Lista de Geografia - 1o bimestre"
