"""Fração empilhada no meio do texto corrido ("coeficiente angular −1/2, que passa por (4, 1);").

Num PDF de explicação de matemática (Geometria Analítica), o numerador é o fim da linha de cima e o denominador é o começo da
linha de baixo, que **continua** com a frase; a regra do denominador só aceitava, depois dele, a pontuação de fechamento, e
a fração saía como "−1" numa linha e "2, que passa por..." na outra. A geometria abaixo é a medida nesse PDF (em pontos);
o teste não usa o PDF, só os números.
"""

from __future__ import annotations

from exercise_formatter.extraction.pdf_fraction_bars import bar_fractions
from exercise_formatter.extraction.pdf_regions import Line, Span


def _span(text, bbox):
    return Span(text=text, bbox=bbox, is_math=False)


def _lines(tail_height):
    top = Line(
        (0, 0), (73.7, 741.4, 199.8, 754.7),
        (
            _span("b)", (73.7, 743.8, 83.0, 754.7)),
            _span(" de coeficiente angular", (83.0, 743.8, 183.4, 754.7)),
            _span(" −", (183.4, 743.2, 194.3, 754.1)),
            _span("1", (195.5, 741.4, 199.8, 749.4)),
        ),
    )
    bottom = Line(
        (0, 1), (195.5, 743.4, 297.6, 757.5),
        (
            _span("2", (195.5, 749.5, 199.8, 757.5)),
            _span(", que passa por", (201.0, 757.5 - tail_height, 268.0, 757.5)),
            _span(" (4, 1);", (268.0, 757.5 - tail_height, 297.6, 757.5)),
        ),
    )
    return [top, bottom]


BAR = [(195.5, 749.2, 199.8, 749.2)]


def test_a_fraction_whose_denominator_line_goes_on_with_the_sentence_is_one_fraction():
    [fraction] = bar_fractions(_lines(tail_height=10.9), BAR)
    assert (fraction.numerator, fraction.denominator) == ("1", "2")
    assert fraction.numerator_line == (0, 0) and fraction.denominator_line == (0, 1)


def test_a_denominator_followed_by_text_of_its_own_size_is_still_not_separated():
    assert bar_fractions(_lines(tail_height=8.0), BAR) == []
