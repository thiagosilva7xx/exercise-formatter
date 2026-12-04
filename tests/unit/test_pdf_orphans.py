"""A rede de segurança das linhas órfãs: uma linha curta (dígito, letra, sinal) logo abaixo de outra, sob o texto dela,
num bloco à parte, quase sempre é parte de uma fração, de um expoente ou de um índice que a leitura não juntou. Se
ninguém a juntou, ela não pode virar um parágrafo próprio **sem aviso**: o exercício dela recebe o aviso, com
confiança média, e o texto continua o mesmo.

O caso que motivou a regra: "(Epel = kx²/2)." saía com um "2 )." solto numa linha de baixo.
"""

import pytest

from exercise_formatter.extraction.pdf_orphans import orphan_lines
from exercise_formatter.extraction.pdf_regions import Line, Span


def _line(key, bbox, *spans):
    return Line(key, tuple(bbox), tuple(Span(text, tuple(box), False) for text, box in spans))


def _text(key, text="Considere a referencia calculada acima", bbox=(72, 100, 372, 112)):
    return _line(key, bbox, (text, bbox))


def _short(key, text, bbox):
    return _line(key, bbox, (text, bbox))




def test_a_short_line_under_the_text_of_the_line_above_is_an_orphan():
    above, orphan = _text((0, 0)), _short((1, 0), "7", (200, 113, 206, 123))
    assert orphan_lines([above, orphan]) == [(orphan, above)]


@pytest.mark.parametrize("text", ["7", "n", "−3", "x2", "2 ).", "2 .", "ab"])
def test_what_counts_as_short(text):
    above, orphan = _text((0, 0)), _short((1, 0), text, (200, 113, 218, 123))
    assert [o for o, _ in orphan_lines([above, orphan])] == [orphan]


@pytest.mark.parametrize("text", ["abcd", "12345", "7 8 9 0", "2 ).)"])
def test_a_line_with_more_than_three_visible_characters_is_not_short(text):
    above, orphan = _text((0, 0)), _short((1, 0), text, (200, 113, 230, 123))
    assert orphan_lines([above, orphan]) == []


def test_a_short_line_at_the_margin_of_the_line_above_is_a_list_item_and_not_an_orphan():
    above, margin = _text((0, 0)), _short((1, 0), "7", (72, 113, 78, 123))
    assert orphan_lines([above, margin]) == []


def test_a_marker_is_never_an_orphan():
    above = _text((0, 0))
    for marker in ("a)", "b)", "(c)"):
        assert orphan_lines([above, _short((1, 0), marker, (200, 113, 212, 123))]) == [], marker


def test_a_line_in_the_same_block_as_the_line_above_is_joined_by_the_reflow_and_is_not_an_orphan():
    above, same_block = _text((0, 0)), _short((0, 1), "7", (200, 113, 206, 123))
    assert orphan_lines([above, same_block]) == []


def test_a_block_that_has_real_text_is_a_paragraph_and_its_short_line_is_joined_to_it():
    above = _text((0, 0))
    short, text = _short((1, 0), "7", (200, 113, 206, 123)), _text((1, 1), "o resto do paragrafo", (72, 124, 300, 136))
    assert orphan_lines([above, short, text]) == []


def test_a_word_split_off_by_an_inline_formula_has_the_rest_of_the_sentence_beside_it():
    above = _text((0, 0), bbox=(72, 100, 472, 112))
    left, orphan, right = (
        _text((1, 0), "frequencias", (72, 113, 150, 125)),
        _short((2, 0), "e", (152, 113, 160, 125)),
        _text((3, 0), "ligeiramente diferentes", (162, 113, 300, 125)),
    )
    assert orphan_lines([above, left, orphan, right]) == []


def test_it_has_to_be_close_to_the_line_above_and_under_its_text():
    above = _text((0, 0))
    far = _short((1, 0), "7", (200, 160, 206, 170))
    past_the_end = _short((2, 0), "7", (500, 113, 506, 123))
    assert orphan_lines([above, far, past_the_end]) == []


def test_a_line_with_a_destination_is_not_an_orphan_but_still_the_line_above_another():
    above, orphan = _text((0, 0)), _short((1, 0), "7", (200, 113, 206, 123))
    assert orphan_lines([above, orphan], skip={(1, 0)}) == []
    assert orphan_lines([above, orphan], skip={(0, 0)}) == [(orphan, above)]


def test_the_named_thresholds_are_the_documented_ones():
    from exercise_formatter.extraction import pdf_orphans as module

    assert module.ORPHAN_MAX_CHARS == 3 and module.ORPHAN_MARGIN == 2.0 and module.ORPHAN_MIN_SHIFT == 0.15



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import RawRun, RichRawDocument  # noqa: E402
from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector  # noqa: E402
from exercise_formatter.parsing.docx_parser import orphan_line_issue, parse_docx_document_full  # noqa: E402

_PNG = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False).tobytes("png")


def _render(page_number, bbox, erase=()):
    return tuple(bbox), _PNG, "png"


def _span(text, bbox, size=11.0):
    x0, y0, x1, y1 = bbox
    return {"text": text, "font": "Carlito-Regular", "size": size, "flags": 4, "bbox": bbox, "origin": (x0, y1 - 2)}


def _block(number, text, bbox):
    return {"type": 0, "number": number, "bbox": bbox, "lines": [{"bbox": bbox, "dir": (1.0, 0.0), "spans": [_span(text, bbox)]}]}


def _page(*blocks):
    return [(842, list(blocks), {}, [], 595)]


def _parse(pages, render=_render):
    collector = _ImageCollector()
    paragraphs, discarded, regions = _extract_paragraphs(pages, collector, render=render)
    rich = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, images=collector.images, discarded=discarded, regions=regions)
    exercises, _preamble, _sections = parse_docx_document_full(rich)
    return paragraphs, exercises


def _runs(paragraphs):
    return [run for paragraph in paragraphs for run in paragraph.runs if isinstance(run, RawRun)]


STATEMENT = _block(0, "1. Considere referencia calculada abaixo", (72, 100, 372, 112))
CHOICES = [_block(2, "a) primeira", (72, 140, 200, 152)), _block(3, "b) segunda", (72, 160, 200, 172))]


def test_an_orphan_that_nobody_joined_flags_the_exercise_and_keeps_the_text():
    orphan = _block(1, "7", (200, 113, 206, 123))
    paragraphs, [exercise] = _parse(_page(STATEMENT, orphan, *CHOICES))

    assert [r.orphan_line for r in _runs(paragraphs) if r.text == "7"] == [True]
    assert exercise.confidence == Confidence.MEDIUM
    assert any(issue.startswith("linha curta abaixo da linha anterior pode ser parte de uma fração ou expoente") for issue in exercise.issues)
    assert orphan_line_issue(1) in exercise.issues
    assert "7" in "".join(getattr(b, "text", "") for b in exercise.statement.blocks)


def test_without_the_orphan_the_same_exercise_has_no_warning():
    paragraphs, [exercise] = _parse(_page(STATEMENT, *CHOICES))
    assert not any(r.orphan_line for r in _runs(paragraphs))
    assert not any("linha curta" in issue for issue in exercise.issues)


def test_a_marker_line_below_the_text_is_not_flagged():
    marker = _block(1, "a)", (200, 113, 212, 123))
    paragraphs, _ = _parse(_page(STATEMENT, marker))
    assert not any(r.orphan_line for r in _runs(paragraphs))


def test_without_region_crops_there_is_no_geometry_to_look_at_and_nothing_is_flagged():
    orphan = _block(1, "7", (200, 113, 206, 123))
    paragraphs, _ = _parse(_page(STATEMENT, orphan, *CHOICES), render=None)
    assert not any(r.orphan_line for r in _runs(paragraphs))


def test_the_orphan_count_is_one_per_line():
    pages = _page(STATEMENT, _block(1, "7", (200, 113, 206, 123)), _block(4, "8", (260, 113, 266, 123)), *CHOICES)
    _, [exercise] = _parse(pages)
    assert orphan_line_issue(2) in exercise.issues


def test_a_stacked_fraction_is_rebuilt_and_is_not_an_orphan():

    statement = _block(0, "1. Calcule 4", (72, 100, 150, 112))
    statement["lines"][0]["spans"] = [_span("1. Calcule ", (72, 100, 128, 112)), _span("4", (128, 100, 134, 112))]
    denominator = _block(1, "9", (129.5, 113, 133.5, 121))
    bar = {"rect": (126, 112.5, 136, 112.5), "items": [("l", (126, 112.5), (136, 112.5))], "fill": None}
    pages = [(842, [statement, denominator, *CHOICES], {}, [bar], 595)]
    paragraphs, [exercise] = _parse(pages)

    assert not any(r.orphan_line for r in _runs(paragraphs))
    assert any("fração(ões) empilhada(s)" in issue for issue in exercise.issues)
