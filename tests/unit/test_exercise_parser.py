from exercise_formatter.domain.models import Confidence, ExerciseType
from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises


def _parse(text: str):
    blocks = segment_exercises(text)
    return parse_exercises(text, blocks)


def test_multiple_choice_exercise_is_parsed_correctly():
    text = "1. Qual a capital do Brasil?\na) Rio de Janeiro\nb) Brasília\nc) São Paulo\n"
    exercises = _parse(text)
    assert len(exercises) == 1

    exercise = exercises[0]
    assert exercise.exercise_type == ExerciseType.MULTIPLE_CHOICE
    assert exercise.statement.blocks[0].text == "Qual a capital do Brasil?"
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C"]
    assert exercise.alternatives[1].blocks[0].text == "Brasília"
    assert exercise.confidence == Confidence.HIGH
    assert exercise.issues == []


def test_open_exercise_without_alternatives():
    text = "1. Explique o conceito de fotossíntese.\n\n2. Descreva a Revolução Industrial.\n"
    exercises = _parse(text)
    assert len(exercises) == 2
    assert all(e.exercise_type == ExerciseType.OPEN for e in exercises)
    assert all(e.alternatives == [] for e in exercises)


def test_multiline_statement_is_preserved():
    text = (
        "1. Leia o texto abaixo.\n"
        "Linha dois do enunciado.\n"
        "Linha três do enunciado.\n"
        "a) opção 1\n"
        "b) opção 2\n"
    )
    exercises = _parse(text)
    statement = exercises[0].statement.blocks[0].text
    assert "Linha dois do enunciado." in statement
    assert "Linha três do enunciado." in statement


def test_multiline_alternative_is_preserved():
    text = (
        "1. Pergunta?\n"
        "a) primeira linha da alternativa\n"
        "segunda linha da mesma alternativa\n"
        "b) outra alternativa\n"
    )
    exercises = _parse(text)
    first_alternative = exercises[0].alternatives[0]
    assert "primeira linha da alternativa" in first_alternative.blocks[0].text
    assert "segunda linha da mesma alternativa" in first_alternative.blocks[0].text


def test_non_sequential_numbering_is_flagged():
    text = (
        "1. Primeira pergunta?\na) x\nb) y\n\n"
        "3. Pergunta com número fora de sequência?\na) x\nb) y\n"
    )
    exercises = _parse(text)
    assert exercises[1].confidence == Confidence.MEDIUM
    assert any("fora de sequência" in issue for issue in exercises[1].issues)


def test_duplicate_alternative_labels_lower_confidence():
    text = "1. Pergunta?\na) x\nb) y\nb) z\n"
    exercises = _parse(text)
    exercise = exercises[0]
    assert exercise.confidence == Confidence.LOW
    assert any("duplicados" in issue for issue in exercise.issues)


def test_too_few_alternatives_is_flagged_as_low_confidence():
    text = "1. Pergunta?\na) única alternativa\n"
    exercises = _parse(text)
    exercise = exercises[0]
    assert exercise.confidence == Confidence.LOW
    assert any("poucas alternativas" in issue for issue in exercise.issues)


def test_original_text_is_preserved_without_modification():
    text = "1. Texto com   espaçamento   estranho e erro de digitacao propocital.\na) x\n"
    exercises = _parse(text)
    assert "espaçamento   estranho e erro de digitacao propocital" in exercises[0].raw_text
