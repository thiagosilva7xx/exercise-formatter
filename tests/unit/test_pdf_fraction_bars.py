"""A fração achada pela **barra**: numerador e denominador de qualquer tamanho, com expoentes e índices.

A geometria é a medida em PDFs reais (em pontos): ``(xA + xB) / 2`` do ponto médio (LaTeX: o numerador é uma linha de
spans, com os índices A e B em fonte menor e mais baixa; o denominador é uma linha à parte; a barra é um traço de
altura 0), ``D₁ / D .`` (o ponto final divide a linha do denominador) e a soma de duas peças de um PDF do Word. Os
falsos positivos são os traços que não são fração: sublinhado, régua de resposta, linha de tabela, linha longa.
"""

import pytest

pymupdf = pytest.importorskip("pymupdf")
docx = pytest.importorskip("docx")
from lxml import etree  # noqa: E402

from exercise_formatter.domain.document import RawRun, RichRawDocument  # noqa: E402
from exercise_formatter.domain.models import Confidence, ExerciseDocument  # noqa: E402
from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector  # noqa: E402
from exercise_formatter.extraction.pdf_fraction_bars import bar_fractions, piece_text, thin_bars  # noqa: E402
from exercise_formatter.extraction.pdf_regions import Line, Span  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, fraction_text, fraction_xml, write_docx  # noqa: E402
from exercise_formatter.parsing.docx_parser import assign_region_kinds, parse_docx_document_full  # noqa: E402

NS = {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}
_PNG = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 4), False).tobytes("png")


def _render(page_number, bbox, erase=()):
    return tuple(bbox), _PNG, "png"


def _span(text, bbox, font="Carlito-Regular", size=10.0, baseline=None):
    x0, y0, x1, y1 = bbox
    return {"text": text, "font": font, "size": size, "flags": 4, "bbox": bbox, "origin": (x0, baseline if baseline is not None else y1 - 2.0)}


def _line(bbox, *spans):
    return {"bbox": bbox, "dir": (1.0, 0.0), "spans": list(spans)}


def _block(number, bbox, *lines):
    return {"type": 0, "number": number, "bbox": bbox, "lines": list(lines)}


def _bar(x0, x1, y):
    return {"rect": (x0, y, x1, y), "items": [("l", (x0, y), (x1, y))], "fill": None}


def _document(blocks, drawings, tex_roman_is_math=False):
    collector = _ImageCollector()
    paragraphs, discarded, regions = _extract_paragraphs(
        [(842, blocks, {}, drawings, 595)], collector, render=_render, tex_roman_is_math=tex_roman_is_math
    )
    rich = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, images=collector.images, discarded=discarded, regions=regions)
    exercises, preamble, sections = parse_docx_document_full(rich)
    document = ExerciseDocument(
        source_path="x.pdf", source_format="pdf", exercises=exercises, preamble=preamble, images=rich.images,
        discarded=rich.discarded, regions=assign_region_kinds(exercises, rich.regions), sections=sections,
    )
    return paragraphs, document


def _flow(paragraphs):
    return ["".join(r.text for r in p.runs if isinstance(r, RawRun)) for p in paragraphs]


STATEMENT = _block(0, (56, 150, 400, 162), _line((56, 150, 400, 162), _span("1. Determine o ponto medio de AB e confira.", (56, 150, 400, 162))))
CHOICES = [
    _block(7, (56, 260, 200, 272), _line((56, 260, 200, 272), _span("a) primeira", (56, 260, 200, 272)))),
    _block(8, (56, 280, 200, 292), _line((56, 280, 200, 292), _span("b) segunda", (56, 280, 200, 292)))),
]


def _midpoint(font_math="CMMI10", font_roman="CMR10", tail=None):

    numerator = _block(
        1, (56, 187, 137, 199),
        _line(
            (56, 187.5, 136.1, 198.9),
            _span("Ponto medio ", (56.0, 187.5, 99.0, 197.4), baseline=195.4),
            _span("x", (100.0, 187.5, 105.7, 197.4), font_math, 10.0, baseline=195.4),
            _span("A", (105.7, 191.3, 111.7, 198.3), "CMMI7", 7.0, baseline=197.2),
            _span(" +", (111.7, 187.5, 122.2, 198.9), font_roman, 10.0, baseline=195.4),
            _span(" x", (122.2, 187.5, 130.1, 197.4), font_math, 10.0, baseline=195.4),
            _span("B", (130.1, 191.3, 136.1, 198.3), "CMMI7", 7.0, baseline=197.2),
        ),
    )
    spans = [_span("2", (115.0, 201.0, 120.0, 211.0), font_roman, 10.0, baseline=209.0)]
    if tail:
        spans += [_span(tail, (139.0, 201.0, 142.0, 211.0), baseline=209.0)]
    right = 142 if tail else 120
    denominator = _block(2, (115, 201, right, 211), _line((115, 201, right, 211), *spans))
    return [STATEMENT, numerator, denominator, *CHOICES], [_bar(100.0, 136.9, 199.5)]




def _g(key, bbox, *spans):
    return Line(key, tuple(bbox), tuple(Span(text, tuple(box), False, False, (), base) for text, box, base in spans))


def test_the_named_thresholds_are_the_documented_ones():
    from exercise_formatter.extraction import pdf_fraction_bars as module

    assert module.FRACTION_BAR_MAX_THICKNESS == 1.2 and module.FRACTION_BAR_MIN_WIDTH == 3.0 and module.FRACTION_BAR_MAX_WIDTH == 200.0
    assert module.FRACTION_BAR_CENTER == 0.25 and module.FRACTION_BAR_MAX_LETTERS == 11 and module.FRACTION_BAR_STACK_ROWS == 2.0


def test_only_thin_horizontal_strokes_of_a_fraction_bar_length_are_bars():
    rules = [(0, 0, 40, 0), (0, 0, 40, 0.5), (0, 0, 40, 6), (0, 0, 2, 0), (0, 0, 300, 0), (0, 0, 0.4, 30)]
    assert thin_bars(rules) == [(0, 0, 40, 0), (0, 0, 40, 0.5)]


def test_a_numerator_of_several_pieces_with_letter_subscripts_and_its_denominator_are_one_fraction():
    num = _g(
        (0, 0), (56, 187, 136, 199),
        ("O ponto medio ", (56, 187.5, 99.0, 197.4), 195.4), ("x", (100.0, 187.5, 105.7, 197.4), 195.4), ("A", (105.7, 191.3, 111.7, 198.3), 197.2),
        (" +", (111.7, 187.5, 122.2, 198.9), 195.4), (" x", (122.2, 187.5, 130.1, 197.4), 195.4), ("B", (130.1, 191.3, 136.1, 198.3), 197.2),
    )
    den = _g((1, 0), (115, 201, 120, 211), ("2", (115.0, 201.0, 120.0, 211.0), 209.0))
    [fraction] = bar_fractions([num, den], [(100.0, 199.5, 136.9, 199.5)])

    assert (fraction.numerator, fraction.denominator) == ("x_{A} + x_{B}", "2")
    assert (fraction.span, fraction.start, fraction.end_span, fraction.last_end) == (1, 0, 5, 1)
    assert fraction.denominator_spans == 1 and fraction.bar


def test_a_stroke_with_text_on_one_side_only_is_not_a_fraction():
    rule = [(100.0, 199.5, 136.9, 199.5)]
    num = _g((0, 0), (100, 187, 137, 199), ("palavra", (100.0, 187.5, 136.0, 197.4), 195.4))
    den = _g((1, 0), (100, 201, 137, 211), ("palavra", (100.0, 201.0, 136.0, 211.0), 209.0))
    assert bar_fractions([num], rule) == [] and bar_fractions([den], rule) == []


def test_the_stroke_under_a_word_followed_by_a_long_line_of_text_is_an_underline_and_not_a_fraction():
    num = _g((0, 0), (100, 187, 137, 199), ("palavra", (100.0, 187.5, 136.0, 197.4), 195.4))
    nxt = _g((1, 0), (56, 201, 500, 211), ("outra linha de texto que passa muito da extensao do traco", (56.0, 201.0, 500.0, 211.0), 209.0))
    assert bar_fractions([num, nxt], [(100.0, 199.5, 136.0, 199.5)]) == []


def test_a_cell_edge_closed_by_vertical_strokes_is_not_a_fraction():
    num = _g((0, 0), (100, 187, 137, 199), ("123456", (100.0, 187.5, 136.0, 197.4), 195.4))
    den = _g((1, 0), (100, 201, 137, 211), ("789", (110.0, 201.0, 126.0, 211.0), 209.0))
    bar = (100.0, 199.5, 136.0, 199.5)
    assert len(bar_fractions([num, den], [bar])) == 1
    assert bar_fractions([num, den], [bar, (100.0, 190.0, 100.0, 210.0), (136.0, 190.0, 136.0, 210.0)]) == []


def test_the_rules_between_the_rows_of_a_table_are_not_fractions():
    cells = [
        _g((i, 0), (100, 187 + 14 * i, 137, 199 + 14 * i), (str(10 + i), (112.0, 187.5 + 14 * i, 124.0, 197.4 + 14 * i), 195.4 + 14 * i))
        for i in range(3)
    ]
    rules = [(100.0, 199.5 + 14 * i, 136.0, 199.5 + 14 * i) for i in range(2)]
    assert bar_fractions(cells, rules) == []


def test_a_cell_of_running_text_is_not_a_piece_of_a_fraction():
    num = _g((0, 0), (100, 187, 137, 199), ("Aprovado Sub Judice", (100.0, 187.5, 136.0, 197.4), 195.4))
    den = _g((1, 0), (100, 201, 137, 211), ("Aprovado Ampla", (100.0, 201.0, 136.0, 211.0), 209.0))
    assert bar_fractions([num, den], [(100.0, 199.5, 136.0, 199.5)]) == []


def test_the_pieces_have_to_be_centred_on_the_bar_and_the_bar_has_the_width_of_the_widest():
    num = _g((0, 0), (100, 187, 137, 199), ("12", (100.0, 187.5, 112.0, 197.4), 195.4))
    den = _g((1, 0), (100, 201, 137, 211), ("34", (112.0, 201.0, 124.0, 211.0), 209.0))
    assert bar_fractions([num, den], [(100.0, 199.5, 136.0, 199.5)]) == []
    wide = _g((0, 0), (100, 187, 137, 199), ("12", (112.0, 187.5, 124.0, 197.4), 195.4))
    assert bar_fractions([wide, den], [(100.0, 199.5, 200.0, 199.5)]) == []


def test_an_operator_has_no_script_and_the_degree_sign_is_not_an_exponent():
    spans = [Span("10", (0, 0, 10, 10), False, False, (), 8.0), Span("p", (10, 3, 15, 8), False, False, (), 6.0), Span(" −", (15, 0, 22, 10), False, False, (), 8.0), Span("1", (22, 4, 26, 10), False, False, (), 9.5)]
    assert piece_text(spans) == "10^{p} −1"
    degree = [Span("110", (0, 0, 18, 10), False, False, (), 8.0), Span("◦", (18, 0, 22, 5), False, False, (), 4.0)]
    assert piece_text(degree) == "110°"




def test_the_midpoint_fraction_is_rebuilt_with_letter_subscripts_and_leaves_no_loose_line():
    blocks, drawings = _midpoint(font_math="Carlito-Regular", font_roman="Carlito-Regular")
    paragraphs, document = _document(blocks, drawings)

    [region] = [r for r in document.regions.values() if r.fraction]
    assert region.fraction == ("x_{A} + x_{B}", "2") and region.alt_text == "(x_A + x_B)/2"
    flow = [text for text in _flow(paragraphs) if text.strip()]
    assert "2" not in [t.strip() for t in flow]
    assert any(t.endswith("(xA + xB)/2") for t in flow)
    [exercise] = document.exercises
    assert exercise.confidence == Confidence.MEDIUM and any("fração(ões) empilhada(s)" in i for i in exercise.issues)


def test_word_writes_the_subscripts_inside_the_numerator_and_text_mode_writes_the_parenthesized_division(tmp_path):
    blocks, drawings = _midpoint(font_math="Carlito-Regular", font_roman="Carlito-Regular")
    _, document = _document(blocks, drawings)
    auto, text = tmp_path / "auto.docx", tmp_path / "texto.docx"
    write_docx(document, auto)
    write_docx(document, text, ExamLayout(math=MathDisplay.TEXT))

    body = etree.fromstring(docx.Document(str(auto)).element.xml.encode("utf-8"))
    assert len(body.xpath("//m:f", namespaces=NS)) == 1
    assert [e.strip() for e in body.xpath("//m:f/m:num/m:sSub/m:e/m:r/m:t/text()", namespaces=NS)] == ["x", "x"]
    assert body.xpath("//m:f/m:num/m:sSub/m:sub/m:r/m:t/text()", namespaces=NS) == ["A", "B"]
    assert body.xpath("normalize-space(//m:f/m:den)", namespaces=NS) == "2"
    assert any("(x_A + x_B)/2" in p.text for p in docx.Document(str(text)).paragraphs)


def test_a_fraction_inside_a_formula_that_only_looked_stacked_becomes_native_math_in_word(tmp_path):

    blocks, drawings = _midpoint()
    paragraphs, document = _document(blocks, drawings, tex_roman_is_math=True)

    [fraction_id] = [rid for rid, r in document.regions.items() if r.fraction]
    container = document.regions[document.regions[fraction_id].inside]
    assert container.unresolved == ()
    path = tmp_path / "saida.docx"
    write_docx(document, path)
    assert len(etree.fromstring(docx.Document(str(path)).element.xml.encode("utf-8")).xpath("//m:f", namespaces=NS)) == 1
    assert len(docx.Document(str(path)).inline_shapes) == 0


def test_a_piece_that_did_not_resolve_is_not_rebuilt_and_the_whole_line_goes_as_an_image(tmp_path):
    blocks, drawings = _midpoint(font_math="Carlito-Regular", font_roman="Carlito-Regular")
    blocks[1]["lines"][0]["spans"][1]["text"] = "x�"
    paragraphs, document = _document(blocks, drawings)

    assert not [r for r in document.regions.values() if r.fraction]
    [region] = [r for r in document.regions.values() if r.unresolved]
    assert "U+FFFD" in region.unresolved and "estrutura empilhada" in region.unresolved
    assert "2" not in [t.strip() for t in _flow(paragraphs) if t.strip()]
    path = tmp_path / "saida.docx"
    write_docx(document, path)
    assert "<m:f>" not in docx.Document(str(path)).element.xml and len(docx.Document(str(path)).inline_shapes) == 1
    [exercise] = document.exercises
    assert any("texto não resolvido" in issue for issue in exercise.issues)


def test_the_period_that_shares_the_denominator_line_goes_back_to_the_flow():
    blocks, drawings = _midpoint(font_math="Carlito-Regular", font_roman="Carlito-Regular", tail=".")
    paragraphs, document = _document(blocks, drawings)
    assert [r.fraction for r in document.regions.values() if r.fraction] == [("x_{A} + x_{B}", "2")]
    assert any(t.endswith("(xA + xB)/2.") for t in _flow(paragraphs))


def test_a_subscript_numerator_with_a_denominator_that_ends_in_a_period():
    numerator = _block(
        1, (50, 118, 101, 136),
        _line(
            (50.2, 118.3, 101.0, 136.5),
            _span("Calcule ", (50.2, 125.4, 87.8, 136.3), size=10.9, baseline=134.0),
            _span("D", (87.8, 118.3, 96.8, 129.2), "LMMathItal", 10.9, baseline=127.0),
            _span("1", (96.8, 122.2, 101.0, 130.2), "LMMathItal", 8.0, baseline=129.0),
        ),
    )
    denominator = _block(
        2, (90, 125, 106, 144),
        _line(
            (90.0, 125.4, 105.7, 144.0),
            _span("D", (90.0, 133.1, 99.0, 144.0), "LMMathItal", 10.9, baseline=142.0),
            _span(" ", (99.0, 125.4, 102.7, 143.8), baseline=142.0),
            _span(".", (102.7, 125.4, 105.7, 136.3), baseline=134.0),
        ),
    )
    statement = _block(0, (30, 100, 400, 112), _line((30, 100, 400, 112), _span("1. Seja D a area.", (30, 100, 400, 112))))
    paragraphs, document = _document([statement, numerator, denominator, *CHOICES], [_bar(87.8, 101.5, 131.4)], tex_roman_is_math=True)

    assert [r.fraction for r in document.regions.values() if r.fraction] == [("D₁", "D")]
    flow = [t for t in _flow(paragraphs) if t.strip()]
    assert any(t.endswith("Calcule D1/D.") for t in flow) and "D ." not in [t.strip() for t in flow]


def test_a_fraction_of_two_plain_pieces_from_a_word_pdf_in_text_mode(tmp_path):
    numerator = _block(
        1, (100, 187, 137, 199),
        _line((100, 187.5, 136.1, 198.9), _span("2", (100.0, 187.5, 105.7, 197.4)), _span(" +", (105.7, 187.5, 116.2, 198.9)), _span(" 8", (116.2, 187.5, 124.1, 197.4))),
    )
    denominator = _block(2, (108, 201, 116, 211), _line((108, 201, 116, 211), _span("2", (110.0, 201.0, 115.0, 211.0))))
    _, document = _document([STATEMENT, numerator, denominator, *CHOICES], [_bar(100.0, 124.1, 199.5)])
    path = tmp_path / "texto.docx"
    write_docx(document, path, ExamLayout(math=MathDisplay.TEXT))
    assert [r.fraction for r in document.regions.values() if r.fraction] == [("2 + 8", "2")]
    assert any("(2 + 8)/2" in p.text for p in docx.Document(str(path)).paragraphs)


def test_an_underline_a_ruler_and_a_table_edge_on_a_page_leave_the_text_untouched():
    word = _block(1, (100, 187, 137, 199), _line((100, 187.5, 136.0, 198.9), _span("palavra", (100.0, 187.5, 136.0, 197.4))))
    tail = _block(2, (56, 400, 500, 412), _line((56, 400, 500, 412), _span("uma linha longa de texto bem abaixo do traco do sublinhado", (56, 400, 500, 412))))
    drawings = [_bar(100.0, 136.0, 199.5), _bar(56.0, 500.0, 330.0)]
    paragraphs, document = _document([STATEMENT, word, tail, *CHOICES], drawings)
    assert not [r for r in document.regions.values() if r.fraction or r.unresolved]


def test_the_fraction_xml_with_letter_scripts_is_well_formed_and_the_old_unicode_ones_still_work():
    node = etree.fromstring(fraction_xml("x_{A} + x_{B}", "2^{n+1}"))
    assert node.xpath("count(m:f/m:num/m:sSub)", namespaces=NS) == 2
    assert node.xpath("string(m:f/m:den/m:sSup/m:sup)", namespaces=NS) == "n+1"
    assert node.xpath("string(m:f/m:den/m:sSup/m:e)", namespaces=NS) == "2"
    old = etree.fromstring(fraction_xml("kx²", "D₁"))
    assert old.xpath("string(m:f/m:num/m:sSup/m:e)", namespaces=NS) == "kx" and old.xpath("string(m:f/m:den/m:sSub/m:sub)", namespaces=NS) == "1"
    assert fraction_text("x_{A} + x_{B}", "2") == "(x_A + x_B)/2" and fraction_text("kx²", "2") == "kx²/2" and fraction_text("a b", "c") == "(a b)/c"




def test_the_slash_and_the_parentheses_are_in_the_text_and_marked_as_added_by_the_reconstruction():
    blocks, drawings = _midpoint(font_math="Carlito-Regular", font_roman="Carlito-Regular")
    paragraphs, document = _document(blocks, drawings)
    runs = [run for paragraph in paragraphs for run in paragraph.runs if isinstance(run, RawRun)]
    assert [run.text for run in runs if run.generated] == ["(", ")", "/"]
    from exercise_formatter.pipeline.json_export import document_to_dict

    payload = document_to_dict(document)
    assert "(xA + xB)/2" in payload["exercises"][0]["raw_text"]
    [region] = [r for r in payload["regions"].values() if r.get("fraction")]
    assert region["fraction"] == ["x_{A} + x_{B}", "2"] and region["alt_text"] == "(x_A + x_B)/2"


def test_one_term_pieces_have_a_bare_slash_and_a_sign_in_front_is_not_a_second_term():
    from exercise_formatter.domain.models import needs_parentheses

    assert not needs_parentheses("kx²") and not needs_parentheses("−3") and not needs_parentheses("D₁")
    assert needs_parentheses("n+1") and needs_parentheses("xA + xB") and needs_parentheses("x_{A} + x_{B}")


def test_a_denominator_with_two_terms_gets_parentheses_too():
    numerator = _block(1, (56, 187, 137, 199), _line((56, 187.5, 136.1, 198.9), _span("a", (100.0, 187.5, 118.0, 197.4))))
    denominator = _block(
        2, (100, 201, 137, 211),
        _line((100, 201, 137, 211), _span("b", (100.0, 201.0, 106.0, 211.0)), _span(" + c", (106.0, 201.0, 136.0, 211.0))),
    )
    paragraphs, document = _document([STATEMENT, numerator, denominator, *CHOICES], [_bar(100.0, 136.0, 199.5)])
    assert [r.fraction for r in document.regions.values() if r.fraction] == [("a", "b + c")]
    assert any("a/(b + c)" in text for text in _flow(paragraphs))




def _mixed_number(gap_text):
    numerator = _block(
        1, (56, 187, 142, 199),
        _line(
            (56, 187.5, 142.0, 198.9),
            _span("Resposta:" + gap_text, (56.0, 187.5, 99.0, 197.4), baseline=195.4),
            _span("2", (99.0, 187.5, 106.0, 197.4), baseline=195.4),
            _span("1", (106.0, 187.5, 112.0, 197.4), baseline=195.4),
        ),
    )
    denominator = _block(2, (106, 201, 112, 211), _line((106, 201, 112, 211), _span("2", (106.0, 201.0, 112.0, 211.0), baseline=209.0)))
    return [STATEMENT, numerator, denominator, *CHOICES], [_bar(106.0, 112.0, 199.5)]


@pytest.mark.parametrize("gap", ["", " "])
def test_a_mixed_number_keeps_the_space_between_the_integer_and_the_fraction_in_the_json_and_in_text_mode(tmp_path, gap):
    blocks, drawings = _mixed_number(gap)
    paragraphs, document = _document(blocks, drawings)
    assert [r.fraction for r in document.regions.values() if r.fraction] == [("1", "2")]
    flow = " ".join(_flow(paragraphs))
    assert "2 1/2" in flow and "21/2" not in flow
    path = tmp_path / "misto.docx"
    write_docx(document, path, ExamLayout(math=MathDisplay.TEXT))
    assert any("2 1/2" in p.text for p in docx.Document(str(path)).paragraphs)
