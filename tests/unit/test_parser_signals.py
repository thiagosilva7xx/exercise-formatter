"""Regras de sinalização: como ``confidence`` e ``issues`` são atribuídos.

O parser nunca corrige uma estrutura ambígua. Cada situação duvidosa
vira uma mensagem legível em ``issues`` e um rebaixamento de
``confidence``.
"""

from exercise_formatter.domain.models import Confidence
from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text: str):
    blocks = segment_exercises(text)
    return parse_exercises(text, blocks)


def test_clean_exercise_has_no_issues():
    text = "1. Pergunta?\na) x\nb) y\nc) z\n"
    exercise = _parse(text)[0]

    assert exercise.confidence == Confidence.HIGH
    assert exercise.issues == []


def test_duplicate_identifier_flags_every_occurrence():

    text = "1. Primeira?\na) x\nb) y\n\n2. Segunda?\na) x\nb) y\n\n2. Outra segunda?\na) x\nb) y\n"
    exercises = _parse(text)

    duplicados = [e for e in exercises if any("duplicado" in i for i in e.issues)]
    assert len(duplicados) == 2
    assert all(e.identifier == "2" for e in duplicados)
    assert all(e.confidence == Confidence.LOW for e in duplicados)
    assert exercises[0].issues == []


def test_padded_identifiers_count_as_the_same_number():
    text = "01 - Primeira?\na) x\nb) y\n\n1. Outra primeira?\na) x\nb) y\n"
    exercises = _parse(text)

    assert all(any("duplicado" in i for i in e.issues) for e in exercises)


def test_confidence_never_goes_back_up():

    text = "1. Pergunta?\na) x\nb) y\nb) z\n\n9. Pergunta com salto?\na) x\nb) y\n\n"
    exercises = _parse(text)

    assert exercises[0].confidence == Confidence.LOW
    assert exercises[1].confidence == Confidence.MEDIUM


def test_low_confidence_wins_over_medium_in_the_same_exercise():
    text = "1. Primeira?\na) x\nb) y\n\n1. Repetida com alternativas fora de ordem?\na) x\nc) y\n"
    exercises = _parse(text)
    repetida = exercises[1]

    assert repetida.confidence == Confidence.LOW
    assert any("incomum" in i for i in repetida.issues)
    assert any("duplicado" in i for i in repetida.issues)


def test_unusual_label_sequence_is_medium():
    text = "1. Pergunta?\na) x\nb) y\nd) z\n"
    exercise = _parse(text)[0]

    assert exercise.confidence == Confidence.MEDIUM
    assert any("incomum: A, B, D" in i for i in exercise.issues)


def test_issues_are_human_readable_strings():
    text = "1. Pergunta?\na) x\nb) y\nb) z\n"
    exercise = _parse(text)[0]

    assert exercise.issues
    for issue in exercise.issues:
        assert isinstance(issue, str)
        assert issue == issue.strip()
        assert len(issue) > 5


def test_ambiguity_is_signalled_not_corrected():

    text = "1. Pergunta?\na) primeira\nb) segunda\nb) terceira\n"
    exercise = _parse(text)[0]

    assert [a.label for a in exercise.alternatives] == ["A", "B", "B"]
    assert [a.blocks[0].text for a in exercise.alternatives] == ["primeira", "segunda", "terceira"]
    assert exercise.raw_text == text
