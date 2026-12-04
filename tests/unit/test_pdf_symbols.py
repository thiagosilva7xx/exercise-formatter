"""Símbolos que o PDF de um documento LaTeX desenha em pedaços ou numa fonte que
o extrator tratava como texto comum.

"q ≠ 1" saía "q̸ = 1": em LaTeX, ``\\neq`` é ``\\not`` e ``=``; a barra é um
caractere de largura zero na CMSY10 (U+0338), escrito **antes** da relação, e,
combinante, ela se prendia ao "q". E o "R" de ℝ (MSBM10), o "⩾" (MSAM10) e os
dígitos e o "+" da CMR10 passavam sem aviso: uma fonte de matemática deve dar
``is_math_font`` em **todo** caractere dela.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.extraction.pdf import (
    _BLACKBOARD,
    _NEGATION_BAR,
    _NEGATIONS,
    _MATH_FONTS,
    _recomposed_texts,
    _span_formatting,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_math_symbols.pdf"
BAR = _NEGATION_BAR


def _spans(*parts):
    return [{"font": font, "text": text} for font, text in parts]




@pytest.mark.parametrize("relation,negated", sorted(_NEGATIONS.items()))
def test_every_relation_is_negated_by_the_bar_before_it(relation, negated):
    texts = _recomposed_texts(_spans(("CMMI10", "q"), ("CMSY10", BAR), ("CMR10", f" {relation} 1")), True)
    assert "".join(texts) == f"q {negated} 1"


def test_the_case_of_the_roteiro_q_is_not_equal_to_one():

    spans = _spans(("CMMI10", " q"), ("CMSY10", BAR), ("CMR10", " "), ("CMR10", "= 1"))
    assert "".join(_recomposed_texts(spans, True)) == " q ≠ 1"


def test_the_bar_written_right_after_the_relation_with_nothing_after_it_also_composes():
    assert "".join(_recomposed_texts(_spans(("CMSY10", "∈" + BAR)), True)) == "∉"
    assert "".join(_recomposed_texts(_spans(("CMR10", "x ="), ("CMSY10", BAR)), True)) == "x ≠"


def test_the_bar_before_exists_goes_to_the_exists_not_to_the_relation_before():

    spans = _spans(("CMR10", "f(x) ="), ("CMSY10", BAR), ("CMSY10", "∃"))
    text = "".join(_recomposed_texts(spans, True))
    assert text == "f(x) =∄" and "≠" not in text


def test_the_bar_with_a_character_after_it_that_is_not_in_the_table_is_not_stolen_by_the_relation_before():

    spans = _spans(("CMR10", "f(x) ="), ("CMSY10", BAR), ("CMSY10", "⊕"))
    assert "".join(_recomposed_texts(spans, True)) == "f(x) =" + BAR + "⊕"
    assert _span_formatting("CMSY10", BAR, True)[2]
    spans = _spans(("CMR10", "x ="), ("CMSY10", BAR), ("CMR10", " 1"))
    assert "".join(_recomposed_texts(spans, True)) == "x =" + BAR + " 1"


def test_the_bar_before_exists_composes_to_the_negated_quantifier():
    assert "".join(_recomposed_texts(_spans(("CMR10", "f(x) "), ("CMSY10", BAR), ("CMSY10", "∃")), True)) == "f(x) ∄"
    assert _NEGATIONS["∃"] == "∄"


def test_the_bar_with_a_space_before_a_relation_does_not_attach_backwards():

    spans = _spans(("CMR10", "a ="), ("CMR10", " b "), ("CMSY10", BAR), ("CMR10", "< c"))
    assert "".join(_recomposed_texts(spans, True)) == "a = b ≮ c"


def test_a_bar_without_a_relation_nearby_stays_and_two_bars_compose_separately():
    assert "".join(_recomposed_texts(_spans(("CMMI10", "q"), ("CMSY10", BAR), ("CMMI10", " r")), True)) == f"q{BAR} r"
    spans = _spans(("CMSY10", BAR), ("CMR10", "= 1,"), ("CMSY10", BAR), ("CMR10", "< 2"))
    assert "".join(_recomposed_texts(spans, True)) == "≠ 1,≮ 2"


def test_the_bar_of_a_text_font_is_an_accent_and_stays():
    spans = _spans(("URWPalladioL-Roma", "a" + BAR), ("URWPalladioL-Roma", " = b"))
    assert "".join(_recomposed_texts(spans, True)) == "a" + BAR + " = b"


def test_the_bar_composes_only_with_the_next_non_space_character():
    spans = _spans(("CMSY10", BAR), ("CMR10", "  "), ("CMMI10", "y ="))
    assert "".join(_recomposed_texts(spans, True)) == BAR + "  y ="


def test_the_negation_does_not_change_the_number_of_spans():
    spans = _spans(("CMMI10", " q"), ("CMSY10", BAR), ("CMR10", "= 1"))
    assert len(_recomposed_texts(spans, True)) == 3




def test_the_blackboard_capitals_of_msbm_become_their_letters():
    assert "".join(_recomposed_texts(_spans(("MSBM10", "R"), ("MSBM10", "ZNQC")), True)) == "ℝℤℕℚℂ"
    assert _BLACKBOARD["A"] == "𝔸" and len(_BLACKBOARD) == 26


def test_only_msbm_and_only_capitals():
    assert "".join(_recomposed_texts(_spans(("MSBM10", "k"), ("CMR10", "R"), ("Helvetica", "R")), True)) == "kRR"
    assert "".join(_recomposed_texts(_spans(("ABCDEF+MSBM10", "R")), True)) == "ℝ"




@pytest.mark.parametrize("hint", _MATH_FONTS)
def test_every_listed_math_font_is_math(hint):
    assert _span_formatting(hint.upper() + "10", "x")[2] is True


@pytest.mark.parametrize("font", ["MSAM10", "MSBM10", "EUFM10", "EUSM10", "WASY10", "STMARY10", "LASY10", "RSFS10",
                                  "CMMIB10", "CMBSY10", "TXSYA", "PXSYA"])
def test_the_ams_euler_and_symbol_families_are_math(font):
    assert _span_formatting(font, "⩾")[2] is True


@pytest.mark.parametrize("font", ["CMR10", "CMR8", "CMR6", "CMBX12", "CMTI10", "CMSL10", "CMSS10", "ABCDEF+CMR10"])
def test_the_tex_text_families_are_math_when_the_body_is_another_font(font):
    assert _span_formatting(font, "1", tex_roman_is_math=True)[2] is True
    assert _span_formatting(font, "1", tex_roman_is_math=False)[2] is False


@pytest.mark.parametrize("font", ["CMTT10", "URWPalladioL-Roma", "SFTT1095", "Helvetica", "Times-Roman"])
def test_typewriter_and_ordinary_fonts_stay_text(font):
    assert _span_formatting(font, "1", tex_roman_is_math=True)[2] is False



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _generator():
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    return generate_pdf_fixture


def test_the_fixture_matches_the_generator(tmp_path):
    regenerated = tmp_path / "regerado.pdf"
    _generator().build_math_symbols_document().save(regenerated)
    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(FIXTURE).extract().paragraphs


def test_the_pdf_really_has_the_bar_before_the_relation():

    with pymupdf.open(FIXTURE) as doc:
        spans = [s for b in doc[0].get_text("dict")["blocks"] for l in b["lines"] for s in l["spans"]]
    texts = [(s["font"], s["text"]) for s in spans]
    index = texts.index(("CMSY10", BAR))
    assert texts[index - 1] == ("CMMI10", "q") and texts[index + 1] == ("CMR10", " = 1")


def test_the_fixture_reads_q_not_equal_to_one_and_the_reals():
    first, second = run_file(FIXTURE).exercises
    assert "".join(b.text for b in first.statement.blocks) == "Sabe-se que q ≠ 1, e que x pertence a ℝ."
    assert BAR not in first.raw_text


def test_every_math_font_character_of_the_fixture_has_a_warning():

    first, second = run_file(FIXTURE).exercises
    for exercise in (first, second):
        assert exercise.confidence == Confidence.MEDIUM
        assert sum("trecho(s) em fonte matemática" in issue for issue in exercise.issues) == 1
    count = int(next(i for i in second.issues if "trecho(s) em fonte" in i).split()[0])
    assert count >= 2


def test_the_extractor_flags_the_math_runs_and_only_them():
    document = PdfExtractor(FIXTURE).extract()
    runs = [r for p in document.paragraphs for r in p.runs if r.text.strip()]
    math = {r.text for r in runs if r.is_math_font}
    plain = {r.text for r in runs if not r.is_math_font}

    assert {"q", " ≠ 1", "ℝ", "2 + 3", "N"} <= math
    assert "ℝ" in math and "2 + 3" in math and "N" in math
    assert "q" not in plain and "ℝ" not in plain and "1. Sabe-se que " in plain




def _doc(*paragraphs):
    from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument

    built = [RawParagraph(runs=list(runs)) for runs in paragraphs]
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def test_math_font_text_in_the_preamble_gets_a_warning_too():

    from exercise_formatter.domain.document import RawRun
    from exercise_formatter.domain.models import ExerciseDocument
    from exercise_formatter.parsing.docx_parser import parse_docx_document, preamble_math_issue, unmapped_characters_issue
    from exercise_formatter.pipeline.json_export import document_to_dict

    document = _doc(
        [RawRun("Seja "), RawRun("an+1", is_math_font=True), RawRun(" e "), RawRun("q ≠ 1", is_math_font=True)],
        [RawRun("a�b", unmapped_offsets=(1,))],
        [RawRun("1. Calcule x")], [RawRun("a) 1")], [RawRun("b) 2")],
    )
    exercises, preamble = parse_docx_document(document)

    assert preamble.issues == [preamble_math_issue(2), unmapped_characters_issue(1)]
    assert exercises[0].issues == []
    payload = document_to_dict(ExerciseDocument("x.pdf", "pdf", exercises, preamble))
    assert payload["preamble"]["issues"] == preamble.issues


def test_a_plain_preamble_has_no_warnings():
    from exercise_formatter.domain.document import RawRun
    from exercise_formatter.parsing.docx_parser import parse_docx_document

    _, preamble = parse_docx_document(_doc([RawRun("Lista de exercícios")], [RawRun("1. a")], [RawRun("a) 1")], [RawRun("b) 2")]))
    assert preamble.issues == []


def test_two_bars_in_the_same_span_compose_each_with_its_relation():

    assert "".join(_recomposed_texts(_spans(("CMSY10", f"{BAR}= 1,{BAR}< 2")), True)) == "≠ 1,≮ 2"


def test_the_text_of_a_region_is_recomposed_too():
    from exercise_formatter.extraction.pdf import _region_lines

    def span(font, text, x):
        return {"font": font, "text": text, "bbox": (x, 100, x + 10, 112)}

    block = {"type": 0, "lines": [{"bbox": (72, 100, 120, 112), "spans": [
        span("CMMI10", "q", 72), span("CMSY10", BAR, 82), span("CMR10", " = 1", 82), span("MSBM10", "R", 100)]}]}
    [line] = _region_lines(0, [block], set(), True)

    assert [s.text for s in line.spans] == ["q", "", " ≠ 1", "ℝ"]
    assert all(s.is_math for s in line.spans)


def test_the_body_font_flag_defaults_to_off_when_nothing_says_otherwise():

    from exercise_formatter.extraction.pdf import _ImageCollector, _extract_paragraphs

    block = {"type": 0, "lines": [{"bbox": (72, 200, 200, 212), "spans": [{"text": "1. 2 + 3 = 5", "font": "CMR10"}]}]}
    paragraphs, _, _ = _extract_paragraphs([(800, [block], {})], _ImageCollector())
    assert not any(run.is_math_font for p in paragraphs for run in p.runs)
