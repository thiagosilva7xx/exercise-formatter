"""Formatos de numeração, de alternativa e de espaçamento que o parser
deve reconhecer em documentos realistas."""

from pathlib import Path

import pytest

from exercise_formatter.domain.models import Confidence, ExerciseType
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


@pytest.mark.parametrize(
    "filename,expected_identifiers,expected_labels",
    [
        ("prova_completa_dot.txt", ["1", "2", "3"], ["A", "B", "C", "D", "E"]),
        ("numeracao_paren_tres.txt", ["1", "2", "3"], ["A", "B", "C", "D", "E"]),
        ("numeracao_traco_tres.txt", ["01", "02", "03"], ["A", "B", "C"]),
        ("questao_label_tres.txt", ["1", "2", "3"], ["A", "B", "C", "D"]),
    ],
)
def test_numbering_formats_are_recognized(filename, expected_identifiers, expected_labels):
    document = run(FIXTURES / filename)

    assert [e.identifier for e in document.exercises] == expected_identifiers
    for exercise in document.exercises:
        assert exercise.exercise_type == ExerciseType.MULTIPLE_CHOICE
        assert [a.label for a in exercise.alternatives] == expected_labels
        assert exercise.confidence == Confidence.HIGH
        assert exercise.issues == []


def test_lowercase_and_uppercase_labels_are_normalized():

    minusculas = run(FIXTURES / "prova_completa_dot.txt").exercises[0]
    maiusculas = run(FIXTURES / "numeracao_paren_tres.txt").exercises[0]

    assert [a.label for a in minusculas.alternatives] == ["A", "B", "C", "D", "E"]
    assert [a.label for a in maiusculas.alternatives] == ["A", "B", "C", "D", "E"]
    assert minusculas.alternatives[1].blocks[0].text == "Amazônia"


def test_parenthesized_labels_are_recognized():
    document = run(FIXTURES / "numeracao_traco_tres.txt")
    alternatives = document.exercises[0].alternatives

    assert [a.label for a in alternatives] == ["A", "B", "C"]
    assert alternatives[2].blocks[0].text == "Coração"


def test_mixed_formats_in_one_document():

    document = run(FIXTURES / "formatos_mistos.txt")

    assert [e.identifier for e in document.exercises] == ["1", "2", "03", "4"]
    assert all(e.confidence == Confidence.HIGH for e in document.exercises)
    assert all(len(e.alternatives) == 3 for e in document.exercises)


def test_inconsistent_spacing_does_not_break_parsing():
    document = run(FIXTURES / "espacamento_inconsistente.txt")

    assert [e.identifier for e in document.exercises] == ["1", "2", "3"]
    assert [a.label for a in document.exercises[0].alternatives] == ["A", "B", "C"]
    assert document.exercises[0].alternatives[1].blocks[0].text == "12"
    assert document.exercises[1].statement.blocks[0].text.startswith("Qual é o valor de pi")


def test_discursive_exercises_have_no_alternatives():
    document = run(FIXTURES / "prova_discursiva.txt")

    assert len(document.exercises) == 3
    for exercise in document.exercises:
        assert exercise.exercise_type == ExerciseType.OPEN
        assert exercise.alternatives == []
        assert exercise.confidence == Confidence.HIGH


def test_multiline_statement_and_alternatives_are_preserved():
    document = run(FIXTURES / "enunciado_e_alternativas_multilinha.txt")
    exercise = document.exercises[0]

    assert "Revolução Industrial teve início na Inglaterra" in exercise.statement.blocks[0].text
    assert "organização das cidades europeias" in exercise.statement.blocks[0].text.replace("\n", " ")
    assert len(exercise.alternatives) == 3

    primeira = exercise.alternatives[0]
    assert "durante o século XIX" in primeira.blocks[0].text
    assert "das cidades." in primeira.blocks[0].text


def test_statement_on_the_line_after_the_marker():

    document = run(FIXTURES / "enunciado_apos_marcador.txt")

    assert len(document.exercises) == 2
    assert document.exercises[0].statement.blocks[0].text.startswith("Qual é o processo")
    assert document.exercises[0].confidence == Confidence.HIGH


@pytest.mark.parametrize("filename", ["com_bom.txt", "crlf_windows.txt"])
def test_windows_files_are_read_correctly(filename):

    document = run(FIXTURES / filename)

    assert len(document.exercises) == 2
    assert all(e.confidence == Confidence.HIGH for e in document.exercises)
    assert not document.exercises[0].statement.blocks[0].text.startswith("﻿")
    assert "\r" not in document.exercises[0].raw_text
