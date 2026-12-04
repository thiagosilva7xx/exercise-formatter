"""Numeração que recomeça dentro de um exercício aberto não abre outros exercícios.

Subitens ("1) 2) 3)"), passos ("1. 2. 3.") e proposições de somatória (01, 02, 04, 08...) dentro de uma questão repetiam números já
usados na lista principal, e cada um virava um exercício. Quando a lista principal volta, logo depois, no número seguinte ao do
exercício aberto, a lista de dentro pertence a ele. Um gabarito (ou outra lista que recomeça) não é seguido pelo número seguinte, e
um título de seção no meio também separa listas de verdade.
"""

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.parsing.docx_parser import parse_docx_document


def _document(*paragraphs, titles=()):
    built = [RawParagraph(runs=[RawRun(text=text)], page=1, is_title=text in titles) for text in paragraphs]
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def _ids(*paragraphs, titles=()):
    exercises, _ = parse_docx_document(_document(*paragraphs, titles=titles))
    return [e.identifier for e in exercises]


MAIN = ["1. Calcule A.", "2. Calcule B.", "3. Calcule C."]


def test_numbered_steps_inside_a_question_do_not_open_exercises():
    ids = _ids(*MAIN, "4. Considere as condições:", "1. andar dez metros;", "2. virar à direita;", "3. parar.", "5. Calcule E.")
    assert ids == ["1", "2", "3", "4", "5"]


def test_numbered_subitems_with_a_parenthesis_inside_a_question_do_not_open_exercises():
    ids = _ids(*MAIN, "4. Julgue os itens:", "1) o primeiro;", "2) o segundo;", "5. Calcule E.")
    assert ids == ["1", "2", "3", "4", "5"]


def test_sum_propositions_with_a_gap_inside_a_question_do_not_open_exercises():
    ids = _ids(*MAIN, "4. Assinale a soma:", "01) verdadeira;", "02) falsa;", "08) falsa;", "16) verdadeira.", "5. Calcule E.")
    assert ids == ["1", "2", "3", "4", "5"]


def test_a_second_list_that_restarts_and_is_not_followed_by_the_next_number_is_kept():
    ids = _ids(*MAIN, "1. Calcule X.", "2. Calcule Y.")
    assert ids == ["1", "2", "3", "1", "2"]


def test_a_section_title_between_the_lists_keeps_both():
    ids = _ids(*MAIN, "Vestibulares", "1. Calcule X.", "2. Calcule Y.", "4. Calcule Z.", titles=("Vestibulares",))
    assert ids == ["1", "2", "3", "1", "2", "4"]


def test_a_single_repeated_number_is_not_a_nested_list():
    ids = _ids(*MAIN, "3. Calcule C de novo.", "4. Calcule D.")
    assert ids == ["1", "2", "3", "3", "4"]


def test_questions_out_of_order_are_not_a_nested_list():
    ids = _ids("61. Calcule A.", "62. Calcule B.", "63. Calcule C.", "64. Calcule D.", "62. Calcule X.", "63. Calcule Y.", "65. Calcule E.")
    assert ids == ["61", "62", "63", "64", "62", "63", "65"]


def test_the_main_list_needs_three_numbers_in_a_row():
    ids = _ids("1. Calcule A.", "2. Calcule B.", "1. Calcule X.", "2. Calcule Y.", "3. Calcule Z.")
    assert ids == ["1", "2", "1", "2", "3"]
