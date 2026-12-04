"""Limitações conhecidas, fixadas em teste.

Estes testes não descrevem o comportamento desejável, e sim o
comportamento **real e aceito** desta versão. Existem para que a
limitação seja explícita e para que qualquer mudança futura nesse
comportamento apareça como uma falha de teste, e não como surpresa.
"""

from exercise_formatter.domain.models import Confidence
from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text: str):
    return parse_exercises(text, segment_exercises(text))


def test_labels_beyond_f_are_not_recognized_as_alternatives():

    text = "1. Pergunta?\na) um\nb) dois\nc) três\nd) quatro\ne) cinco\nf) seis\ng) sete\n"
    exercise = _parse(text)[0]

    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D", "E", "F"]
    assert exercise.alternatives[-1].blocks[0].text == "seis\ng) sete"


def test_a_numbered_list_item_can_still_pass_as_an_exercise():

    text = (
        "1. Considere as etapas:\n"
        "1. Primeira\n"
        "2. Segunda\n"
        "3. Terceira\n"
    )
    exercises = _parse(text)

    assert len(exercises) == 4
    assert exercises[1].confidence == Confidence.LOW
    assert exercises[2].confidence == Confidence.HIGH
    assert exercises[3].confidence == Confidence.HIGH


def test_a_line_starting_with_a_number_and_a_space_is_always_a_marker():

    text = "1. Leia o texto:\n2. Guerra Mundial começou em 1939.\na) x\nb) y\n"
    exercises = _parse(text)

    assert len(exercises) == 2
    assert exercises[1].identifier == "2"
    assert exercises[1].statement.blocks[0].text.startswith("Guerra Mundial")
