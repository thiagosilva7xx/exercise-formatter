"""Recortes de figura vetorial (etapa 2): a geometria
(``extraction/pdf_regions.figure_regions``), sem PDF, e o caminho inteiro com o
fixture gerado por código (``test_vector_figures.pdf``)."""

import sys
from pathlib import Path

import pytest

from exercise_formatter.extraction.pdf_regions import Drawing, Line, Span, figure_regions

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_vector_figures.pdf"
PAGE_HEIGHT = 842.0


def _line(key, bbox, text, math=False):
    return Line(key, bbox, (Span(text, bbox, math),))


def _shape(x0, y0, x1, y1, closed=False, straight=False, horizontal=0, vertical=0):
    return Drawing((x0, y0, x1, y1), closed, straight, horizontal, vertical)


def _segment_h(x0, x1, y):
    return Drawing((x0, y, x1, y), False, True, 1, 0)


def _segment_v(x, y0, y1):
    return Drawing((x, y0, x, y1), False, True, 0, 1)


TRIANGLE = _shape(200, 220, 320, 300)




def test_a_closed_shape_with_text_and_nothing_else_inside_is_a_frame():
    title = _line((0, 0), (90, 130, 300, 142), "Lista de Geometria")
    box = _shape(72, 110, 523, 160, closed=True)
    assert figure_regions([title], [box], PAGE_HEIGHT) == []


def test_a_closed_shape_with_text_and_a_drawing_inside_is_not_a_frame():
    label = _line((0, 0), (250, 260, 258, 272), "P")
    box = _shape(190, 210, 330, 310, closed=True)
    [figure] = figure_regions([label], [box, TRIANGLE], PAGE_HEIGHT)
    assert figure.drawings == [0, 1]


def test_drawings_in_the_margin_band_are_page_elements():
    header_rule = _segment_h(72, 523, 50)
    footer_box = _shape(72, 790, 523, 800, closed=True)
    assert figure_regions([], [header_rule, footer_box], PAGE_HEIGHT) == []


def test_an_underline_drawn_in_pieces_is_not_a_figure():
    word = Line((0, 0), (72, 520, 300, 532), (Span("Leia o texto ", (72, 520, 150, 532), False),
                                              Span("sublinhado", (150, 520, 210, 532), False)))
    pieces = [_segment_h(150, 180, 533), _segment_h(180, 210, 533)]
    assert figure_regions([word], pieces, PAGE_HEIGHT) == []


def test_an_underline_inside_a_box_does_not_stop_it_from_being_a_frame():

    text = Line((0, 0), (100, 120, 450, 132), (Span("Material do Portal da OBMEP. ", (100, 120, 300, 132), False),
                                              Span("Recorrências - Parte 1", (300, 120, 420, 132), False)))
    box = _shape(80, 110, 500, 150, closed=True)
    pieces = [_segment_h(300, 340, 133), _segment_h(340, 380, 133), _segment_h(380, 420, 133)]
    assert figure_regions([text], [box, *pieces], PAGE_HEIGHT) == []


def test_a_short_stroke_under_a_long_line_is_not_an_underline():

    numbers = Line((0, 0), (250, 185, 390, 197), (Span("0 1 2 1 2 7 8 1", (250, 185, 390, 197), True),))
    dots = [_shape(x, 196, x + 5, 201, closed=True) for x in (255, 275, 300, 320)]
    segments = [_segment_h(257, 277, 198.5), _segment_h(302, 322, 198.5)]
    [figure] = figure_regions([numbers], [*segments, *dots], PAGE_HEIGHT)
    assert set(figure.drawings) == set(range(6))


def test_a_lone_rule_or_a_dot_is_not_a_figure():
    assert figure_regions([], [_segment_h(100, 400, 300)], PAGE_HEIGHT) == []
    assert figure_regions([], [_shape(100, 300, 104, 304, closed=True)], PAGE_HEIGHT) == []


def test_a_number_line_with_dots_is_a_figure():
    line = _segment_h(250, 380, 300)
    dots = [_shape(x, 297.5, x + 5, 302.5, closed=True) for x in (248, 378)]
    assert len(figure_regions([], [line, *dots], PAGE_HEIGHT)) == 1


def test_a_drawing_that_is_already_an_image_or_a_formula_is_skipped():
    border = _shape(198, 608, 282, 652)
    assert figure_regions([], [border], PAGE_HEIGHT, images=[(200, 610, 280, 650)]) == []
    root = _shape(300, 100, 340, 120)
    assert figure_regions([], [root], PAGE_HEIGHT, formulas=[(290, 95, 350, 125)]) == []


def test_what_a_formula_took_is_not_a_figure():
    assert figure_regions([], [TRIANGLE], PAGE_HEIGHT, used={0}) == []




def test_parts_side_by_side_are_one_figure():

    triangles = [_shape(x, 450, x + 25, 518) for x in (200, 260, 320)]
    [figure] = figure_regions([], triangles, PAGE_HEIGHT)
    assert figure.drawings == [0, 1, 2]


def test_parts_stacked_are_one_figure():

    rows = [_shape(250, y, 380, y + 5) for y in (130, 162, 194)]
    [figure] = figure_regions([], rows, PAGE_HEIGHT)
    assert figure.drawings == [0, 1, 2]


def test_prose_between_two_drawings_keeps_them_apart():
    rows = [_shape(250, 130, 380, 135), _shape(250, 165, 380, 170)]
    prose = _line((0, 0), (100, 142, 500, 154), "um parágrafo de texto entre as duas figuras")
    assert len(figure_regions([prose], rows, PAGE_HEIGHT)) == 2




def test_labels_inside_and_close_to_the_figure_belong_to_it():
    inside = _line((0, 0), (256, 268, 264, 280), "P")
    beside = _line((0, 1), (326, 252, 338, 264), "r1")
    below = _line((0, 2), (252, 306, 266, 318), "(i)")
    far = _line((0, 3), (400, 252, 412, 264), "r9")
    [figure] = figure_regions([inside, beside, below, far], [TRIANGLE], PAGE_HEIGHT)

    assert {line.text for line in figure.members} == {"P", "r1", "(i)"}
    assert figure.bbox[2] >= 338 and figure.bbox[3] >= 318


def test_a_label_pulls_its_neighbour():

    first = _line((0, 0), (250, 302, 300, 312), "0 1 2 1")
    second = _line((0, 1), (250, 315, 300, 325), "9 9 3")
    [figure] = figure_regions([first, second], [_shape(250, 290, 380, 300)], PAGE_HEIGHT)
    assert {line.text for line in figure.members} == {"0 1 2 1", "9 9 3"}


def test_a_long_line_only_if_it_is_whole_inside_the_figure():

    crossing = _line((0, 0), (85, 448, 365, 460), "Quantos palitos formam o lado desse triângulo?")
    [figure] = figure_regions([crossing], [_shape(200, 450, 396, 518)], PAGE_HEIGHT)
    assert figure.members == []

    within = _line((0, 0), (210, 260, 310, 272), "um texto longo dentro")
    [figure] = figure_regions([within], [TRIANGLE], PAGE_HEIGHT)
    assert figure.members == [within]


def test_a_short_piece_of_a_sentence_is_not_a_label():

    sentence = _line((0, 0), (85, 112, 210, 124), "Note que a1 = 2")
    piece = _line((0, 1), (260, 112, 300, 124), "a2 = 5.")
    [figure] = figure_regions([sentence, piece], [_shape(255, 126, 330, 140)], PAGE_HEIGHT)
    assert figure.members == []




def _grid(cells):
    lines = [_segment_h(200, 320, y) for y in (410, 430, 450)] + [_segment_v(x, 410, 450) for x in (200, 260, 320)]
    texts = [_line((0, i), (x, y, x + 8, y + 10), t) for i, (x, y, t) in enumerate(cells)]
    return figure_regions(texts, lines, PAGE_HEIGHT)


def test_a_grid_of_straight_lines_with_text_is_possibly_a_table():
    [figure] = _grid([(225, 414, "x"), (285, 414, "1"), (225, 434, "y"), (285, 434, "2")])
    assert figure.possible_table


def test_a_grid_with_little_text_is_just_a_figure():
    [figure] = _grid([(225, 414, "x")])
    assert not figure.possible_table


def test_a_grid_with_a_curve_is_not_a_table():
    lines = [_segment_h(200, 320, y) for y in (410, 430, 450)] + [_segment_v(x, 410, 450) for x in (200, 260, 320)]
    circle = _shape(250, 415, 270, 435)
    texts = [_line((0, i), (x, y, x + 8, y + 10), t) for i, (x, y, t) in
             enumerate([(225, 414, "x"), (285, 414, "1"), (225, 434, "y"), (285, 434, "2")])]
    [figure] = figure_regions(texts, [*lines, circle], PAGE_HEIGHT)
    assert not figure.possible_table



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import Confidence, ImageBlock, RegionKind  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.parsing.docx_parser import POSSIBLE_TABLE_ISSUE, vector_figures_issue  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _generator():
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    return generate_pdf_fixture


def test_the_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_vector_figures_document().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(FIXTURE).extract()
    assert new.paragraphs == old.paragraphs and new.regions == old.regions


def test_the_figures_of_the_fixture_and_their_labels():
    document = run_file(FIXTURE)

    assert [(r.kind, r.text, r.possible_table) for r in document.regions.values()] == [
        (RegionKind.FIGURE, "P\nr1\n(i)", False),
        (RegionKind.FIGURE, "x\n1\ny\n2", True),
    ]
    first, second, _, _ = document.exercises
    statement = "".join(getattr(b, "text", "") for b in first.statement.blocks)
    assert "r1" not in statement and "(i)" not in statement
    assert isinstance(first.statement.blocks[-1], ImageBlock) and first.statement.blocks[-1].region == "region1"
    assert [a.label for a in first.alternatives] == ["A", "B"]


def test_frames_underlines_and_raster_images_are_not_figures():
    document = run_file(FIXTURE)
    assert document.preamble.blocks[0].text == "Lista de Geometria - Figuras"
    _, _, underlined, photo = document.exercises
    assert underlined.issues == [] and underlined.confidence == Confidence.HIGH
    [image] = [b for b in photo.statement.blocks if isinstance(b, ImageBlock)]
    assert image.region is None


def test_figure_issues():
    first, second, _, _ = run_file(FIXTURE).exercises

    assert first.issues == [vector_figures_issue(1)] and first.confidence == Confidence.MEDIUM
    assert second.issues == [vector_figures_issue(1), POSSIBLE_TABLE_ISSUE]


def test_a_label_in_a_math_font_goes_to_the_figure_not_to_a_formula(tmp_path):

    generator = _generator()
    doc = pymupdf.open()
    page, text = generator._content_page(doc, {"FI": "CMMI10"})
    generator._append_content(doc, page, b"".join((
        text(72, 200, ("Helvetica", "1. Observe o segmento:")),
        text(232, 243, ("FI", "C1")),
        text(72, 300, ("Helvetica", "a) sim")),
        text(72, 316, ("Helvetica", "b) nao")),
    )))
    page.draw_line((250, 240), (380, 240), color=(0, 0, 0), width=0.6)
    for x in (250, 380):
        page.draw_circle((x, 240), 2.5, color=(0, 0, 1), fill=(0, 0, 1))
    doc.save(tmp_path / "cantor.pdf")

    regions = list(run_file(tmp_path / "cantor.pdf").regions.values())
    assert [(r.kind, r.text) for r in regions] == [(RegionKind.FIGURE, "C1")]


def test_a_figure_without_labels_goes_before_the_first_line_below_it(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "1. Observe a figura:", fontname="Helvetica", fontsize=11)
    page.draw_polyline([(200, 200), (260, 120), (320, 200), (200, 200)], color=(0, 0, 0))
    page.insert_text((72, 230), "a) sim", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 246), "b) nao", fontname="Helvetica", fontsize=11)
    doc.save(tmp_path / "meio.pdf")

    [exercise] = run_file(tmp_path / "meio.pdf").exercises
    assert isinstance(exercise.statement.blocks[-1], ImageBlock)
    assert [b.text for a in exercise.alternatives for b in a.blocks] == ["sim", "nao"]


def test_a_figure_with_nothing_below_goes_to_the_end_of_the_page(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "1. Observe a figura:", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 120), "a) sim", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 136), "b) nao", fontname="Helvetica", fontsize=11)
    page.draw_polyline([(200, 600), (260, 520), (320, 600), (200, 600)], color=(0, 0, 0))
    doc.save(tmp_path / "fim.pdf")

    [exercise] = run_file(tmp_path / "fim.pdf").exercises
    assert isinstance(exercise.alternatives[-1].blocks[-1], ImageBlock)




def test_a_slide_background_is_not_a_figure():

    text = _line((0, 0), (40, 80, 320, 92), "Seja S o conjunto de todos os números")
    background = _shape(0, 0, 363, 272, closed=True, straight=True, horizontal=2, vertical=2)
    digits = _shape(100, 120, 260, 190)
    [figure] = figure_regions([text], [background, digits], 272, page_width=363)
    assert figure.drawings == [1] and figure.members == []


def test_a_box_with_a_small_icon_inside_is_still_a_frame():

    text = _line((0, 0), (430, 120, 600, 132), "A ligação da dupla impede a rotação")
    bubble = _shape(420, 100, 610, 170, closed=True)
    icon = _shape(430, 104, 440, 116, closed=True)
    bar = _shape(420, 100, 424, 170, closed=True, straight=True, horizontal=2, vertical=2)
    assert figure_regions([text], [bubble, icon, bar], PAGE_HEIGHT) == []


def test_a_box_around_a_large_drawing_is_not_a_frame():
    text = _line((0, 0), (90, 120, 180, 132), "Observe:")
    box = _shape(80, 110, 400, 300, closed=True)
    [figure] = figure_regions([text], [box, _shape(150, 150, 350, 290)], PAGE_HEIGHT)
    assert figure.drawings == [0, 1]


def test_a_single_rectangle_is_not_a_figure():
    bar = _shape(50, 300, 54, 360, closed=True, straight=True, horizontal=2, vertical=2)
    assert figure_regions([], [bar], PAGE_HEIGHT) == []


def test_a_rule_under_a_heading_does_not_join_the_figure_below_it():

    rule = _segment_h(45, 550, 184)
    molecule = _shape(79, 213, 116, 240)
    [figure] = figure_regions([], [rule, molecule], PAGE_HEIGHT)
    assert figure.drawings == [1]


def test_a_figure_full_of_prose_is_a_text_box():
    lines = [_line((0, i), (110, 120 + 14 * i, 390, 132 + 14 * i), "uma linha de prosa comprida dentro da caixa")
             for i in range(4)]
    box_lines = [_segment_h(100, 400, 110), _segment_h(100, 400, 190), _segment_v(100, 110, 190),
                 _segment_v(400, 110, 190), _shape(380, 170, 395, 185)]
    assert figure_regions(lines, box_lines, PAGE_HEIGHT) == []


def test_a_tag_whose_text_overflows_the_shape_is_a_frame():

    tag = _shape(50, 300, 74, 310, closed=True)
    text = _line((0, 0), (53, 297, 71, 313), "2.1")
    assert figure_regions([text], [tag], PAGE_HEIGHT) == []


def test_the_json_of_a_figure_region():
    from exercise_formatter.pipeline.json_export import document_to_dict

    payload = document_to_dict(run_file(FIXTURE))
    table = payload["regions"]["region2"]
    assert (table["kind"], table["mode"], table["text"], table["possible_table"], table["latex"]) == (
        "figure", "display", "x\n1\ny\n2", True, None
    )
    assert table["alt_text"] == "x 1 y 2" and table["page"] == 1
    statement = payload["exercises"][1]["statement"]["blocks"]
    assert statement[-1]["type"] == "image" and statement[-1]["region"] == "region2"


def test_a_title_bar_does_not_join_the_figure_below_it():

    bar = _shape(60, 300, 300, 303.5, closed=True, straight=True, horizontal=2, vertical=2)
    grid = _shape(120, 330, 240, 430)
    [figure] = figure_regions([], [bar, grid], PAGE_HEIGHT)
    assert figure.drawings == [1]


def test_a_bar_across_the_page_does_not_join_the_figure_under_it():

    bar = _shape(0, 33.4, 362.8, 36.0, closed=True, straight=True, horizontal=2, vertical=2)
    circles = [_shape(172, 42, 191, 61, closed=True), _shape(156, 68, 175, 87, closed=True)]
    [figure] = figure_regions([], [bar, *circles], 272, page_width=362.8)
    assert figure.drawings == [1, 2]


def test_a_numbered_node_touching_a_figure_is_part_of_it():

    node = _shape(92, 170, 111, 189, closed=True)
    label = _line((0, 0), (99, 174, 104, 185), "2")
    edge = _segment_h(111.6, 124, 179.4)
    other = _shape(124, 170, 143, 189, closed=True)
    [figure] = figure_regions([label], [node, edge, other], PAGE_HEIGHT)
    assert 0 in figure.drawings and figure.bbox[0] <= 92


def test_a_big_balloon_next_to_a_figure_stays_a_frame():
    balloon = _shape(300, 100, 500, 170, closed=True)
    text = _line((0, 0), (310, 120, 490, 132), "a ligação da dupla impede a rotação")
    molecule = _shape(200, 110, 297, 160)
    [figure] = figure_regions([text], [balloon, molecule], PAGE_HEIGHT)
    assert figure.drawings == [1]


def test_separate_squares_side_by_side_are_one_figure():

    blocks = [_shape(x, 128, x + 15.6, 143.6, closed=True, straight=True, horizontal=2, vertical=2) for x in (250, 285, 320)]
    [figure] = figure_regions([], blocks, PAGE_HEIGHT)
    assert figure.drawings == [0, 1, 2]


def test_a_badge_whose_number_starts_a_long_line_is_a_frame():

    badge = _shape(45.4, 137.9, 56.1, 150.0, closed=True)
    line = Line((0, 0), (48.5, 139.4, 265.0, 149.3), (Span("1", (48.5, 139.4, 53.5, 149.3), False),
                                                     Span(" d) Só no pent-2-eno", (53.5, 139.4, 265.0, 149.3), False)))
    assert figure_regions([line], [badge], PAGE_HEIGHT) == []


def test_a_box_drawn_in_four_strokes_around_an_answer_is_not_a_figure():

    sentence = Line((0, 0), (100, 105, 320, 117), (Span("pode ser pintado de 3 · 2 = ", (100, 105, 205, 117), False),
                                                  Span("6", (209, 106, 216, 117), True),
                                                  Span(" maneiras.", (220, 105, 320, 117), False)))
    box = [_segment_h(206.6, 218.8, 104.6), _segment_v(206.8, 104.6, 117.9),
           _segment_v(218.6, 104.6, 117.9), _segment_h(206.6, 218.8, 117.9)]
    assert figure_regions([sentence], box, PAGE_HEIGHT) == []


def test_a_one_column_table_is_not_a_box():

    lines = [_segment_h(200, 320, y) for y in (410, 430, 450)] + [_segment_v(x, 410, 450) for x in (200, 320)]
    texts = [_line((0, i), (250, y, 258, y + 10), t) for i, (y, t) in enumerate([(413, "a"), (433, "b")])]
    [figure] = figure_regions(texts, lines, PAGE_HEIGHT)
    assert len(figure.drawings) == 5




def test_short_alternative_lines_beside_a_figure_are_not_its_labels():
    vertex = _line((0, 0), (250, 260, 258, 272), "P")
    alternatives = [_line((1, n), (325, 222 + 16 * n, 365, 234 + 16 * n), text) for n, text in enumerate(("a) 36.", "b) 100.", "c) 120.", "d) 150."))]

    [figure] = figure_regions([vertex, *alternatives], [TRIANGLE], PAGE_HEIGHT)

    assert [line.text for line in figure.members] == ["P"]


def test_a_short_alternative_line_inside_the_box_of_a_figure_is_not_its_label():
    inside = _line((0, 0), (240, 250, 280, 262), "a) 12")
    vertex = _line((0, 1), (250, 270, 258, 282), "Q")

    [figure] = figure_regions([inside, vertex], [TRIANGLE], PAGE_HEIGHT)

    assert [line.text for line in figure.members] == ["Q"]
