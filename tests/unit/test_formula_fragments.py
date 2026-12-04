"""Numeros que parecem marcador de exercicio mas sao parte de uma formula.

O denominador "81." de uma fracao, o radicando "5." de uma raiz, o "100." de uma
fracao com a frase seguinte na mesma linha: linhas curtas que o texto puro nao
distingue de "81." de um exercicio. A geometria distingue: uma barra junto, ou uma
peca empilhada dentro de uma regiao de formula, ou um sinal de raiz imediatamente
antes. Essas linhas nao abrem exercicio: ficam no texto do exercicio em que estao,
que ganha um aviso.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence
from exercise_formatter.extraction.pdf_regions import (
    FormulaRegion,
    Line,
    Span,
    formula_fragment_lines,
)
from exercise_formatter.parsing.docx_parser import (
    formula_fragments_issue,
    parse_docx_document_full,
)
from exercise_formatter.parsing.exercise_segmenter import segment_exercises

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_false_markers.pdf"


def _line(key, bbox, *spans):
    x0, y0, x1, y1 = bbox
    width = (x1 - x0) / max(len(spans), 1)
    built = tuple(Span(t, (x0 + i * width, y0, x0 + (i + 1) * width, y1), m) for i, (t, m) in enumerate(spans))
    return Line((0, key), bbox, built)


def _region(bbox):
    return FormulaRegion(mode="inline", members=[], bbox=bbox)


NUMERATOR = _line(1, (160, 116, 168, 128), ("7", True))
DENOMINATOR = _line(2, (158, 134, 174, 146), ("81.", True))
BAR = (156.0, 132.5, 172.0, 132.5)


def _found(lines, formulas=(), rules=()):
    return formula_fragment_lines(list(lines), list(formulas), list(rules))




def test_a_number_under_a_fraction_bar_is_a_fragment():
    assert _found([NUMERATOR, DENOMINATOR], rules=[BAR]) == {DENOMINATOR.key}


def test_a_bar_alone_is_enough_even_with_the_numerator_in_a_wide_line():
    wide = _line(1, (100, 116, 300, 128), ("Como |Cn| = ", False), ("7", True))
    assert _found([wide, DENOMINATOR], rules=[BAR]) == {DENOMINATOR.key}


def test_the_number_may_be_followed_by_text_in_the_same_line():
    line = Line((0, 2), (158, 134, 258, 146), (
        Span("100.", (158, 134, 174, 146), True), Span(" Assim, o valor cai.", (174, 134, 258, 146), False),
    ))
    assert _found([NUMERATOR, line], rules=[BAR]) == {line.key}


def test_a_closing_parenthesis_alone_on_its_line_is_no_longer_a_marker_so_there_is_no_fragment_to_protect():
    line = _line(2, (158, 134, 174, 146), ("2)", True))
    assert _found([line], rules=[BAR]) == set()


def test_without_a_bar_or_a_formula_the_label_stays_a_marker():
    assert _found([NUMERATOR, DENOMINATOR]) == set()
    assert _found([DENOMINATOR]) == set()


def test_a_long_rule_is_a_separator_not_a_fraction_bar():
    assert _found([DENOMINATOR], rules=[(72.0, 132.5, 523.0, 132.5)]) == set()


def test_a_thick_stroke_is_not_a_bar():
    assert _found([DENOMINATOR], rules=[(156.0, 128.0, 172.0, 134.0)]) == set()


def test_a_bar_that_only_touches_the_number_a_little_is_not_its_bar():
    assert _found([DENOMINATOR], rules=[(170.0, 132.5, 186.0, 132.5)]) == set()
    assert _found([DENOMINATOR], rules=[(158.0, 132.5, 166.0, 132.5)]) == {DENOMINATOR.key}


def test_a_bar_far_from_the_number_is_not_its_bar():
    assert _found([DENOMINATOR], rules=[(156.0, 100.0, 172.0, 100.0)]) == set()
    assert _found([DENOMINATOR], rules=[(156.0, 150.0, 172.0, 150.0)]) == {DENOMINATOR.key}
    assert _found([DENOMINATOR], rules=[(156.0, 175.0, 172.0, 175.0)]) == set()


def test_a_bar_below_the_number_counts_too():
    numerator = _line(1, (160, 116, 168, 128), ("1.", True))
    assert _found([numerator], rules=[(156.0, 131.0, 172.0, 131.0)]) == {numerator.key}




def test_a_stacked_number_inside_a_formula_region_is_a_fragment_without_a_bar():
    assert _found([NUMERATOR, DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == {DENOMINATOR.key}


def test_inside_a_formula_region_but_alone_it_stays_a_marker():
    assert _found([DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == set()


def test_stacked_but_outside_every_formula_region_it_stays_a_marker():
    assert _found([NUMERATOR, DENOMINATOR], formulas=[_region((300, 110, 340, 150))]) == set()


def test_a_wide_line_right_above_is_not_a_numerator():
    wide = _line(1, (116, 116, 216, 128), ("Uma linha larga centrada", False))
    assert _found([wide, DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == set()


def test_a_line_that_does_not_overlap_horizontally_is_not_stacked():
    beside = _line(1, (300, 116, 308, 128), ("7", True))
    assert _found([beside, DENOMINATOR], formulas=[_region((150, 110, 320, 150))]) == set()


def test_a_formula_region_that_is_only_beside_or_above_does_not_contain_the_number():
    assert _found([NUMERATOR, DENOMINATOR], formulas=[_region((150, 300, 180, 340))]) == set()
    assert _found([NUMERATOR, DENOMINATOR], formulas=[_region((400, 110, 440, 150))]) == set()


def test_a_left_aligned_neighbour_is_a_list_not_a_fraction():

    left = _line(1, (158, 116, 164, 128), ("7", True))
    assert _found([left, DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == set()
    near = _line(1, (159, 116, 167, 128), ("7", True))
    assert _found([near, DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == {DENOMINATOR.key}


def test_an_answer_key_item_inside_a_formula_region_stays_a_marker():

    item = Line((0, 2), (65, 134, 200, 146), (
        Span("25. ", (65, 134, 81, 146), False), Span("a) A(1, 1)", (81, 134, 200, 146), True),
    ))
    below = _line(3, (66, 148, 80, 160), ("1,5", True))
    region = [_region((60, 130, 210, 165))]
    assert _found([item, below], formulas=region) == set()
    only = Line((0, 2), (65, 134, 81, 146), (Span("25.", (65, 134, 81, 146), True),))
    above = _line(3, (66, 120, 80, 132), ("1,5", True))
    assert _found([above, only], formulas=region) == {only.key}


def test_a_line_on_the_same_baseline_is_not_stacked():
    same = _line(1, (160, 134, 168, 146), ("7", True))
    assert _found([same, DENOMINATOR], formulas=[_region((150, 110, 180, 150))]) == set()


def test_a_line_too_far_above_is_not_stacked():
    far = _line(1, (160, 60, 168, 72), ("7", True))
    assert _found([far, DENOMINATOR], formulas=[_region((150, 50, 180, 150))]) == set()




def test_a_number_right_after_a_radical_sign_is_a_fragment():
    radical = _line(1, (483, 417, 492, 428), ("√", True))
    radicand = _line(2, (492, 418, 502, 438), ("5.", True))
    assert _found([radical, radicand]) == {radicand.key}


def test_a_radical_sign_far_before_the_number_does_not_count():
    radical = _line(1, (400, 417, 409, 428), ("√", True))
    radicand = _line(2, (492, 418, 502, 438), ("5.", True))
    assert _found([radical, radicand]) == set()


def test_a_radical_sign_on_another_row_does_not_count():
    radical = _line(1, (483, 380, 492, 391), ("√", True))
    radicand = _line(2, (492, 418, 502, 438), ("5.", True))
    assert _found([radical, radicand]) == set()


def test_a_line_with_a_radical_sign_in_the_middle_does_not_count():
    other = _line(1, (440, 417, 492, 428), ("√ e mais", False))
    radicand = _line(2, (492, 418, 502, 438), ("5.", True))
    assert _found([other, radicand]) == set()




def test_only_a_leading_number_marker_is_a_candidate():
    for index, text in enumerate(("Exercício 3.", "a)", "Resolva")):
        line = _line(2, (158, 134, 214, 146), (text, True))
        assert _found([line], rules=[(158.0, 132.5, 214.0, 132.5)]) == set(), index


def test_only_the_marker_counts_not_the_rest_of_the_line():

    line = _line(2, (158, 134, 274, 146), ("3. ", False), ("Resolva a conta.", False))
    assert _found([line], rules=[(200.0, 132.5, 216.0, 132.5)]) == set()




def test_the_segmenter_ignores_blocked_markers():
    text = "1. Calcule\n7\n81.\n2. Outro\n"
    assert [b.identifier for b in segment_exercises(text)] == ["1", "81", "2"]
    start = text.index("81.")
    blocked = [(start, start + 3)]
    assert [b.identifier for b in segment_exercises(text, blocked)] == ["1", "2"]
    assert segment_exercises(text, blocked)[0].text == "1. Calcule\n7\n81.\n"


def test_a_blocked_range_is_half_open():
    text = "1. a\n2. b\n"
    second = text.index("2.")
    assert [b.identifier for b in segment_exercises(text, [(second + 1, second + 3)])] == ["1", "2"]
    assert [b.identifier for b in segment_exercises(text, [(second - 1, second)])] == ["1", "2"]
    assert [b.identifier for b in segment_exercises(text, [(second, second + 1)])] == ["1"]




def _doc(*paragraphs):
    built = [
        RawParagraph(runs=[RawRun(text=text, formula_fragment=fragment)], page=1)
        for text, fragment in (p if isinstance(p, tuple) else (p, False) for p in paragraphs)
    ]
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def test_the_parser_does_not_open_an_exercise_in_a_fragment_and_flags_the_one_it_is_in():
    exercises, _, _ = parse_docx_document_full(_doc("1. Calcule", "7", ("81.", True), "Fim.", "2. Outro"))

    assert [e.identifier for e in exercises] == ["1", "2"]
    assert "81." in exercises[0].raw_text and "Fim." in exercises[0].raw_text
    assert exercises[0].issues == [formula_fragments_issue(1)]
    assert exercises[0].confidence is Confidence.MEDIUM
    assert exercises[1].issues == [] and exercises[1].confidence is Confidence.HIGH


def test_the_same_line_without_the_flag_opens_an_exercise():
    exercises, _, _ = parse_docx_document_full(_doc("1. Calcule", "7", "81.", "Fim.", "2. Outro"))
    assert [e.identifier for e in exercises] == ["1", "81", "2"]


def test_the_issue_counts_every_fragment_of_the_exercise():
    exercises, _, _ = parse_docx_document_full(_doc("1. Calcule", ("81.", True), "e", ("100.", True), "2. Outro"))
    assert exercises[0].issues == [formula_fragments_issue(2)]


def test_a_fragment_in_the_preamble_is_flagged_there():
    _, preamble, _ = parse_docx_document_full(_doc("Prova", ("81.", True), "1. Primeiro"))
    assert preamble.issues == [formula_fragments_issue(1)]


def test_a_fragment_in_a_section_lead_is_flagged_there():
    paragraphs = [
        RawParagraph(runs=[RawRun(text="1. Primeiro")], page=1),
        RawParagraph(runs=[RawRun(text="Gabarito")], page=1, is_title=True),
        RawParagraph(runs=[RawRun(text="81.", formula_fragment=True)], page=1),
        RawParagraph(runs=[RawRun(text="1. Resposta")], page=1),
    ]
    _, _, sections = parse_docx_document_full(RichRawDocument(source_path="x.pdf", paragraphs=paragraphs))
    assert sections[0].issues == [formula_fragments_issue(1)]


def test_the_issue_text_names_the_count():
    assert formula_fragments_issue(3).startswith("3 linha(s)")



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_false_markers_document().save(regenerated)
    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(FIXTURE).extract().paragraphs


def test_the_fixture_has_three_exercises_and_no_81_or_100():
    assert [e.identifier for e in run_file(FIXTURE).exercises] == ["1", "2", "3"]


def test_the_denominators_stay_in_the_text_of_their_exercise_with_a_warning():
    first, second, third = run_file(FIXTURE).exercises

    assert "81." in first.raw_text and "100. Assim, o valor cai." in second.raw_text
    assert first.issues == [formula_fragments_issue(1)] == second.issues
    assert first.confidence is second.confidence is Confidence.MEDIUM
    assert third.issues == [] and third.confidence is Confidence.HIGH


def test_the_genuine_marker_after_a_long_rule_still_opens_an_exercise():
    assert run_file(FIXTURE).exercises[2].raw_text == "3.\nResolva sem calculadora."


def test_the_json_carries_the_warning():
    payload = document_to_dict(run_file(FIXTURE))
    assert [e["identifier"] for e in payload["exercises"]] == ["1", "2", "3"]
    assert payload["exercises"][0]["issues"] == [formula_fragments_issue(1)]
