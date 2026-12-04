"""Preservação literal do texto original.

O sistema não corrige ortografia, gramática, pontuação nem
espaçamento. Estes testes usam textos com erros e formatação
propositalmente estranhos.
"""

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text: str):
    return parse_exercises(text, segment_exercises(text))


def test_spelling_errors_are_not_corrected():
    text = "1. Qual e a capitau do Brazil?\na) Rio de Janero\nb) Brazilia\n"
    exercise = _parse(text)[0]

    assert exercise.statement.blocks[0].text == "Qual e a capitau do Brazil?"
    assert exercise.alternatives[0].blocks[0].text == "Rio de Janero"
    assert exercise.alternatives[1].blocks[0].text == "Brazilia"


def test_punctuation_is_not_normalized():
    text = "1. Pergunta sem ponto final\na) alternativa com ponto.\nb) outra,,, com vírgulas\n"
    exercise = _parse(text)[0]

    assert exercise.statement.blocks[0].text == "Pergunta sem ponto final"
    assert exercise.alternatives[1].blocks[0].text == "outra,,, com vírgulas"


def test_internal_spacing_is_preserved():
    text = "1. Texto  com   espaços    irregulares?\na) op  ção  um\n"
    exercise = _parse(text)[0]

    assert exercise.statement.blocks[0].text == "Texto  com   espaços    irregulares?"
    assert exercise.alternatives[0].blocks[0].text == "op  ção  um"


def test_accents_and_special_characters_are_preserved():
    text = "1. Qual é a função de ½ x² + √4 em relação a π?\na) É crescente\nb) Não é definida\n"
    exercise = _parse(text)[0]

    assert "½ x² + √4" in exercise.statement.blocks[0].text
    assert "π" in exercise.statement.blocks[0].text
    assert exercise.alternatives[1].blocks[0].text == "Não é definida"


def test_raw_text_is_byte_for_byte_identical_to_the_block():
    text = "1. Pergunta?\n\n\na)   alternativa   com   espaços\n\nb) outra\n"
    exercise = _parse(text)[0]

    assert exercise.raw_text == text


def test_line_breaks_inside_the_statement_are_kept():
    text = "1. Primeira linha\nSegunda linha\nTerceira linha\na) x\nb) y\n"
    exercise = _parse(text)[0]

    assert exercise.statement.blocks[0].text == "Primeira linha\nSegunda linha\nTerceira linha"
