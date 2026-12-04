"""Imagem decorativa que não é figura: a arte de fundo da página (``pdf_decor``).

Um PDF de diagramação põe, atrás do texto de cada página, uma imagem do tamanho da página. Ela vinha como um parágrafo de
imagem por página (no PDF do 6º ano do SAS, 29 páginas saíam só com a arte). Os PDFs daqui são mínimos e gerados por
código; nenhum é material de terceiros.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import DiscardedKind  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_decor import background_images, covers_page  # noqa: E402
from exercise_formatter.pipeline.messages import discarded_message  # noqa: E402

PAGE = (595, 842)


def _png(width: int, height: int, color) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    pixmap.clear_with(255)
    pixmap.set_rect(pymupdf.IRect(0, 0, width, height // 2), color)
    return pixmap.tobytes("png")


def _page(doc, text="1. Calcule o valor da expressao dada.", background=True, below=None):
    page = doc.new_page(width=PAGE[0], height=PAGE[1])
    if background:
        page.insert_image(pymupdf.Rect(-10, -10, PAGE[0] + 10, PAGE[1] + 10), stream=_png(400, 560, (200, 190, 170)))
    page.insert_text((56, 100), text, fontsize=11, fontname="helv")
    page.insert_text((56, 118), "a) um   b) dois   c) tres   d) quatro", fontsize=11, fontname="helv")
    if below is not None:
        below(page)
    return page


def _small_figure(page, y=300):
    page.insert_image(pymupdf.Rect(150, y, 330, y + 120), stream=_png(180, 120, (30, 90, 200)))


def _extract(tmp_path, pages=2, **kwargs):
    doc = pymupdf.open()
    for number in range(pages):
        _page(doc, text=f"{number + 1}. Calcule o valor da expressao dada.", **kwargs)
    path = tmp_path / "prova.pdf"
    doc.save(path)
    return PdfExtractor(path).extract()


def _image_paragraphs(rich):
    return [p for p in rich.paragraphs if any(getattr(run, "image", None) for run in p.runs)]


def test_a_full_page_image_behind_the_text_is_not_emitted_and_is_recorded_once(tmp_path):
    rich = _extract(tmp_path, pages=3)
    assert _image_paragraphs(rich) == []
    assert rich.images == {}
    [element] = [d for d in rich.discarded if d.kind == DiscardedKind.PAGE_BACKGROUND]
    assert element.pages == (1, 2, 3)
    message = discarded_message(rich.discarded)
    assert message.startswith("3 imagens de fundo de página ignoradas: p.1-3")


def test_only_the_small_legitimate_figure_comes_out(tmp_path):
    doc = pymupdf.open()
    for number in range(2):
        _page(doc, text=f"{number + 1}. Observe a figura e responda.", below=_small_figure)
    path = tmp_path / "prova.pdf"
    doc.save(path)
    rich = PdfExtractor(path).extract()
    assert len(_image_paragraphs(rich)) == 2
    assert len(rich.images) == 1
    assert [d.pages for d in rich.discarded if d.kind == DiscardedKind.PAGE_BACKGROUND] == [(1, 2)]


def test_a_full_page_image_drawn_over_the_text_is_not_a_background(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE[0], height=PAGE[1])
    page.insert_text((56, 100), "1. Texto antes da imagem", fontsize=11, fontname="helv")
    page.insert_image(pymupdf.Rect(0, 0, *PAGE), stream=_png(400, 560, (10, 120, 60)))
    assert background_images(page.get_text("dict")["blocks"], *PAGE) == set()
    empty = doc.new_page(width=PAGE[0], height=PAGE[1])
    empty.insert_image(pymupdf.Rect(0, 0, *PAGE), stream=_png(400, 560, (10, 120, 60)))
    assert background_images(empty.get_text("dict")["blocks"], *PAGE) == set()


def test_the_cover_rules_are_the_documented_ones():
    assert covers_page((-10, -10, PAGE[0] + 10, PAGE[1] + 10), *PAGE)
    assert covers_page((0, 0, 560, 780), *PAGE)
    assert not covers_page((0, 0, 400, 842), *PAGE)
    assert not covers_page((100, 100, 500, 700), *PAGE)
