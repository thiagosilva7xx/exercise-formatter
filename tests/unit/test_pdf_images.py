"""Imagem com máscara de transparência (SMask) na leitura de PDF.

Num PDF a imagem e a transparência dela são objetos separados. Nos PDFs
reais de validação, a forma de uma fórmula colada ("1 km") estava só na
máscara, sobre uma base preta uniforme: extraída sem compor, a figura era
um retângulo preto.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")

from exercise_formatter.extraction.pdf import PdfExtractor, _compose_with_mask

FIXTURE = Path(__file__).parent.parent / "fixtures" / "pdf" / "test_masked_image.pdf"
GENERATOR = Path(__file__).parent.parent / "fixtures" / "generate_pdf_fixture.py"


def _generator():
    sys.path.insert(0, str(GENERATOR.parent))
    import generate_pdf_fixture

    return generate_pdf_fixture


def _open(data: bytes):
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def _compose(image: bytes, mask: bytes) -> bytes:

    return _compose_with_mask(pymupdf.Pixmap(image), mask)


def _png(colorspace, size, value) -> bytes:
    pixmap = pymupdf.Pixmap(colorspace, pymupdf.IRect(0, 0, *size), False)
    pixmap.clear_with(value)
    return pixmap.tobytes("png")


def _half_mask(size) -> bytes:

    width, height = size
    mask = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, width, height), False)
    mask.clear_with(0)
    mask.set_rect(pymupdf.IRect(0, 0, width // 2, height), (255,))
    return mask.tobytes("png")




def _extracted_image(path):
    document = PdfExtractor(path).extract()
    assert len(document.images) == 1
    return next(iter(document.images.values()))


def test_masked_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_masked_image_document().save(regenerated)

    assert _extracted_image(regenerated).data == _extracted_image(FIXTURE).data


def test_image_with_smask_is_composed_into_a_png_with_alpha():
    stored = _extracted_image(FIXTURE)
    image = _open(stored.data)

    assert stored.content_type == "image/png"
    assert stored.part_name.endswith(".png")
    assert image.mode == "RGBA"
    assert image.size == (40, 20)


def test_the_extracted_image_is_not_a_uniform_rectangle_and_alpha_comes_from_the_mask():
    image = _open(_extracted_image(FIXTURE).data)

    assert image.getchannel("A").getextrema() == (0, 255)
    assert image.getpixel((5, 10)) == (0, 0, 0, 255)
    assert image.getpixel((35, 10))[3] == 0




def test_compose_without_alpha_in_the_base():
    composed = _open(_compose(_png(pymupdf.csRGB, (10, 4), 0), _half_mask((10, 4))))

    assert composed.mode == "RGBA"
    assert composed.getpixel((1, 1))[3] == 255
    assert composed.getpixel((8, 1))[3] == 0


def test_a_uniform_alpha_in_the_base_is_replaced_by_the_mask():

    base = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 10, 4), True)
    base.clear_with(255)
    composed = _open(_compose(base.tobytes("png"), _half_mask((10, 4))))

    assert composed.getpixel((1, 1))[3] == 255
    assert composed.getpixel((8, 1))[3] == 0


def test_a_cmyk_base_becomes_rgb_because_png_cannot_hold_cmyk():
    cmyk = pymupdf.Pixmap(pymupdf.csCMYK, pymupdf.IRect(0, 0, 10, 4), False)
    cmyk.clear_with(0)
    composed = _open(_compose(cmyk.tobytes("jpg"), _half_mask((10, 4))))

    assert composed.mode == "RGBA"
    assert composed.getpixel((8, 1))[3] == 0


def test_a_mask_with_another_resolution_is_scaled_to_the_base():
    composed = _open(_compose(_png(pymupdf.csRGB, (20, 8), 0), _half_mask((10, 4))))

    assert composed.size == (20, 8)
    assert composed.getpixel((2, 4))[3] == 255
    assert composed.getpixel((17, 4))[3] == 0
