"""``Overrides`` (decisões que só mudam o rótulo de um bloco): o texto do documento nunca fica sem dono.

Regressão: ao recusar o título do capítulo 1 ("1 As quatro operações", que a leitura toma por seção e que fecha o preâmbulo), as letras entre o fim do preâmbulo e o primeiro exercício
ficavam fora do preâmbulo, das seções e dos exercícios (268 caracteres em Matemática Básica com um árbitro aleatório). O preâmbulo termina na primeira seção que existe de fato.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.leitura import Overrides, parse_com_overrides  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402

from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402


@pytest.fixture()
def rich(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 60), "Lista de exercicios de matematica basica do comeco", fontsize=9, fontname="helv")
    page.insert_text((56, 100), "1 As quatro operacoes", fontsize=14, fontname="hebo")
    y = 130
    for item in range(1, 6):
        page.insert_text((56, y), f"1.{item} Calcule o valor da expressao numero {item}.", fontsize=9, fontname="helv"); y += 24
    path = tmp_path / "capitulo.pdf"
    doc.save(path)
    return PdfExtractor(path).extract()


def _missing(rich, parsed):

    exercises, preamble, sections = parsed
    text = DocumentView(rich).text
    spans = [(e.position.start_offset, e.position.end_offset) for e in exercises]
    spans += [(s.position.start_offset, s.position.end_offset) for s in sections]
    if preamble is not None:
        spans.append((preamble.position.start_offset, preamble.position.end_offset))
    return [i for i, ch in enumerate(text) if not ch.isspace() and not any(a <= i < b for a, b in spans)]


def test_without_overrides_the_chapter_title_is_a_section(rich):
    _exercises, _preamble, sections = parse_docx_document_full(rich)

    assert [s.title for s in sections] == ["1 As quatro operacoes"]


def test_a_refused_chapter_title_keeps_its_text_in_the_preamble(rich):
    view = DocumentView(rich)
    title = next(p for p in view.paragraphs if view.text[p.start:p.end].startswith("1 As quatro"))
    parsed = parse_com_overrides(rich, Overrides(refuse_sections=frozenset({title.start})))
    _exercises, preamble, sections = parsed

    assert _missing(rich, parsed) == []
    assert sections == []
    assert "1 As quatro operacoes" in " ".join(block.text for block in preamble.blocks)


def test_a_dropped_marker_merges_its_text_into_the_exercise_before(rich):
    exercises, _preamble, _sections = parse_docx_document_full(rich)
    last = exercises[-1].position.start_offset
    parsed = parse_com_overrides(rich, Overrides(drop_markers=frozenset({last})))

    assert len(parsed[0]) == len(exercises) - 1
    assert _missing(rich, parsed) == []


def test_forcing_a_paragraph_that_is_not_a_title_changes_nothing(rich):
    view = DocumentView(rich)
    cover = next(p for p in view.paragraphs if view.text[p.start:p.end].startswith("Lista de exercicios"))
    parsed = parse_com_overrides(rich, Overrides(force_sections=frozenset({cover.start})))

    assert _missing(rich, parsed) == []
