"""A fração cujo numerador tem expoente e cujo denominador divide a linha com a pontuação de fechamento.

O caso real (uma lista de MHS): "(Epel = kx²/2)." chega do PyMuPDF como

- a linha do texto, que acaba em ``kx`` (fonte menor) e ``2`` (menor ainda e mais alto, o expoente);
- uma linha **à parte** com o denominador ``2``, abaixo, e o ``).`` que vem depois da fração: o PyMuPDF põe os dois
  na mesma linha ("2 ).");
- a barra de fração, um traço horizontal entre as duas.

A geometria abaixo é a medida nesse PDF (em pontos). Antes, o denominador não era uma peça curta ("2 )." tem a
pontuação), o expoente não era do numerador, e as duas linhas já eram uma fórmula inline que ninguém olhava: o Word
saía com "(Epel = kx2" e, embaixo, um parágrafo solto "2 ).".
"""

import pytest

pymupdf = pytest.importorskip("pymupdf")
docx = pytest.importorskip("docx")
from lxml import etree  # noqa: E402

NS = {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}

from exercise_formatter.domain.document import ImageRun, RawRun, RichRawDocument  # noqa: E402
from exercise_formatter.domain.models import Confidence, ExerciseDocument  # noqa: E402
from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector  # noqa: E402
from exercise_formatter.extraction.pdf_fractions import stacked_fractions  # noqa: E402
from exercise_formatter.extraction.pdf_regions import Line, Span  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, fraction_text, fraction_xml, write_docx  # noqa: E402
from exercise_formatter.parsing.docx_parser import assign_region_kinds, parse_docx_document_full  # noqa: E402


_PNG = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False).tobytes("png")


def _render(page_number, bbox, erase=()):
    return tuple(bbox), _PNG, "png"


def _span(text, bbox, font="Carlito-Regular", size=10.9, baseline=None):
    x0, y0, x1, y1 = bbox
    return {
        "text": text, "font": font, "size": size, "flags": 4, "bbox": bbox,
        "origin": (x0, baseline if baseline is not None else y1 - 0.2 * (y1 - y0)),
    }


def _line(bbox, *spans):
    return {"bbox": bbox, "dir": (1.0, 0.0), "spans": list(spans)}


def _page(tail=("2", " ", ").")):

    statement = {
        "type": 0, "number": 0, "bbox": (56, 600, 400, 612),
        "lines": [_line((56, 600, 400, 612), _span("1. Uma mola de constante k é alongada em 5 cm.", (56, 600, 400, 612)))],
    }
    first = {
        "type": 0, "number": 1, "bbox": (56, 614, 400, 626),
        "lines": [_line((56, 604.7, 400, 615.7), _span("A)", (55.8, 604.7, 65.4, 615.7)), _span(" Calcule a força elástica.", (65.4, 604.7, 300, 615.7)))],
    }
    item = {
        "type": 0, "number": 2, "bbox": (56, 619, 374, 639),
        "lines": [_line(
            (56.2, 620.2, 373.9, 636.1),
            _span("B)", (56.2, 623.8, 65.4, 634.7)),
            _span(" ", (65.4, 623.8, 70.9, 634.7)),
            _span("Calcule a energia potencial elástica armazenada na mola (", (70.9, 623.8, 325.7, 634.7)),
            _span("E", (325.7, 623.4, 333.8, 634.3), "CMMI10"),
            _span("pel", (333.8, 627.5, 344.5, 635.5), "CMMI8", 8.0),
            _span(" ", (344.5, 625.2, 348.1, 636.1), "CMR10"),
            _span("=", (348.1, 623.4, 356.6, 634.3), "CMR10"),
            _span(" ", (356.6, 625.7, 360.8, 633.7), "CMMI8", 8.0),
            _span("kx", (360.8, 621.4, 370.2, 629.4), "CMMI8", 8.0, baseline=627.7),
            _span("2", (370.2, 620.2, 373.9, 626.2), "CMR6", 6.0, baseline=624.8),
        )],
    }
    denominator = {
        "type": 0, "number": 3, "bbox": (365.5, 623.8, 381.6, 638.4),
        "lines": [_line(
            (365.5, 623.8, 381.6, 638.4),
            _span("2", (365.5, 629.5, 369.7, 637.5), "CMR8", 8.0, baseline=635.7),
            _span(tail[1], (369.7, 623.8, 375.6, 638.4), baseline=635.7),
            _span(tail[2], (375.6, 623.8, 381.6, 634.7)),
        )],
    }
    bar = {"rect": (360.8, 629.2, 374.4, 629.2), "items": [("l", (360.8, 629.2), (374.4, 629.2))], "fill": None}
    return [(842, [statement, first, item, denominator], {}, [bar], 595)]


def _document(pages):
    collector = _ImageCollector()
    paragraphs, discarded, regions = _extract_paragraphs(pages, collector, render=_render, tex_roman_is_math=True)
    rich = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, images=collector.images, discarded=discarded, regions=regions)
    exercises, preamble, sections = parse_docx_document_full(rich)
    document = ExerciseDocument(
        source_path="x.pdf", source_format="pdf", exercises=exercises, preamble=preamble, images=rich.images,
        discarded=rich.discarded, regions=assign_region_kinds(exercises, rich.regions), sections=sections,
    )
    return paragraphs, document


def _texts(paragraphs):
    return ["".join(run.text for run in p.runs if isinstance(run, RawRun)) for p in paragraphs]




def _g(key, bbox, *spans):
    return Line(key, tuple(bbox), tuple(Span(text, tuple(box), False) for text, box in spans))


def test_the_exponent_is_part_of_the_numerator_and_the_closing_dot_is_not_part_of_the_denominator():
    text = _g((0, 0), (56, 620.2, 373.9, 636.1), ("(Epel = ", (300, 623.4, 360.8, 634.3)), ("kx", (360.8, 621.4, 370.2, 629.4)), ("2", (370.2, 620.2, 373.9, 626.2)))
    below = _g((1, 0), (365.5, 623.8, 381.6, 638.4), ("2", (365.5, 629.5, 369.7, 637.5)), (" ", (369.7, 623.8, 375.6, 638.4)), (").", (375.6, 623.8, 381.6, 634.7)))
    [fraction] = stacked_fractions([text, below], [(360.8, 629.2, 374.4, 629.2)])

    assert (fraction.numerator, fraction.denominator) == ("kx²", "2")
    assert (fraction.span, fraction.end_span, fraction.denominator_spans) == (1, 2, 1)
    assert fraction.bbox[0] == 360.8 and fraction.bbox[2] == 373.9 and fraction.bbox[3] == 637.5


def test_a_denominator_line_that_is_a_marker_or_has_other_text_after_it_is_not_a_denominator():
    text = _g((0, 0), (56, 620, 374, 636), ("kx", (360.8, 621.4, 370.2, 629.4)))
    marker = _g((1, 0), (365.5, 629, 381.6, 638), ("2", (365.5, 629.5, 369.7, 637.5)), (")", (369.7, 629.5, 373, 637.5)), (" depois", (373, 629.5, 400, 637.5)))
    assert stacked_fractions([text, marker], [(360.8, 629.2, 374.4, 629.2)]) == []


def test_a_numerator_followed_by_text_does_not_take_the_closing_punctuation_of_the_denominator():
    text = _g((0, 0), (56, 620, 400, 636), ("kx", (360.8, 621.4, 370.2, 629.4)), (" + b", (372, 621.4, 400, 629.4)))
    below = _g((1, 0), (365.5, 623.8, 381.6, 638.4), ("2", (365.5, 629.5, 369.7, 637.5)), (").", (375.6, 623.8, 381.6, 634.7)))
    assert stacked_fractions([text, below], [(360.8, 629.2, 374.4, 629.2)]) == []


def test_a_raised_mark_that_is_not_an_exponent_keeps_the_word_from_being_a_numerator():
    text = _g((0, 0), (56, 620, 400, 636), ("110", (100, 621.4, 118, 633.4)), ("◦", (118, 620, 122, 625)))
    below = _g((1, 0), (105, 633, 114, 641), ("2", (105, 633.5, 114, 641)))
    assert stacked_fractions([text, below], [(100, 633.2, 122, 633.2)]) == []




def test_the_stacked_fraction_with_an_exponent_leaves_no_loose_line_behind():
    paragraphs, document = _document(_page())

    assert [(r.fraction, r.mode.value) for r in document.regions.values() if r.fraction] == [(("kx²", "2"), "inline")]
    texts = [t for t in _texts(paragraphs) if t.strip()]
    assert not any(t.strip() in ("2", "2 ).", ").") for t in texts)
    assert texts[-1].endswith("kx2/2).")
    [exercise] = document.exercises
    assert exercise.confidence == Confidence.MEDIUM
    assert any("fração(ões) empilhada(s)" in issue and "kx²/2" in issue for issue in exercise.issues)


def _body(path):
    return docx.Document(str(path)).element.body.xml


def test_word_writes_the_fraction_with_the_exponent_inside_the_numerator(tmp_path):
    _, document = _document(_page())
    path = tmp_path / "automatico.docx"
    write_docx(document, path)
    body = etree.fromstring(docx.Document(str(path)).element.xml.encode("utf-8"))

    assert len(body.xpath("//m:f", namespaces=NS)) == 1
    assert body.xpath("normalize-space(//m:f/m:num/m:sSup/m:e)", namespaces=NS) == "kx"
    assert body.xpath("normalize-space(//m:f/m:num/m:sSup/m:sup)", namespaces=NS) == "2"
    assert body.xpath("normalize-space(//m:f/m:den)", namespaces=NS) == "2"
    paragraphs = [p.text for p in docx.Document(str(path)).paragraphs if p.text.strip()]
    assert not any(text.strip() in ("2", "2 ).", ").") for text in paragraphs)
    assert paragraphs[-1].endswith(").") and "2 )." not in paragraphs[-1]


def test_text_mode_writes_kx_squared_over_two_and_images_mode_writes_the_line_image(tmp_path):
    _, document = _document(_page())
    text_path, image_path = tmp_path / "texto.docx", tmp_path / "imagens.docx"
    write_docx(document, text_path, ExamLayout(math=MathDisplay.TEXT))
    write_docx(document, image_path, ExamLayout(math=MathDisplay.IMAGES))

    assert [p.text for p in docx.Document(str(text_path)).paragraphs if p.text.strip()][-1].endswith("(Epel = kx²/2).")
    assert "<m:f>" not in _body(text_path)
    assert "<m:f>" not in _body(image_path)
    assert len(docx.Document(str(image_path)).inline_shapes) == 1
    assert not any(t.strip() in ("2", "2 ).", ").") for t in (p.text for p in docx.Document(str(image_path)).paragraphs))


def test_the_text_mode_parenthesizes_a_piece_with_a_sum_and_keeps_the_exponent():
    assert fraction_text("kx²", "2") == "kx²/2"
    assert fraction_text("n+1", "2") == "(n+1)/2"
    assert fraction_text("4", "10") == "4/10" and fraction_text("−3", "4") == "−3/4"


def test_the_fraction_xml_with_an_exponent_is_well_formed():
    ns = NS
    node = etree.fromstring(fraction_xml("kx²", "2"))
    assert node.xpath("string(m:f/m:num/m:sSup/m:e)", namespaces=ns) == "kx"
    assert node.xpath("string(m:f/m:num/m:sSup/m:sup)", namespaces=ns) == "2"
    assert node.xpath("string(m:f/m:den)", namespaces=ns) == "2"
    plain = etree.fromstring(fraction_xml("4", "10"))
    assert not plain.xpath("//m:sSup", namespaces=ns)


def test_the_closing_punctuation_stays_in_the_region_of_the_formula_it_was_in():
    paragraphs, document = _document(_page())
    [fraction] = [rid for rid, r in document.regions.items() if r.fraction]
    container = document.regions[fraction].inside
    assert container and document.regions[container].fraction is None
    runs = [run for p in paragraphs for run in p.runs if isinstance(run, RawRun)]
    tail = [run for run in runs if run.text == ")."]
    assert tail and all(run.region == container for run in tail)
    assert not any(isinstance(run, ImageRun) for p in paragraphs for run in p.runs)




def _b(key, bbox, *spans):

    return Line(key, tuple(bbox), tuple(Span(text, tuple(box), False, False, (), base) for text, box, base in spans))


def test_a_numerator_with_a_subscript_and_a_denominator_followed_by_a_period_are_one_fraction():
    text = _b((0, 0), (50.2, 118.3, 101.0, 136.5), ("Calcule", (50.2, 125.4, 83.0, 136.3), 135.0), ("D", (87.8, 118.3, 96.8, 129.2), 127.0), ("1", (96.8, 122.2, 101.0, 130.2), 129.0))
    below = _b((1, 0), (90.0, 125.4, 105.7, 144.0), ("D", (90.0, 133.1, 99.0, 144.0), 142.0), (" ", (99.0, 125.4, 102.7, 143.8), 142.0), (".", (102.7, 125.4, 105.7, 136.3), 135.0))
    [fraction] = stacked_fractions([text, below], [])

    assert (fraction.numerator, fraction.denominator) == ("D₁", "D")
    assert (fraction.end_span, fraction.denominator_spans) == (2, 1)


def test_a_greek_letter_is_a_piece_of_a_fraction():
    text = _g((0, 0), (257, 116, 338, 136), ("| = 𝜂. ", (304, 116.4, 332.2, 136.0)), ("𝜆", (332.2, 116.4, 337.9, 127.4)))
    below = _g((1, 0), (332.1, 124.1, 340.7, 143.3), ("2", (332.1, 132.2, 338.2, 143.3)))
    [fraction] = stacked_fractions([text, below], [])
    assert (fraction.numerator, fraction.denominator) == ("𝜆", "2")


def test_the_subscript_goes_inside_the_piece_in_word_and_in_text_mode():
    ns = NS
    node = etree.fromstring(fraction_xml("D₁", "D"))
    assert node.xpath("string(m:f/m:num/m:sSub/m:e)", namespaces=ns) == "D"
    assert node.xpath("string(m:f/m:num/m:sSub/m:sub)", namespaces=ns) == "1"
    assert fraction_text("D₁", "D") == "D₁/D"
