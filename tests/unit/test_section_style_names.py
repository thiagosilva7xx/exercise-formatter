"""O estilo de Word do título de seção passou de "Exercise Formatter Section Title" para "Provarq Section Title". O escritor gera só o nome novo; o leitor reconhece os dois (arquivos já gerados e modelos de prova com o nome antigo
continuam sendo relidos com os títulos). Os DOCX de entrada são construídos por código, com o nome do estilo escrito aqui, e não pela constante do programa."""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")
docx = pytest.importorskip("docx")

from test_docx_round_trip import _counts, _round_trip  # noqa: E402
from test_numbered_section_titles import _sections_pdf  # noqa: E402

from exercise_formatter.domain.models import LEGACY_SECTION_TITLE_STYLE, SECTION_TITLE_STYLE, SECTION_TITLE_STYLES  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

OLD_NAME = "Exercise Formatter Section Title"
NEW_NAME = "Provarq Section Title"


def _document_with_title_style(style_name: str | None):
    document = docx.Document()
    document.add_paragraph("Lista de exercícios")
    title = document.add_paragraph("Funções do primeiro grau")
    if style_name is not None:
        style = document.styles.add_style(style_name, docx.enum.style.WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = document.styles["Normal"]
        title.style = style
    document.add_paragraph("1. Calcule o valor da expressão dada abaixo.")
    document.add_paragraph("a) um")
    document.add_paragraph("b) dois")
    return document


def _titles(path):
    return [(" ".join(run.text for run in p.runs if hasattr(run, "text")), p.is_title) for p in DocxExtractor(path).extract().paragraphs if p.is_title]


def test_the_constants_say_new_name_first_and_keep_the_old_one():
    assert SECTION_TITLE_STYLE == NEW_NAME and LEGACY_SECTION_TITLE_STYLE == OLD_NAME and SECTION_TITLE_STYLES == (NEW_NAME, OLD_NAME)


@pytest.mark.parametrize("name", [OLD_NAME, NEW_NAME])
def test_the_reader_takes_a_title_in_either_style_name_as_a_section(tmp_path, name):
    path = tmp_path / "titulo.docx"
    _document_with_title_style(name).save(str(path))

    assert [text for text, _ in _titles(path)] == ["Funções do primeiro grau"]
    result = run_file(str(path))
    assert [s.title for s in result.sections] == ["Funções do primeiro grau"]


def test_without_the_style_the_same_text_is_not_a_title(tmp_path):
    path = tmp_path / "plano.docx"
    _document_with_title_style(None).save(str(path))

    assert _titles(path) == [] and run_file(str(path)).sections == []


@pytest.mark.parametrize("name", [OLD_NAME, NEW_NAME])
def test_a_model_read_without_the_body_tables_still_sees_the_title(tmp_path, name):
    path = tmp_path / "modelo.docx"
    _document_with_title_style(name).save(str(path))

    paragraphs = DocxExtractor(path, top_level_only=True).extract().paragraphs

    assert [p.is_title for p in paragraphs].count(True) == 1


def test_a_new_file_has_the_new_style_and_no_style_with_the_old_name(tmp_path):
    first, again, target = _round_trip(_sections_pdf(tmp_path), tmp_path)

    names = [style.name for style in docx.Document(str(target)).styles]
    assert NEW_NAME in names and OLD_NAME not in names and not any("Exercise Formatter" in n for n in names)
    assert _counts(first) == _counts(again)


def test_a_file_generated_with_the_old_name_is_reread_with_its_titles(tmp_path):

    first, _again, target = _round_trip(_sections_pdf(tmp_path), tmp_path)
    old = docx.Document(str(target))
    for style in old.styles:
        if style.name == NEW_NAME:
            style.element.find(f"{{{style.element.nsmap['w']}}}name").set(f"{{{style.element.nsmap['w']}}}val", OLD_NAME)
    legacy = tmp_path / "antigo.docx"
    old.save(str(legacy))

    assert OLD_NAME in [s.name for s in docx.Document(str(legacy)).styles]
    assert _counts(run_file(str(legacy))) == _counts(first)
