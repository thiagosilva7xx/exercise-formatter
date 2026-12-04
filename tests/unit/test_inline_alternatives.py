"""Alternativas na mesma linha do enunciado (``parsing/inline_alternatives.py``): a regra pura, o parser e o
caminho inteiro com um PDF gerado por código. O que se quer (P1 de um teste real): ``Qual delas é verdadeira?
a) I`` seguido de ``b) II``, ``c) III``, ``d) IV`` não pode deixar o ``a)`` no enunciado e rotular as outras de novo
por posição."""

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence
from exercise_formatter.parsing.docx_parser import document_text, parse_docx_document
from exercise_formatter.parsing.inline_alternatives import (
    ISSUE,
    MIN_AFTER_SENTENCE,
    MIN_FROM_LINE_START,
    MULTIPLE_ISSUE,
    inline_alternative_breaks,
    inline_alternative_plan,
)


def breaks(text, bold=None, next_text=None):
    return inline_alternative_breaks(text, bold if bold is not None else [False] * len(text), next_text)


def split(text, next_text=None, bold=None):
    cuts = set(breaks(text, bold, next_text))
    return "".join("\n" if i in cuts else char for i, char in enumerate(text))




def test_the_whole_row_on_one_line_is_split_before_every_label():
    assert split("Qual delas é verdadeira? a) I  b) II  c) III  d) IV").split("\n") == [
        "Qual delas é verdadeira?", "a) I ", "b) II ", "c) III ", "d) IV",
    ]


def test_only_a_on_the_statement_line_and_b_in_the_next_paragraph():
    assert split("A que horas Pedro chegou? a) 17 h 10 min", "b) 17 h 20 min") == (
        "A que horas Pedro chegou?\na) 17 h 10 min"
    )


@pytest.mark.parametrize("text", ["A que horas Pedro chegou? a) 17 h 10 min", "Considere o caso. a) é o primeiro."])
def test_an_isolated_a_without_the_others_is_not_split(text):
    assert breaks(text) == [] and breaks(text, next_text="uma linha qualquer") == []


@pytest.mark.parametrize(
    "text",
    [
        "Resolva o item a) do problema.",
        "Resolva os itens a) e b) do problema.",
        "Veja o exemplo. a) e b) são diferentes",
        "Veja o exemplo. a) b) c) d)",
    ],
)
def test_references_in_prose_are_not_split(text):
    assert breaks(text) == []


def test_the_next_paragraph_has_to_be_the_next_label_in_the_same_form():
    assert breaks("Qual? a) um", next_text="c) três") == []
    assert breaks("Qual? a) um", next_text="B) dois") == []
    assert breaks("Qual? a) um", next_text="(b) dois") == []
    assert breaks("Qual? a) um", next_text="b) dois") != []
    assert breaks("Qual? A) um", next_text="B) dois") != [] and breaks("Qual? (a) um", next_text="(b) dois") != []


def test_the_sequence_must_keep_the_case_and_the_parentheses():
    assert breaks("Qual? a) um B) dois") == []
    assert breaks("Qual? a) um (b) dois") == []
    assert split("Qual? (A) um (B) dois") == "Qual?\n(A) um\n(B) dois"


def test_the_sequence_stops_at_the_first_missing_label():
    assert split("Qual? a) um b) dois d) quatro") == "Qual?\na) um\nb) dois d) quatro"


def test_a_bold_statement_without_final_punctuation_counts_as_a_sentence_end():
    text = "Qual é o valor a) 4 b) 5"
    bold = [i < len("Qual é o valor") for i in range(len(text))]
    assert breaks(text, bold) == [text.index(" a)"), text.index(" b)")]
    assert breaks(text) == []


@pytest.mark.parametrize("end", ["?", ":", ".", "!"])
def test_every_sentence_end_counts(end):
    assert breaks(f"Calcule{end} a) 4 b) 5") != []


def test_a_paragraph_that_starts_with_a_splits_from_three_labels_on():
    assert split("a) 14  b) 20  c) 30  d) 50").split("\n") == ["a) 14 ", "b) 20 ", "c) 30 ", "d) 50"]
    assert breaks("a) 14  b) 20") == []
    assert breaks("a) o item b) do texto") == []


def test_the_thresholds_are_the_documented_ones():
    assert (MIN_AFTER_SENTENCE, MIN_FROM_LINE_START) == (2, 3)


def test_the_break_replaces_a_space_and_never_changes_the_length():
    text = "Qual delas é verdadeira? a) I  b) II"
    assert all(text[i] in " \t" for i in breaks(text)) and len(split(text)) == len(text)




def _document(*lines, bold_first=False):
    paragraphs = []
    for line in lines:
        runs = [RawRun(text=line)] if isinstance(line, str) else [RawRun(text=t, is_bold=b) for t, b in line]
        paragraphs.append(RawParagraph(runs=runs))
    return RichRawDocument(source_path="x.docx", paragraphs=paragraphs)


def _exercise(*lines):
    exercises, _ = parse_docx_document(_document("0. Antes", *lines))
    return exercises[-1]


def test_the_row_on_the_statement_line_becomes_four_alternatives():
    exercise = _exercise("1. Qual delas é verdadeira? a) I  b) II  c) III  d) IV")
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D"]
    assert [a.blocks[0].text for a in exercise.alternatives] == ["I", "II", "III", "IV"]
    assert exercise.statement.blocks[0].text == "Qual delas é verdadeira?"
    assert ISSUE in exercise.issues and exercise.confidence == Confidence.HIGH


def test_a_on_the_statement_line_and_the_rest_in_the_next_paragraphs():
    exercise = _exercise("1. A que horas Pedro chegou? a) 17 h 10 min", "b) 17 h 20 min", "c) 17 h 50 min", "d) 17 h 30 min")
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D"]
    assert exercise.alternatives[0].blocks[0].text == "17 h 10 min"
    assert "a)" not in exercise.statement.blocks[0].text
    assert exercise.issues == [ISSUE] and "incomum" not in " ".join(exercise.issues)


def test_the_text_of_the_document_only_changes_a_space_for_a_line_break():
    lines = ("1. Qual delas é verdadeira? a) I  b) II  c) III",)
    text = document_text(_document(*lines))
    assert text.replace("\n", " ") == lines[0]


def test_an_isolated_a_in_the_statement_stays_there_and_raises_no_issue():
    exercise = _exercise("3. Calcule o valor. a) Primeira etapa do cálculo", "e depois responda")
    assert exercise.alternatives == [] or exercise.alternatives[0].label == "A"
    assert ISSUE not in exercise.issues and "a) Primeira" in exercise.statement.blocks[0].text


def test_a_reference_in_the_middle_of_the_prose_is_not_split():
    exercise = _exercise("4. Resolva o item a) do problema e depois o item b) do outro.")
    assert exercise.alternatives == [] and ISSUE not in exercise.issues
    assert "item a) do problema" in exercise.statement.blocks[0].text


def test_a_bold_statement_followed_by_the_row_is_split_and_keeps_its_formatting():
    exercise = _exercise([("5. Qual o valor", True), (" a) 4  b) 5", False)])
    assert [a.label for a in exercise.alternatives] == ["A", "B"]
    assert exercise.statement.blocks[0].text == "Qual o valor" and exercise.statement.blocks[0].is_bold


def test_a_row_that_already_starts_the_paragraph_is_split_too():
    exercise = _exercise("6. Quanto vale?", "a) 14  b) 20  c) 30  d) 50")
    assert [a.blocks[0].text for a in exercise.alternatives] == ["14", "20", "30", "50"]




def _pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)

    def line(x, y, text):
        page.insert_text((x, y), text, fontsize=11, fontname="helv")

    line(72, 100, "Questão 01: Na lousa, o professor escreveu quatro igualdades.")
    line(72, 140, "Qual delas é verdadeira? a) I")
    line(190, 140, "b) II")
    line(230, 140, "c) III")
    line(72, 156, "d) IV")
    line(72, 200, "Questão 02: A que horas Pedro chegou? a) 17 h 10 min")
    line(72, 216, "b) 17 h 20 min")
    line(72, 232, "c) 17 h 50 min")
    line(72, 248, "d) 17 h 30 min")
    line(72, 300, "Questão 03: Veja o item a) do texto e responda.")
    path = tmp_path / "inline.pdf"
    doc.save(path)
    return path


def test_the_pdf_with_the_row_on_the_statement_line_gets_the_right_labels(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    document = run_file(_pdf(tmp_path))
    first, second, third = document.exercises

    assert [a.label for a in first.alternatives] == ["A", "B", "C", "D"]
    assert [a.blocks[0].text for a in first.alternatives] == ["I", "II", "III", "IV"]
    assert [a.blocks[0].text for a in second.alternatives] == ["17 h 10 min", "17 h 20 min", "17 h 50 min", "17 h 30 min"]
    assert ISSUE in first.issues and ISSUE in second.issues
    assert third.alternatives == [] and ISSUE not in third.issues


def test_the_word_keeps_the_labels_of_the_source(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    path = tmp_path / "saida.docx"
    write_docx(run_file(_pdf(tmp_path)), path)

    texts = [p.text for p in docx.Document(str(path)).paragraphs]
    assert texts.count("a) I") == 1 and "b) II" in texts and "d) IV" in texts
    assert "a) 17 h 10 min" in texts and "d) 17 h 30 min" in texts
    assert not any("verdadeira? a)" in t for t in texts)


def test_labels_that_are_not_consecutive_from_a_are_an_issue_not_a_silent_renumbering():
    exercise = _exercise("1. Qual?", "b) um", "c) dois", "d) três")
    assert [a.label for a in exercise.alternatives] == ["B", "C", "D"]
    assert any("rótulos de alternativa não consecutivos" in issue for issue in exercise.issues)
    assert exercise.confidence == Confidence.MEDIUM


def test_the_output_label_is_the_source_letter_and_falls_back_to_the_position():
    from exercise_formatter.domain.models import Alternative
    from exercise_formatter.output.docx_writer import output_label

    assert output_label(Alternative(label="C", blocks=[], position=None), 0) == "c)"
    assert output_label(Alternative(label="", blocks=[], position=None), 1) == "b)"
    assert output_label(Alternative(label="1", blocks=[], position=None), 2) == "c)"
    assert output_label(Alternative(label="é", blocks=[], position=None), 3) == "d)"




def test_only_a_starts_a_sequence():
    assert breaks("Qual? b) um c) dois") == [] and breaks("Qual? c) um d) dois") == []


def test_a_bold_run_that_continues_into_the_label_is_not_a_sentence_end():
    text = "Qual o valor a) 4 b) 5"
    assert breaks(text, [True] * len(text)) == []


def test_a_line_that_starts_with_a_gives_exactly_the_inner_breaks():
    text = "a) 14  b) 20  c) 30"
    assert breaks(text) == [text.index("  b)") + 1, text.index("  c)") + 1] and min(breaks(text)) > 0


def test_the_issue_goes_only_to_the_exercise_that_was_split():
    exercises, _ = parse_docx_document(_document("0. Antes", "1. Qual? a) um  b) dois", "2. Outra?", "a) x", "b) y"))
    assert ISSUE in exercises[1].issues and ISSUE not in exercises[0].issues and ISSUE not in exercises[2].issues


def test_an_inline_object_before_the_row_does_not_shift_the_break():
    from exercise_formatter.domain.document import ImageRun

    paragraph = RawParagraph(runs=[RawRun(text="1. Veja "), ImageRun(image="k"), RawRun(text=" agora? a) um  b) dois")])
    exercises, _ = parse_docx_document(
        RichRawDocument(source_path="x.docx", paragraphs=[RawParagraph(runs=[RawRun(text="0. Antes")]), paragraph])
    )
    assert [a.blocks[0].text for a in exercises[1].alternatives] == ["um", "dois"]
    assert exercises[1].statement.blocks[-1].text.endswith("agora?")


def test_a_label_glued_to_the_previous_character_is_never_a_break_point():

    assert breaks("Qual?a) um  b) dois") == []
    assert breaks("Qual? a) um;b) dois") == []




PROSE = "Considere os pontos: (a) x > 0 e (b) y > 0 no plano. Qual a relação? a) I b) II c) III"


def test_with_two_candidate_sequences_the_alternatives_are_the_last_one():
    assert split(PROSE).split("\n") == [
        "Considere os pontos: (a) x > 0 e (b) y > 0 no plano. Qual a relação?", "a) I", "b) II", "c) III",
    ]


def test_the_plan_says_when_there_was_more_than_one_sequence():
    text, bold = PROSE, [False] * len(PROSE)
    cuts, several = inline_alternative_plan(text, bold)
    assert several and cuts == breaks(PROSE)
    assert inline_alternative_plan("Assinale: a) um  b) dois  c) tres", [False] * 32) == (breaks("Assinale: a) um  b) dois  c) tres"), False)


def test_a_single_sequence_after_a_colon_still_splits_as_before():
    assert split("Assinale: a) um b) dois c) tres").split("\n") == ["Assinale:", "a) um", "b) dois", "c) tres"]


def test_the_last_sequence_may_be_completed_by_the_next_paragraphs():
    text = "Considere (a) x e (b) y. Qual delas? a) I"
    assert split(text, next_text="b) II").split("\n") == ["Considere (a) x e (b) y. Qual delas?", "a) I"]


def test_the_exercise_keeps_the_enumeration_as_text_takes_the_real_alternatives_and_warns():
    exercise = _exercise("1. " + PROSE)
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C"]
    assert [a.blocks[0].text for a in exercise.alternatives] == ["I", "II", "III"]
    assert exercise.statement.blocks[0].text == "Considere os pontos: (a) x > 0 e (b) y > 0 no plano. Qual a relação?"
    assert MULTIPLE_ISSUE in exercise.issues and exercise.confidence == Confidence.MEDIUM


def test_one_sequence_raises_no_multiple_warning():
    exercise = _exercise("1. Assinale: a) um b) dois c) tres")
    assert MULTIPLE_ISSUE not in exercise.issues and ISSUE in exercise.issues
