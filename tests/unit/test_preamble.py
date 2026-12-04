"""Extração do preâmbulo (texto antes do primeiro exercício)."""

from exercise_formatter.parsing.exercise_segmenter import extract_preamble, segment_exercises


def _preamble(text: str):
    return extract_preamble(text, segment_exercises(text))


def test_text_before_first_marker_becomes_preamble():
    text = "PROVA DE BIOLOGIA\nLeia com atenção.\n\n1. Pergunta?\na) x\nb) y\n"
    preamble = _preamble(text)

    assert preamble is not None
    assert preamble.blocks[0].text == "PROVA DE BIOLOGIA\nLeia com atenção."


def test_no_preamble_when_document_starts_with_an_exercise():
    assert _preamble("1. Pergunta?\na) x\nb) y\n") is None


def test_blank_lines_before_first_exercise_are_not_a_preamble():
    assert _preamble("\n\n   \n1. Pergunta?\na) x\nb) y\n") is None


def test_document_without_markers_is_entirely_preamble():
    text = "Comunicado aos alunos.\nA prova foi adiada.\n"
    preamble = _preamble(text)

    assert preamble is not None
    assert preamble.blocks[0].text == "Comunicado aos alunos.\nA prova foi adiada."


def test_empty_document_has_no_preamble():
    assert _preamble("") is None


def test_orphan_alternatives_are_kept_in_the_preamble():

    text = "a) primeira\nb) segunda\nc) terceira\n"
    preamble = _preamble(text)

    assert preamble is not None
    assert "a) primeira" in preamble.blocks[0].text
    assert "c) terceira" in preamble.blocks[0].text


def test_preamble_position_covers_the_original_span():
    text = "CABEÇALHO\n\n1. Pergunta?\na) x\nb) y\n"
    preamble = _preamble(text)

    assert preamble.position.start_offset == 0
    assert preamble.position.end_offset == text.index("1. Pergunta?")
    assert text[: preamble.position.end_offset].strip() == preamble.blocks[0].text
