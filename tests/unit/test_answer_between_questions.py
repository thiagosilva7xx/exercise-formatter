"""Um "Resposta:" no meio das questões não abre um gabarito.

Bancos de questões trazem, abaixo de cada questão, um título em destaque ("Resposta:") e a letra certa. No PDF esse título é
reconhecido como título de seção; antes, o primeiro deles passava todo o resto do documento para soluções. Um gabarito de
verdade recomeça a numeração; aqui o número seguinte é o que continua a lista de enunciados.
"""

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import ExerciseKind
from exercise_formatter.parsing.docx_parser import parse_docx_document

S, SOL = ExerciseKind.STATEMENT, ExerciseKind.SOLUTION


def _document(*paragraphs, titles=()):
    built = [RawParagraph(runs=[RawRun(text=text)], page=1, is_title=text in titles) for text in paragraphs]
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def _kinds(*paragraphs, titles=()):
    exercises, _ = parse_docx_document(_document(*paragraphs, titles=titles))
    return [(e.identifier, e.kind) for e in exercises]


def test_an_answer_title_between_questions_keeps_the_next_ones_as_statements():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4", "Resposta:", "[B]",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7", "Resposta:", "[A]",
        "3. Quanto é 4 + 4?", "a) 8", "b) 9", "Resposta:", "[A]",
        titles=("Resposta:",),
    )
    assert kinds == [("1", S), ("2", S), ("3", S)]


def test_a_variant_of_the_answer_title_in_a_document_with_answers_under_each_question_does_not_open_a_key():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4", "Resposta:", "[B]",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7", "Resposta:", "[A]",
        "[Resposta do ponto de vista da Física]", "[A]",
        "3. Quanto é 4 + 4?", "a) 8", "b) 9", "Resposta:", "[A]",
        "4. Quanto é 5 + 5?", "a) 8", "b) 9", "Resposta:", "[A]",
        titles=("Resposta:", "[Resposta do ponto de vista da Física]"),
    )
    assert kinds == [("1", S), ("2", S), ("3", S), ("4", S)]


def test_a_stray_number_inside_an_answer_does_not_hide_the_next_question():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4", "Resposta:", "[B]",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7", "Resposta:", "[A]",
        "3. Quanto é 4 + 4?", "a) 8", "b) 9", "Resposta:", "[A]", "3150. contas",
        "4. Quanto é 5 + 5?", "a) 8", "b) 9", "Resposta:", "[A]",
        titles=("Resposta:",),
    )
    assert [k for k in kinds if k[0] in "1234"] == [("1", S), ("2", S), ("3", S), ("4", S)]


def test_a_title_that_appears_once_is_a_key_even_if_the_numbers_go_on():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7",
        "Gabarito",
        "3. B", "4. A",
        titles=("Gabarito",),
    )
    assert kinds == [("1", S), ("2", S), ("3", SOL), ("4", SOL)]


def test_an_answer_key_that_restarts_the_numbering_is_still_solutions():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7",
        "Gabarito",
        "1. B", "2. A",
        titles=("Gabarito",),
    )
    assert kinds == [("1", S), ("2", S), ("1", SOL), ("2", SOL)]


def test_an_answer_title_followed_by_a_number_that_does_not_continue_the_list_stays_a_key():
    kinds = _kinds(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        "2. Quanto é 3 + 3?", "a) 6", "b) 7",
        "Respostas",
        "2. A", "1. B",
        titles=("Respostas",),
    )
    assert kinds == [("1", S), ("2", S), ("2", SOL), ("1", SOL)]
