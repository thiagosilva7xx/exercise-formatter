"""Texto que antecede o primeiro exercício (cabeçalho, instruções).

Esse trecho não pertence a nenhum exercício, mas também não pode ser
descartado: fica em ``ExerciseDocument.preamble``, com posição.
"""

import json
from pathlib import Path

from exercise_formatter.pipeline.json_export import to_json
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


def test_header_before_first_exercise_is_preserved():
    document = run(FIXTURES / "prova_completa_dot.txt")

    assert document.preamble is not None
    assert "COLÉGIO ESTADUAL MONTEIRO LOBATO" in document.preamble.blocks[0].text
    assert "Não é permitido o uso de calculadora." in document.preamble.blocks[0].text
    assert len(document.exercises) == 3


def test_preamble_is_not_mixed_into_the_first_exercise():
    document = run(FIXTURES / "preambulo_com_instrucoes.txt")
    primeiro = document.exercises[0]

    assert "INSTRUÇÕES:" in document.preamble.blocks[0].text
    assert "INSTRUÇÕES:" not in primeiro.statement.blocks[0].text
    assert primeiro.statement.blocks[0].text.startswith("Qual é o documento")


def test_preamble_position_ends_where_first_exercise_starts():
    document = run(FIXTURES / "preambulo_com_instrucoes.txt")

    assert document.preamble.position.start_offset == 0
    assert document.preamble.position.end_offset == document.exercises[0].position.start_offset
    assert document.preamble.position.start_line == 1


def test_document_without_exercises_keeps_all_text_in_the_preamble():
    document = run(FIXTURES / "sem_exercicios.txt")

    assert document.exercises == []
    assert document.preamble is not None
    assert "AVISO IMPORTANTE AOS ALUNOS" in document.preamble.blocks[0].text
    assert "caneta azul ou preta" in document.preamble.blocks[0].text


def test_document_starting_with_an_exercise_has_no_preamble():
    document = run(FIXTURES / "numeracao_paren_tres.txt")

    assert document.preamble is None


def test_preamble_is_exported_to_json():
    document = run(FIXTURES / "prova_completa_dot.txt")
    payload = json.loads(to_json(document))

    assert payload["preamble"] is not None
    assert "MONTEIRO LOBATO" in payload["preamble"]["blocks"][0]["text"]
    assert payload["preamble"]["position"]["start_offset"] == 0

    sem_preambulo = json.loads(to_json(run(FIXTURES / "numeracao_paren_tres.txt")))
    assert sem_preambulo["preamble"] is None
