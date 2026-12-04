"""Toda região planejada de um PDF sai **exatamente uma vez**. Sondas sintéticas, com a assinatura real das funções:

- uma figura sem rótulos pendurada (``plan.after``) numa linha que depois vira fórmula em destaque (``plan.display``)
  sumia, porque a linha de uma fórmula não olhava o que estava pendurado nela;
- uma figura **com** rótulos, no fim da coluna direita e sem linha abaixo dela nessa coluna, era agendada antes de uma
  linha da coluna esquerda;
- a linha "Questão 1" seguida de uma peça curta alinhada embaixo do "1" virava a fração "1/2";
- a rede de segurança: uma região planejada que ninguém emitiu sai no fim da página, com aviso no exercício.
"""

from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun  # noqa: E402
from exercise_formatter.domain.models import Confidence, RegionKind, RegionMode  # noqa: E402
from exercise_formatter.extraction import pdf as pdf_module  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor, _extract_paragraphs, _ImageCollector, _PagePlan, _RegionBuilder  # noqa: E402
from exercise_formatter.extraction.pdf_fractions import stacked_fractions  # noqa: E402
from exercise_formatter.extraction.pdf_regions import FigureRegion, Line, Span  # noqa: E402
from exercise_formatter.parsing.docx_parser import DISPLACED_REGION_ISSUE, parse_docx_document  # noqa: E402
from exercise_formatter.domain.document import RichRawDocument  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf"


def _render(page_number, bbox, erase=()):
    return tuple(bbox), f"png-{bbox}".encode(), "png"


def _line(key, bbox, text="texto", math=False):
    return Line(key, tuple(bbox), (Span(text, tuple(bbox), math),))


def _block(*texts):

    lines = [
        {
            "bbox": (72, 100 + 20 * index, 300, 112 + 20 * index),
            "spans": [{"text": text, "font": "Helvetica", "size": 10.0, "origin": (72, 110 + 20 * index), "bbox": (72, 100 + 20 * index, 300, 112 + 20 * index)}],
        }
        for index, text in enumerate(texts)
    ]
    return {"type": 0, "number": 0, "bbox": (72, 100, 300, 112 + 20 * len(texts)), "lines": lines}


def _planned(builder, kind, mode, page, bbox, text=""):

    region_id, run = builder._add(kind, mode, page, bbox, text)
    return region_id, RawParagraph(runs=[run])


def _run(monkeypatch, texts, planner):

    def fake_plan(self, page_number, height, width, blocks, drawings, dropped, tex_roman_is_math):
        return planner(self, page_number)

    monkeypatch.setattr(_RegionBuilder, "plan", fake_plan)
    paragraphs, _, regions = _extract_paragraphs([(800, [_block(*texts)], {})], _ImageCollector(), render=_render)
    return paragraphs, regions


def _images(paragraphs) -> list[ImageRun]:
    return [run for paragraph in paragraphs for run in paragraph.runs if isinstance(run, ImageRun)]


def _region_counts(paragraphs) -> dict[str, int]:
    counts: dict[str, int] = {}
    for run in _images(paragraphs):
        if run.region:
            counts[run.region] = counts.get(run.region, 0) + 1
    return counts




def test_a_figure_hung_after_a_line_that_became_a_display_formula_is_not_lost(monkeypatch):
    def planner(builder, page):
        formula, formula_paragraph = _planned(builder, RegionKind.FORMULA, RegionMode.DISPLAY, page, (72, 120, 300, 132), "x = 1")
        figure, figure_paragraph = _planned(builder, RegionKind.FIGURE, RegionMode.DISPLAY, page, (72, 200, 300, 260), "")
        plan = _PagePlan()
        plan.display[(0, 1)] = (formula, formula_paragraph)
        plan.after.setdefault((0, 1), []).append((figure, figure_paragraph))
        return plan

    paragraphs, regions = _run(monkeypatch, ["1. Calcule", "x = 1", "a) 1"], planner)
    assert _region_counts(paragraphs) == {"region1": 1, "region2": 1}
    assert not any(run.out_of_place for run in _images(paragraphs))




def test_a_planned_region_nobody_emitted_goes_to_the_end_of_the_page_once_and_flagged(monkeypatch):
    def planner(builder, page):
        region, paragraph = _planned(builder, RegionKind.FIGURE, RegionMode.DISPLAY, page, (72, 200, 300, 260), "")
        plan = _PagePlan()
        plan.before[(9, 9)] = [(region, paragraph)]
        return plan

    paragraphs, _ = _run(monkeypatch, ["1. Calcule", "a) 1", "b) 2"], planner)
    assert _region_counts(paragraphs) == {"region1": 1}
    [image] = _images(paragraphs)
    assert image.out_of_place and paragraphs[-1].runs == [image]


def test_the_parser_flags_the_exercise_that_has_a_region_out_of_place(monkeypatch):
    def planner(builder, page):
        region, paragraph = _planned(builder, RegionKind.FIGURE, RegionMode.DISPLAY, page, (72, 200, 300, 260), "")
        plan = _PagePlan()
        plan.before[(9, 9)] = [(region, paragraph)]
        return plan

    paragraphs, regions = _run(monkeypatch, ["1. Calcule", "a) 1", "b) 2"], planner)
    [exercise], _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, regions=regions))
    assert DISPLACED_REGION_ISSUE in exercise.issues and exercise.confidence == Confidence.MEDIUM


def test_a_region_emitted_in_its_place_is_never_emitted_twice(monkeypatch):
    def planner(builder, page):
        region, paragraph = _planned(builder, RegionKind.FIGURE, RegionMode.DISPLAY, page, (72, 200, 300, 260), "")
        plan = _PagePlan()
        plan.before[(0, 1)] = [(region, paragraph)]
        plan.after[(0, 2)] = [(region, paragraph)]
        plan.page_end.append((region, paragraph))
        return plan

    paragraphs, _ = _run(monkeypatch, ["1. Calcule", "a) 1", "b) 2"], planner)
    assert _region_counts(paragraphs) == {"region1": 1} and not _images(paragraphs)[0].out_of_place




def test_a_labeled_figure_at_the_end_of_the_right_column_is_not_scheduled_in_a_line_of_the_left_column():
    builder = _RegionBuilder(_ImageCollector(), _render)
    columns = [(50.0, 260.0), (310.0, 560.0)]
    left_below = _line((0, 1), (50, 300, 250, 312), "linha da coluna da esquerda, mais embaixo")
    left_above = _line((0, 0), (50, 100, 250, 112))
    right_above = _line((1, 0), (320, 100, 550, 112))
    label = _line((2, 0), (400, 200, 440, 212), "rótulo")
    figure = FigureRegion(bbox=(320, 150, 550, 260), drawings=[0], members=[label])
    plan = _PagePlan()

    builder._plan_figure(plan, 0, [left_above, left_below, right_above, label], figure, columns=columns)

    assert (0, 1) not in plan.before and not plan.before and not plan.page_end
    assert plan.display[(2, 0)][0] == "region1"


def test_a_figure_without_labels_in_a_column_with_no_text_keeps_the_order_of_before():
    builder = _RegionBuilder(_ImageCollector(), _render)
    columns = [(50.0, 260.0), (310.0, 560.0)]
    left_below = _line((0, 1), (50, 300, 250, 312))
    figure = FigureRegion(bbox=(320, 150, 550, 260), drawings=[0], members=[])
    plan = _PagePlan()
    builder._plan_figure(plan, 0, [left_below], figure, columns=columns)
    builder._anchor_figures(plan, [left_below])
    assert list(plan.before) == [(0, 1)]




def test_the_number_of_a_question_line_is_not_the_numerator_of_a_fraction():
    heading = Line((0, 0), (100, 100, 150, 112), (Span("Questão 1", (100, 100, 150, 112), False),))
    piece = _line((1, 0), (143, 108, 150, 116), "2")
    assert stacked_fractions([heading, piece], []) == []


@pytest.mark.parametrize("heading", ["1.", "Exercício 3", "Questão 12"])
def test_no_exercise_marker_is_a_numerator(heading):
    line = Line((0, 0), (100, 100, 150, 112), (Span(heading, (100, 100, 150, 112), False),))
    piece = _line((1, 0), (130, 108, 150, 116), "2")
    assert stacked_fractions([line, piece], []) == []


def test_an_alternative_marker_is_not_a_numerator_but_the_number_after_it_is():
    line = _line((0, 0), (100, 100, 130, 112), "a) 4")
    denominator = _line((1, 0), (121, 108, 128, 116), "10")
    found = stacked_fractions([line, denominator], [])
    assert [(f.numerator, f.denominator) for f in found] == [("4", "10")]




UNREADABLE = {"test_encrypted.pdf": "EncryptedPdfError", "test_scanned.pdf": "ScannedPdfError"}


@pytest.mark.parametrize("name, error", sorted(UNREADABLE.items()))
def test_the_error_fixtures_fail_with_their_own_specific_error(name, error):
    with pytest.raises(Exception) as raised:
        PdfExtractor(FIXTURES / name).extract()
    assert type(raised.value).__name__ == error


@pytest.mark.parametrize("path", [p for p in sorted(FIXTURES.glob("*.pdf")) if p.name not in UNREADABLE], ids=lambda p: p.name)
def test_every_display_region_of_the_fixture_pdfs_is_in_the_flow_exactly_once(path):
    rich = PdfExtractor(path).extract()
    counts = _region_counts(rich.paragraphs)
    inline = {run.region for p in rich.paragraphs for run in p.runs if isinstance(run, RawRun) and run.region}
    for region_id, region in rich.regions.items():
        if region.mode == RegionMode.DISPLAY:
            assert counts.get(region_id) == 1, (path.name, region_id)
        else:
            assert region_id in inline or region.fraction is not None, (path.name, region_id)
    assert not any(run.out_of_place for run in _images(rich.paragraphs))
