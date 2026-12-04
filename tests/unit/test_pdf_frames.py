"""Moldura de cartão (``pdf_decor``): a imagem quase vazia, com borda e sombra, que fica atrás de uma questão.

No PDF de validação do 6º ano do SAS cada questão fica dentro de um cartão, que o PyMuPDF entrega como uma imagem de tons
de cinza (borda escura, miolo branco) com a transparência no estado gráfico do PDF: extraída como bitmap, ela virava um
retângulo preto. Ela só enfeita: tem texto por cima e quase nada dentro. Os PDFs daqui são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import DiscardedKind  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_decor import white_fraction  # noqa: E402
from exercise_formatter.pipeline.messages import discarded_message  # noqa: E402


def _card_png(width=440, height=260) -> bytes:

    pixmap = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, width, height), False)
    pixmap.clear_with(60)
    pixmap.set_rect(pymupdf.IRect(6, 6, width - 6, height - 6), (255,))
    return pixmap.tobytes("png")


def _figure_png(width=180, height=120) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    pixmap.clear_with(255)
    pixmap.set_rect(pymupdf.IRect(0, 0, width // 2, height), (30, 90, 200))
    pixmap.set_rect(pymupdf.IRect(width // 2, height // 2, width, height), (200, 60, 40))
    return pixmap.tobytes("png")


def _extract(tmp_path, build):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    build(page)
    path = tmp_path / "prova.pdf"
    doc.save(path)
    return PdfExtractor(path).extract()


def _text(page, y, text, x=60):
    page.insert_text((x, y), text, fontsize=11, fontname="helv")


def _card_with_question(page):
    page.insert_image(pymupdf.Rect(40, 60, 500, 330), stream=_card_png())
    _text(page, 100, "1. Observe a figura abaixo e responda ao que se pede com atencao.")
    _text(page, 120, "a) a primeira opcao   b) a segunda opcao")
    _text(page, 140, "c) a terceira opcao   d) a quarta opcao")


def _image_paragraphs(rich):
    return [p for p in rich.paragraphs if any(getattr(run, "image", None) for run in p.runs)]


def test_a_nearly_empty_card_with_text_over_it_is_a_frame_and_the_real_figure_stays(tmp_path):
    def build(page):
        _card_with_question(page)
        page.insert_image(pymupdf.Rect(150, 400, 330, 520), stream=_figure_png())
        _text(page, 560, "2. Outra questao, depois da figura.")

    rich = _extract(tmp_path, build)
    assert len(_image_paragraphs(rich)) == 1 and len(rich.images) == 1
    [frame] = [d for d in rich.discarded if d.kind == DiscardedKind.CARD_FRAME]
    assert frame.pages == (1,)
    assert discarded_message(rich.discarded) == (
        '1 moldura de cartão ignorada: p.1, registrado(s) no JSON em "discarded_page_elements"'
    )


def test_a_real_figure_inside_the_card_stays_and_the_card_is_discarded(tmp_path):
    def build(page):
        _card_with_question(page)
        page.insert_image(pymupdf.Rect(300, 160, 480, 280), stream=_figure_png())

    rich = _extract(tmp_path, build)
    assert len(_image_paragraphs(rich)) == 1
    assert [d.pages for d in rich.discarded if d.kind == DiscardedKind.CARD_FRAME] == [(1,)]


def test_an_image_with_content_and_text_over_it_is_not_a_frame(tmp_path):
    def build(page):
        page.insert_image(pymupdf.Rect(40, 60, 500, 330), stream=_figure_png(440, 260))
        _text(page, 100, "1. Legenda sobre a foto, primeira linha.")
        _text(page, 120, "Legenda sobre a foto, segunda linha.")

    rich = _extract(tmp_path, build)
    assert len(_image_paragraphs(rich)) == 1
    assert [d for d in rich.discarded if d.kind == DiscardedKind.CARD_FRAME] == []


def test_a_nearly_empty_image_with_a_single_line_over_it_is_kept(tmp_path):
    def build(page):
        page.insert_image(pymupdf.Rect(40, 60, 500, 330), stream=_card_png())
        _text(page, 100, "1. Uma linha so sobre a imagem.")

    rich = _extract(tmp_path, build)
    assert [d for d in rich.discarded if d.kind == DiscardedKind.CARD_FRAME] == []


def test_white_fraction_ignores_the_masked_boxes():
    clip = pymupdf.Rect(0, 0, 100, 50)
    samples = bytearray([255] * 5000)
    for row in range(10, 20):
        samples[row * 100 + 30 : row * 100 + 70] = bytes([0] * 40)
    assert white_fraction(bytes(samples), 100, 50, clip, []) == pytest.approx(1 - 400 / 5000)
    assert white_fraction(bytes(samples), 100, 50, clip, [(30, 10, 70, 20)]) == 1.0
    assert white_fraction(bytes(samples), 100, 50, clip, [(0, 0, 100, 48)]) is None
