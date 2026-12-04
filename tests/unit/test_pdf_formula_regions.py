"""Recortes de fórmula (etapa 1): a geometria (``extraction/pdf_regions.py``),
sem PDF, e o caminho inteiro com o fixture gerado por código
(``test_formula_regions.pdf``)."""

import io
import sys
from pathlib import Path

import pytest

from exercise_formatter.extraction.pdf_regions import (
    INDENT,
    Line,
    Marker,
    Span,
    formula_regions,
    leading_marker,
    rows,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_formula_regions.pdf"


def _line(key, bbox, *spans):

    x0, y0, x1, y1 = bbox
    width = (x1 - x0) / max(len(spans), 1)
    built = tuple(Span(t, (x0 + i * width, y0, x0 + (i + 1) * width, y1), m) for i, (t, m) in enumerate(spans))
    return Line(key, bbox, built)




def test_a_numerator_overlapping_its_line_joins_the_row():
    host = _line((0, 0), (100, 100, 200, 112), ("x = ", True))
    numerator = _line((0, 1), (205, 96, 215, 104), ("1", True))
    assert len(rows([host, numerator])) == 1


def test_two_consecutive_text_lines_are_two_rows():

    first = _line((0, 0), (100, 100, 400, 112), ("primeira linha", False))
    second = _line((0, 1), (100, 110.5, 400, 122.5), ("segunda linha", False))
    assert len(rows([first, second])) == 2


def test_lines_far_apart_horizontally_are_different_rows():
    left = _line((0, 0), (100, 100, 200, 112), ("x", True))
    right = _line((0, 1), (225, 100, 300, 112), ("y", True))
    assert len(rows([left, right])) == 2




def test_a_row_without_prose_is_display():
    [region] = formula_regions([_line((0, 0), (200, 100, 260, 112), ("x + y = 1", True))], [])
    assert region.mode == "display"


def test_a_row_mostly_math_is_display_even_with_a_little_prose():
    line = _line((0, 0), (100, 100, 400, 112), ("se", False), ("f(n) = n + 1 = 2n - 3k", True))
    [region] = formula_regions([line], [])
    assert region.mode == "display"


def test_prose_with_a_stacked_fraction_is_inline():
    host = _line((0, 0), (100, 100, 300, 112), ("a média vale ", False), ("x", True), (" do total", False))
    numerator = _line((0, 1), (305, 96, 312, 104), ("1", True))
    denominator = _line((0, 2), (305, 108, 312, 116), ("2", True))
    [region] = formula_regions([host, numerator, denominator], [])
    assert region.mode == "inline"
    assert {line.key for line in region.members} == {(0, 0), (0, 1), (0, 2)}


def test_prose_with_a_lone_variable_is_no_region():
    line = _line((0, 0), (100, 100, 400, 112), ("a população de bactéria na hora ", False), ("n", True), (".", False))
    assert formula_regions([line], []) == []


def test_prose_with_much_math_on_one_level_is_inline():
    line = _line((0, 0), (100, 100, 400, 112), ("Logo, vale que temos ", False), ("Rn+2 = 7Rn+1", True))
    [region] = formula_regions([line], [])
    assert region.mode == "inline"


def _centered(x0: float):
    above = _line((0, 0), (100, 60, 500, 72), ("Vamos mostrar, por indução, que", False))
    equation = _line((1, 0), (x0, 100, x0 + 300, 112), ("x4n = 1, x4n+1 = 1", True), ("e também para todo", False))
    below = _line((2, 0), (100, 140, 500, 152), ("Para n = 0, tem-se o seguinte.", False))
    return formula_regions([above, equation, below], [])


def test_an_isolated_indented_row_with_half_math_is_display():
    [region] = _centered(100 + INDENT + 10)
    assert region.mode == "display"


def test_the_same_row_at_the_margin_stays_inline():
    [region] = _centered(100)
    assert region.mode == "inline"


def test_the_limits_below_a_sum_are_part_of_its_row():

    body = _line((0, 0), (100, 100, 400, 114), ("Somando, temos que a soma ", False), ("S = sum k", True))
    limits = _line((0, 1), (330, 116, 350, 122), ("k=1", True))
    [region] = formula_regions([body, limits], [])
    assert region.mode == "inline"
    assert len(region.members) == 2


def test_consecutive_display_rows_are_one_region():
    first = _line((0, 0), (200, 100, 320, 112), ("x0 = 1,", True))
    second = _line((0, 1), (200, 114, 330, 126), ("x1 = (-1)x0 + 2 = 1,", True))
    [region] = formula_regions([first, second], [])
    assert len(region.members) == 2




def test_a_marker_in_its_own_span_stays_out_of_the_region():
    line = _line((0, 0), (72, 100, 200, 112), ("a) ", False), ("x + y = 1", True))
    [region] = formula_regions([line], [])

    assert region.mode == "display"
    assert region.marker == Marker((0, 0), 1, 0)
    assert region.bbox[0] == line.spans[1].bbox[0]
    assert region.marker.split(line) == ("a) ", [line.spans[1]])


def test_a_marker_inside_a_span_is_cut_by_character_proportion():
    line = Line((0, 0), (72, 100, 172, 112), (Span("2. x+y", (72, 100, 132, 112), True),))
    marker = leading_marker(line)

    assert marker == Marker((0, 0), 0, 3)
    text, rest = marker.split(line)
    assert text == "2. " and rest[0].text == "x+y"
    assert rest[0].bbox[0] == pytest.approx(72 + 60 * 3 / 6)


def test_display_rows_with_markers_are_not_merged():
    first = _line((0, 0), (72, 100, 200, 112), ("a) ", False), ("x = 1", True))
    second = _line((0, 1), (72, 114, 200, 126), ("b) ", False), ("x = 2", True))
    assert len(formula_regions([first, second], [])) == 2




def test_a_thin_rule_crossing_the_region_is_taken_and_a_box_is_not():
    numerator = _line((0, 0), (210, 96, 230, 106), ("n + 1", True))
    denominator = _line((0, 1), (215, 108, 225, 118), ("2", True))
    host = _line((0, 2), (180, 100, 205, 112), ("f =", True))
    bar = (208, 106.5, 232, 107)
    frame = (60, 40, 540, 300)
    long_rule = (72, 107, 520, 107.5)
    square = (224, 100, 229, 105)
    [region] = formula_regions([host, numerator, denominator], [frame, bar, long_rule, square])

    assert region.drawings == [1]



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import Confidence, ImageBlock, RegionKind, RegionMode  # noqa: E402
from exercise_formatter.extraction.pdf import (  # noqa: E402
    CROP_DPI,
    PdfExtractor,
    _extract_paragraphs,
    _ImageCollector,
    _tex_roman_is_math,
)
from exercise_formatter.parsing.docx_parser import displayed_formulas_issue, unresolved_inline_issue  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_formula_regions_document().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(FIXTURE).extract()
    assert new.paragraphs == old.paragraphs
    assert new.regions == old.regions


def test_the_regions_of_the_fixture():
    regions = run_file(FIXTURE).regions

    assert [(r.kind, r.mode, r.text) for r in regions.values()] == [
        (RegionKind.FORMULA, RegionMode.DISPLAY, "f(n) =\nn + 1\n2"),
        (RegionKind.FORMULA, RegionMode.INLINE, "Se x = n, entao a media vale 1\n2 do total de alunos da turma."),
        (RegionKind.FORMULA, RegionMode.DISPLAY, "x + y = 1"),
        (RegionKind.FORMULA, RegionMode.DISPLAY, "x = 2y + 3"),
    ]
    for region in regions.values():
        assert region.page == 1 and region.latex is None
        assert region.alt_text == " ".join(region.text.split())


def test_the_fraction_bar_is_inside_the_display_crop():
    display = run_file(FIXTURE).regions["region1"]
    x0, y0, x1, y1 = display.bbox
    assert x0 <= 238 and x1 >= 268 and y0 <= 232 <= y1


def test_a_marker_in_a_span_without_space_gets_one_before_the_image():

    from exercise_formatter.extraction.pdf import _marker_runs

    blocks = [{"lines": [{"spans": [
        {"text": "Exercício 10.", "font": "Helvetica-Bold"},
        {"text": "f(n) = n + 1", "font": "CMMI10"},
    ]}]}]
    runs = _marker_runs(blocks, Marker((0, 0), 1, 0))
    assert [(r.text, r.is_bold) for r in runs] == [("Exercício 10.", True), (" ", False)]


def test_the_crop_is_a_png_of_the_region_at_fixed_resolution():
    document = run_file(FIXTURE)
    region = document.regions["region1"]
    image = document.images[region.image]
    from PIL import Image

    picture = Image.open(io.BytesIO(image.data))
    x0, y0, x1, y1 = region.bbox
    assert image.content_type == "image/png"
    assert CROP_DPI == 200
    assert picture.width == pytest.approx((x1 - x0) * 200 / 72, abs=2)
    assert picture.height == pytest.approx((y1 - y0) * CROP_DPI / 72, abs=2)
    assert picture.mode == "L"


def test_a_crop_with_color_stays_in_color():
    from exercise_formatter.extraction.pdf import _gray_if_colorless

    gray = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 2), False)
    gray.set_rect(gray.irect, (120, 120, 120))
    assert _gray_if_colorless(gray).n == 1
    colored = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 2), False)
    colored.set_rect(colored.irect, (120, 120, 120))
    colored.set_pixel(3, 1, (200, 30, 30))
    assert _gray_if_colorless(colored).n == 3


def test_display_replaces_the_text_and_inline_keeps_it():
    first, second, third = run_file(FIXTURE).exercises

    [image] = [b for b in first.statement.blocks if isinstance(b, ImageBlock)]
    assert image.region == "region1"
    assert "n + 1" not in "".join(getattr(b, "text", "") for b in first.statement.blocks)
    text = "".join(b.text for b in second.statement.blocks)
    assert text == "Se x = n, entao a media vale 1 2 do total de alunos da turma."
    assert {b.region for b in second.statement.blocks if b.text.strip()} == {"region2"}
    assert [a.label for a in third.alternatives] == ["A", "B"]
    assert [a.blocks[0].region for a in third.alternatives] == ["region3", "region4"]


def test_each_replacement_is_an_issue_with_medium_confidence():
    first, second, third = run_file(FIXTURE).exercises

    assert first.issues == [displayed_formulas_issue(1)] and first.confidence == Confidence.MEDIUM
    assert third.issues == [displayed_formulas_issue(2)]
    assert [i for i in second.issues if "imagem" in i] == [
        unresolved_inline_issue([run_file(FIXTURE).regions["region2"]])
    ]
    assert not any(issue.startswith("contém") for e in (first, third) for issue in e.issues)


def test_the_json_has_the_regions_and_the_blocks_point_to_them():
    payload = document_to_dict(run_file(FIXTURE))

    assert set(payload["regions"]) == {"region1", "region2", "region3", "region4"}
    entry = payload["regions"]["region1"]
    assert entry == {
        "kind": "formula",
        "mode": "display",
        "page": 1,
        "bbox": entry["bbox"],
        "text": "f(n) =\nn + 1\n2",
        "alt_text": "f(n) = n + 1 2",
        "image": entry["image"],
        "latex": None,
        "exercise_kind": "statement",
        "possible_table": False,
        "unresolved": [],
        "frame": None,
    }
    assert entry["image"] in payload["images"]
    statement = payload["exercises"][0]["statement"]["blocks"]
    assert statement[-1]["region"] == "region1"
    assert "region" not in statement[0]


def test_without_rendering_there_are_no_regions():
    with pymupdf.open(FIXTURE) as doc:
        pages = [(p.rect.height, p.get_text("dict")["blocks"], {}, p.get_drawings()) for p in doc]
    paragraphs, _, regions = _extract_paragraphs(pages, _ImageCollector())
    assert regions == {}
    assert not any(getattr(run, "region", None) for p in paragraphs for run in p.runs)


def test_tex_roman_counts_as_math_only_when_it_is_not_the_body_font():
    def page(*fonts):
        spans = [{"font": font, "text": "x" * size} for font, size in fonts]
        return (800, [{"type": 0, "lines": [{"spans": spans}]}], {})

    assert _tex_roman_is_math([page(("URWPalladioL-Roma", 100), ("CMR10", 30))]) is True
    assert _tex_roman_is_math([page(("CMR10", 100), ("CMMI10", 30))]) is False




def test_what_enters_the_crop_from_a_neighbouring_line_is_erased():

    from exercise_formatter.extraction.pdf import _to_erase

    region = (200.0, 455.0, 394.0, 516.0)
    question = _line((0, 0), (85, 451, 317, 462), ("Quantos palitos formam o lado", False))
    member = _line((1, 0), (230, 470, 260, 480), ("r1", False))
    touching = _line((2, 0), (300, 512, 420, 524), ("legenda que encosta", False))
    far = _line((3, 0), (85, 600, 300, 612), ("longe", False))
    boxes = _to_erase(region, [question, member, touching, far], {(1, 0)}, keep=[(310, 505, 330, 515)])

    assert boxes == [(198.0, 453.0, 317, 462)]


def test_erasing_uses_the_origin_of_the_cropped_pixmap(tmp_path):

    from exercise_formatter.extraction.pdf import _erase

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((210, 460), "TEXTO DE FORA", fontname="Helvetica", fontsize=11)
    clip = pymupdf.Rect(200, 450, 400, 520)
    pixmap = page.get_pixmap(clip=clip, dpi=200)
    assert (pixmap.x, pixmap.y) != (0, 0)
    dark_before = sum(pixmap.pixel(x, y)[0] < 128 for x in range(0, 300) for y in range(0, 30))

    _erase(pixmap, clip, [(200, 450, 330, 463)])

    assert dark_before > 0
    assert sum(pixmap.pixel(x, y)[0] < 128 for x in range(0, 300) for y in range(0, 30)) == 0


def test_the_crop_of_a_figure_does_not_carry_the_question_above_it(tmp_path):

    from PIL import Image

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 200), "1. Observe a figura:", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 230), "Quantos palitos formam o lado desse triangulo?", fontname="Helvetica", fontsize=11)
    for left in (160, 220, 280):
        page.draw_polyline([(left, 300), (left + 20, 270), (left + 40, 300), (left, 300)], color=(0, 0, 0))
    page.draw_polyline([(340, 300), (370, 227), (400, 300), (340, 300)], color=(0, 0, 0))
    page.insert_text((72, 330), "a) 3", fontname="Helvetica", fontsize=11)
    page.insert_text((72, 346), "b) 4", fontname="Helvetica", fontsize=11)
    doc.save(tmp_path / "palitos.pdf")

    document = run_file(tmp_path / "palitos.pdf")
    [figure] = document.regions.values()
    picture = Image.open(io.BytesIO(document.images[figure.image].data)).convert("L")
    x0, y0, _, _ = figure.bbox
    scale = picture.width / (figure.bbox[2] - x0)
    band = range(0, int((233 - y0) * scale))
    columns = range(0, int((335 - x0) * scale))
    assert all(picture.getpixel((x, y)) > 200 for x in columns for y in band)
    assert "Quantos palitos" in "".join(getattr(b, "text", "") for b in document.exercises[0].statement.blocks)


def test_a_box_around_a_formula_goes_with_it():

    formula = _line((0, 0), (130, 176, 255, 192), ("mdc(325, 275, 450) = 25.", True))
    box = [(126, 172, 259, 172.5), (126, 196, 259, 196.5), (126, 172, 126.5, 196.5), (258.5, 172, 259, 196.5)]
    [region] = formula_regions([formula], box)
    assert region.drawings == [0, 1, 2, 3]
    assert region.bbox == (126, 172, 259, 196.5)
