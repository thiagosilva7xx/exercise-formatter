"""Testes de ``extraction/pdf.py``.

Os fixtures são gerados por ``tests/fixtures/generate_pdf_fixture.py``; um
teste confere que os arquivos versionados continuam iguais ao que o
gerador produz (comparando a estrutura **extraída**, como em
``test_docx_extractor.py`` — PyMuPDF grava metadados como a data de
criação, que byte a byte mudariam a cada geração).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import ImageRun
from exercise_formatter.domain.models import Confidence
from exercise_formatter.extraction.pdf import (
    EncryptedPdfError,
    PdfExtractor,
    PdfReadError,
    ScannedPdfError,
)
from exercise_formatter.parsing.docx_parser import parse_docx_document

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "pdf"
BASIC_FIXTURE = FIXTURES_DIR / "test_basic.pdf"
TWO_COLUMNS_FIXTURE = FIXTURES_DIR / "test_two_columns.pdf"
SCANNED_FIXTURE = FIXTURES_DIR / "test_scanned.pdf"
IMAGE_AND_MATH_FIXTURE = FIXTURES_DIR / "test_image_and_math.pdf"
ENCRYPTED_FIXTURE = FIXTURES_DIR / "test_encrypted.pdf"
GENERATOR = Path(__file__).parent.parent / "fixtures" / "generate_pdf_fixture.py"


def _generator():
    sys.path.insert(0, str(GENERATOR.parent))
    import generate_pdf_fixture

    return generate_pdf_fixture


def _paragraph_texts(document) -> list[str]:
    return ["".join(run.text for run in paragraph.runs) for paragraph in document.paragraphs]


def test_basic_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_basic_document().save(regenerated)

    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(BASIC_FIXTURE).extract().paragraphs


def test_two_columns_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_two_columns_document().save(regenerated)

    assert (
        PdfExtractor(regenerated).extract().paragraphs
        == PdfExtractor(TWO_COLUMNS_FIXTURE).extract().paragraphs
    )




def test_alternatives_glued_in_one_native_block_are_not_lost():

    document = PdfExtractor(BASIC_FIXTURE).extract()
    texts = _paragraph_texts(document)

    assert texts[:4] == [
        "1. Qual e a capital do Brasil",
        "a) Rio de Janeiro",
        "b) Brasilia",
        "c) Sao Paulo",
    ]


def test_wrapped_statement_without_terminal_punctuation_is_joined():
    document = PdfExtractor(BASIC_FIXTURE).extract()
    texts = _paragraph_texts(document)

    assert "2. Qual e o rio que corta a cidade de Manaus, no estado do Amazonas?" in texts


def test_bold_and_italic_are_inferred_from_the_font_name():
    document = PdfExtractor(BASIC_FIXTURE).extract()

    bold_runs = [
        run for paragraph in document.paragraphs for run in paragraph.runs if run.is_bold
    ]
    italic_runs = [
        run for paragraph in document.paragraphs for run in paragraph.runs if run.is_italic
    ]

    assert [run.text for run in bold_runs] == ["Amazonas"]
    assert [run.text for run in italic_runs] == ["Negro"]
    assert not any(run.is_italic for run in bold_runs)


def test_no_exercise_or_alternative_marker_is_lost_end_to_end():

    document = PdfExtractor(BASIC_FIXTURE).extract()
    exercises, preamble = parse_docx_document(document)

    assert preamble is None
    assert [exercise.identifier for exercise in exercises] == ["1", "2"]
    assert [alt.label for alt in exercises[0].alternatives] == ["A", "B", "C"]
    assert [alt.label for alt in exercises[1].alternatives] == ["A", "B"]


def test_two_columns_are_read_in_logical_order_not_raster_order():

    document = PdfExtractor(TWO_COLUMNS_FIXTURE).extract()
    exercises, _ = parse_docx_document(document)

    assert [exercise.identifier for exercise in exercises] == ["1", "2", "3", "4"]




def test_scanned_pdf_is_rejected_before_parsing():
    with pytest.raises(ScannedPdfError, match="OCR"):
        PdfExtractor(SCANNED_FIXTURE).extract()


def test_scanned_fixture_matches_the_generator(tmp_path):

    regenerated = tmp_path / "regerado.pdf"
    _generator().build_scanned_document().save(regenerated)

    for path in (regenerated, SCANNED_FIXTURE):
        with pytest.raises(ScannedPdfError):
            PdfExtractor(path).extract()




def test_encrypted_pdf_is_rejected_with_its_own_message_before_the_scanned_check():

    with pytest.raises(EncryptedPdfError, match="protegido por senha") as error:
        PdfExtractor(ENCRYPTED_FIXTURE).extract()

    assert "OCR" not in str(error.value)
    assert "escaneado" not in str(error.value)


def test_encrypted_fixture_matches_the_generator(tmp_path):
    generator = _generator()
    regenerated = tmp_path / "regerado.pdf"
    generator.save_encrypted(generator.build_encrypted_document(), regenerated)

    for path in (regenerated, ENCRYPTED_FIXTURE):
        with pytest.raises(EncryptedPdfError):
            PdfExtractor(path).extract()




def test_image_and_math_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_image_and_math_document().save(regenerated)

    for path in (regenerated, IMAGE_AND_MATH_FIXTURE):
        document = PdfExtractor(path).extract()
        assert len(document.images) == 1
        assert list(document.images.values())[0].content_type == "image/png"


def test_an_image_becomes_a_real_image_run_with_bytes_and_dimensions():
    document = PdfExtractor(IMAGE_AND_MATH_FIXTURE).extract()

    image_runs = [
        run for paragraph in document.paragraphs for run in paragraph.runs if isinstance(run, ImageRun)
    ]
    assert len(image_runs) == 2

    key = image_runs[0].image
    assert key == image_runs[1].image
    assert document.images[key].data
    assert image_runs[0].width_emu > 0
    assert image_runs[0].height_emu > 0


def test_image_is_flagged_on_the_exercise_with_medium_confidence():
    document = PdfExtractor(IMAGE_AND_MATH_FIXTURE).extract()
    exercises, _ = parse_docx_document(document)

    exercise = exercises[0]
    assert exercise.confidence == Confidence.MEDIUM
    assert any("imagens" in issue or "imagem" in issue for issue in exercise.issues)




def test_math_font_span_is_kept_as_text_not_discarded():

    document = PdfExtractor(IMAGE_AND_MATH_FIXTURE).extract()
    exercises, _ = parse_docx_document(document)

    exercise = exercises[1]
    statement_text = "".join(b.text for b in exercise.statement.blocks)
    assert "pqr" in statement_text


def test_math_font_span_is_flagged_and_lowers_confidence():

    document = PdfExtractor(IMAGE_AND_MATH_FIXTURE).extract()
    exercises, _ = parse_docx_document(document)

    exercise = exercises[1]
    assert exercise.confidence == Confidence.MEDIUM
    assert any("fonte matemática" in issue for issue in exercise.issues)
    assert any("pqr" in issue for issue in exercise.issues)




def test_corrupt_file_raises_pdf_read_error(tmp_path):
    fake = tmp_path / "nao_e_um_pdf.pdf"
    fake.write_text("isto nao e um PDF valido", encoding="utf-8")

    with pytest.raises(PdfReadError, match="não foi possível ler"):
        PdfExtractor(fake).extract()
