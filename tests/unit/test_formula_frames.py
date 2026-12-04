"""Molduras em volta de fórmulas (``Drawing.boxed``, ``pdf_regions._take_frame``).

Uma caixa de resposta (``\fbox``, uma caixa do Word) que cerca **só** a fórmula entra no
recorte dela, e no texto a moldura se perde (o aviso diz); uma que cerca mais que a
fórmula não é simples: o recorte não muda, e só o aviso fica.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, FrameKind, ImageBlock, Region, RegionKind, RegionMode, TextBlock
from exercise_formatter.extraction.pdf_regions import (
    Drawing,
    FormulaRegion,
    Line,
    Span,
    _take_frame,
)
from exercise_formatter.parsing.docx_parser import _frame_issues, parse_docx_document_full

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_formula_frames.pdf"


def _line(key, bbox, text="x"):
    return Line((0, key), bbox, (Span(text, bbox, True),))


def _region(bbox=(100.0, 100.0, 160.0, 112.0), members=None):
    return FormulaRegion("display", members if members is not None else [_line(0, bbox)], bbox)




def _drawing(rect=(0, 0, 50, 20), straight=True, filled=False, horizontal=2, vertical=2):
    return Drawing(rect, closed=filled, straight=straight, horizontal=horizontal, vertical=vertical, filled=filled)


def test_an_unfilled_axis_aligned_rectangle_is_a_frame():
    assert _drawing().boxed
    assert _drawing(horizontal=4, vertical=4).boxed


def test_what_is_not_a_frame():
    assert not _drawing(filled=True).boxed
    assert not _drawing(straight=False).boxed
    assert not _drawing(horizontal=1, vertical=2).boxed
    assert not _drawing(horizontal=2, vertical=1).boxed
    assert not _drawing(rect=(0, 0, 50, 2.5)).boxed
    assert not _drawing(rect=(0, 0, 2.5, 50)).boxed
    assert _drawing(rect=(0, 0, 50, 2.6)).boxed




def test_a_frame_around_only_the_formula_enters_the_crop():
    region = _region()
    frame = (96.0, 96.0, 164.0, 116.0)
    _take_frame(region, [(7, frame)], region.members)

    assert region.frame is FrameKind.INCLUDED
    assert region.drawings == [7]
    assert region.bbox == (96.0, 96.0, 164.0, 116.0)


def test_a_frame_that_covers_part_of_the_row_enters_too():
    region = _region((100.0, 100.0, 300.0, 112.0))
    _take_frame(region, [(0, (180.0, 97.0, 240.0, 115.0))], region.members)
    assert region.frame is FrameKind.INCLUDED and region.bbox == (100.0, 97.0, 300.0, 115.0)


def test_a_frame_with_other_text_inside_is_not_simple_and_the_crop_stays():
    region = _region()
    outsider = _line(5, (100.0, 80.0, 150.0, 92.0), "Resposta final:")
    _take_frame(region, [(3, (90.0, 75.0, 170.0, 118.0))], [*region.members, outsider])

    assert region.frame is FrameKind.NOT_SIMPLE
    assert region.drawings == [] and region.bbox == (100.0, 100.0, 160.0, 112.0)


def test_text_outside_the_frame_does_not_make_it_not_simple():
    region = _region()
    outsider = _line(5, (100.0, 40.0, 150.0, 52.0), "Resposta final:")
    _take_frame(region, [(3, (96.0, 96.0, 164.0, 116.0))], [*region.members, outsider])
    assert region.frame is FrameKind.INCLUDED


def test_a_blank_line_inside_the_frame_does_not_count():
    region = _region()
    blank = _line(5, (100.0, 94.0, 150.0, 99.0), "  ")
    _take_frame(region, [(3, (96.0, 92.0, 164.0, 116.0))], [*region.members, blank])
    assert region.frame is FrameKind.INCLUDED


def test_a_frame_far_bigger_than_the_formula_is_left_alone():
    region = _region()
    frame = (87.0, 96.0, 164.0, 116.0)
    _take_frame(region, [(0, frame)], region.members)
    assert region.frame is None and region.drawings == []
    near = (88.0, 96.0, 164.0, 116.0)
    _take_frame(region, [(0, near)], region.members)
    assert region.frame is FrameKind.INCLUDED


def test_a_frame_close_to_the_region_but_not_touching_it_is_not_its_frame():
    region = _region()
    _take_frame(region, [(0, (100.0, 114.0, 160.0, 120.0))], region.members)
    assert region.frame is None and region.drawings == []


def test_text_of_the_neighbourhood_inside_a_frame_within_reach_makes_it_not_simple():
    region = _region()
    outsider = _line(5, (110.0, 90.0, 150.0, 100.0), "texto")
    _take_frame(region, [(0, (92.0, 92.0, 168.0, 120.0))], [*region.members, outsider])
    assert region.frame is FrameKind.NOT_SIMPLE and region.bbox == (100.0, 100.0, 160.0, 112.0)


def test_a_later_not_simple_frame_does_not_undo_an_included_one():
    region = _region()
    outsider = _line(5, (100.0, 80.0, 150.0, 92.0), "texto")
    frames = [(1, (96.0, 96.0, 164.0, 116.0)), (2, (90.0, 75.0, 170.0, 118.0))]
    _take_frame(region, frames, [*region.members, outsider])
    assert region.frame is FrameKind.INCLUDED


def test_a_tiny_frame_that_holds_no_text_of_the_region_is_ignored():

    region = _region((100.0, 100.0, 300.0, 112.0))
    _take_frame(region, [(0, (261.0, 108.0, 266.0, 112.0))], region.members)
    assert region.frame is None and region.drawings == [] and region.bbox == (100.0, 100.0, 300.0, 112.0)


def test_a_frame_that_holds_the_text_of_one_span_only_counts():
    line = Line((0, 1), (100.0, 100.0, 300.0, 112.0), (
        Span("texto longo ", (100.0, 100.0, 200.0, 112.0), False), Span("x + y", (200.0, 100.0, 300.0, 112.0), True),
    ))
    region = FormulaRegion("inline", [line], line.bbox)
    _take_frame(region, [(0, (198.0, 97.0, 303.0, 115.0))], [line])
    assert region.frame is FrameKind.INCLUDED
    other = FormulaRegion("inline", [line], line.bbox)
    _take_frame(other, [(0, (100.0, 90.0, 120.0, 98.0))], [line])
    assert other.frame is None


def test_a_frame_that_does_not_touch_the_region_is_ignored():
    region = _region()
    _take_frame(region, [(0, (300.0, 100.0, 360.0, 112.0))], region.members)
    assert region.frame is None


def test_a_frame_around_other_text_but_not_the_whole_region_is_ignored():
    region = _region((100.0, 100.0, 300.0, 112.0))
    outsider = _line(5, (200.0, 130.0, 250.0, 142.0), "texto")
    _take_frame(region, [(0, (190.0, 110.0, 260.0, 150.0))], [*region.members, outsider])
    assert region.frame is None


def test_the_first_verdict_of_not_simple_is_not_overwritten_by_a_later_frame_that_is_not_either():
    region = _region()
    outsider = _line(5, (100.0, 80.0, 150.0, 92.0), "texto")
    frames = [(1, (90.0, 75.0, 170.0, 118.0)), (2, (85.0, 70.0, 175.0, 120.0))]
    _take_frame(region, frames, [*region.members, outsider])
    assert region.frame is FrameKind.NOT_SIMPLE




def _formula(frame=None):
    return Region(
        kind=RegionKind.FORMULA, mode=RegionMode.INLINE, page=1, bbox=(0, 0, 1, 1), text="x", alt_text="x",
        image="i", frame=frame,
    )


def test_the_frame_issues_count_each_region_once_and_by_kind():
    regions = {"a": _formula(FrameKind.INCLUDED), "b": _formula(FrameKind.NOT_SIMPLE), "c": _formula(),
               "d": _formula(FrameKind.INCLUDED)}
    blocks = [TextBlock(text="1", region="a"), TextBlock(text="2", region="a"), TextBlock(text="3", region="b"),
              TextBlock(text="4", region="c"), ImageBlock(image="i", width_emu=1, height_emu=1, region="d")]
    included, not_simple = _frame_issues(blocks, regions)

    assert included.startswith("2 fórmula(s) com moldura em volta incluída no recorte") and "se perde" in included
    assert not_simple.startswith("1 fórmula(s) dentro de uma moldura que cerca mais que a fórmula")
    assert _frame_issues([TextBlock(text="5", region="c")], regions) == []
    assert len(_frame_issues([TextBlock(text="1", region="a")], regions)) == 1


def test_the_parser_flags_the_exercise_and_the_preamble():
    regions = {"r1": _formula(FrameKind.INCLUDED)}
    paragraphs = [
        RawParagraph(runs=[RawRun(text="Prova de x", region="r1")], page=1),
        RawParagraph(runs=[RawRun(text="1. Calcule")], page=1),
        RawParagraph(runs=[RawRun(text="x + y", region="r1")], page=1),
        RawParagraph(runs=[RawRun(text="2. Outro")], page=1),
    ]
    exercises, preamble, _ = parse_docx_document_full(
        RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, regions=regions)
    )
    assert preamble.issues == _frame_issues([TextBlock(text="x", region="r1")], regions)
    assert exercises[0].issues == preamble.issues and exercises[0].confidence is Confidence.MEDIUM
    assert exercises[1].issues == [] and exercises[1].confidence is Confidence.HIGH



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_formula_frames_document().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(FIXTURE).extract()
    assert new.paragraphs == old.paragraphs and new.regions == old.regions


def test_each_fixture_region_has_its_frame_verdict():
    document = run_file(FIXTURE)
    assert [(r.mode, r.frame) for r in document.regions.values()] == [
        (RegionMode.INLINE, FrameKind.INCLUDED),
        (RegionMode.DISPLAY, FrameKind.INCLUDED),
        (RegionMode.DISPLAY, FrameKind.NOT_SIMPLE),
        (RegionMode.DISPLAY, None),
    ]


def test_an_inline_formula_with_a_frame_falls_back_to_the_image():

    region = run_file(FIXTURE).regions["region1"]
    assert region.unresolved == ("moldura em volta",)


def test_the_issues_and_the_json():
    document = run_file(FIXTURE)
    first, second, third, fourth = document.exercises

    assert any("moldura em volta incluída" in issue for issue in first.issues)
    assert any("moldura em volta incluída" in issue for issue in second.issues)
    assert any("cerca mais que a fórmula" in issue for issue in third.issues)
    assert not any("moldura" in issue for issue in fourth.issues)
    assert all(e.confidence is Confidence.MEDIUM for e in document.exercises)

    regions = document_to_dict(document)["regions"]
    assert [regions[key]["frame"] for key in sorted(regions)] == ["included", "included", "not_simple", None]


def _dark_rows(document, region_id):

    region = document.regions[region_id]
    pixmap = pymupdf.Pixmap(document.images[region.image].data)
    gray = pymupdf.Pixmap(pymupdf.csGRAY, pixmap)
    width, rows = gray.width, []
    for row in range(min(14, gray.height)):
        start = row * gray.stride
        values = gray.samples[start:start + width]
        rows.append(sum(value < 128 for value in values) / width)
    return max(rows)


def test_the_crop_of_a_simple_frame_carries_it_and_the_others_do_not():
    document = run_file(FIXTURE)
    assert _dark_rows(document, "region2") > 0.5
    assert _dark_rows(document, "region3") < 0.3
    assert _dark_rows(document, "region4") < 0.3


def test_the_frame_grew_the_crop_box():
    document = run_file(FIXTURE)
    x0, y0, x1, y1 = document.regions["region2"].bbox
    assert x0 <= 194.0 and y0 <= 198.0 and x1 >= 262.0 and y1 >= 216.0
