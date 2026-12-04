"""Testes da remontagem de parágrafo (``extraction/pdf_reflow.py``), sem
precisar de PDF nenhum: a entrada é construída à mão, como o
``extraction/pdf.py`` a montaria a partir do PyMuPDF.
"""

from exercise_formatter.domain.document import RawRun
from exercise_formatter.extraction.pdf_reflow import PdfLine, PdfSpan, reflow_lines


def _line(text: str, is_bold: bool = False, is_italic: bool = False) -> PdfLine:
    return PdfLine(spans=(PdfSpan(text=text, is_bold=is_bold, is_italic=is_italic),))


def _texts(paragraph) -> str:
    return "".join(run.text for run in paragraph.runs)


def test_single_line_is_one_paragraph():
    paragraphs = reflow_lines([_line("1. Qual é a capital do Brasil?")])
    assert len(paragraphs) == 1
    assert _texts(paragraphs[0]) == "1. Qual é a capital do Brasil?"


def test_wrapped_sentence_without_terminal_punctuation_joins_with_a_space():

    paragraphs = reflow_lines(
        [
            _line("1. Qual é a capital do estado que faz fronteira"),
            _line("com a Bolívia e o Paraguai?"),
        ]
    )
    assert len(paragraphs) == 1
    assert _texts(paragraphs[0]) == (
        "1. Qual é a capital do estado que faz fronteira com a Bolívia e o Paraguai?"
    )


def test_terminal_punctuation_ends_the_paragraph():
    paragraphs = reflow_lines(
        [
            _line("1. Qual é a capital do Brasil?"),
            _line("a) Rio de Janeiro"),
        ]
    )
    assert len(paragraphs) == 2
    assert _texts(paragraphs[0]) == "1. Qual é a capital do Brasil?"
    assert _texts(paragraphs[1]) == "a) Rio de Janeiro"


def test_alternative_glued_to_statement_without_terminal_punctuation_still_breaks():

    paragraphs = reflow_lines(
        [
            _line("1. Qual é a capital do Brasil"),
            _line("a) Rio de Janeiro"),
            _line("b) Brasília"),
        ]
    )
    assert [_texts(p) for p in paragraphs] == [
        "1. Qual é a capital do Brasil",
        "a) Rio de Janeiro",
        "b) Brasília",
    ]


def test_three_alternatives_glued_together_still_separate():

    paragraphs = reflow_lines(
        [
            _line("2. Quanto é 2 + 2"),
            _line("a) 3"),
            _line("b) 4"),
            _line("c) 5"),
        ]
    )
    assert [_texts(p) for p in paragraphs] == [
        "2. Quanto é 2 + 2",
        "a) 3",
        "b) 4",
        "c) 5",
    ]


def test_last_line_always_ends_the_paragraph():
    paragraphs = reflow_lines([_line("texto sem pontuação nem marcador a seguir")])
    assert len(paragraphs) == 1


def test_empty_input_produces_no_paragraphs():
    assert reflow_lines([]) == []


def test_formatting_is_preserved_through_the_join():
    paragraphs = reflow_lines(
        [
            _line("1. Qual é a capital do"),
            PdfLine(
                spans=(
                    PdfSpan(text="Brasil", is_bold=True),
                    PdfSpan(text="?", is_bold=False),
                )
            ),
        ]
    )
    assert len(paragraphs) == 1
    runs = paragraphs[0].runs
    bold_runs = [r for r in runs if r.is_bold]
    assert bold_runs == [RawRun(text="Brasil", is_bold=True)]
    assert _texts(paragraphs[0]) == "1. Qual é a capital do Brasil?"


def test_empty_spans_do_not_produce_empty_runs():
    paragraphs = reflow_lines(
        [
            PdfLine(spans=(PdfSpan(text=""), PdfSpan(text="1. Enunciado."))),
        ]
    )
    assert len(paragraphs) == 1
    assert all(run.text for run in paragraphs[0].runs)


import pytest  # noqa: E402


@pytest.mark.parametrize("sign", ["-", "\u2212", "\u2013", "+", "="])
@pytest.mark.parametrize("following", ["5 unidades", "x vale", "Resolva"])
def test_a_line_ending_in_a_sign_keeps_it_and_never_glues_to_the_next_line(sign, following):

    paragraphs = reflow_lines([_line(f"o valor de x {sign}"), _line(following)])
    shown = " ".join(_texts(p) for p in paragraphs)
    assert shown == f"o valor de x {sign} {following}"
    assert sign in shown and f"{sign}{following[0]}" not in shown
