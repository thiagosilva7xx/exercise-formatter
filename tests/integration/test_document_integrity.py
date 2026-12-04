"""Invariantes que devem valer para *qualquer* documento TXT.

Estes testes rodam sobre todos os fixtures de uma vez. Eles não
descrevem o que o parser entendeu, e sim o que ele nunca pode fazer:
perder conteúdo, inventar conteúdo ou devolver posições inconsistentes.
"""

from pathlib import Path

import pytest

from exercise_formatter.extraction.txt_extractor import extract_txt
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
ALL_FIXTURES = sorted(p.name for p in FIXTURES.glob("*.txt"))


def _document_and_text(filename: str):
    path = FIXTURES / filename
    return run(path), extract_txt(path).text


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_no_content_is_lost(filename):

    document, text = _document_and_text(filename)

    if document.exercises:
        first_start = document.exercises[0].position.start_offset
        assert "".join(e.raw_text for e in document.exercises) == text[first_start:]
        preamble_region = text[:first_start]
    else:
        preamble_region = text

    expected_preamble = document.preamble.blocks[0].text if document.preamble else ""
    assert preamble_region.strip() == expected_preamble


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_raw_text_matches_its_own_position(filename):
    document, text = _document_and_text(filename)

    for exercise in document.exercises:
        position = exercise.position
        assert text[position.start_offset:position.end_offset] == exercise.raw_text


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_statement_and_alternatives_come_from_the_original_text(filename):

    document, text = _document_and_text(filename)

    for exercise in document.exercises:
        assert exercise.statement.blocks[0].text in text
        for alternative in exercise.alternatives:
            assert alternative.blocks[0].text in text


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_positions_are_coherent(filename):
    document, text = _document_and_text(filename)

    for exercise in document.exercises:
        for position in [exercise.position, exercise.statement.position] + [
            a.position for a in exercise.alternatives
        ]:
            assert 0 <= position.start_offset <= position.end_offset <= len(text)
            assert 1 <= position.start_line <= position.end_line
            assert position.start_line == text.count("\n", 0, position.start_offset) + 1


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_exercise_blocks_do_not_overlap(filename):
    document, _ = _document_and_text(filename)

    for previous, current in zip(document.exercises, document.exercises[1:]):
        assert previous.position.end_offset == current.position.start_offset


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_alternatives_belong_to_their_exercise(filename):
    document, _ = _document_and_text(filename)

    for exercise in document.exercises:
        for alternative in exercise.alternatives:
            assert alternative.position.start_offset >= exercise.position.start_offset
            assert alternative.position.end_offset <= exercise.position.end_offset
