from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def test_segments_dot_numbered_exercises():
    text = "1. Primeira pergunta?\na) x\nb) y\n\n2. Segunda pergunta?\na) x\nb) y\n"
    blocks = segment_exercises(text)
    assert [b.identifier for b in blocks] == ["1", "2"]


def test_segments_paren_numbered_exercises():
    text = "1) Pergunta um?\nA) x\nB) y\n\n2) Pergunta dois?\nA) x\nB) y\n"
    blocks = segment_exercises(text)
    assert [b.identifier for b in blocks] == ["1", "2"]


def test_segments_dash_numbered_exercises():
    text = "01 - Pergunta um?\n(A) x\n(B) y\n\n02 - Pergunta dois?\n(A) x\n(B) y\n"
    blocks = segment_exercises(text)
    assert [b.identifier for b in blocks] == ["01", "02"]


def test_segments_questao_label_exercises():
    text = "Questão 1: Pergunta um?\nA) x\nB) y\n\nQuestão 2: Pergunta dois?\nA) x\nB) y\n"
    blocks = segment_exercises(text)
    assert [b.identifier for b in blocks] == ["1", "2"]


def test_segments_exercicio_label_exercises():
    text = "Exercício 1. Pergunta um?\nA) x\nB) y\n\nExercício 2. Pergunta dois?\nA) x\nB) y\n"
    blocks = segment_exercises(text)
    assert [b.identifier for b in blocks] == ["1", "2"]


def test_block_spans_until_next_marker():
    text = "1. Primeira\na) x\n\n2. Segunda\na) x\n"
    blocks = segment_exercises(text)
    assert blocks[0].position.start_offset == 0
    assert blocks[0].position.end_offset == text.index("2. Segunda")


def test_no_markers_returns_empty_list():
    assert segment_exercises("apenas um texto qualquer, sem exercícios") == []
