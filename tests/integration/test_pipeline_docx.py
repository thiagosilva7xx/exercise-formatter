"""Pipeline DOCX de ponta a ponta: arquivo .docx real -> ExerciseDocument -> JSON.

Os documentos são gerados na hora com ``python-docx``, a partir de uma
especificação legível (lista de parágrafos com seus runs). O que se
verifica é o caminho completo: extração, identificação dos exercícios,
formatação nos blocos certos e exportação.
"""

import base64
import io
import json
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402
from docx.opc.exceptions import PackageNotFoundError  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402
from lxml import etree  # noqa: E402

from exercise_formatter.domain.models import (  # noqa: E402
    Confidence,
    EquationBlock,
    ExerciseType,
    ImageBlock,
    TextBlock,
)
from exercise_formatter.domain.document import MathRun  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor, DocxReadError  # noqa: E402
from exercise_formatter.extraction.txt_extractor import extract_txt  # noqa: E402
from exercise_formatter.pipeline.json_export import to_json  # noqa: E402
from exercise_formatter.pipeline.pipeline import run, run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
DOCX_FIXTURES = Path(__file__).parent.parent / "fixtures" / "docx"
ALL_FIXTURES = sorted(p.name for p in FIXTURES.glob("*.txt"))

sys.path.insert(0, str(DOCX_FIXTURES.parent))
try:
    import generate_docx_fixture  # noqa: E402
finally:
    sys.path.pop(0)

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)




def R(text, bold=False, italic=False):

    return (text, bold, italic)


class Link(NamedTuple):
    """Hiperlink da especificação: o texto visível e sua formatação."""

    text: str
    bold: bool = False
    italic: bool = False


def build_docx(path: Path, paragraphs) -> Path:

    document = docx.Document()
    for spec in paragraphs:
        paragraph = document.add_paragraph()
        for run in [R(spec)] if isinstance(spec, str) else spec:
            if isinstance(run, Link):
                generate_docx_fixture.add_hyperlink(
                    paragraph, run.text, "https://exemplo.org", bold=run.bold, italic=run.italic
                )
                continue
            if isinstance(run, str):
                run = R(run)
            text, bold, italic = run
            if not text:
                continue
            word_run = paragraph.add_run(text)
            if bold:
                word_run.bold = True
            if italic:
                word_run.italic = True
    document.save(path)
    return path


def spec_text(paragraphs) -> str:

    lines = []
    for spec in paragraphs:
        runs = [R(spec)] if isinstance(spec, str) else spec
        lines.append("".join(r if isinstance(r, str) else r[0] for r in runs))
    return "\n".join(lines)


INLINE_OBJECT_MARK = chr(0xFFFC)


def _joined(blocks) -> str:

    return "".join(
        block.text if isinstance(block, TextBlock) else INLINE_OBJECT_MARK for block in blocks
    )


EXAM = [
    [R("PROVA DE GEOGRAFIA", bold=True)],
    "Leia atentamente cada questão.",
    "",
    ["1. ", R("Qual é o maior bioma brasileiro?", bold=True)],
    "a) Cerrado",
    ["b) ", R("Amazônia", italic=True)],
    "",
    "2. Explique a importância desse bioma para o clima.",
]


@pytest.fixture
def exam_path(tmp_path) -> Path:
    return build_docx(tmp_path / "prova.docx", EXAM)




def test_pipeline_identifies_the_exercises_of_a_docx(exam_path):
    document = run_docx(exam_path)

    assert document.source_format == "docx"
    assert document.source_path == str(exam_path)
    assert [e.identifier for e in document.exercises] == ["1", "2"]
    assert [e.exercise_type for e in document.exercises] == [
        ExerciseType.MULTIPLE_CHOICE,
        ExerciseType.OPEN,
    ]
    assert all(e.confidence == Confidence.HIGH for e in document.exercises)
    assert all(e.issues == [] for e in document.exercises)


def test_bold_statement_is_a_bold_block_in_the_right_place(exam_path):
    statement = run_docx(exam_path).exercises[0].statement

    assert statement.blocks == [TextBlock("Qual é o maior bioma brasileiro?", is_bold=True)]


def test_alternatives_are_separated_with_their_own_formatting(exam_path):
    alternatives = run_docx(exam_path).exercises[0].alternatives

    assert [a.label for a in alternatives] == ["A", "B"]
    assert alternatives[0].blocks == [TextBlock("Cerrado")]
    assert alternatives[1].blocks == [TextBlock("Amazônia", is_italic=True)]


def test_preamble_is_separated_from_the_exercises_and_keeps_its_formatting(exam_path):
    document = run_docx(exam_path)

    assert document.preamble.blocks == [
        TextBlock("PROVA DE GEOGRAFIA", is_bold=True),
        TextBlock("\n"),
        TextBlock("Leia atentamente cada questão."),
    ]
    assert "PROVA DE GEOGRAFIA" not in _joined(document.exercises[0].statement.blocks)


def test_bold_appears_only_where_the_document_has_it(exam_path):
    document = run_docx(exam_path)

    bold_texts = []
    italic_texts = []
    all_blocks = list(document.preamble.blocks)
    for exercise in document.exercises:
        all_blocks += exercise.statement.blocks
        for alternative in exercise.alternatives:
            all_blocks += alternative.blocks
    for block in all_blocks:
        if block.is_bold:
            bold_texts.append(block.text)
        if block.is_italic:
            italic_texts.append(block.text)

    assert bold_texts == ["PROVA DE GEOGRAFIA", "Qual é o maior bioma brasileiro?"]
    assert italic_texts == ["Amazônia"]


def test_open_exercise_after_a_blank_paragraph(exam_path):
    second = run_docx(exam_path).exercises[1]

    assert second.alternatives == []
    assert _joined(second.statement.blocks) == "Explique a importância desse bioma para o clima."




def test_json_reflects_the_semantic_separation(exam_path):
    payload = json.loads(to_json(run_docx(exam_path)))
    first = payload["exercises"][0]

    assert payload["source_format"] == "docx"
    assert payload["exercise_count"] == 2

    assert first["statement"]["blocks"] == [
        {
            "type": "text",
            "text": "Qual é o maior bioma brasileiro?",
            "is_bold": True,
            "is_italic": False,
            "is_strikethrough": False,
            "vertical_align": "baseline",
        }
    ]
    assert [(a["label"], a["blocks"]) for a in first["alternatives"]] == [
        ("A", [{"type": "text", "text": "Cerrado", "is_bold": False, "is_italic": False, "is_strikethrough": False, "vertical_align": "baseline"}]),
        ("B", [{"type": "text", "text": "Amazônia", "is_bold": False, "is_italic": True, "is_strikethrough": False, "vertical_align": "baseline"}]),
    ]
    assert payload["preamble"]["blocks"][0] == {
        "type": "text",
        "text": "PROVA DE GEOGRAFIA",
        "is_bold": True,
        "is_italic": False,
        "is_strikethrough": False,
        "vertical_align": "baseline",
    }
    assert first["confidence"] == "high"
    assert first["issues"] == []


def test_json_raw_text_is_plain_text_without_formatting(exam_path):
    payload = json.loads(to_json(run_docx(exam_path)))

    assert payload["exercises"][0]["raw_text"] == (
        "1. Qual é o maior bioma brasileiro?\na) Cerrado\nb) Amazônia\n\n"
    )
    assert payload["exercises"][1]["raw_text"] == (
        "2. Explique a importância desse bioma para o clima."
    )




def test_preamble_plus_raw_text_reconstruct_the_original_document(exam_path):

    document = run_docx(exam_path)
    original = spec_text(EXAM)

    first_start = document.exercises[0].position.start_offset
    assert "".join(e.raw_text for e in document.exercises) == original[first_start:]
    assert original[:first_start].strip() == _joined(document.preamble.blocks)


def test_positions_point_into_the_document_text(exam_path):
    document = run_docx(exam_path)
    original = spec_text(EXAM)

    for exercise in document.exercises:
        position = exercise.position
        assert original[position.start_offset:position.end_offset] == exercise.raw_text
        assert _joined(exercise.statement.blocks) in original
        for alternative in exercise.alternatives:
            assert _joined(alternative.blocks) in original


def test_line_numbers_are_paragraph_numbers(exam_path):

    first, second = run_docx(exam_path).exercises

    assert first.position.start_line == 4
    assert first.alternatives[0].position.start_line == 5
    assert first.alternatives[1].position.start_line == 6
    assert second.position.start_line == 8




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


_NO_DOCX_EQUIVALENT = {"caracteres_de_controle.txt"}


@pytest.mark.parametrize("filename", [f for f in ALL_FIXTURES if f not in _NO_DOCX_EQUIVALENT])
def test_docx_file_of_a_txt_matches_the_txt_pipeline(filename, tmp_path):

    txt_path = FIXTURES / filename
    lines = extract_txt(txt_path).text.split("\n")
    docx_path = build_docx(tmp_path / "equivalente.docx", lines)

    from_txt = run(txt_path)
    from_docx = run_docx(docx_path)

    assert [_summary(e) for e in from_docx.exercises] == [_summary(e) for e in from_txt.exercises]
    if from_txt.preamble is None:
        assert from_docx.preamble is None
    else:
        assert _joined(from_docx.preamble.blocks) == _joined(from_txt.preamble.blocks)
        assert from_docx.preamble.position == from_txt.preamble.position




def test_txt_pipeline_is_unaffected():
    document = run(FIXTURES / "prova_completa_dot.txt")

    assert document.source_format == "txt"
    assert len(document.exercises) == 3
    assert document.exercises[0].statement.blocks == [
        TextBlock("Qual é o maior bioma brasileiro em extensão territorial?")
    ]




def test_table_text_is_linearized_into_the_exercise_and_flagged(tmp_path):
    document = docx.Document()
    document.add_paragraph("1. Pergunta?")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "CELULA_A"
    table.cell(0, 1).text = "CELULA_B"
    document.add_paragraph("a) x")
    document.add_paragraph("b) y")
    path = tmp_path / "tabela.docx"
    document.save(path)

    result = run_docx(path)

    assert len(result.exercises) == 1
    exercise = result.exercises[0]
    assert _joined(exercise.statement.blocks) == "Pergunta?\nCELULA_A\nCELULA_B"
    assert [_joined(a.blocks) for a in exercise.alternatives] == ["x", "y"]
    assert "texto de tabela linearizado: confira a ordem" in exercise.issues
    assert exercise.confidence.value == "medium"
    assert "CELULA_A" in json.dumps(json.loads(to_json(result)), ensure_ascii=False)


def test_an_image_leaves_a_marker_between_the_surrounding_text(tmp_path):

    document = docx.Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("1. Veja a figura: ")
    paragraph.add_run().add_picture(io.BytesIO(PNG_1X1))
    paragraph.add_run(" e responda.")
    document.add_paragraph("a) x")
    document.add_paragraph("b) y")
    path = tmp_path / "imagem.docx"
    document.save(path)

    exercise = run_docx(path).exercises[0]

    assert _shape(exercise.statement.blocks) == [
        _text("Veja a figura: "),
        ("image",),
        _text(" e responda."),
    ]
    assert exercise.confidence == Confidence.MEDIUM
    assert any("contém imagem" in issue for issue in exercise.issues)


def test_equations_inside_tables_are_extracted_together_with_the_table(tmp_path):

    document = docx.Document()
    document.add_paragraph("1. Pergunta?")
    table = document.add_table(rows=1, cols=1)
    generate_docx_fixture.add_omml(
        table.cell(0, 0).paragraphs[0], generate_docx_fixture.OMML_X_SQUARED
    )
    document.add_paragraph("a) x")
    document.add_paragraph("b) y")
    path = tmp_path / "equacao_em_tabela.docx"
    document.save(path)

    result = run_docx(path)

    assert len(result.exercises) == 1
    assert "texto de tabela linearizado: confira a ordem" in result.exercises[0].issues
    assert "oMath" in to_json(result)




def test_automatic_word_numbering_is_rebuilt_and_flagged(tmp_path):

    document = docx.Document()
    document.add_paragraph("Qual é a capital do Brasil?", style="List Number")
    document.add_paragraph("Rio de Janeiro", style="List Bullet")
    document.add_paragraph("Brasília", style="List Bullet")
    path = tmp_path / "lista_automatica.docx"
    document.save(path)

    result = run_docx(path)

    assert [e.identifier for e in result.exercises] == ["1"]
    exercise = result.exercises[0]
    assert all(text in exercise.raw_text for text in ("Qual é a capital do Brasil?", "Rio de Janeiro", "Brasília"))
    assert any("numeração automática" in issue for issue in exercise.issues)


def test_bold_from_a_paragraph_style_is_not_detected(tmp_path):

    document = docx.Document()
    style = document.styles.add_style("EnunciadoNegrito", docx.enum.style.WD_STYLE_TYPE.PARAGRAPH)
    style.font.bold = True
    document.add_paragraph("1. Pergunta em negrito pelo estilo?", style="EnunciadoNegrito")
    document.add_paragraph("a) x")
    document.add_paragraph("b) y")
    path = tmp_path / "estilo.docx"
    document.save(path)

    statement = run_docx(path).exercises[0].statement

    assert statement.blocks == [TextBlock("Pergunta em negrito pelo estilo?", is_bold=False)]




def test_missing_file_raises_instead_of_returning_an_empty_document(tmp_path):
    with pytest.raises(DocxReadError) as error:
        run_docx(tmp_path / "nao_existe.docx")

    assert isinstance(error.value.__cause__, PackageNotFoundError)


def test_a_txt_file_is_not_accepted_as_docx():
    with pytest.raises(DocxReadError, match="não foi possível ler"):
        run_docx(FIXTURES / "numbered_dot.txt")



MATH_DOCX = DOCX_FIXTURES / "test_math.docx"

MATH_TEXT = (
    "PROVA DE MATEMÁTICA\n"
    f"Use a fórmula {INLINE_OBJECT_MARK} quando necessário.\n"
    "\n"
    f"1. Qual é o valor de {INLINE_OBJECT_MARK} quando x = 3?\n"
    f"a) {INLINE_OBJECT_MARK}\n"
    f"b) {INLINE_OBJECT_MARK} do total\n"
    "\n"
    "2. Resolva a equação:\n"
    f"{INLINE_OBJECT_MARK}\n"
    "a) x = 2\n"
    "b) x = 3"
)

OMML = generate_docx_fixture


def _canonical(xml: str) -> bytes:

    return etree.tostring(etree.fromstring(xml), method="c14n", exclusive=True)


def _shape(blocks) -> list:

    shape = []
    for block in blocks:
        if isinstance(block, EquationBlock):
            shape.append(("equation", _canonical(block.xml), block.is_display))
        elif isinstance(block, ImageBlock):
            shape.append(("image",))
        else:
            shape.append(("text", block.text, block.is_bold, block.is_italic))
    return shape


def _equation(omml: str, display: bool = False) -> tuple:
    return ("equation", _canonical(omml), display)


def _text(value: str) -> tuple:
    return ("text", value, False, False)


def _all_blocks(document) -> list:
    blocks = list(document.preamble.blocks) if document.preamble else []
    for exercise in document.exercises:
        blocks += exercise.statement.blocks
        for alternative in exercise.alternatives:
            blocks += alternative.blocks
    return blocks


@pytest.fixture(scope="module")
def math_document():
    return run_docx(MATH_DOCX)




def test_exercises_with_equations_are_recognized_without_flags(math_document):

    first, second = math_document.exercises

    assert [e.identifier for e in math_document.exercises] == ["1", "2"]
    assert all(e.exercise_type == ExerciseType.MULTIPLE_CHOICE for e in math_document.exercises)
    assert all(e.confidence == Confidence.HIGH for e in math_document.exercises)
    assert all(e.issues == [] for e in math_document.exercises)
    assert [a.label for a in first.alternatives] == ["A", "B"]
    assert [a.label for a in second.alternatives] == ["A", "B"]


def test_inline_equation_in_a_statement_sits_between_its_text(math_document):
    statement = math_document.exercises[0].statement

    assert _shape(statement.blocks) == [
        _text("Qual é o valor de "),
        _equation(OMML.OMML_X_SQUARED),
        _text(" quando x = 3?"),
    ]


def test_alternative_made_only_of_an_equation_keeps_it(math_document):
    alternative = math_document.exercises[0].alternatives[0]

    assert _shape(alternative.blocks) == [_equation(OMML.OMML_ONE_HALF)]


def test_alternative_with_an_equation_and_text(math_document):
    alternative = math_document.exercises[0].alternatives[1]

    assert _shape(alternative.blocks) == [
        _equation(OMML.OMML_THREE_QUARTERS),
        _text(" do total"),
    ]


def test_display_equation_paragraph_belongs_to_the_statement(math_document):

    statement = math_document.exercises[1].statement

    assert _shape(statement.blocks) == [
        _text("Resolva a equação:"),
        _text("\n"),
        _equation(OMML.OMML_QUADRATIC_FORMULA, display=True),
    ]
    assert statement.blocks[-1].is_display is True
    assert [b.text for b in math_document.exercises[1].alternatives[0].blocks] == ["x = 2"]


def test_equation_in_the_preamble(math_document):
    assert _shape(math_document.preamble.blocks) == [
        ("text", "PROVA DE MATEMÁTICA", True, False),
        _text("\n"),
        _text("Use a fórmula "),
        _equation(OMML.OMML_E_MC2),
        _text(" quando necessário."),
    ]


def test_only_inline_equations_are_not_display(math_document):
    equations = [b for b in _all_blocks(math_document) if isinstance(b, EquationBlock)]

    assert [e.is_display for e in equations] == [False, False, False, False, True]




def test_equation_xml_keeps_its_full_content(math_document):
    quadratic = math_document.exercises[1].statement.blocks[-1]

    for fragment in ("<m:oMathPara", "<m:f>", "<m:rad>", "<m:sSup>", "Cambria Math", "−b±", "−4ac"):
        assert fragment in quadratic.xml


def test_equation_xml_is_a_complete_standalone_fragment(math_document):

    for block in _all_blocks(math_document):
        if not isinstance(block, EquationBlock):
            continue
        root = etree.fromstring(block.xml)
        assert etree.QName(root).namespace == "http://schemas.openxmlformats.org/officeDocument/2006/math"
        assert etree.QName(root).localname in {"oMath", "oMathPara"}


def test_equation_xml_is_compact(math_document):

    for block in _all_blocks(math_document):
        if isinstance(block, EquationBlock):
            assert block.xml.count("xmlns:") <= 2
            assert len(block.xml) < 1500


def test_equation_xml_is_extracted_without_the_surrounding_text(math_document):
    statement = math_document.exercises[0].statement
    equation = statement.blocks[1]

    assert "Qual é o valor" not in equation.xml
    assert "quando x = 3" not in equation.xml
    assert not equation.xml.endswith(" quando x = 3?")




def test_json_marks_equations_with_their_own_block_type():
    payload = json.loads(to_json(run_docx(MATH_DOCX)))
    first = payload["exercises"][0]
    blocks = first["statement"]["blocks"]

    assert [b["type"] for b in blocks] == ["text", "equation", "text"]
    equation = blocks[1]
    assert set(equation) == {"type", "xml", "is_display"}
    assert equation["is_display"] is False
    assert "text" not in equation
    assert _canonical(equation["xml"]) == _canonical(OMML.OMML_X_SQUARED)

    assert [b["type"] for b in first["alternatives"][0]["blocks"]] == ["equation"]
    assert [b["type"] for b in payload["exercises"][1]["statement"]["blocks"]] == [
        "text",
        "text",
        "equation",
    ]
    assert payload["exercises"][1]["statement"]["blocks"][-1]["is_display"] is True
    assert [b["type"] for b in payload["preamble"]["blocks"]] == [
        "text", "text", "text", "equation", "text"
    ]


def test_json_equation_xml_round_trips_through_json():

    payload = json.loads(to_json(run_docx(MATH_DOCX)))
    quadratic = payload["exercises"][1]["statement"]["blocks"][-1]["xml"]

    assert "−b±" in quadratic
    assert '"Cambria Math"' in quadratic
    assert _canonical(quadratic) == _canonical(OMML.OMML_QUADRATIC_FORMULA)




def test_every_equation_in_the_file_reaches_the_ast(math_document):

    body = docx.Document(MATH_DOCX).element.body
    in_file = body.xpath("//m:oMathPara | //m:oMath[not(ancestor::m:oMathPara)]")
    in_ast = [b for b in _all_blocks(math_document) if isinstance(b, EquationBlock)]

    assert len(in_file) == 5
    assert len(in_ast) == len(in_file)


def test_preamble_plus_exercises_are_100_percent_of_a_document_with_equations(math_document):

    first_start = math_document.exercises[0].position.start_offset

    assert MATH_TEXT[:first_start].strip() == _joined(math_document.preamble.blocks)
    assert "".join(e.raw_text for e in math_document.exercises) == MATH_TEXT[first_start:]
    for exercise in math_document.exercises:
        position = exercise.position
        assert MATH_TEXT[position.start_offset:position.end_offset] == exercise.raw_text


def test_equation_marks_in_raw_text_match_the_equation_blocks(math_document):

    for exercise in math_document.exercises:
        blocks = list(exercise.statement.blocks)
        for alternative in exercise.alternatives:
            blocks += alternative.blocks
        in_blocks = sum(isinstance(b, EquationBlock) for b in blocks)

        assert exercise.raw_text.count(INLINE_OBJECT_MARK) == in_blocks

    total = sum(e.raw_text.count(INLINE_OBJECT_MARK) for e in math_document.exercises)
    total += _joined(math_document.preamble.blocks).count(INLINE_OBJECT_MARK)
    assert total == 5


def test_positions_and_line_numbers_with_equations(math_document):
    first, second = math_document.exercises

    assert first.position.start_line == 4
    assert first.alternatives[0].position.start_line == 5
    assert first.alternatives[1].position.start_line == 6
    assert second.position.start_line == 8
    assert second.statement.position.start_line == 8
    assert second.statement.position.end_line == 10
    assert second.alternatives[0].position.start_line == 10

    for exercise in math_document.exercises:
        for alternative in exercise.alternatives:
            start, end = alternative.position.start_offset, alternative.position.end_offset
            assert start >= exercise.position.start_offset
            assert end <= exercise.position.end_offset


def test_docx_with_equations_matches_its_txt_twin(tmp_path, math_document):

    twin = tmp_path / "gemeo.txt"
    twin.write_text(MATH_TEXT, encoding="utf-8")

    from_txt = run(twin)

    assert [_summary(e) for e in math_document.exercises] == [_summary(e) for e in from_txt.exercises]
    assert _joined(math_document.preamble.blocks) == _joined(from_txt.preamble.blocks)
    assert math_document.preamble.position == from_txt.preamble.position


def test_equation_xml_can_be_reinjected_into_a_new_docx(tmp_path, math_document):

    equations = [b for b in _all_blocks(math_document) if isinstance(b, EquationBlock)]

    rebuilt = docx.Document()
    for equation in equations:
        paragraph = rebuilt.add_paragraph("Equação: ")
        paragraph._p.append(parse_xml(equation.xml))
    path = tmp_path / "reinjetado.docx"
    rebuilt.save(path)

    reread = [
        run
        for paragraph in DocxExtractor(path).extract().paragraphs
        for run in paragraph.runs
        if isinstance(run, MathRun)
    ]

    assert [(_canonical(r.xml), r.is_display) for r in reread] == [
        (_canonical(e.xml), e.is_display) for e in equations
    ]




@pytest.mark.parametrize("filename", ALL_FIXTURES)
def test_txt_pipeline_never_produces_equation_blocks(filename):
    document = run(FIXTURES / filename)

    assert not any(isinstance(b, EquationBlock) for b in _all_blocks(document))
    assert '"type": "equation"' not in to_json(document)




def test_equation_glued_to_the_alternative_label_is_not_recognized_but_not_lost(tmp_path):

    document = docx.Document()
    document.add_paragraph("1. Pergunta?")
    glued = document.add_paragraph("a)")
    generate_docx_fixture.add_omml(glued, generate_docx_fixture.OMML_ONE_HALF)
    document.add_paragraph("b) x")
    document.add_paragraph("c) y")
    path = tmp_path / "colada.docx"
    document.save(path)

    exercise = run_docx(path).exercises[0]

    assert [a.label for a in exercise.alternatives] == ["B", "C"]
    assert exercise.confidence == Confidence.MEDIUM
    assert any(isinstance(b, EquationBlock) for b in exercise.statement.blocks)



EXAM_WITH_LINKS = [
    [R("PROVA DE HISTÓRIA", bold=True)],
    ["Fonte: ", Link("www.exemplo.com.br")],
    "",
    ["1. Leia o trecho (disponível em: ", Link("www.exemplo.com/texto"), ") e responda."],
    "a) Sim",
    ["b) Veja ", Link("este link", italic=True)],
    "",
    ["2. ", Link("Explique", bold=True), " o processo."],
]


@pytest.fixture
def exam_with_links_path(tmp_path) -> Path:
    return build_docx(tmp_path / "prova_links.docx", EXAM_WITH_LINKS)


def test_hyperlink_text_is_kept_in_the_statement(exam_with_links_path):

    statement = run_docx(exam_with_links_path).exercises[0].statement

    assert _joined(statement.blocks) == "Leia o trecho (disponível em: www.exemplo.com/texto) e responda."
    assert statement.blocks == [
        TextBlock("Leia o trecho (disponível em: "),
        TextBlock("www.exemplo.com/texto"),
        TextBlock(") e responda."),
    ]


def test_hyperlink_formatting_reaches_the_blocks(exam_with_links_path):
    first, second = run_docx(exam_with_links_path).exercises

    assert first.alternatives[1].blocks == [
        TextBlock("Veja "),
        TextBlock("este link", is_italic=True),
    ]
    assert second.statement.blocks == [
        TextBlock("Explique", is_bold=True),
        TextBlock(" o processo."),
    ]


def test_hyperlink_text_is_kept_in_the_preamble(exam_with_links_path):
    preamble = run_docx(exam_with_links_path).preamble

    assert preamble.blocks == [
        TextBlock("PROVA DE HISTÓRIA", is_bold=True),
        TextBlock("\n"),
        TextBlock("Fonte: "),
        TextBlock("www.exemplo.com.br"),
    ]


def test_documents_with_hyperlinks_are_still_recognized_and_unflagged(exam_with_links_path):
    document = run_docx(exam_with_links_path)

    assert [e.identifier for e in document.exercises] == ["1", "2"]
    assert all(e.confidence == Confidence.HIGH for e in document.exercises)
    assert all(e.issues == [] for e in document.exercises)


def test_preamble_plus_exercises_are_100_percent_of_a_document_with_hyperlinks(exam_with_links_path):

    document = run_docx(exam_with_links_path)
    original = spec_text(EXAM_WITH_LINKS)

    first_start = document.exercises[0].position.start_offset
    reconstructed = original[:first_start].strip()
    assert reconstructed == _joined(document.preamble.blocks)
    assert "".join(e.raw_text for e in document.exercises) == original[first_start:]

    for link_text in ("www.exemplo.com.br", "www.exemplo.com/texto", "este link", "Explique"):
        covered = _joined(document.preamble.blocks) + "".join(e.raw_text for e in document.exercises)
        assert link_text in covered

    for exercise in document.exercises:
        position = exercise.position
        assert original[position.start_offset:position.end_offset] == exercise.raw_text


def test_hyperlink_text_is_in_raw_text_and_in_the_json(exam_with_links_path):
    payload = json.loads(to_json(run_docx(exam_with_links_path)))
    first = payload["exercises"][0]

    assert "www.exemplo.com/texto" in first["raw_text"]
    assert [b["text"] for b in first["statement"]["blocks"]] == [
        "Leia o trecho (disponível em: ",
        "www.exemplo.com/texto",
        ") e responda.",
    ]
    assert payload["preamble"]["blocks"][-1]["text"] == "www.exemplo.com.br"


def test_line_numbers_do_not_shift_because_of_hyperlinks(exam_with_links_path):
    first, second = run_docx(exam_with_links_path).exercises

    assert first.position.start_line == 4
    assert first.alternatives[1].position.start_line == 6
    assert second.position.start_line == 8


def test_committed_hyperlink_fixture_loses_nothing():

    document = run_docx(DOCX_FIXTURES / "test_hyperlinks.docx")

    assert document.exercises == []
    assert _joined(document.preamble.blocks) == (
        "Disponível em: www.exemplo.com.br. Acesso em: 10 jan. 2025.\n"
        "Leia o texto em negrito e responda.\n"
        "primeiro e segundo\n"
        "somente link\n"
        f"Calcule {INLINE_OBJECT_MARK} depois aqui fim."
    )
    equations = [b for b in document.preamble.blocks if isinstance(b, EquationBlock)]
    assert len(equations) == 1
    assert "<m:t>x2</m:t>" in equations[0].xml
