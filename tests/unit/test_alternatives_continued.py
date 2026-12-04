"""Alternativas que o PDF juntou na mesma linha e que continuam uma lista já aberta nos parágrafos de cima.

O corte das alternativas na mesma linha só valia quando a sequência começava em "a)". Com as alternativas em uma fileira, o PDF
traz "a) 24" numa linha e "b) 6√3 c) 18√3 d) 24√3 e) 32√3" na seguinte (ou o "b)" sozinho, figuras, e "cm c) cm d) cm e) cm"): só a
primeira era lida. Agora, com a lista aberta num rótulo, uma linha que traz os dois rótulos seguintes (ou mais), na ordem, os separa.
"""

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.parsing.docx_parser import parse_docx_document


def _labels(*paragraphs):
    built = [RawParagraph(runs=[RawRun(text=text)], page=1) for text in paragraphs]
    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=built))
    return ["".join(a.label for a in e.alternatives) for e in exercises]


def test_a_row_of_alternatives_after_the_first_one_is_split():
    assert _labels("1. Qual é a área?", "a) 24", "b) 6√3 c) 18√3 d) 24√3 e) 32√3") == ["ABCDE"]


def test_the_last_alternative_of_a_line_that_starts_with_a_label_is_split():
    assert _labels("1. Qual é o valor?", "a) 1", "b) 2", "c) 3", "d) p ∈ ℕ e √k ∈ ℝ e) p = 4") == ["ABCDE"]


def test_labels_after_a_leftover_of_text_and_figures_are_split():
    assert _labels("1. Quanto mede x?", "a) 15 cm", "b)", "￼", "cm c) cm d) cm e) cm") == ["ABCDE"]


def test_a_label_that_is_not_the_next_one_in_the_middle_of_a_line_is_not_split():
    assert _labels("1. Qual é o valor?", "a) 1", "talvez c) 3 d) 4") == ["A"]


def test_labels_that_skip_the_next_one_are_not_a_continuation():
    assert _labels("1. Qual é o valor?", "a) 1", "c) 3 d) 4 e) 5") == ["AC"]


def test_the_open_list_does_not_leak_into_the_next_exercise():
    assert _labels("1. Qual é o valor?", "a) 1", "b) 2", "2. Complete: b) 6 c) 7 d) 8") == ["AB", ""]
