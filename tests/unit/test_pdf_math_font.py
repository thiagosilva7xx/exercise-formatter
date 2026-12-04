"""Detecção de fonte de matemática em PDF (``extraction/pdf.py``), isolada
de PyMuPDF: ``_span_formatting`` olha o nome da fonte e, só na família
Symbol, também o texto do span."""

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import _span_formatting

FORMULA = "α + β"


@pytest.mark.parametrize(
    "font_name",
    [
        "CambriaMath",
        "STIXGeneral",
        "SymbolMT",
        "Symbol",
        "LMMathItalic10-Regular",
        "LMMathSymbols8-Regular",
        "CMMI10",
        "CMSY10",
        "CMEX10",
    ],
)
def test_known_math_fonts_are_flagged(font_name):
    _, _, is_math = _span_formatting(font_name, FORMULA)
    assert is_math is True, font_name


@pytest.mark.parametrize(
    "font_name",
    [
        "Helvetica",
        "Helvetica-Bold",
        "Times-Italic",
        "Arial-BoldMT",
        "Calibri",
        "CMR10",
        "CMSS10",
    ],
)
def test_non_math_fonts_are_not_flagged(font_name):
    _, _, is_math = _span_formatting(font_name, FORMULA)
    assert is_math is False, font_name


def test_math_font_never_infers_bold_or_italic_even_when_the_name_says_so():

    for font_name in ("LMMathItalic10-Regular", "CambriaMath-Bold", "STIX-BoldItalic"):
        is_bold, is_italic, is_math = _span_formatting(font_name, FORMULA)
        assert is_math is True, font_name
        assert is_bold is False, font_name
        assert is_italic is False, font_name


def test_non_math_bold_and_italic_are_still_inferred_normally():

    is_bold, is_italic, is_math = _span_formatting("Arial-BoldItalicMT", FORMULA)
    assert is_math is False
    assert is_bold is True
    assert is_italic is True




@pytest.mark.parametrize(
    "text",
    [
        "\x1f",
        "\x14\x15",
        "",
        " \x1f",
        "   ",
        "",
    ],
)
def test_symbol_without_a_visible_symbol_is_not_math(text):
    for font_name in ("SymbolMT", "Symbol"):
        _, _, is_math = _span_formatting(font_name, text)
        assert is_math is False, (font_name, text)


@pytest.mark.parametrize("text", ["α", "∑", "≤", "α", " π "])
def test_symbol_with_a_visible_symbol_is_math(text):
    _, _, is_math = _span_formatting("SymbolMT", text)
    assert is_math is True, text


def test_a_math_font_whose_name_contains_symbol_is_math_whatever_the_text():

    for text in ("\x1f", "", " "):
        _, _, is_math = _span_formatting("LMMathSymbols10-Regular", text)
        assert is_math is True, text




def test_math_alphabet_in_an_ordinary_font_is_math():

    _, _, is_math = _span_formatting("DejaVuSerif", "𝑐𝑚𝑠")
    assert is_math is True


@pytest.mark.parametrize("char", ["\U0001d400", "\U0001d7ff", "𝜆", "𝐹", "𝟎"])
def test_the_whole_math_alphabet_range_counts(char):
    _, _, is_math = _span_formatting("Calibri", f"velocidade {char} = 3")
    assert is_math is True, hex(ord(char))


@pytest.mark.parametrize(
    "text",
    [
        "Qual é a velocidade, em cm/s, da onda?",
        "Ação, reação, ênfase — çãõéí",
        "α + β = γ",
        "√2 ≤ x ≈ 1,41 · 10³",
        "\U0001d3ff",
        "\U0001d800",
    ],
)
def test_ordinary_text_in_an_ordinary_font_is_not_math(text):
    _, _, is_math = _span_formatting("DejaVuSerif", text)
    assert is_math is False, text


def test_math_alphabet_gets_the_same_issue_and_confidence_as_a_math_font():

    from exercise_formatter.domain.document import RichRawDocument
    from exercise_formatter.domain.models import Confidence
    from exercise_formatter.extraction.pdf import _text_block_lines
    from exercise_formatter.extraction.pdf_reflow import reflow_lines
    from exercise_formatter.parsing.docx_parser import parse_docx_document

    def block(*spans):
        return {"lines": [{"spans": [{"text": t, "font": f} for t, f in spans]}]}

    def parse(*spans):
        lines = _text_block_lines(block(*spans)) + _text_block_lines(block(("a) 400", "DejaVuSerif"))) \
            + _text_block_lines(block(("b) 340", "DejaVuSerif")))
        document = RichRawDocument(source_path="x.pdf", paragraphs=reflow_lines(lines))
        [exercise], _ = parse_docx_document(document)
        return exercise

    alphabet = parse(("1. A velocidade vale 400 ", "DejaVuSerif"), ("𝑐𝑚𝑠", "DejaVuSerif"))
    font = parse(("1. A velocidade vale 400 ", "DejaVuSerif"), ("cms", "CambriaMath"))
    plain = parse(("1. A velocidade vale 400 cm/s", "DejaVuSerif"))

    prefix = "1 trecho(s) em fonte matemática — extração de PDF não garante ordem nem correção de fórmulas"
    assert alphabet.confidence == font.confidence == Confidence.MEDIUM
    assert [i.split(" (ex.")[0] for i in alphabet.issues] == [i.split(" (ex.")[0] for i in font.issues] == [
        prefix + ", revisar manualmente"
    ]
    assert "[𝑐𝑚𝑠]" in alphabet.issues[0]
    assert plain.confidence == Confidence.HIGH and plain.issues == []
