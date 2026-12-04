"""Elementos repetidos de página retirados do texto e registrados — de ponta
a ponta, com o fixture ``test_repeated_elements.pdf``; e como o registro
aparece no JSON e na CLI."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

import exercise_formatter.cli as cli
from exercise_formatter.domain.models import (
    DiscardedElement,
    DiscardedKind,
    ExerciseDocument,
    ImageBlock,
)
from exercise_formatter.extraction.pdf import PdfExtractor
from exercise_formatter.parsing.docx_parser import parse_docx_document
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.messages import discarded_message

FIXTURE = Path(__file__).parent.parent / "fixtures" / "pdf" / "test_repeated_elements.pdf"
GENERATOR = Path(__file__).parent.parent / "fixtures" / "generate_pdf_fixture.py"


def _generator():
    sys.path.insert(0, str(GENERATOR.parent))
    import generate_pdf_fixture

    return generate_pdf_fixture


def _all_text(exercise) -> str:
    blocks = [*exercise.statement.blocks, *(b for a in exercise.alternatives for b in a.blocks)]
    return "".join(getattr(b, "text", "") for b in blocks)


@pytest.fixture(scope="module")
def extracted():
    document = PdfExtractor(FIXTURE).extract()
    exercises, preamble = parse_docx_document(document)
    return document, exercises, preamble


def test_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_repeated_elements_document().save(regenerated)

    assert PdfExtractor(regenerated).extract().discarded == PdfExtractor(FIXTURE).extract().discarded


def test_header_footer_page_numbers_and_decorative_image_are_recorded(extracted):
    document, _, _ = extracted

    assert [(e.kind, e.normalized, e.example, e.pages) for e in document.discarded if e.normalized] == [
        (DiscardedKind.HEADER_FOOTER, "Lista de Fisica - Ondas", "Lista de Fisica - Ondas", (1, 2, 3, 4)),
        (DiscardedKind.HEADER_FOOTER, "Prof. Fulano de Tal", "Prof. Fulano de Tal", (1, 2, 3, 4)),
        (DiscardedKind.PAGE_NUMBER, "#", "1", (1, 2, 3, 4)),
        (DiscardedKind.HEADER_FOOTER, "Pagina # de #", "Pagina 1 de 4", (1, 2, 3, 4)),
    ]
    [image] = [e for e in document.discarded if e.kind is DiscardedKind.DECORATIVE_IMAGE]
    assert image.pages == (1, 2, 3, 4)
    assert image.image in document.images


def test_no_exercise_carries_header_or_footer_text(extracted):
    _, exercises, _ = extracted

    for exercise in exercises:
        text = _all_text(exercise)
        assert "Lista de Fisica" not in text
        assert "Fulano" not in text


def test_the_repeated_question_marker_in_the_band_is_kept(extracted):
    _, exercises, preamble = extracted

    assert [e.identifier for e in exercises] == ["1", "2", "3", "4"]
    assert preamble is None


def test_the_content_image_repeated_in_the_middle_of_the_text_is_kept(extracted):
    document, exercises, _ = extracted

    decorative = {e.image for e in document.discarded if e.image}
    for exercise in exercises:
        images = [b for b in exercise.statement.blocks if isinstance(b, ImageBlock)]
        assert len(images) == 1
        assert images[0].image not in decorative




def _document_with(discarded) -> ExerciseDocument:
    return ExerciseDocument(source_path="p.pdf", source_format="pdf", exercises=[], discarded=discarded)


SAMPLE = [
    DiscardedElement(DiscardedKind.HEADER_FOOTER, (1, 2, 3), normalized="Thiago Silva", example="Thiago Silva"),
    DiscardedElement(DiscardedKind.HEADER_FOOTER, (1, 2), normalized="# / #", example="1 / 52"),
    DiscardedElement(DiscardedKind.DECORATIVE_IMAGE, (1, 2, 3, 4), image="page1_image0.png"),
]


def test_json_carries_kind_count_sample_and_pages():
    payload = document_to_dict(_document_with(SAMPLE))

    assert payload["discarded_page_elements"] == [
        {"kind": "header_footer", "count": 3, "normalized": "Thiago Silva", "example": "Thiago Silva", "pages": [1, 2, 3]},
        {"kind": "header_footer", "count": 2, "normalized": "# / #", "example": "1 / 52", "pages": [1, 2]},
        {"kind": "decorative_image", "count": 4, "image": "page1_image0.png", "pages": [1, 2, 3, 4]},
    ]


def test_json_has_an_empty_list_when_nothing_was_discarded():
    assert document_to_dict(_document_with([]))["discarded_page_elements"] == []


def test_the_message_counts_by_kind_and_shows_an_example():
    assert discarded_message(SAMPLE) == (
        "9 elemento(s) repetido(s) de página retirado(s) do texto (cabeçalho/rodapé: 5, "
        'imagem decorativa: 4), registrado(s) no JSON em '
        '"discarded_page_elements"; ex.: "Thiago Silva"'
    )


def test_no_message_when_nothing_was_discarded():
    assert discarded_message([]) is None


def test_the_cli_prints_the_warning(monkeypatch, tmp_path, capsys):
    source = tmp_path / "prova.txt"
    source.write_text("1. Pergunta?\n", encoding="utf-8")
    monkeypatch.setattr(cli, "run_file", lambda path: _document_with(SAMPLE))

    assert cli.main([str(source), "-o", str(tmp_path / "saida.json")]) == cli.EXIT_OK
    assert f"aviso: {discarded_message(SAMPLE)}\n" in capsys.readouterr().err


def test_the_cli_says_nothing_when_nothing_was_discarded(tmp_path, capsys):
    source = tmp_path / "prova.txt"
    source.write_text("1. Pergunta?\na) x\nb) y\n", encoding="utf-8")

    assert cli.main([str(source), "-o", str(tmp_path / "saida.json")]) == cli.EXIT_OK
    assert "elemento(s) repetido(s)" not in capsys.readouterr().err
