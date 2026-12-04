"""Sobrescrito e subscrito de um PDF, pela geometria (``extraction/pdf_scripts.py``).

Um trecho menor que a base, com a linha de base deslocada, e script; o resto (o
marcador, um numerador depois de "=", o primeiro trecho de uma linha) fica na linha. O
parser registra a posicao inferida e rebaixa a confianca; o JSON e o Word a levam.
"""

import re
import sys
import zipfile
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, VerticalAlign
from exercise_formatter.extraction.pdf_scripts import ScriptSpan, positions
from exercise_formatter.parsing.docx_parser import geometry_scripts_issue, parse_docx_document_full

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_scripts.pdf"
BASE, SUP, SUB = VerticalAlign.BASELINE, VerticalAlign.SUPERSCRIPT, VerticalAlign.SUBSCRIPT


def _s(text, x0, size=10.0, baseline=100.0):

    return ScriptSpan(text, size, baseline, x0, x0 + 0.5 * size * len(text))




def test_a_smaller_lowered_span_after_its_base_is_a_subscript():
    assert positions([_s("a", 0), _s("n", 5, 7, 101.5)]) == [BASE, SUB]


def test_a_smaller_raised_span_after_its_base_is_a_superscript():
    assert positions([_s("x", 0), _s("2", 5, 7, 96)]) == [BASE, SUP]


def test_a_script_of_several_spans_is_all_script():
    spans = [_s("a", 0), _s("n", 5, 7, 101.5), _s("+", 8.5, 7, 101.5), _s("1", 12, 7, 101.5)]
    assert positions(spans) == [BASE, SUB, SUB, SUB]


def test_the_size_threshold_is_80_percent_of_the_base():
    assert positions([_s("a", 0), _s("n", 5, 8.0, 101.5)]) == [BASE, SUB]
    assert positions([_s("a", 0), _s("n", 5, 8.1, 101.5)]) == [BASE, BASE]


def test_the_shift_threshold_is_a_tenth_of_the_base_size():
    assert positions([_s("a", 0), _s("n", 5, 7, 101.0)]) == [BASE, SUB]
    assert positions([_s("a", 0), _s("n", 5, 7, 100.9)]) == [BASE, BASE]
    assert positions([_s("x", 0), _s("2", 5, 7, 99.0)]) == [BASE, SUP]
    assert positions([_s("x", 0), _s("2", 5, 7, 99.1)]) == [BASE, BASE]


def test_a_smaller_span_on_the_same_baseline_is_not_a_script():
    assert positions([_s("Titulo", 0, 12), _s(" texto", 36, 9)]) == [BASE, BASE]


def test_the_configurable_thresholds():
    spans = [_s("a", 0), _s("n", 5, 8.5, 101.0)]
    assert positions(spans) == [BASE, BASE]
    assert positions(spans, size_ratio=0.9) == [BASE, SUB]
    assert positions([_s("a", 0), _s("n", 5, 7, 100.5)], min_shift=0.04) == [BASE, SUB]


def test_a_span_with_no_base_at_its_left_stays_on_the_line():
    assert positions([_s("1", 0, 6.5, 96), _s(" Nota de rodape.", 3.5, 9)]) == [BASE, BASE]
    assert positions([_s("2", 0, 7, 96)]) == [BASE]


def test_the_base_must_be_close():
    assert positions([_s("a", 0), _s("n", 5 + 10.1, 7, 101.5)]) == [BASE, BASE]
    assert positions([_s("a", 0), _s("n", 5 + 10.0, 7, 101.5)]) == [BASE, SUB]


def test_a_gap_inside_a_script_breaks_the_chain():
    spans = [_s("a", 0), _s("n", 5, 7, 101.5), _s("m", 8.5 + 7.1, 7, 101.5)]
    assert positions(spans) == [BASE, SUB, BASE]


def test_a_script_right_after_an_operator_is_not_a_script():

    for operator in "=+−-×,(":
        assert positions([_s("x " + operator, 0), _s("3", 20, 7, 96)]) == [BASE, BASE], operator


def test_a_script_after_a_closing_bracket_or_a_letter_is_a_script():
    for end in ")]|′a2":
        assert positions([_s("f" + end, 0), _s("n", 10, 7, 101.5)]) == [BASE, SUB], end


def test_a_space_between_the_base_and_the_script_breaks_the_link():
    assert positions([_s("que ", 0), _s("7", 20, 7, 96)]) == [BASE, BASE]
    separated = [_s("que", 0), _s(" ", 15, 7, 100), _s("7", 18.5, 7, 96)]
    assert positions(separated) == [BASE, BASE, BASE]
    body_space = [_s("que", 0), _s(" ", 15, 10, 100), _s("7", 20, 7, 96)]
    assert positions(body_space) == [BASE, BASE, BASE]


def test_a_space_inside_a_script_does_not_break_it():
    spans = [_s("a", 0), _s("n", 5, 7, 101.5), _s(" ", 8.5, 7, 101.5), _s("+", 12, 7, 101.5)]
    assert positions(spans) == [BASE, SUB, BASE, SUB]


def test_the_marker_is_never_a_script_nor_a_base():

    spans = [_s("a)", 0), _s("1", 10, 7, 96)]
    assert positions(spans, marker_end=2) == [BASE, BASE]
    assert positions(spans) == [BASE, SUP]
    assert positions([_s("a", 0), _s("1", 5, 7, 96)], marker_end=2) == [BASE, BASE]
    assert positions([_s("1.", 0, 7, 96), _s(" resto", 7, 10)], marker_end=2) == [BASE, BASE]


def test_a_body_size_space_cuts_the_chain_even_after_another_script():
    spans = [_s("a", 0), _s("n", 5, 7, 101.5), _s(" ", 8.5, 10, 100), _s("m", 13.5, 7, 101.5)]
    assert positions(spans) == [BASE, SUB, BASE, BASE]


def test_a_period_is_not_a_base():
    assert positions([_s("fim.", 0), _s("2", 20, 7, 96)]) == [BASE, BASE]


def test_a_span_that_contains_the_marker_can_still_be_the_base():
    spans = [_s("1. Seja a", 0), _s("n", 45, 7, 101.5)]
    assert positions(spans, marker_end=3) == [BASE, SUB]


def test_empty_spans_and_zero_sizes_are_safe():
    assert positions([]) == []
    assert positions([_s("a", 0), ScriptSpan("n", 0.0, 101.5, 5, 8)]) == [BASE, BASE]
    assert positions([_s("a", 0), ScriptSpan("  ", 7, 101.5, 5, 8)]) == [BASE, BASE]



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction import pdf as pdf_module  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402


def _raw(*spans, direction=(1.0, 0.0)):

    return {
        "dir": direction,
        "spans": [
            {"text": t, "size": size, "origin": (x0, base), "bbox": (x0, base - size, x1, base + 2), "font": "Helvetica"}
            for t, size, base, x0, x1 in spans
        ],
    }


def test_a_raw_line_reads_its_scripts():
    line = _raw(("a", 10, 100, 0, 5), ("n", 7, 101.5, 5, 9))
    assert pdf_module._script_positions(line, ["a", "n"]) == [BASE, SUB]


def test_a_marker_at_the_start_of_a_raw_line_is_left_alone():
    line = _raw(("a) ", 10, 100, 0, 15), ("1", 7, 96, 15, 19))
    assert pdf_module._script_positions(line, ["a) ", "1"]) == [BASE, BASE]
    line = _raw(("12. Seja a", 10, 100, 0, 50), ("n", 7, 101.5, 50, 54))
    assert pdf_module._script_positions(line, ["12. Seja a", "n"]) == [BASE, SUB]


def test_a_rotated_line_has_no_scripts():
    line = _raw(("a", 10, 100, 0, 5), ("n", 7, 101.5, 5, 9), direction=(0.0, -1.0))
    assert pdf_module._script_positions(line, ["a", "n"]) == [BASE, BASE]


def test_a_tilted_or_reversed_line_has_no_scripts():
    spans = (("a", 10, 100, 0, 5), ("n", 7, 101.5, 5, 9))
    assert pdf_module._script_positions(_raw(*spans, direction=(0.9, 0.4)), ["a", "n"]) == [BASE, BASE]
    assert pdf_module._script_positions(_raw(*spans, direction=(-1.0, 0.0)), ["a", "n"]) == [BASE, BASE]
    assert pdf_module._script_positions(_raw(*spans, direction=(1.0, 0.0)), ["a", "n"]) == [BASE, SUB]


def test_a_script_glued_to_the_marker_has_no_base():

    line = _raw(("1)", 10, 100, 0, 8), (" 2", 7, 96, 8, 14))
    assert pdf_module._script_positions(line, ["1)", " 2"]) == [BASE, BASE]
    other = _raw(("1)x", 10, 100, 0, 8), (" 2", 7, 96, 8, 14))
    assert pdf_module._script_positions(other, ["1)x", " 2"]) == [BASE, SUP]


def test_a_line_without_geometry_has_no_scripts():
    line = {"spans": [{"text": "a", "font": "x"}, {"text": "n", "font": "x"}]}
    assert pdf_module._script_positions(line, ["a", "n"]) == [BASE, BASE]


def test_the_texts_used_are_the_recomposed_ones():
    line = _raw(("a", 10, 100, 0, 5), ("n", 7, 101.5, 5, 9))
    assert pdf_module._script_positions(line, ["a", "="]) == [BASE, SUB]
    assert pdf_module._script_positions(line, ["a=", "n"]) == [BASE, BASE]




def _run(text, align=BASE, geometry=False):
    return RawRun(text=text, vertical_align=align, vertical_from_geometry=geometry)


def _document(*paragraphs):
    return RichRawDocument(source_path="x.pdf", paragraphs=[RawParagraph(runs=list(p), page=1) for p in paragraphs])


def test_the_parser_flags_geometry_scripts_once_per_group_and_lowers_the_confidence():
    exercises, _, _ = parse_docx_document_full(_document(
        [_run("1. Seja a"), _run("n", SUB, True), _run("+", SUB, True), _run("1", SUB, True), _run(" e x"), _run("2", SUP, True)],
        [_run("2. Outro")],
    ))

    assert exercises[0].confidence is Confidence.MEDIUM
    assert exercises[0].issues == [geometry_scripts_issue(2, '". Seja a[n+1] e x2"')]
    assert exercises[1].issues == [] and exercises[1].confidence is Confidence.HIGH


def test_the_script_keeps_its_position_in_the_blocks():
    exercises, _, _ = parse_docx_document_full(_document([_run("1. a"), _run("n", SUB, True)], [_run("2. b")]))
    assert [(b.text, b.vertical_align) for b in exercises[0].statement.blocks] == [("a", BASE), ("n", SUB)]


def test_a_script_that_the_file_declared_is_not_a_geometry_issue():
    exercises, _, _ = parse_docx_document_full(_document([_run("1. H"), _run("2", SUB)], [_run("2. b")]))
    assert exercises[0].issues == [] and exercises[0].confidence is Confidence.HIGH


def test_the_issue_message_names_the_geometry():
    message = geometry_scripts_issue(3, '"a[n]"')
    assert message.startswith("posição de subscrito/sobrescrito inferida pela geometria")
    assert "3 trecho(s)" in message and '"a[n]"' in message


def test_two_separate_scripts_are_two_groups():
    exercises, _, _ = parse_docx_document_full(_document(
        [_run("1. a"), _run("n", SUB, True), _run(" b"), _run("m", SUB, True)], [_run("2. c")],
    ))
    assert exercises[0].issues == [geometry_scripts_issue(2, '"1. a[n] bm"')]


def test_a_script_in_the_preamble_is_flagged_there():
    _, preamble, _ = parse_docx_document_full(_document([_run("Prova de a"), _run("n", SUB, True)], [_run("1. a")]))
    assert preamble.issues == [geometry_scripts_issue(1, '"ova de a[n]"')]


def test_scripts_in_alternatives_are_counted_too():
    exercises, _, _ = parse_docx_document_full(_document(
        [_run("1. Qual?")], [_run("a) x"), _run("2", SUP, True)], [_run("b) y")],
    ))
    assert exercises[0].issues == [geometry_scripts_issue(1, '"a) x[2]"')]



from exercise_formatter.output.docx_writer import ExamLayout, write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_scripts_document().save(regenerated)
    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(FIXTURE).extract().paragraphs


def _aligns(paragraph):
    return [(run.text, run.vertical_align) for run in paragraph.runs]


def test_the_fixture_extraction():
    paragraphs = PdfExtractor(FIXTURE).extract().paragraphs
    assert _aligns(paragraphs[0]) == [
        ("1. Seja a", BASE), ("n+1", SUB), (" = 3", BASE), ("n-1", SUP), (" e H", BASE), ("2", SUB), ("O.", BASE),
    ]


def test_what_is_not_a_script_stays_on_the_line():

    paragraphs = PdfExtractor(FIXTURE).extract().paragraphs
    for paragraph in paragraphs[1:]:
        assert all(run.vertical_align == BASE and not run.vertical_from_geometry for run in paragraph.runs)


def test_the_fixture_exercise_and_json():
    document = run_file(FIXTURE)
    first, second = document.exercises

    assert first.confidence is Confidence.MEDIUM
    assert first.issues == [geometry_scripts_issue(3, '". Seja a[n+1] = 3n-"')]
    assert second.issues == [] and second.confidence is Confidence.HIGH

    blocks = document_to_dict(document)["exercises"][0]["statement"]["blocks"]
    assert [(b["text"], b["vertical_align"]) for b in blocks] == [
        ("Seja a", "baseline"), ("n+1", "subscript"), (" = 3", "baseline"), ("n-1", "superscript"),
        (" e H", "baseline"), ("2", "subscript"), ("O.", "baseline"),
    ]


def test_the_word_file_has_the_subscripts_and_superscripts(tmp_path):
    target = tmp_path / "prova.docx"
    write_docx(run_file(FIXTURE), target, ExamLayout(columns=1))

    with zipfile.ZipFile(target) as package:
        xml = package.read("word/document.xml").decode("utf-8")
    pattern = r'<w:vertAlign w:val="(\w+)"/>(?:(?!</w:r>).)*?<w:t[^>]*>([^<]*)</w:t>'
    runs = re.findall(pattern, xml)
    assert runs == [("subscript", "n+1"), ("superscript", "n-1"), ("subscript", "2")]
