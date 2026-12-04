"""Estrutura de blocos: conteúdo como ``list[Block]`` em vez de ``str``.

O parser TXT deve produzir exatamente um ``TextBlock`` sem formatação
por enunciado, alternativa e preâmbulo, e o exportador deve serializar
essa lista sem perder nada — inclusive as marcações de formatação que
só um extrator futuro (DOCX) irá ativar.
"""

import inspect
import json
from pathlib import Path

import pytest

from exercise_formatter.domain.document import MathRun, RawParagraph, RawRun
from exercise_formatter.domain.models import (
    Block,
    Confidence,
    EquationBlock,
    Exercise,
    ExerciseDocument,
    ExerciseType,
    SourcePosition,
    Statement,
    TextBlock,
)
from exercise_formatter.pipeline.json_export import document_to_dict, to_json
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
ALL_FIXTURES = sorted(p.name for p in FIXTURES.glob("*.txt"))
POSITION = SourcePosition(0, 1, 1, 1)


def _document_with_statement(statement: Statement) -> ExerciseDocument:
    exercise = Exercise(
        identifier="1",
        statement=statement,
        alternatives=[],
        exercise_type=ExerciseType.OPEN,
        position=POSITION,
        raw_text="x",
        confidence=Confidence.HIGH,
    )
    return ExerciseDocument(source_path="x.txt", source_format="txt", exercises=[exercise])




def test_text_block_defaults_to_no_formatting():
    block = TextBlock(text="olá")

    assert block.text == "olá"
    assert block.is_bold is False
    assert block.is_italic is False


def test_text_block_is_a_block():
    assert isinstance(TextBlock(text="x"), Block)


def test_block_is_a_plain_class_not_an_abstract_one():

    assert not inspect.isabstract(Block)




@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_txt_parser_produces_exactly_one_plain_text_block_per_field(filename):
    document = run(FIXTURES / filename)

    contents = [e.statement.blocks for e in document.exercises]
    contents += [a.blocks for e in document.exercises for a in e.alternatives]
    if document.preamble:
        contents.append(document.preamble.blocks)

    for blocks in contents:
        assert len(blocks) == 1
        assert type(blocks[0]) is TextBlock
        assert blocks[0].is_bold is False
        assert blocks[0].is_italic is False


def test_parsed_text_is_unchanged_inside_the_block():
    document = run(FIXTURES / "prova_completa_dot.txt")
    exercise = document.exercises[0]

    assert exercise.statement.blocks == [
        TextBlock(text="Qual é o maior bioma brasileiro em extensão territorial?")
    ]
    assert exercise.alternatives[1].blocks == [TextBlock(text="Amazônia")]




def test_json_serializes_blocks_with_a_type_discriminator():
    payload = json.loads(to_json(run(FIXTURES / "prova_completa_dot.txt")))
    exercise = payload["exercises"][0]

    assert exercise["statement"]["blocks"] == [
        {
            "type": "text",
            "text": "Qual é o maior bioma brasileiro em extensão territorial?",
            "is_bold": False,
            "is_italic": False,
            "is_strikethrough": False,
            "vertical_align": "baseline",
        }
    ]
    assert exercise["alternatives"][1]["label"] == "B"
    assert exercise["alternatives"][1]["blocks"][0]["text"] == "Amazônia"
    assert payload["preamble"]["blocks"][0]["type"] == "text"


def test_json_no_longer_exposes_plain_text_fields():
    payload = json.loads(to_json(run(FIXTURES / "prova_completa_dot.txt")))
    exercise = payload["exercises"][0]

    assert "text" not in exercise["statement"]
    assert "text" not in exercise["alternatives"][0]
    assert "text" not in payload["preamble"]


def test_json_keeps_raw_text_and_positions_untouched():

    payload = json.loads(to_json(run(FIXTURES / "numeracao_paren_tres.txt")))
    exercise = payload["exercises"][0]

    assert exercise["raw_text"].startswith("1) Qual é a fórmula química da água?")
    assert set(exercise["position"]) == {"start_offset", "end_offset", "start_line", "end_line"}
    assert set(exercise["statement"]["position"]) == set(exercise["position"])


def test_json_preserves_formatting_flags_and_block_order():
    statement = Statement(
        blocks=[
            TextBlock(text="normal "),
            TextBlock(text="negrito", is_bold=True),
            TextBlock(text=" itálico", is_italic=True),
        ],
        position=POSITION,
    )

    blocks = document_to_dict(_document_with_statement(statement))["exercises"][0]["statement"]["blocks"]

    assert [b["text"] for b in blocks] == ["normal ", "negrito", " itálico"]
    assert [b["is_bold"] for b in blocks] == [False, True, False]
    assert [b["is_italic"] for b in blocks] == [False, False, True]


def test_json_rejects_a_block_type_it_cannot_serialize():

    class UnknownBlock(Block):
        pass

    statement = Statement(blocks=[UnknownBlock()], position=POSITION)

    with pytest.raises(TypeError, match="UnknownBlock"):
        to_json(_document_with_statement(statement))



OMML = (
    '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
    '<m:r><m:t>x² − "b" ± 4ac</m:t></m:r></m:oMath>'
)


def test_equation_block_defaults_to_inline():
    block = EquationBlock(xml=OMML)

    assert block.xml == OMML
    assert block.is_display is False


def test_equation_block_is_a_block_but_not_a_text_block():
    block = EquationBlock(xml=OMML)

    assert isinstance(block, Block)
    assert not isinstance(block, TextBlock)
    assert not hasattr(block, "text")


def test_math_run_is_not_text():

    run = MathRun(xml=OMML)

    assert run.xml == OMML
    assert run.is_display is False
    assert not hasattr(run, "text")
    with pytest.raises(AttributeError):
        "".join(r.text for r in [RawRun("a"), run])


def test_raw_paragraph_accepts_text_and_math_runs_in_order():
    paragraph = RawParagraph(runs=[RawRun("a "), MathRun(xml=OMML), RawRun(" b")])

    assert [type(r).__name__ for r in paragraph.runs] == ["RawRun", "MathRun", "RawRun"]


def test_json_serializes_an_equation_block_as_its_own_type():
    statement = Statement(
        blocks=[TextBlock("Calcule "), EquationBlock(xml=OMML), TextBlock(".")],
        position=POSITION,
    )

    blocks = document_to_dict(_document_with_statement(statement))["exercises"][0]["statement"]["blocks"]

    assert [b["type"] for b in blocks] == ["text", "equation", "text"]
    assert blocks[1] == {"type": "equation", "xml": OMML, "is_display": False}


def test_json_marks_a_display_equation():
    statement = Statement(blocks=[EquationBlock(xml=OMML, is_display=True)], position=POSITION)

    blocks = document_to_dict(_document_with_statement(statement))["exercises"][0]["statement"]["blocks"]

    assert blocks == [{"type": "equation", "xml": OMML, "is_display": True}]


def test_json_equation_xml_survives_serialization_unchanged():

    statement = Statement(blocks=[EquationBlock(xml=OMML)], position=POSITION)

    payload = json.loads(to_json(_document_with_statement(statement)))

    assert payload["exercises"][0]["statement"]["blocks"][0]["xml"] == OMML
    assert "x² − " in to_json(_document_with_statement(statement))


@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_txt_never_produces_equations_in_the_model_or_the_json(filename):

    document = run(FIXTURES / filename)

    blocks = list(document.preamble.blocks) if document.preamble else []
    for exercise in document.exercises:
        blocks += exercise.statement.blocks
        for alternative in exercise.alternatives:
            blocks += alternative.blocks

    assert all(type(b) is TextBlock for b in blocks)
    assert '"equation"' not in to_json(document)
