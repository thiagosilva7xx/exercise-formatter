"""Casos difíceis e ambíguos.

A regra que estes testes fixam é sempre a mesma: quando a estrutura não
é clara, o parser **sinaliza** (``confidence`` + ``issues``) e preserva
o conteúdo — nunca reorganiza o documento para que ele "faça sentido".
"""

from pathlib import Path

from exercise_formatter.domain.models import Confidence, ExerciseType
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


def _issues(exercise) -> str:
    return " | ".join(exercise.issues)


def test_non_sequential_numbering_is_flagged_as_medium():

    document = run(FIXTURES / "numeracao_nao_sequencial.txt")
    por_id = {e.identifier: e for e in document.exercises}

    assert [e.identifier for e in document.exercises] == ["1", "2", "5", "6"]
    assert por_id["5"].confidence == Confidence.MEDIUM
    assert "fora de sequência" in _issues(por_id["5"])
    assert "esperado 3, encontrado 5" in _issues(por_id["5"])

    assert por_id["1"].confidence == Confidence.HIGH
    assert por_id["6"].confidence == Confidence.HIGH


def test_duplicate_alternative_label_is_flagged_as_low():
    document = run(FIXTURES / "alternativa_duplicada.txt")
    primeira, segunda = document.exercises

    assert [a.label for a in primeira.alternatives] == ["A", "B", "B", "C"]
    assert primeira.confidence == Confidence.LOW
    assert "duplicados" in _issues(primeira)

    assert primeira.alternatives[1].blocks[0].text == "Pacífico"
    assert primeira.alternatives[2].blocks[0].text == "Índico"

    assert segunda.confidence == Confidence.HIGH


def test_missing_alternatives_are_flagged_when_detectable():
    document = run(FIXTURES / "alternativas_faltando.txt")
    por_id = {e.identifier: e for e in document.exercises}

    assert por_id["3"].confidence == Confidence.LOW
    assert "poucas alternativas" in _issues(por_id["3"])
    assert [a.label for a in por_id["3"].alternatives] == ["A"]

    assert por_id["1"].confidence == Confidence.HIGH
    assert por_id["4"].confidence == Confidence.HIGH


def test_question_without_any_alternative_is_read_as_open():

    document = run(FIXTURES / "alternativas_faltando.txt")
    sem_alternativas = {e.identifier: e for e in document.exercises}["2"]

    assert sem_alternativas.exercise_type == ExerciseType.OPEN
    assert sem_alternativas.alternatives == []
    assert sem_alternativas.statement.blocks[0].text == "Qual é o símbolo químico da prata?"


def test_empty_statement_is_flagged_and_exercise_is_kept():
    document = run(FIXTURES / "enunciado_vazio.txt")
    primeira, segunda = document.exercises

    assert primeira.statement.blocks[0].text == ""
    assert primeira.confidence == Confidence.LOW
    assert "enunciado vazio" in _issues(primeira)
    assert [a.label for a in primeira.alternatives] == ["A", "B", "C"]

    assert segunda.confidence == Confidence.HIGH


def test_numbered_list_inside_statement_is_flagged():

    document = run(FIXTURES / "lista_numerada_no_enunciado.txt")

    assert len(document.exercises) > 1
    suspeitos = [e for e in document.exercises if e.confidence == Confidence.LOW]
    assert suspeitos, "nenhum sinal emitido para uma lista numerada no enunciado"
    assert any("falso-positivo" in _issues(e) for e in suspeitos)
    assert any("duplicado" in _issues(e) for e in suspeitos)

    assert document.exercises[0].statement.blocks[0].text.endswith("listadas abaixo:")


def test_year_at_line_start_is_flagged_as_out_of_sequence():

    document = run(FIXTURES / "numero_inicio_de_linha.txt")
    falso_positivo = document.exercises[-1]

    assert falso_positivo.identifier == "1922"
    assert falso_positivo.confidence != Confidence.HIGH
    assert "fora de sequência" in _issues(falso_positivo)
    assert "Theatro Municipal" in falso_positivo.statement.blocks[0].text


def test_numbers_inside_the_statement_are_not_markers():

    document = run(FIXTURES / "numeros_no_enunciado.txt")

    assert [e.identifier for e in document.exercises] == ["1", "2", "3"]
    assert all(e.confidence == Confidence.HIGH for e in document.exercises)
    assert all(e.issues == [] for e in document.exercises)

    assert "R$ 250,00" in document.exercises[0].statement.blocks[0].text
    assert "Em 1500," in document.exercises[1].statement.blocks[0].text
    assert "2.5 + 1.5" in document.exercises[2].statement.blocks[0].text
