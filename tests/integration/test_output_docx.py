"""Ida e volta: extrair um DOCX, gerar um DOCX novo e reextrair."""

import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from lxml import etree  # noqa: E402

from exercise_formatter.domain.models import (  # noqa: E402
    EquationBlock,
    ExerciseDocument,
    ImageBlock,
    TextBlock,
)
from exercise_formatter.output.docx_writer import ExamLayout, write_docx  # noqa: E402
from exercise_formatter.parsing.docx_parser import document_text  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
SOURCE = FIXTURES / "docx" / "test_mixed_styles.docx"


@pytest.fixture(scope="module")
def source() -> ExerciseDocument:
    return run_docx(SOURCE)


@pytest.fixture(scope="module")
def regenerated(source, tmp_path_factory) -> ExerciseDocument:

    path = tmp_path_factory.mktemp("saida") / "gerado.docx"
    write_docx(source, path)
    return run_docx(path)


def _shape(blocks, document: ExerciseDocument) -> list:

    shape = []
    for block in blocks:
        if isinstance(block, TextBlock):
            shape.append(
                ("text", block.text, block.is_bold, block.is_italic, block.is_strikethrough)
            )
        elif isinstance(block, EquationBlock):
            canonical = etree.tostring(
                etree.fromstring(block.xml), method="c14n", exclusive=True
            )
            shape.append(("equation", canonical, block.is_display))
        elif isinstance(block, ImageBlock):
            shape.append(
                (
                    "image",
                    document.images[block.image].data,
                    document.images[block.image].content_type,
                    block.width_emu,
                    block.height_emu,
                )
            )
        else:  # pragma: no cover - um bloco novo sem tratamento aqui
            raise AssertionError(f"bloco não comparável: {type(block).__name__}")
    return shape


def _content(document: ExerciseDocument) -> list:

    content = [_shape(document.preamble.blocks, document)]
    for exercise in document.exercises:
        content.append(_shape(exercise.statement.blocks, document))
        content.extend(_shape(a.blocks, document) for a in exercise.alternatives)
    return content




def test_the_generator_reproduces_the_committed_source_fixture(tmp_path):

    sys.path.insert(0, str(FIXTURES))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_mixed_styles_document().save(regenerated)

    assert (
        DocxExtractor(regenerated).extract().paragraphs
        == DocxExtractor(SOURCE).extract().paragraphs
    )


def test_the_source_fixture_has_the_documented_text():

    assert document_text(DocxExtractor(SOURCE).extract()) == (
        "LISTA DE REVISÃO\n"
        "Aluno(a): ____________\nTurma: ____\n"
        "Responda às questões a seguir.\n"
        "\n"
        "3. Qual é a capital do Brasil?\n"
        "A) Brasília\n"
        "B) Rio de Janeiro\n"
        "\n"
        "7. Calcule ￼ para x = 3.\n"
        "(a) ￼\n"
        "(b) 9\n"
        "(c) 12\n"
        "\n"
        "12. Observe a figura ￼\n"
        "e responda:\n"
        "a) ￼ do total\n"
        "b) Nenhuma das anteriores"
    )




def test_every_block_comes_back_identical(source, regenerated):

    assert _content(regenerated) == _content(source)


def test_the_statements_come_back_with_the_same_text(source, regenerated):
    def texts(document):
        return [
            "".join(b.text for b in e.statement.blocks if isinstance(b, TextBlock))
            for e in document.exercises
        ]

    assert texts(regenerated) == texts(source)


def test_the_alternatives_come_back_in_the_same_number(source, regenerated):
    assert [len(e.alternatives) for e in regenerated.exercises] == [
        len(e.alternatives) for e in source.exercises
    ]
    assert [len(e.alternatives) for e in regenerated.exercises] == [2, 3, 2]


def test_the_equations_come_back(source, regenerated):
    def equations(document):
        blocks = []
        for exercise in document.exercises:
            blocks.append(exercise.statement.blocks)
            blocks.extend(a.blocks for a in exercise.alternatives)
        return [b for group in blocks for b in group if isinstance(b, EquationBlock)]

    assert len(equations(regenerated)) == len(equations(source)) == 2


def test_the_images_come_back(source, regenerated):
    def images(document):
        blocks = []
        for exercise in document.exercises:
            blocks.append(exercise.statement.blocks)
            blocks.extend(a.blocks for a in exercise.alternatives)
        return [b for group in blocks for b in group if isinstance(b, ImageBlock)]

    assert len(images(regenerated)) == len(images(source)) == 2


def test_the_image_bytes_are_identical(source, regenerated):
    assert sorted(i.data for i in regenerated.images.values()) == sorted(
        i.data for i in source.images.values()
    )


def test_the_repeated_image_is_still_a_single_file(source, regenerated, tmp_path):

    path = tmp_path / "gerado.docx"
    write_docx(source, path)

    with zipfile.ZipFile(path) as package:
        media = [n for n in package.namelist() if n.startswith("word/media/")]

    assert len(media) == 1
    assert len(regenerated.images) == 1


def test_the_preamble_comes_back(source, regenerated):
    assert _shape(regenerated.preamble.blocks, regenerated) == _shape(
        source.preamble.blocks, source
    )


def test_the_manual_line_break_stays_a_manual_line_break(source, regenerated, tmp_path):

    origem = [b.text for b in source.preamble.blocks if isinstance(b, TextBlock)]
    assert "Aluno(a): ____________\nTurma: ____" in origem

    assert [b.text for b in regenerated.preamble.blocks if isinstance(b, TextBlock)] == origem

    path = tmp_path / "gerado.docx"
    write_docx(source, path)
    paragraphs = DocxExtractor(path).extract().paragraphs
    assert sum(1 for p in paragraphs for r in p.runs if "\n" in getattr(r, "text", "")) == 1


def test_the_two_paragraph_statement_stays_two_paragraphs(regenerated):

    blocks = regenerated.exercises[2].statement.blocks

    assert any(isinstance(b, TextBlock) and b.text == "\n" for b in blocks)




def test_the_identifiers_come_back_renumbered(source, regenerated):
    assert [e.identifier for e in source.exercises] == ["3", "7", "12"]
    assert [e.identifier for e in regenerated.exercises] == ["1", "2", "3"]


def test_the_alternative_markers_come_back_in_a_single_style(source, tmp_path):

    path = tmp_path / "gerado.docx"
    write_docx(source, path)

    original = document_text(DocxExtractor(SOURCE).extract())
    generated = document_text(DocxExtractor(path).extract())

    assert "A) Brasília" in original and "(a) " in original
    assert "a) Brasília" in generated
    assert "A) " not in generated and "(a) " not in generated
    assert "(b) 9" in original and "b) 9" in generated


def test_the_out_of_sequence_numbering_is_no_longer_flagged(source, regenerated):

    assert any("fora de sequência" in i for e in source.exercises for i in e.issues)

    assert not any(
        "fora de sequência" in issue
        for exercise in regenerated.exercises
        for issue in exercise.issues
    )
    assert any("figura" in i for e in regenerated.exercises for i in e.issues)




@pytest.mark.parametrize("columns", [1, 2])
def test_the_layout_does_not_change_the_content(source, tmp_path, columns):
    path = tmp_path / f"colunas_{columns}.docx"

    write_docx(source, path, ExamLayout(columns=columns))

    assert _content(run_docx(path)) == _content(source)




def test_a_document_extracted_from_a_txt_also_generates_a_word(tmp_path):

    from exercise_formatter.pipeline.pipeline import run

    origem = run(FIXTURES / "txt" / "alternativa_duplicada.txt")
    path = tmp_path / "de_txt.docx"

    write_docx(origem, path)

    gerado = run_docx(path)
    assert [e.identifier for e in gerado.exercises] == ["1", "2"]
    assert [len(e.alternatives) for e in gerado.exercises] == [
        len(e.alternatives) for e in origem.exercises
    ]
    assert gerado.images == {}


def test_generating_twice_gives_the_same_document(source, tmp_path):

    primeiro = tmp_path / "um.docx"
    segundo = tmp_path / "dois.docx"

    write_docx(source, primeiro)
    write_docx(run_docx(primeiro), segundo)

    assert document_text(DocxExtractor(segundo).extract()) == document_text(
        DocxExtractor(primeiro).extract()
    )
