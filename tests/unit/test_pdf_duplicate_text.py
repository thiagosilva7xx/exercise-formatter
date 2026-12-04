"""Texto desenhado duas vezes no mesmo lugar (``pdf_duplicates``).

Um quadrinho de um PDF de diagramação tinha "OI, PESSOAL!" e "PODEM ME CHAMAR" desenhados duas vezes, um sobre o outro. A
cópia sai do fluxo, com registro. Os PDFs daqui são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import DiscardedKind  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_duplicates import duplicate_lines  # noqa: E402
from exercise_formatter.pipeline.messages import discarded_message  # noqa: E402


def _extract(tmp_path, build):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    build(page)
    path = tmp_path / "prova.pdf"
    doc.save(path)
    return PdfExtractor(path).extract()


def _text(rich):
    return "\n".join("".join(getattr(run, "text", "") for run in p.runs) for p in rich.paragraphs)


def test_text_drawn_twice_in_the_same_place_comes_out_once_and_is_recorded(tmp_path):
    def build(page):
        page.insert_text((56, 100), "1. Observe o quadrinho e responda.", fontsize=11, fontname="helv")
        for _ in range(2):
            page.insert_text((240, 300), "OI, PESSOAL!", fontsize=8, fontname="helv")
            page.insert_text((230, 320), "PODEM ME CHAMAR", fontsize=8, fontname="helv")

    rich = _extract(tmp_path, build)
    text = _text(rich)
    assert text.count("OI, PESSOAL!") == 1 and text.count("PODEM ME CHAMAR") == 1
    [element] = [d for d in rich.discarded if d.kind == DiscardedKind.DUPLICATE_TEXT]
    assert element.pages == (1, 1)
    assert discarded_message(rich.discarded) == (
        'texto duplicado removido: 2 (p.1; ex.: "OI, PESSOAL!"), registrado(s) no JSON em "discarded_page_elements"'
    )


def test_the_same_text_in_another_place_is_not_a_copy(tmp_path):
    def build(page):
        page.insert_text((56, 100), "1. Marque a opcao correta em cada item.", fontsize=11, fontname="helv")
        page.insert_text((56, 140), "sim", fontsize=11, fontname="helv")
        page.insert_text((56, 180), "sim", fontsize=11, fontname="helv")
        page.insert_text((56.3, 140.2), "sim", fontsize=11, fontname="helv")

    rich = _extract(tmp_path, build)
    assert _text(rich).count("sim") == 2
    assert [d.pages for d in rich.discarded if d.kind == DiscardedKind.DUPLICATE_TEXT] == [(1,)]


def test_the_rule_is_same_text_and_ninety_percent_of_overlap():
    def block(text, x0, x1):
        return {"type": 0, "lines": [{"bbox": (x0, 100, x1, 110), "spans": [{"text": text}]}]}

    assert duplicate_lines([block("OI", 10, 50), block("OI", 10, 50)]) == {(1, 0)}
    assert duplicate_lines([block("OI", 10, 50), block("OI", 14, 54)]) == set()
    assert duplicate_lines([block("OI", 10, 50), block("OLA", 10, 50)]) == set()
