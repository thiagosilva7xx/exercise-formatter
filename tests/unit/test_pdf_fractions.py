"""Frações empilhadas em fonte comum (P4 de um teste real): ``4`` sobre ``10`` nas alternativas de uma lista
de revisão, que o PDF entrega como "a) 4" e, num parágrafo à parte, "10". A geometria
(``extraction/pdf_fractions``), sem PDF; a leitura de um PDF gerado por código; e a saída do Word (fração
nativa, ``a/b`` em "só texto", imagem em "imagens") com o JSON e o texto original preservados."""

import pytest

from exercise_formatter.extraction import pdf_fractions as F
from exercise_formatter.extraction.pdf_regions import Line, Span
from exercise_formatter.extraction.pdf_fractions import stacked_fractions


def _line(key, bbox, text):
    return Line(key, bbox, (Span(text, bbox, False),))


def _bar(x0, x1, y):
    return (x0, y, x1, y + 0.5)


def _alternative(index, label, numerator, denominator, x=309.0, y=625.0):

    width = 4.7 * len(label + numerator) + 4.0
    line = _line((index * 2, 0), (x, y, x + width, y + 13), f"{label} {numerator}")
    nx0 = x + width - 4.4 * len(numerator)
    centre = (nx0 + x + width) / 2
    half = 2.2 * len(denominator) + 1
    den = _line((index * 2 + 1, 0), (centre - half, y + 8, centre + half, y + 16), denominator)
    return line, den, _bar(centre - half, centre + half, y + 7)




def test_the_four_fractions_of_question_26_are_found_with_their_bars():
    parts = [_alternative(i, f"{label})", n, d, x=309 + 40 * i) for i, (label, n, d) in enumerate(
        [("a", "4", "10"), ("b", "4", "9"), ("c", "44", "100"), ("d", "40", "9")]
    )]
    lines = [piece for line, den, _bar_ in parts for piece in (line, den)]
    found = stacked_fractions(lines, [bar for _l, _d, bar in parts])

    assert [(f.numerator, f.denominator, f.bar) for f in found] == [
        ("4", "10", True), ("4", "9", True), ("44", "100", True), ("40", "9", True),
    ]
    first = found[0]
    assert first.numerator_line == (0, 0) and first.denominator_line == (1, 0) and (first.start, first.end) == (3, 4)


def test_a_short_line_alone_over_another_is_a_fraction_when_close_and_centered():
    numerator = _line((0, 0), (100, 100, 108, 110), "3")
    denominator = _line((1, 0), (100, 106, 108, 114), "5")
    [fraction] = stacked_fractions([numerator, denominator], [])
    assert (fraction.numerator, fraction.denominator, fraction.bar) == ("3", "5", False)


def test_without_a_bar_the_denominator_has_to_be_close_with_a_bar_it_may_be_farther():
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    near = _line((1, 0), (100, 108, 108, 116), "5")
    far = _line((1, 0), (100, 116, 108, 124), "5")
    assert len(stacked_fractions([numerator, near], [])) == 1
    assert stacked_fractions([numerator, far], []) == []
    [with_bar] = stacked_fractions([numerator, far], [_bar(98, 110, 115)])
    assert with_bar.bar


def test_two_normal_lines_of_a_list_are_not_a_fraction():

    one = _line((0, 0), (100, 100, 108, 112), "1")
    two = _line((1, 0), (100, 114, 108, 126), "2")
    assert stacked_fractions([one, two], []) == []


def test_pieces_that_are_not_centered_are_not_fused():
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    left_over = _line((1, 0), (112, 106, 120, 114), "5")
    assert stacked_fractions([numerator, left_over], []) == []
    half = _line((2, 0), (104, 106, 124, 114), "55555")
    assert stacked_fractions([numerator, half], []) == []


def test_a_denominator_bigger_than_the_line_of_the_numerator_is_not_a_fraction():
    numerator = _line((0, 0), (100, 100, 108, 108), "3")
    big = _line((1, 0), (100, 104, 108, 118), "5")
    assert stacked_fractions([numerator, big], []) == []


@pytest.mark.parametrize("text", ["81.", "a)", "1)", "5.", "(3)", "1234567", "texto longo"])
def test_markers_punctuated_and_long_pieces_are_never_pieces_of_a_fraction(text):
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    denominator = _line((1, 0), (100, 106, 100 + 4.4 * len(text), 114), text)
    assert stacked_fractions([numerator, denominator], []) == []
    assert stacked_fractions([_line((0, 0), (100, 100, 100 + 4.4 * len(text), 112), text), _line((1, 0), (100, 106, 108, 114), "5")], []) == []


def test_three_stacked_pieces_are_a_list_and_not_a_fraction():
    a = _line((0, 0), (100, 100, 108, 110), "10")
    b = _line((1, 0), (100, 106, 108, 114), "20")
    c = _line((2, 0), (100, 112, 108, 120), "30")
    assert stacked_fractions([a, b, c], []) == []


def test_a_numerator_with_two_possible_denominators_is_ambiguous():
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    first = _line((1, 0), (100, 106, 108, 114), "5")
    second = _line((2, 0), (100, 107, 108, 115), "7")
    assert stacked_fractions([numerator, first, second], []) == []


def test_the_skipped_lines_are_left_alone():
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    denominator = _line((1, 0), (100, 106, 108, 114), "5")
    assert stacked_fractions([numerator, denominator], [], skip={(1, 0)}) == []


def test_the_numerator_can_be_a_word_in_the_middle_of_a_line():
    line = Line((0, 0), (50, 100, 150, 112), (Span("calcule 3 hoje", (50, 100, 150, 112), False),))
    denominator = _line((1, 0), (107, 108, 115, 116), "5")
    [fraction] = stacked_fractions([line, denominator], [])
    assert (fraction.numerator, fraction.start, fraction.end) == ("3", 8, 9)


def test_the_named_thresholds_are_the_documented_ones():
    assert (F.FRACTION_MAX_CHARS, F.FRACTION_ALIGNMENT) == (6, 0.25)
    assert (F.FRACTION_MIN_SHIFT, F.FRACTION_MAX_SHIFT, F.FRACTION_MAX_SHIFT_BAR) == (0.3, 0.9, 1.4)




def _pdf(tmp_path, name="fracoes.pdf", extra=None):

    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "Questão 01: Qual é essa fração do problema?", fontsize=11, fontname="helv")
    y = 140
    for label, numerator, denominator in (("a)", "4", "10"), ("b)", "4", "9"), ("c)", "44", "100"), ("d)", "40", "9")):
        head = pymupdf.get_text_length(f"{label} ", fontsize=11, fontname="helv")
        width = pymupdf.get_text_length(numerator, fontsize=11, fontname="helv")
        small = pymupdf.get_text_length(denominator, fontsize=7.6, fontname="helv")
        centre = 72 + head + width / 2
        page.insert_text((72, y), f"{label} {numerator}", fontsize=11, fontname="helv")
        page.insert_text((centre - small / 2, y + 8), denominator, fontsize=7.6, fontname="helv")
        page.draw_line((centre - 6, y + 2.5), (centre + 6, y + 2.5), width=0.5)
        y += 34
    if extra:
        extra(page, y)
    path = tmp_path / name
    doc.save(path)
    return path


def _statement_and_alternatives(document):
    [exercise] = document.exercises
    return exercise


def test_the_pdf_fractions_are_one_region_each_with_their_text_in_the_flow(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    document = run_file(_pdf(tmp_path))
    exercise = _statement_and_alternatives(document)

    assert [(r.fraction, r.alt_text, r.mode.value) for r in document.regions.values()] == [
        (("4", "10"), "4/10", "inline"), (("4", "9"), "4/9", "inline"),
        (("44", "100"), "44/100", "inline"), (("40", "9"), "40/9", "inline"),
    ]
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D"]
    texts = ["".join(b.text for b in a.blocks if hasattr(b, "text")).split() for a in exercise.alternatives]
    assert texts == [["4/10"], ["4/9"], ["44/100"], ["40/9"]]
    assert all(getattr(b, "region", None) for a in exercise.alternatives for b in a.blocks if b.text.strip())


def test_each_fraction_exercise_is_flagged_with_medium_confidence(tmp_path):
    from exercise_formatter.domain.models import Confidence
    from exercise_formatter.parsing.docx_parser import fractions_issue  # noqa: F401
    from exercise_formatter.pipeline.pipeline import run_file

    exercise = _statement_and_alternatives(run_file(_pdf(tmp_path)))
    assert exercise.confidence == Confidence.MEDIUM
    assert any(issue.startswith("4 fração(ões) empilhada(s) em fonte comum") and "4/10" in issue for issue in exercise.issues)


def test_the_json_keeps_the_fraction_and_the_original_text(tmp_path):
    from exercise_formatter.pipeline.json_export import document_to_dict
    from exercise_formatter.pipeline.pipeline import run_file

    payload = document_to_dict(run_file(_pdf(tmp_path)))
    region = payload["regions"]["region1"]
    assert region["fraction"] == ["4", "10"] and region["text"] == "4\n10" and region["alt_text"] == "4/10"
    blocks = payload["exercises"][0]["alternatives"][0]["blocks"]
    assert [b["text"] for b in blocks if b["text"].strip()] == ["4", "/", "10"] and blocks[0]["region"] == "region1"


def test_a_region_that_is_not_a_fraction_has_no_fraction_key_in_the_json():
    from exercise_formatter.domain.models import Region, RegionKind, RegionMode
    from exercise_formatter.pipeline.json_export import _region_to_dict

    region = Region(RegionKind.FIGURE, RegionMode.DISPLAY, 1, (0, 0, 1, 1), "", "")
    assert "fraction" not in _region_to_dict(region)


def _omml(path):
    docx = pytest.importorskip("docx")
    return docx.Document(str(path)).element.body.xml


def test_word_writes_a_native_fraction_in_the_automatic_mode(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    path = tmp_path / "saida.docx"
    write_docx(run_file(_pdf(tmp_path)), path)
    xml = _omml(path)

    assert xml.count("<m:f>") == 4 and xml.count("<m:num>") == 4 and xml.count("<m:den>") == 4
    assert "<m:t>44</m:t>" in xml and "<m:t>100</m:t>" in xml
    labels = [p.text for p in docx.Document(str(path)).paragraphs if p.text.strip()]
    assert labels[1:] == ["a) ", "b) ", "c) ", "d) "]


def test_word_writes_a_slash_text_in_the_text_only_mode_and_the_image_in_the_images_mode(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    document = run_file(_pdf(tmp_path))
    text_path, image_path = tmp_path / "texto.docx", tmp_path / "imagem.docx"
    write_docx(document, text_path, ExamLayout(math=MathDisplay.TEXT))
    write_docx(document, image_path, ExamLayout(math=MathDisplay.IMAGES))

    assert [p.text for p in docx.Document(str(text_path)).paragraphs if p.text.strip()][1:] == [
        "a) 4/10", "b) 4/9", "c) 44/100", "d) 40/9",
    ]
    assert "<m:f>" not in _omml(text_path)
    assert "<m:f>" not in _omml(image_path) and len(docx.Document(str(image_path)).inline_shapes) == 4


def test_the_fraction_xml_is_escaped_and_well_formed():
    from lxml import etree

    from exercise_formatter.output.docx_writer import fraction_xml

    node = etree.fromstring(fraction_xml("a<b", "x&y"))
    ns = {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}
    assert node.xpath("string(m:f/m:num)", namespaces=ns) == "a<b" and node.xpath("string(m:f/m:den)", namespaces=ns) == "x&y"


def test_unaligned_pieces_a_marker_and_a_list_of_numbers_are_not_fused(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    def extra(page, y):
        page.insert_text((72, y + 10), "e ainda 7", fontsize=11, fontname="helv")
        page.insert_text((250, y + 18), "9", fontsize=7.6, fontname="helv")
        for i in range(3):
            page.insert_text((400, y + 60 + 14 * i), str(i + 1), fontsize=11, fontname="helv")
        page.insert_text((72, y + 120), "81.", fontsize=11, fontname="helv")
        page.insert_text((72, y + 128), "5", fontsize=7.6, fontname="helv")

    document = run_file(_pdf(tmp_path, "sem_fracao.pdf", extra))
    assert [r.fraction for r in document.regions.values()] == [("4", "10"), ("4", "9"), ("44", "100"), ("40", "9")]




@pytest.mark.parametrize("sign", ["+", "-", "−"])
def test_a_sign_alone_is_not_a_piece_of_a_fraction(sign):
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    assert stacked_fractions([numerator, _line((1, 0), (100, 106, 108, 114), sign)], []) == []
    assert stacked_fractions([_line((0, 0), (100, 100, 108, 112), sign), _line((1, 0), (100, 106, 108, 114), "5")], []) == []


def test_two_words_that_both_fit_over_the_denominator_are_ambiguous():
    line = Line((0, 0), (100, 100, 110, 112), (Span("3 4", (100, 100, 110, 112), False),))
    denominator = _line((1, 0), (98, 106, 112, 114), "ab")
    assert stacked_fractions([line, denominator], []) == []


@pytest.mark.parametrize(
    "rule",
    [
        (98, 113, 110, 118),
        (98, 130, 110, 130.5),
        (0, 115, 300, 115.5),
        (300, 115, 308, 115.5),
    ],
)
def test_only_a_short_thin_bar_between_the_pieces_widens_the_limit(rule):
    numerator = _line((0, 0), (100, 100, 108, 112), "3")
    far = _line((1, 0), (100, 116, 108, 124), "5")
    assert stacked_fractions([numerator, far], [rule]) == []
    assert len(stacked_fractions([numerator, far], [_bar(98, 110, 115)])) == 1


def test_splitting_a_span_keeps_the_unmapped_positions_and_the_restored_once():
    from exercise_formatter.extraction.pdf import _merge_fractions
    from exercise_formatter.extraction.pdf_reflow import PdfLine, PdfSpan

    span = PdfSpan(text="a) 4 b\ufffdc", restored=("fi",), unmapped_offsets=(6,))
    denominator = PdfLine(spans=(PdfSpan(text="10"),))
    merged = _merge_fractions(PdfLine(spans=(span,)), [(0, 3, 4, "region9", (1, 0))], lambda key: denominator)

    assert [(s.text, s.region) for s in merged.spans] == [
        ("a) ", None), ("4", "region9"), ("/", "region9"), ("10", "region9"), (" b\ufffdc", None),
    ]
    assert sum(len(s.restored) for s in merged.spans) == 1 and merged.spans[0].restored == ("fi",)
    assert [s.unmapped_offsets for s in merged.spans] == [(), (), (), (), (2,)]
    assert merged.text == "a) 4/10 b\ufffdc"


def test_the_labels_of_a_figure_are_not_taken_for_a_fraction(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.pipeline.pipeline import run_file

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "Questão 01: Observe a figura e responda.", fontsize=11, fontname="helv")
    shape = page.new_shape()
    shape.draw_rect(pymupdf.Rect(200, 300, 300, 360))
    shape.finish(fill=(0.7, 0.85, 1.0), color=(0, 0, 0))
    shape.draw_circle(pymupdf.Point(250, 330), 12)
    shape.finish(fill=(1, 0.5, 0.5), color=(0, 0, 0))
    shape.commit()
    page.insert_text((248, 326), "1", fontsize=11, fontname="helv")
    page.insert_text((248, 334), "2", fontsize=7.6, fontname="helv")
    page.insert_text((72, 420), "a) um", fontsize=11, fontname="helv")
    page.insert_text((72, 436), "b) dois", fontsize=11, fontname="helv")
    path = tmp_path / "rotulos.pdf"
    doc.save(path)

    document = run_file(path)
    assert [r.kind.value for r in document.regions.values()] == ["figure"]
    assert all(r.fraction is None for r in document.regions.values())


def test_repeated_page_elements_are_not_taken_for_a_fraction(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.pipeline.pipeline import run_file

    doc = pymupdf.open()
    for number in range(4):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"Questão {number + 1:02d}: Quanto vale a soma pedida?", fontsize=11, fontname="helv")
        page.insert_text((72, 140), "a) um", fontsize=11, fontname="helv")
        page.insert_text((72, 156), "b) dois", fontsize=11, fontname="helv")
        page.insert_text((300, 800), "5", fontsize=11, fontname="helv")
        page.insert_text((300, 808), "x", fontsize=7.6, fontname="helv")
    path = tmp_path / "rodape.pdf"
    doc.save(path)

    document = run_file(path)
    assert document.discarded and not document.regions


def test_an_inline_region_that_is_not_a_fraction_is_not_reported_as_one():
    from exercise_formatter.domain.models import Region, RegionKind, RegionMode, TextBlock
    from exercise_formatter.parsing.docx_parser import _fraction_regions

    formula = Region(RegionKind.FORMULA, RegionMode.INLINE, 1, (0, 0, 1, 1), "x", "x")
    fraction = Region(RegionKind.FORMULA, RegionMode.INLINE, 1, (0, 0, 1, 1), "1\n2", "1/2", fraction=("1", "2"))
    blocks = [TextBlock(text="x", region="r1"), TextBlock(text="1", region="r2"), TextBlock(text="2", region="r2")]
    assert _fraction_regions(blocks, {"r1": formula, "r2": fraction}) == [fraction]
