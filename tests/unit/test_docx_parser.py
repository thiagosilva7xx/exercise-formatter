"""Ponte DOCX -> parser: identifica exercícios e preserva a formatação.

Os documentos aqui são montados à mão (``RawParagraph``/``RawRun``), sem
abrir nenhum arquivo .docx; por isso estes testes rodam mesmo sem a
biblioteca ``python-docx``. O teste de ponta a ponta com arquivos reais
está em ``tests/integration/test_pipeline_docx.py``.
"""

from pathlib import Path

import pytest

import exercise_formatter.parsing.docx_parser as docx_parser
from exercise_formatter.domain.document import MathRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, EquationBlock, ExerciseType, TextBlock
from exercise_formatter.extraction.txt_extractor import extract_txt
from exercise_formatter.parsing.docx_parser import (
    INLINE_OBJECT_PLACEHOLDER,
    document_text,
    parse_docx_document,
)
from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
ALL_FIXTURES = sorted(p.name for p in FIXTURES.glob("*.txt"))


def R(text, bold=False, italic=False) -> RawRun:
    return RawRun(text=text, is_bold=bold, is_italic=italic)


def P(*runs) -> RawParagraph:

    return RawParagraph(runs=[R(r) if isinstance(r, str) else r for r in runs])


def _parse(*paragraphs):
    document = RichRawDocument(source_path="x.docx", paragraphs=list(paragraphs))
    return parse_docx_document(document)


def _joined(blocks) -> str:

    return "".join(
        block.text if isinstance(block, TextBlock) else INLINE_OBJECT_PLACEHOLDER for block in blocks
    )


E1 = MathRun(xml='<m:oMath xmlns:m="urn:m"><m:r><m:t>x</m:t></m:r></m:oMath>')
E2 = MathRun(xml='<m:oMath xmlns:m="urn:m"><m:r><m:t>y</m:t></m:r></m:oMath>')
E_DISPLAY = MathRun(
    xml='<m:oMathPara xmlns:m="urn:m"><m:oMath><m:r><m:t>z</m:t></m:r></m:oMath></m:oMathPara>',
    is_display=True,
)


def _eq(run: MathRun) -> EquationBlock:
    return EquationBlock(xml=run.xml, is_display=run.is_display)




def test_document_text_joins_paragraphs_with_newlines():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[P("um ", R("dois", bold=True)), P(), P("três")],
    )

    assert document_text(document) == "um dois\n\ntrês"


def test_empty_runs_add_nothing_to_the_text():
    document = RichRawDocument(source_path="x.docx", paragraphs=[P("a", "", "b")])

    assert document_text(document) == "ab"




def test_bold_statement_becomes_a_bold_block():
    exercises, _ = _parse(
        P("1. ", R("Qual é a capital do Brasil?", bold=True)),
        P("a) Rio de Janeiro"),
        P("b) Brasília"),
    )
    exercise = exercises[0]

    assert exercise.statement.blocks == [TextBlock("Qual é a capital do Brasil?", is_bold=True)]
    assert [a.blocks for a in exercise.alternatives] == [
        [TextBlock("Rio de Janeiro")],
        [TextBlock("Brasília")],
    ]


def test_marker_and_statement_in_the_same_run_keep_the_run_formatting():
    exercises, _ = _parse(P(R("1. Qual é a capital?", bold=True)), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks == [TextBlock("Qual é a capital?", is_bold=True)]


def test_formatting_of_the_marker_does_not_leak_into_the_statement():
    exercises, _ = _parse(P(R("1.", bold=True), " Qual é a capital?"), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks == [TextBlock("Qual é a capital?")]


def test_emphasis_in_the_middle_of_the_statement_splits_the_blocks():
    exercises, _ = _parse(
        P("1. Assinale a alternativa ", R("correta", bold=True), " sobre o tema."),
        P("a) x"),
        P("b) y"),
    )

    assert exercises[0].statement.blocks == [
        TextBlock("Assinale a alternativa "),
        TextBlock("correta", is_bold=True),
        TextBlock(" sobre o tema."),
    ]


def test_italic_and_bold_flags_are_independent():
    exercises, _ = _parse(
        P("1. ", R("ambos", bold=True, italic=True), " ", R("só itálico", italic=True)),
        P("a) x"),
        P("b) y"),
    )

    assert exercises[0].statement.blocks == [
        TextBlock("ambos", is_bold=True, is_italic=True),
        TextBlock(" "),
        TextBlock("só itálico", is_italic=True),
    ]


def test_alternative_keeps_formatting_and_drops_the_label():
    exercises, _ = _parse(
        P("1. Pergunta?"),
        P(R("a)", bold=True), " Rio "),
        P("b) Um ", R("valor", italic=True), " fixo"),
    )
    first, second = exercises[0].alternatives

    assert first.label == "A"
    assert first.blocks == [TextBlock("Rio")]
    assert second.blocks == [
        TextBlock("Um "),
        TextBlock("valor", is_italic=True),
        TextBlock(" fixo"),
    ]


def test_multi_paragraph_statement_uses_unformatted_newline_blocks():
    exercises, _ = _parse(
        P("1. Leia o texto:"),
        P("Trecho em ", R("itálico", italic=True)),
        P("a) x"),
        P("b) y"),
    )
    blocks = exercises[0].statement.blocks

    assert blocks == [
        TextBlock("Leia o texto:"),
        TextBlock("\n"),
        TextBlock("Trecho em "),
        TextBlock("itálico", is_italic=True),
    ]
    assert _joined(blocks) == "Leia o texto:\nTrecho em itálico"


def test_multi_paragraph_alternative():
    exercises, _ = _parse(
        P("1. Pergunta?"),
        P("a) primeira"),
        P("segunda ", R("linha", bold=True)),
        P("b) outra"),
    )

    assert exercises[0].alternatives[0].blocks == [
        TextBlock("primeira"),
        TextBlock("\n"),
        TextBlock("segunda "),
        TextBlock("linha", is_bold=True),
    ]


def test_statement_on_the_paragraph_after_a_lone_marker():
    exercises, _ = _parse(
        P("1."),
        P(R("Enunciado em negrito", bold=True)),
        P("a) x"),
        P("b) y"),
    )

    assert exercises[0].statement.blocks == [TextBlock("Enunciado em negrito", is_bold=True)]


def test_preamble_keeps_its_formatting():
    exercises, preamble = _parse(
        P(R("PROVA DE BIOLOGIA", bold=True)),
        P("Leia com ", R("atenção", italic=True)),
        P(),
        P("1. Pergunta?"),
        P("a) x"),
        P("b) y"),
    )

    assert len(exercises) == 1
    assert preamble.blocks == [
        TextBlock("PROVA DE BIOLOGIA", is_bold=True),
        TextBlock("\n"),
        TextBlock("Leia com "),
        TextBlock("atenção", is_italic=True),
    ]


def test_no_block_is_ever_empty():
    exercises, preamble = _parse(
        P("Cabeçalho"),
        P("1. ", R("", bold=True), "Pergunta?"),
        P("a) x"),
        P("b) y"),
    )

    contents = [e.statement.blocks for e in exercises]
    contents += [a.blocks for e in exercises for a in e.alternatives]
    contents.append(preamble.blocks)
    for blocks in contents:
        assert all(block.text for block in blocks)


def test_empty_statement_has_no_blocks_and_is_flagged():
    exercises, _ = _parse(P("1."), P("a) x"), P("b) y"))
    exercise = exercises[0]

    assert exercise.statement.blocks == []
    assert exercise.confidence == Confidence.LOW
    assert "enunciado vazio" in exercise.issues


def test_plain_document_never_produces_formatted_blocks():
    exercises, preamble = _parse(P("Cabeçalho"), P("1. Pergunta?"), P("a) x"), P("b) y"))

    blocks = [b for e in exercises for b in e.statement.blocks]
    blocks += [b for e in exercises for a in e.alternatives for b in a.blocks]
    blocks += preamble.blocks
    assert blocks
    assert not any(b.is_bold or b.is_italic for b in blocks)




def test_every_numbering_format_is_recognized_per_paragraph():
    exercises, _ = _parse(
        P("1. Primeira?"), P("a) x"), P("b) y"),
        P("2) Segunda?"), P("A) x"), P("B) y"),
        P("03 - Terceira?"), P("(A) x"), P("(B) y"),
        P("Questão 4: Quarta?"), P("a) x"), P("b) y"),
    )

    assert [e.identifier for e in exercises] == ["1", "2", "03", "4"]
    assert all(e.exercise_type == ExerciseType.MULTIPLE_CHOICE for e in exercises)
    assert all(e.confidence == Confidence.HIGH for e in exercises)


def test_open_exercise_has_no_alternatives():
    exercises, _ = _parse(P("1. Explique o conceito."), P(), P("2. Descreva o processo."))

    assert [e.exercise_type for e in exercises] == [ExerciseType.OPEN, ExerciseType.OPEN]
    assert [_joined(e.statement.blocks) for e in exercises] == [
        "Explique o conceito.",
        "Descreva o processo.",
    ]


def test_numbers_in_the_middle_of_a_paragraph_are_not_markers():
    exercises, _ = _parse(P("1. Em 1500, os portugueses chegaram. Quanto é 2. 5 + 3. 5?"), P("a) x"), P("b) y"))

    assert len(exercises) == 1


def test_ambiguity_is_flagged_exactly_as_in_txt():
    exercises, _ = _parse(
        P("1. Primeira?"), P("a) x"), P("b) y"),
        P("1. Repetida?"), P("a) x"), P("b) y"), P("b) z"),
    )

    assert exercises[1].confidence == Confidence.LOW
    assert any("regride ou repete" in i for i in exercises[1].issues)
    assert any("duplicados" in i for i in exercises[1].issues)




def _as_docx(text: str) -> RichRawDocument:

    paragraphs = [RawParagraph(runs=[RawRun(line)] if line else []) for line in text.split("\n")]
    return RichRawDocument(source_path="x.docx", paragraphs=paragraphs)


def _summary(exercise) -> dict:
    return {
        "identifier": exercise.identifier,
        "type": exercise.exercise_type,
        "confidence": exercise.confidence,
        "issues": exercise.issues,
        "raw_text": exercise.raw_text,
        "position": exercise.position,
        "statement": (_joined(exercise.statement.blocks), exercise.statement.position),
        "alternatives": [
            (a.label, _joined(a.blocks), a.position) for a in exercise.alternatives
        ],
    }


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_docx_of_a_txt_gives_the_same_result_as_the_txt_pipeline(filename):

    path = FIXTURES / filename
    expected = run(path)
    text = extract_txt(path).text

    assert document_text(_as_docx(text)) == text

    exercises, preamble = parse_docx_document(_as_docx(text))

    assert [_summary(e) for e in exercises] == [_summary(e) for e in expected.exercises]
    if expected.preamble is None:
        assert preamble is None
    else:
        assert _joined(preamble.blocks) == _joined(expected.preamble.blocks)
        assert preamble.position == expected.preamble.position




def test_preamble_plus_raw_text_reconstruct_the_document_text():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[
            P(R("CABEÇALHO", bold=True)),
            P(),
            P("1. ", R("Primeira", bold=True), "?"),
            P("a) x"),
            P("b) ", R("y", italic=True)),
            P(),
            P("2. Segunda?"),
            P("a) x"),
            P("b) y"),
        ],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)

    first_start = exercises[0].position.start_offset
    assert "".join(e.raw_text for e in exercises) == text[first_start:]
    assert text[:first_start].strip() == _joined(preamble.blocks)
    for exercise in exercises:
        position = exercise.position
        assert text[position.start_offset:position.end_offset] == exercise.raw_text


def test_raw_text_is_plain_text_without_formatting_marks():
    exercises, _ = _parse(P("1. ", R("Negrito", bold=True), "?"), P("a) x"), P("b) y"))

    assert exercises[0].raw_text == "1. Negrito?\na) x\nb) y"


def test_block_text_is_always_a_literal_slice_of_the_document_text():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[
            P("Título"),
            P("1. Um ", R("dois", bold=True), " três"),
            P("quatro"),
            P("a) ", R("cinco", italic=True)),
            P("b) seis"),
        ],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)

    for exercise in exercises:
        assert _joined(exercise.statement.blocks) in text
        for alternative in exercise.alternatives:
            assert _joined(alternative.blocks) in text
    assert _joined(preamble.blocks) in text




def test_inconsistency_with_the_txt_parser_fails_loudly(monkeypatch):

    real_parse = docx_parser.parse_exercises

    def tampered(full_text, blocks, check=True):
        exercises = real_parse(full_text, blocks, check)
        exercises[0].statement.blocks[0].text = "texto que não está no documento"
        return exercises

    monkeypatch.setattr(docx_parser, "parse_exercises", tampered)

    with pytest.raises(RuntimeError, match="inconsistência interna"):
        _parse(P("1. Pergunta?"), P("a) x"), P("b) y"))




def test_automatic_word_numbering_is_not_recognized():

    exercises, preamble = _parse(P("Qual é a capital do Brasil?"), P("Rio de Janeiro"), P("Brasília"))

    assert exercises == []
    assert _joined(preamble.blocks) == "Qual é a capital do Brasil?\nRio de Janeiro\nBrasília"


def test_non_breaking_space_after_the_marker_is_not_recognized():

    exercises, preamble = _parse(P("1. Qual é a capital?"), P("a) x"), P("b) y"))

    assert exercises == []
    assert "Qual é a capital?" in _joined(preamble.blocks)


def test_manual_line_break_inside_a_paragraph_can_start_an_exercise():

    exercises, _ = _parse(P("1. Primeira?\n2. Segunda?"))

    assert [e.identifier for e in exercises] == ["1", "2"]




def test_equation_placeholder_is_the_object_replacement_character():
    assert INLINE_OBJECT_PLACEHOLDER == chr(0xFFFC)
    assert len(INLINE_OBJECT_PLACEHOLDER) == 1


def test_document_text_reserves_exactly_one_character_per_equation():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[P("a ", E1, " b"), P(E1, E2), P(E_DISPLAY)],
    )

    assert document_text(document) == (
        f"a {INLINE_OBJECT_PLACEHOLDER} b\n{INLINE_OBJECT_PLACEHOLDER}{INLINE_OBJECT_PLACEHOLDER}\n{INLINE_OBJECT_PLACEHOLDER}"
    )


def test_equation_in_a_statement_becomes_an_equation_block_in_place():
    exercises, _ = _parse(P("1. Calcule ", E1, " agora."), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks == [
        TextBlock("Calcule "),
        _eq(E1),
        TextBlock(" agora."),
    ]


def test_equation_block_keeps_the_original_xml_untouched():
    exercises, _ = _parse(P("1. Calcule ", E1), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks[1].xml == E1.xml


def test_display_flag_is_carried_to_the_block():
    exercises, _ = _parse(P("1. Resolva:"), P(E_DISPLAY), P("a) x"), P("b) y"))
    blocks = exercises[0].statement.blocks

    assert blocks == [TextBlock("Resolva:"), TextBlock("\n"), _eq(E_DISPLAY)]
    assert blocks[-1].is_display is True


def test_inline_equation_is_not_display():
    exercises, _ = _parse(P("1. Calcule ", E1), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks[-1].is_display is False


def test_alternative_made_only_of_an_equation_is_not_empty_nor_flagged():

    exercises, _ = _parse(P("1. Pergunta?"), P("a) ", E1), P("b) ", E2))
    exercise = exercises[0]

    assert [a.blocks for a in exercise.alternatives] == [[_eq(E1)], [_eq(E2)]]
    assert exercise.confidence == Confidence.HIGH
    assert exercise.issues == []


def test_alternative_with_text_and_an_equation_keeps_their_order():
    exercises, _ = _parse(P("1. Pergunta?"), P("a) ", E1, " do total"), P("b) y"))

    assert exercises[0].alternatives[0].blocks == [_eq(E1), TextBlock(" do total")]


def test_statement_made_only_of_an_equation_is_not_an_empty_statement():
    exercises, _ = _parse(P("1. ", E1), P("a) x"), P("b) y"))
    exercise = exercises[0]

    assert exercise.statement.blocks == [_eq(E1)]
    assert "enunciado vazio" not in exercise.issues
    assert exercise.confidence == Confidence.HIGH


def test_adjacent_equations_keep_their_order():
    exercises, _ = _parse(P("1. ", E1, E2, " fim"), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks == [_eq(E1), _eq(E2), TextBlock(" fim")]


def test_equation_paragraph_between_statement_lines():
    exercises, _ = _parse(
        P("1. Primeira linha"),
        P(E1),
        P("Terceira linha"),
        P("a) x"),
        P("b) y"),
    )

    assert exercises[0].statement.blocks == [
        TextBlock("Primeira linha"),
        TextBlock("\n"),
        _eq(E1),
        TextBlock("\n"),
        TextBlock("Terceira linha"),
    ]


def test_equation_in_the_preamble_keeps_its_place():
    exercises, preamble = _parse(
        P(R("PROVA", bold=True)),
        P("Use ", E1, " sempre."),
        P("1. Pergunta?"),
        P("a) x"),
        P("b) y"),
    )

    assert len(exercises) == 1
    assert preamble.blocks == [
        TextBlock("PROVA", is_bold=True),
        TextBlock("\n"),
        TextBlock("Use "),
        _eq(E1),
        TextBlock(" sempre."),
    ]


def test_paragraph_starting_with_an_equation_is_not_an_exercise_marker():
    exercises, preamble = _parse(P(E1, "1. Pergunta?"), P("a) x"), P("b) y"))

    assert exercises == []
    assert preamble.blocks[0] == _eq(E1)


def test_document_of_only_equations_goes_entirely_to_the_preamble():
    exercises, preamble = _parse(P(E1), P(E2))

    assert exercises == []
    assert preamble.blocks == [_eq(E1), TextBlock("\n"), _eq(E2)]


def test_bold_text_next_to_an_equation_keeps_its_formatting():
    exercises, _ = _parse(P("1. ", R("Calcule ", bold=True), E1), P("a) x"), P("b) y"))

    assert exercises[0].statement.blocks == [TextBlock("Calcule ", is_bold=True), _eq(E1)]


def test_equations_never_change_confidence_or_issues():
    with_equations, _ = _parse(
        P("1. Primeira ", E1), P("a) ", E1), P("b) y"),
        P("1. Repetida ", E2), P("a) x"), P("b) y"), P("b) z"),
    )
    plain, _ = _parse(
        P("1. Primeira x"), P("a) x"), P("b) y"),
        P("1. Repetida y"), P("a) x"), P("b) y"), P("b) z"),
    )

    assert [(e.confidence, e.issues) for e in with_equations] == [
        (e.confidence, e.issues) for e in plain
    ]
    assert any("regride ou repete" in i for i in with_equations[1].issues)


def test_docx_with_equations_equals_its_txt_twin():

    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[
            P("CABEÇALHO ", E1),
            P(),
            P("1. Valor de ", E1, "?"),
            P("a) ", E1),
            P("b) ", E2, " do total"),
            P(),
            P("3. Fora de sequência ", E_DISPLAY),
            P("a) x"),
            P("b) y"),
        ],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)
    twin = parse_exercises(text, segment_exercises(text))

    assert [_summary(e) for e in exercises] == [_summary(e) for e in twin]
    assert exercises[1].confidence == Confidence.MEDIUM


def test_preamble_plus_raw_text_reconstruct_a_document_with_equations():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[
            P(R("CABEÇALHO", bold=True), " ", E1),
            P(),
            P("1. ", E1, " e ", E2),
            P("a) ", E_DISPLAY),
            P("b) y"),
            P(),
            P("2. Segunda?"),
            P("a) x"),
            P("b) y"),
        ],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)

    first_start = exercises[0].position.start_offset
    assert "".join(e.raw_text for e in exercises) == text[first_start:]
    assert text[:first_start].strip() == _joined(preamble.blocks)
    assert text.count(INLINE_OBJECT_PLACEHOLDER) == 4


def test_every_equation_of_the_document_appears_once_in_the_blocks():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[
            P("Cabeçalho ", E1),
            P("1. ", E1, E2),
            P("a) ", E_DISPLAY),
            P("b) ", E1),
        ],
    )

    exercises, preamble = parse_docx_document(document)

    blocks = list(preamble.blocks)
    for exercise in exercises:
        blocks += exercise.statement.blocks
        for alternative in exercise.alternatives:
            blocks += alternative.blocks
    equations = [b for b in blocks if isinstance(b, EquationBlock)]

    assert len(equations) == 5
    assert [e.xml for e in equations] == [E1.xml, E1.xml, E2.xml, E_DISPLAY.xml, E1.xml]
