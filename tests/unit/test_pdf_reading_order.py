"""Ordem de leitura dos blocos de uma página (``pdf_order``).

O PyMuPDF entrega os blocos na ordem em que o PDF os desenha. Num PDF de diagramação, a barra de título de uma seção é
desenhada depois da questão que está abaixo dela, e uma questão de baixo antes da de cima. Os PDFs daqui são mínimos e
gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_order import reading_order  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402


def _block(x0, y0, x1, y1):
    return {"type": 0, "bbox": (x0, y0, x1, y1)}


def _paragraph_texts(rich):
    return ["".join(getattr(run, "text", "") for run in p.runs) for p in rich.paragraphs]


def _section_bar_after_the_question(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 160), "1. Calcule o valor da expressao dada abaixo.", fontsize=11, fontname="helv")
    page.insert_text((56, 180), "a) um   b) dois   c) tres   d) quatro", fontsize=11, fontname="helv")
    page.draw_rect(pymupdf.Rect(40, 80, 400, 110), fill=(0.4, 0.4, 0.4), color=None)
    page.insert_text((56, 100), "Matematica - Questoes de 01 a 10", fontsize=15, fontname="hebo", color=(1, 1, 1))
    page.insert_text((56, 300), "2. Outra questao, mais abaixo na pagina.", fontsize=11, fontname="helv")
    path = tmp_path / "secao.pdf"
    doc.save(path)
    return path


def test_the_section_bar_above_question_1_comes_before_it(tmp_path):
    rich = PdfExtractor(_section_bar_after_the_question(tmp_path)).extract()
    texts = _paragraph_texts(rich)
    bar = next(i for i, text in enumerate(texts) if text.startswith("Matematica - Questoes"))
    question = next(i for i, text in enumerate(texts) if text.startswith("1. Calcule"))
    assert bar < question


def test_the_section_title_is_not_part_of_the_question_text(tmp_path):
    exercises, preamble, sections = parse_docx_document_full(PdfExtractor(_section_bar_after_the_question(tmp_path)).extract())
    first = exercises[0]
    assert "Questoes de 01" not in first.raw_text
    assert any("Questoes de 01" in section.title for section in sections) or (
        preamble is not None and "Questoes de 01" in "".join(getattr(b, "text", "") for b in preamble.blocks)
    )


def test_a_lower_question_drawn_first_comes_after_the_upper_one(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 500), "6. Questao de baixo, desenhada primeiro na pagina.", fontsize=11, fontname="helv")
    page.insert_text((56, 520), "a) um   b) dois", fontsize=11, fontname="helv")
    page.insert_text((56, 120), "5. Questao de cima, desenhada depois da de baixo.", fontsize=11, fontname="helv")
    page.insert_text((56, 140), "a) tres   b) quatro", fontsize=11, fontname="helv")
    path = tmp_path / "cartoes.pdf"
    doc.save(path)
    exercises, _preamble, _sections = parse_docx_document_full(PdfExtractor(path).extract())
    assert [e.identifier for e in exercises] == ["5", "6"]


def test_blocks_side_by_side_keep_their_drawing_order():
    left_top, left_bottom = _block(50, 100, 280, 300), _block(50, 320, 280, 700)
    right_top = _block(320, 100, 550, 300)
    blocks = [left_top, left_bottom, right_top]
    assert reading_order(blocks) == blocks


def test_a_page_already_in_reading_order_does_not_change():
    blocks = [_block(50, 100, 500, 140), _block(50, 150, 500, 300), _block(50, 320, 500, 400)]
    assert reading_order(blocks) == blocks


def test_a_stacked_block_drawn_late_moves_before_the_first_block_below_it_and_the_input_is_untouched():
    title, body, lower = _block(50, 60, 300, 80), _block(50, 100, 500, 200), _block(50, 220, 500, 300)
    blocks = [body, lower, title]
    assert reading_order(blocks) == [title, body, lower]
    assert blocks == [body, lower, title]


def test_a_title_in_a_font_declared_bold_by_its_flag_is_a_title_even_without_bold_in_its_name():
    from exercise_formatter.extraction.pdf import _is_title_block

    def block(font, flags):
        span = {"text": "Matematica - Questoes de 11 a 20", "font": font, "size": 14.0, "flags": flags}
        return {"type": 0, "lines": [{"spans": [span]}]}

    assert _is_title_block(block("MyriadPro-Black", 20), 11.0)
    assert _is_title_block(block("MyriadPro-Regular", 4), 11.0)
    plain = {"lines": [{"spans": [{"text": "Matematica", "font": "MyriadPro-Regular", "size": 11.0, "flags": 4}]}]}
    assert not _is_title_block(plain, 11.0)


def test_a_figure_pulled_up_does_not_let_the_blocks_after_it_pass_the_statement_that_waited_for_it():
    statement = _block(43, 104, 317, 270)
    caption = _block(309, 270, 538, 281)
    stem = _block(63, 285, 456, 302)
    alternatives = _block(63, 301, 424, 365)
    photo = _block(328, 129, 537, 246)
    blocks = [statement, caption, stem, alternatives, photo]
    assert reading_order(blocks) == [statement, photo, caption, stem, alternatives]
