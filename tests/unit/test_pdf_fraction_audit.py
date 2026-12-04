"""Os falsos positivos de uma auditoria visual das frações reconstruídas (folhas de contato, ``experiments/
auditoria_fracoes.py``): 8 de 91, todos da fração de peças curtas.

- "7" sob o qual vem "LIVRO" (o logotipo da capa), "Final" sobre "48" (o cabeçalho de uma tabela): uma peça que é
  uma palavra não é peça de fração;
- "a" sobre "de" e "em" sobre "desde" (palavras de um texto estreito): sem barra, as peças precisam de algum dígito;
- o número binomial (o "5" sobre o "2" entre parênteses grandes): sem barra, depois de "(" não é fração;
- o "q" sobre o "3" quando a fração é "2(p−1)(q−1)+1" sobre "3": a barra decide primeiro, e o numerador é inteiro.

Cada exclusão deixa passar o caso real parecido.
"""

import pytest

from exercise_formatter.extraction.pdf_fraction_bars import bar_fractions
from exercise_formatter.extraction.pdf_fractions import stacked_fractions
from exercise_formatter.extraction.pdf_regions import Line, Span


def _line(key, bbox, *spans):
    return Line(key, tuple(bbox), tuple(Span(text, tuple(box), False, False, (), base) for text, box, base in spans))


def _bar(x0, x1, y):
    return (x0, y, x1, y)




def test_the_big_numeral_of_a_cover_logo_over_a_word_is_not_a_fraction():
    seven = _line((0, 0), (100, 100, 140, 150), ("7", (100.0, 100.0, 140.0, 150.0), 140.0))
    book = _line((1, 0), (105, 152, 135, 162), ("LIVRO", (105.0, 152.0, 135.0, 162.0), 160.0))
    assert stacked_fractions([seven, book], []) == []


def test_a_column_header_over_a_number_is_not_a_fraction_even_with_the_rule_between_them():
    header = _line((0, 0), (100, 100, 136, 112), ("Final", (100.0, 100.0, 136.0, 110.0), 108.0))
    value = _line((1, 0), (112, 113, 124, 125), ("48", (112.0, 113.0, 124.0, 123.0), 121.0))
    rule = [_bar(100.0, 136.0, 111.5)]
    assert stacked_fractions([header, value], rule) == [] and bar_fractions([header, value], rule) == []


def test_a_real_one_letter_or_digit_piece_still_is_a_fraction():
    num = _line((0, 0), (100, 100, 112, 112), ("a", (100.0, 100.0, 112.0, 110.0), 108.0))
    den = _line((1, 0), (100, 113, 112, 125), ("b", (100.0, 113.0, 112.0, 123.0), 121.0))
    assert len(stacked_fractions([num, den], [_bar(100.0, 112.0, 111.5)])) == 1
    four = _line((0, 0), (100, 100, 112, 112), ("4", (100.0, 100.0, 112.0, 110.0), 108.0))
    ten = _line((1, 0), (100, 110, 112, 120), ("10", (100.0, 110.0, 112.0, 120.0), 118.0))
    assert len(stacked_fractions([four, ten], [])) == 1




def test_two_words_of_a_narrow_text_one_over_the_other_are_not_a_fraction():
    upper = _line((0, 0), (100, 100, 112, 112), ("a", (100.0, 100.0, 108.0, 110.0), 108.0))
    lower = _line((1, 0), (100, 113, 112, 125), ("de", (100.0, 113.0, 112.0, 123.0), 121.0))
    assert stacked_fractions([upper, lower], []) == []




def _binomial(with_bar):
    numerator = _line(
        (0, 0), (131, 151, 140, 164),
        ("(︁", (131.2, 151.7, 135.8, 163.8), 160.0), ("5", (135.8, 155.7, 140.0, 163.7), 160.0),
    )
    denominator = _line((1, 0), (135.8, 160.3, 140.0, 168.3), ("1", (135.8, 160.3, 140.0, 168.3), 166.0))
    rules = [_bar(135.0, 141.0, 160.0)] if with_bar else []
    return [numerator, denominator], rules


def test_the_binomial_number_between_big_parentheses_is_not_a_fraction():
    lines, rules = _binomial(with_bar=False)
    assert stacked_fractions(lines, rules) == []


def test_the_same_digits_after_a_parenthesis_with_a_bar_are_a_fraction():
    lines, rules = _binomial(with_bar=True)
    [fraction] = stacked_fractions(lines, rules)
    assert (fraction.numerator, fraction.denominator) == ("5", "1")



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import RichRawDocument  # noqa: E402
from exercise_formatter.domain.models import ExerciseDocument  # noqa: E402
from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector  # noqa: E402
from exercise_formatter.parsing.docx_parser import assign_region_kinds, parse_docx_document_full  # noqa: E402

_PNG = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False).tobytes("png")


def _render(page_number, bbox, erase=()):
    return tuple(bbox), _PNG, "png"


def _span(text, bbox, baseline):
    return {"text": text, "font": "Carlito-Regular", "size": 10.0, "flags": 4, "bbox": bbox, "origin": (bbox[0], baseline)}


def _block(number, bbox, *lines):
    return {"type": 0, "number": number, "bbox": bbox, "lines": [{"bbox": bbox, "dir": (1.0, 0.0), "spans": list(spans)} for spans in lines]}


def test_with_a_bar_the_whole_numerator_is_taken_and_not_the_one_word_that_sits_over_the_denominator():
    statement = _block(0, (56, 150, 400, 162), [_span("1. Calcule o valor da expressao.", (56, 150, 400, 162), 160.0)])
    numerator = _block(
        1, (56, 187, 142, 199),
        [
            _span("Valor: ", (56.0, 187.5, 99.0, 197.4), 195.4),
            _span("p+", (100.0, 187.5, 110.0, 197.4), 195.4),
            _span(" q", (112.0, 187.5, 124.0, 197.4), 195.4),
            _span(" +1", (126.0, 187.5, 142.0, 197.4), 195.4),
        ],
    )
    denominator = _block(2, (115, 201, 125, 211), [_span("3", (118.0, 201.0, 123.0, 211.0), 209.0)])
    bar = {"rect": (100.0, 199.5, 142.0, 199.5), "items": [("l", (100.0, 199.5), (142.0, 199.5))], "fill": None}
    choices = [_block(3, (56, 260, 200, 272), [_span("a) primeira", (56, 260, 200, 272), 270.0)])]
    collector = _ImageCollector()
    paragraphs, discarded, regions = _extract_paragraphs([(842, [statement, numerator, denominator, *choices], {}, [bar], 595)], collector, render=_render)
    rich = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, images=collector.images, discarded=discarded, regions=regions)
    exercises, preamble, sections = parse_docx_document_full(rich)
    document = ExerciseDocument(
        source_path="x.pdf", source_format="pdf", exercises=exercises, preamble=preamble, images=rich.images,
        discarded=rich.discarded, regions=assign_region_kinds(exercises, rich.regions), sections=sections,
    )
    assert [r.fraction for r in document.regions.values() if r.fraction] == [("p+ q +1", "3")]
