"""Falsos positivos de marcador causados por números no início da linha.

A detecção é por início de linha, então este é o ponto mais frágil do
parser. Os testes abaixo separam dois grupos: o que **não pode**
virar exercício de jeito nenhum, e o que inevitavelmente vira — e que,
por isso, precisa sair sinalizado.
"""

import pytest

from exercise_formatter.domain.models import Confidence
from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text: str):
    blocks = segment_exercises(text)
    return parse_exercises(text, blocks)


@pytest.mark.parametrize(
    "linha",
    [
        "O valor era de 2. 500 reais no total.",
        "A resposta correta é 3. Veja a explicação.",
        "Em 1500 os portugueses chegaram ao Brasil.",
        "Calcule 2.5 + 1.5 e marque o resultado.",
        "A razão é 3-4 nesse caso.",
        "Use a fórmula 10-2 para resolver.",
        "Veja a figura 2) no material de apoio.",
    ],
)
def test_numbers_in_the_middle_of_a_line_never_create_exercises(linha):
    text = f"1. Enunciado inicial.\n{linha}\na) primeira\nb) segunda\n"
    exercises = _parse(text)

    assert len(exercises) == 1
    assert linha in exercises[0].statement.blocks[0].text


@pytest.mark.parametrize(
    "texto_sem_marcador",
    [
        "2.5 metros de altura\n",
        "1.500,00 reais\n",
        "10-20 unidades por caixa\n",
        "3)x sem espaço depois\n",
    ],
)
def test_lines_that_only_look_like_markers_are_not_segmented(texto_sem_marcador):

    assert segment_exercises(texto_sem_marcador) == []


def test_numbered_list_inside_statement_creates_false_markers_but_is_flagged():

    text = (
        "1. Considere as etapas abaixo:\n"
        "1. Primeira etapa\n"
        "2. Segunda etapa\n"
        "Quantas etapas existem?\n"
        "a) uma\n"
        "b) duas\n"
    )
    exercises = _parse(text)

    assert len(exercises) == 3
    assert exercises[0].confidence == Confidence.LOW
    assert exercises[1].confidence == Confidence.LOW
    assert any("falso-positivo" in i for i in exercises[1].issues)

    assert "".join(e.raw_text for e in exercises) == text


def test_numbering_that_restarts_is_flagged_as_low():
    text = "1. Primeira?\na) x\nb) y\n\n1. De novo a um?\na) x\nb) y\n"
    exercises = _parse(text)

    assert exercises[1].confidence == Confidence.LOW
    assert any("regride ou repete" in i for i in exercises[1].issues)


def test_numbering_that_goes_backwards_is_flagged_as_low():
    text = "5. Quinta?\na) x\nb) y\n\n2. Segunda?\na) x\nb) y\n"
    exercises = _parse(text)

    assert exercises[1].confidence == Confidence.LOW
    assert any("regride ou repete" in i for i in exercises[1].issues)


def test_forward_jump_is_only_medium():

    text = "1. Primeira?\na) x\nb) y\n\n7. Sétima?\na) x\nb) y\n"
    exercises = _parse(text)

    assert exercises[1].confidence == Confidence.MEDIUM
    assert any("fora de sequência" in i for i in exercises[1].issues)
