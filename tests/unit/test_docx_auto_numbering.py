"""Numeração automática do Word: o número de uma lista numerada pelo Word não está no texto do parágrafo, e o
leitor o reconstrói (``extraction/docx_numbering.py``) para o parser achar o marcador. DOCX sintéticos mínimos, com o
``numbering.xml`` escrito à mão: nada de arquivo de terceiros."""

from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402

from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.extraction.docx_numbering import format_number  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

W = nsdecls("w")


def abstract(abstract_id, levels):
    body = "".join(
        f'<w:lvl w:ilvl="{i}"><w:start w:val="{start}"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/></w:lvl>'
        for i, (fmt, text, start) in enumerate(levels)
    )
    return parse_xml(f'<w:abstractNum {W} w:abstractNumId="{abstract_id}"><w:multiLevelType w:val="multilevel"/>{body}</w:abstractNum>')


def new_document(abstracts, nums):
    document = docx.Document()
    root = document.part.numbering_part.element
    for child in list(root):
        root.remove(child)
    for item in abstracts:
        root.append(item)
    for num_id, abstract_id, override in nums:
        extra = f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="{override}"/></w:lvlOverride>' if override else ""
        root.append(parse_xml(f'<w:num {W} w:numId="{num_id}"><w:abstractNumId w:val="{abstract_id}"/>{extra}</w:num>'))
    return document


def numbered(document, text, num_id, level=0):
    paragraph = document.add_paragraph(text)
    paragraph._p.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:ilvl w:val="{level}"/><w:numId w:val="{num_id}"/></w:numPr>'))
    return paragraph


def texts(path):
    return ["".join(run.text for run in paragraph.runs if hasattr(run, "text")) for paragraph in DocxExtractor(path).extract().paragraphs]


def test_a_decimal_list_becomes_exercises_with_the_automatic_numbers(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1)])], [(1, 0, None)])
    for text in ("Quanto é 2 + 2?", "Quanto é 3 + 3?", "Quanto é 4 + 4?"):
        numbered(document, text, 1)
    path = tmp_path / "lista.docx"
    document.save(path)

    result = run_file(path)

    assert [e.identifier for e in result.exercises] == ["1", "2", "3"]
    assert texts(path) == ["1) Quanto é 2 + 2?", "2) Quanto é 3 + 3?", "3) Quanto é 4 + 4?"]
    assert all(any("numeração automática" in issue for issue in e.issues) for e in result.exercises)


def test_levels_give_the_alternatives_and_a_new_item_restarts_them(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1), ("lowerLetter", "%2)", 1)])], [(1, 0, None)])
    numbered(document, "Quanto é 2 + 2?", 1)
    for text in ("3", "4", "5"):
        numbered(document, text, 1, 1)
    numbered(document, "Quanto é 3 + 3?", 1)
    for text in ("5", "6"):
        numbered(document, text, 1, 1)
    path = tmp_path / "niveis.docx"
    document.save(path)

    result = run_file(path)

    assert [t for t in texts(path) if t] == ["1. Quanto é 2 + 2?", "a) 3", "b) 4", "c) 5", "2. Quanto é 3 + 3?", "a) 5", "b) 6"]
    assert [e.identifier for e in result.exercises] == ["1", "2"]
    assert [len(e.alternatives) for e in result.exercises] == [3, 2]
    assert [t for t in texts(path) if t][-2:] == ["a) 5", "b) 6"]


def test_start_value_and_start_override_are_respected(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 5)])], [(1, 0, None), (2, 0, 1)])
    numbered(document, "Quinta", 1)
    numbered(document, "Sexta", 1)
    numbered(document, "Recomeça", 2)
    path = tmp_path / "inicio.docx"
    document.save(path)

    assert [t for t in texts(path) if t] == ["5) Quinta", "6) Sexta", "1) Recomeça"]


def test_numbering_from_the_paragraph_style_is_read(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1)])], [(1, 0, None)])
    style = document.styles.add_style("Questao", 1)
    style.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:numId w:val="1"/></w:numPr>'))
    for text in ("um", "dois"):
        document.add_paragraph(text, style="Questao")
    path = tmp_path / "estilo.docx"
    document.save(path)

    assert [t for t in texts(path) if t] == ["1) um", "2) dois"]


def test_bullets_and_numId_zero_get_no_number_and_typed_numbers_are_not_doubled(tmp_path):
    document = new_document([abstract(0, [("bullet", "•", 1)]), abstract(1, [("decimal", "%1)", 1)])], [(1, 0, None), (2, 1, None)])
    numbered(document, "com bolinha", 1)
    numbered(document, "sem lista", 0)
    numbered(document, "1) já digitado", 2)
    path = tmp_path / "sem.docx"
    document.save(path)

    assert [t for t in texts(path) if t] == ["com bolinha", "sem lista", "1) já digitado"]


def test_a_document_without_numbering_is_read_as_before(tmp_path):
    document = docx.Document()
    document.add_paragraph("1) Digitado")
    document.add_paragraph("2) Também")
    path = tmp_path / "plano.docx"
    document.save(path)

    result = run_file(path)

    assert [e.identifier for e in result.exercises] == ["1", "2"]
    assert not any("numeração automática" in issue for e in result.exercises for issue in e.issues)


def test_the_model_reader_does_not_write_numbers_into_the_text(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1)])], [(1, 0, None)])
    numbered(document, "texto", 1)
    path = tmp_path / "modelo.docx"
    document.save(path)

    paragraphs = DocxExtractor(path, top_level_only=True).extract().paragraphs

    assert "".join(run.text for p in paragraphs for run in p.runs if hasattr(run, "text")).strip() == "texto"


@pytest.mark.parametrize(
    ("value", "fmt", "expected"),
    [(3, "decimal", "3"), (3, "decimalZero", "03"), (1, "lowerLetter", "a"), (27, "lowerLetter", "aa"), (2, "upperLetter", "B"), (4, "lowerRoman", "iv"), (14, "upperRoman", "XIV"), (1, "bullet", None), (1, "ideographDigital", None)],
)
def test_number_formats(value, fmt, expected):
    assert format_number(value, fmt) == expected
