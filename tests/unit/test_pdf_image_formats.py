"""Formatos de imagem que o Word não aceita, na leitura de PDF.

Num PDF real de validação, 28 JPEG com o marcador da Adobe (26 em tons de
cinza, 2 CMYK) derrubavam a exportação para o Word: o ``python-docx`` só
reconhece JPEG com JFIF ou Exif. Agora a extração converte para PNG (sem
perda) o que o Word não aceita, decodificando pelo objeto do PDF — que diz o
espaço de cor; os bytes soltos não dizem, e os "cinza" daquele PDF eram o
canal preto de um CMYK, lidos invertidos pelos bytes.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, ExerciseDocument, ImageBlock
from exercise_formatter.extraction.pdf import (
    _WORD_IMAGE_SIGNATURES,
    PdfExtractor,
    _ImageCollector,
    _word_accepts,
)
from exercise_formatter.parsing.docx_parser import UNCONVERTED_IMAGE_ISSUE, parse_docx_document
from exercise_formatter.pipeline.pipeline import run_file

FIXTURE = Path(__file__).parent.parent / "fixtures" / "pdf" / "test_jpeg_formats.pdf"
GENERATOR = Path(__file__).parent.parent / "fixtures" / "generate_pdf_fixture.py"


def _generator():
    sys.path.insert(0, str(GENERATOR.parent))
    import generate_pdf_fixture

    return generate_pdf_fixture




def test_the_accepted_signatures_are_exactly_the_ones_python_docx_recognizes():

    image = pytest.importorskip("docx.image")
    assert set(_WORD_IMAGE_SIGNATURES) == {(offset, signature) for _, offset, signature in image.SIGNATURES}


@pytest.mark.parametrize(
    "header,accepted",
    [
        (b"\x89PNG\r\n\x1a\n" + b"\x00" * 24, True),
        (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 21, True),
        (b"\xff\xd8\xff\xe1\x00\x10Exif\x00" + b"\x00" * 21, True),
        (b"\xff\xd8\xff\xee\x00\x0eAdobe" + b"\x00" * 21, False),
        (b"GIF89a" + b"\x00" * 26, True),
        (b"II*\x00" + b"\x00" * 28, True),
        (b"BM" + b"\x00" * 30, True),
        (b"\x00\x00\x00\x0cjP  \r\n\x87\n" + b"\x00" * 20, False),
        (b"qualquer coisa", False),
    ],
)
def test_word_accepts_matches_python_docx(header, accepted):
    image = pytest.importorskip("docx.image.image")
    from docx.image.exceptions import UnrecognizedImageError

    try:
        image._ImageHeaderFactory(io.BytesIO(header))
        python_docx = True
    except UnrecognizedImageError:
        python_docx = False
    except Exception:
        python_docx = True

    assert _word_accepts(header) is accepted is python_docx




def test_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_jpeg_formats_document().save(regenerated)

    assert PdfExtractor(regenerated).extract().images == PdfExtractor(FIXTURE).extract().images


def _extracted():
    document = PdfExtractor(FIXTURE).extract()
    runs = [r for p in document.paragraphs for r in p.runs if isinstance(r, ImageRun)]
    page = pymupdf.open(FIXTURE)[0]
    blocks = [b for b in page.get_text("dict")["blocks"] if b.get("type") == 1]
    return document, runs, page, blocks


def test_adobe_and_cmyk_jpegs_become_png_and_a_jfif_jpeg_keeps_its_bytes():
    document, runs, _, blocks = _extracted()

    assert [document.images[r.image].content_type for r in runs] == ["image/png"] * 3 + ["image/jpeg"]
    assert all(r.image.endswith(".png") for r in runs[:3])
    assert document.images[runs[3].image].data == blocks[3]["image"]
    for run in runs[:3]:
        assert _word_accepts(document.images[run.image].data)


def test_the_converted_colors_are_the_ones_the_pdf_shows():

    document, runs, page, blocks = _extracted()

    for run, block in zip(runs, blocks):
        ours = Image.open(io.BytesIO(document.images[run.image].data)).convert("RGB")
        reference = page.get_pixmap(clip=pymupdf.Rect(block["bbox"]), dpi=72)
        for x_ours, x_ref in ((5, 5), (35, reference.width - 5)):
            expected = reference.pixel(x_ref, reference.height // 2)
            got = ours.getpixel((x_ours, 10))
            assert all(abs(a - b) <= 12 for a, b in zip(got, expected)), (run.image, got, expected)

    raw_left = pymupdf.Pixmap(blocks[2]["image"]).pixel(5, 10)[0]
    converted_left = Image.open(io.BytesIO(document.images[runs[2].image].data)).convert("L").getpixel((5, 10))
    assert raw_left < 100 < converted_left


def test_the_word_export_opens_with_all_the_images(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import ExamItem, write_exam

    document = run_file(FIXTURE)
    target = tmp_path / "prova.docx"
    write_exam([ExamItem(document, exercise) for exercise in document.exercises], target)

    opened = docx.Document(str(target))
    assert len(opened.inline_shapes) == 4




def _undecodable_block():
    return {"image": b"isto nao e uma imagem", "ext": "jpx", "bbox": (72, 100, 152, 140)}


def test_an_image_that_cannot_be_converted_becomes_an_image_without_bytes():
    collector = _ImageCollector()

    first = collector.collect(_undecodable_block(), page_number=0)
    second = collector.collect(_undecodable_block(), page_number=1)

    for run in (first, second):
        assert run.conversion_failed is True
        assert run.image is None and run.content_type is None
        assert run.width_emu > 0 and run.height_emu > 0
    assert collector.images == {}


def test_a_failed_conversion_is_an_issue_and_the_export_still_works(tmp_path):
    pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import MISSING_IMAGE_PLACEHOLDER, ExamItem, write_exam

    failed = _ImageCollector().collect(_undecodable_block(), page_number=0)
    rich = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="1. Observe a figura:")]),
            RawParagraph(runs=[failed]),
            RawParagraph(runs=[RawRun(text="a) Sim")]),
            RawParagraph(runs=[RawRun(text="b) Não")]),
        ],
    )
    [exercise], _ = parse_docx_document(rich)

    assert UNCONVERTED_IMAGE_ISSUE in exercise.issues
    assert exercise.confidence == Confidence.MEDIUM
    assert any(isinstance(b, ImageBlock) and b.image is None for b in exercise.statement.blocks)

    document = ExerciseDocument(source_path="x.pdf", source_format="pdf", exercises=[exercise])
    target = tmp_path / "prova.docx"
    write_exam([ExamItem(document, exercise)], target)

    import docx

    assert MISSING_IMAGE_PLACEHOLDER in "\n".join(p.text for p in docx.Document(str(target)).paragraphs)




def _noise_cmyk_jpeg(width: int, height: int) -> bytes:

    image = Image.frombytes("CMYK", (width, height), os.urandom(width * height * 4))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


def _pdf_with_image(tmp_path, stream: bytes, mask: bytes | None = None) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "1. Observe a foto:", fontname="Helvetica", fontsize=11)
    page.insert_image(pymupdf.Rect(72, 90, 472, 450), stream=stream, mask=mask)
    page.insert_text((72, 480), "a) Sim", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 496), "b) Nao", fontname="Helvetica", fontsize=11)
    path = tmp_path / "foto.pdf"
    doc.save(path)
    return path


def _only_image(path: Path):
    document = PdfExtractor(path).extract()
    [run] = [r for p in document.paragraphs for r in p.runs if isinstance(r, ImageRun)]
    return document.images[run.image], run


def test_a_converted_image_whose_png_passes_2_mib_goes_as_jpeg_quality_95(tmp_path):
    path = _pdf_with_image(tmp_path, _noise_cmyk_jpeg(1000, 900))
    image, run = _only_image(path)

    assert image.content_type == "image/jpeg" and run.image.endswith(".jpeg")
    assert _word_accepts(image.data) and image.data[6:10] == b"JFIF"
    png = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(image.data)).tobytes("png")
    assert len(png) > 2 * 1024 * 1024 > len(image.data)


def test_the_jpeg_keeps_the_colors_the_pdf_shows(tmp_path):

    page_image = Image.frombytes("CMYK", (1000, 900), os.urandom(1000 * 900 * 4))
    for top in (80, 430, 780):
        page_image.paste((255, 0, 0, 0), (0, top, 1000, top + 40))
    buffer = io.BytesIO()
    page_image.save(buffer, "JPEG", quality=95)
    path = _pdf_with_image(tmp_path, buffer.getvalue())
    image, _ = _only_image(path)
    assert image.content_type == "image/jpeg"

    ours = Image.open(io.BytesIO(image.data)).convert("RGB")
    with pymupdf.open(path) as doc:
        reference = doc[0].get_pixmap(clip=pymupdf.Rect(72, 90, 472, 450), dpi=72)
    for y in (100, 450, 800):
        expected = reference.pixel(reference.width // 2, round(y * reference.height / 900))
        got = ours.getpixel((500, y))
        assert all(abs(a - b) <= 40 for a, b in zip(got, expected)), (y, got, expected)


def test_a_large_image_with_transparency_stays_png(tmp_path):

    side = 1000
    base = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, side, side), False)
    base.set_rect(base.irect, (0, 0, 0))
    noise = pymupdf.Pixmap(pymupdf.csRGB, side, side, os.urandom(side * side * 3), False)
    mask = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, side, side), False)
    mask.set_rect(pymupdf.IRect(0, 0, side, side * 9 // 10), (255,))
    path = _pdf_with_image(tmp_path, noise.tobytes("png"), mask=mask.tobytes("png"))
    image, run = _only_image(path)

    assert image.content_type == "image/png" and run.image.endswith(".png")
    assert len(image.data) > 2 * 1024 * 1024


def test_the_limit_is_strictly_greater_than(monkeypatch):

    from exercise_formatter.extraction import pdf

    _, _, page, blocks = _extracted()
    base = pymupdf.Pixmap(blocks[0]["image"])
    png = pdf._as_rgb_or_gray(base).tobytes("png")

    assert pdf._PNG_SIZE_LIMIT == 2 * 1024 * 1024
    monkeypatch.setattr(pdf, "_PNG_SIZE_LIMIT", len(png))
    assert pdf._encode(base) == (png, "png")
    monkeypatch.setattr(pdf, "_PNG_SIZE_LIMIT", len(png) - 1)
    data, ext = pdf._encode(base)
    assert ext == "jpeg" and data[6:10] == b"JFIF"


def test_the_jpeg_quality_is_95(monkeypatch):
    from exercise_formatter.extraction import pdf

    _, _, _, blocks = _extracted()
    base = pymupdf.Pixmap(blocks[0]["image"])
    monkeypatch.setattr(pdf, "_PNG_SIZE_LIMIT", 0)

    data, _ = pdf._encode(base)
    assert pdf._JPEG_QUALITY == 95
    assert data == pdf._as_rgb_or_gray(base).tobytes("jpg", jpg_quality=95)
    assert data != pdf._as_rgb_or_gray(base).tobytes("jpg", jpg_quality=80)
