"""Numeração automática do Word ligada ao ESTILO do parágrafo (``styles.xml`` com ``w:numPr``, inclusive por ``w:basedOn``), níveis e reinícios.

DOCX sintéticos construídos por código (``numbering.xml`` e estilos escritos à mão): não há documento real do corpus com numeração só de estilo que
prove o ganho (a checagem do corpus achou 0 DOCX com parágrafos numerados só pelo estilo de um estilo comum), então estes testes são a prova.
"""

from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402

from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

W = nsdecls("w")


def abstract(abstract_id, levels, link_styles=None):
    body = ""
    for i, (fmt, text, start) in enumerate(levels):
        link = f'<w:pStyle w:val="{link_styles[i]}"/>' if link_styles and i < len(link_styles) and link_styles[i] else ""
        body += f'<w:lvl w:ilvl="{i}"><w:start w:val="{start}"/><w:numFmt w:val="{fmt}"/>{link}<w:lvlText w:val="{text}"/></w:lvl>'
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


def style_with_numbering(document, name, num_id=None, level=None, based_on=None):
    style = document.styles.add_style(name, 1)
    if based_on is not None:
        style.base_style = document.styles[based_on]
    if num_id is not None:
        level_xml = f'<w:ilvl w:val="{level}"/>' if level is not None else ""
        style.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}>{level_xml}<w:numId w:val="{num_id}"/></w:numPr>'))
    return style


def texts(path):
    return [t for t in ("".join(r.text for r in p.runs if hasattr(r, "text")) for p in DocxExtractor(path).extract().paragraphs) if t]


def test_a_style_that_inherits_the_numbering_from_its_base_style_numbers_the_paragraph(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1)])], [(1, 0, None)])
    style_with_numbering(document, "Base", num_id=1)
    style_with_numbering(document, "Questao", based_on="Base")
    for text in ("Quanto é 2 + 2?", "Quanto é 3 + 3?"):
        document.add_paragraph(text, style="Questao")
    path = tmp_path / "base.docx"
    document.save(path)

    assert texts(path) == ["1) Quanto é 2 + 2?", "2) Quanto é 3 + 3?"]
    assert [e.identifier for e in run_file(path).exercises] == ["1", "2"]


def test_the_level_of_a_style_gives_the_alternatives_and_the_question_restarts_them(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1), ("lowerLetter", "%2)", 1)])], [(1, 0, None)])
    style_with_numbering(document, "Questao", num_id=1, level=0)
    style_with_numbering(document, "Opcao", num_id=1, level=1)
    document.add_paragraph("Quanto é 2 + 2?", style="Questao")
    for text in ("3", "4"):
        document.add_paragraph(text, style="Opcao")
    document.add_paragraph("Quanto é 3 + 3?", style="Questao")
    for text in ("5", "6"):
        document.add_paragraph(text, style="Opcao")
    path = tmp_path / "niveis.docx"
    document.save(path)

    assert texts(path) == ["1. Quanto é 2 + 2?", "a) 3", "b) 4", "2. Quanto é 3 + 3?", "a) 5", "b) 6"]
    assert [len(e.alternatives) for e in run_file(path).exercises] == [2, 2]


def test_a_direct_numbering_wins_over_the_one_of_the_style(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1)]), abstract(1, [("upperLetter", "%1.", 1)])], [(1, 0, None), (2, 1, None)])
    style_with_numbering(document, "Questao", num_id=1)
    paragraph = document.add_paragraph("Direta", style="Questao")
    paragraph._p.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'))
    document.add_paragraph("Pelo estilo", style="Questao")
    path = tmp_path / "direta.docx"
    document.save(path)

    assert texts(path) == ["A. Direta", "1) Pelo estilo"]


def test_a_second_list_that_restarts_by_override_starts_again_at_the_override(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1)])], [(1, 0, None), (2, 0, 1)])
    style_with_numbering(document, "ListaA", num_id=1)
    style_with_numbering(document, "ListaB", num_id=2)
    for text in ("a1", "a2", "a3"):
        document.add_paragraph(text, style="ListaA")
    for text in ("b1", "b2"):
        document.add_paragraph(text, style="ListaB")
    path = tmp_path / "reinicio.docx"
    document.save(path)

    assert texts(path) == ["1. a1", "2. a2", "3. a3", "1. b1", "2. b2"]


def test_a_numbered_heading_style_does_not_open_an_exercise(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1", 1)])], [(1, 0, None)])
    heading = document.styles["Heading 1"]
    heading.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:numId w:val="1"/></w:numPr>'))
    document.add_paragraph("Conjuntos", style="Heading 1")
    for number, text in ((1, "Quanto é 2 + 2?"), (2, "Quanto é 3 + 3?")):
        document.add_paragraph(f"{number}. {text}")
        document.add_paragraph("a) 1")
        document.add_paragraph("b) 2")
    path = tmp_path / "titulo.docx"
    document.save(path)

    exercises = run_file(path).exercises

    assert [e.identifier for e in exercises] == ["1", "2"]
    assert not any("Conjuntos" in e.raw_text for e in exercises)


def test_a_numbered_heading_with_a_period_label_is_a_section_and_not_an_exercise(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1)])], [(1, 0, None)])
    heading = document.styles["Heading 1"]
    heading.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:numId w:val="1"/></w:numPr>'))
    document.add_paragraph("Conjuntos", style="Heading 1")
    for number, text in ((1, "Quanto é 2 + 2?"), (2, "Quanto é 3 + 3?")):
        document.add_paragraph(f"{number}) {text}")
        document.add_paragraph("a) 1")
        document.add_paragraph("b) 2")
    document.add_paragraph("Funções", style="Heading 1")
    path = tmp_path / "titulo_ponto.docx"
    document.save(path)

    result = run_file(path)

    assert [e.identifier for e in result.exercises] == ["1", "2"]
    assert not any("Conjuntos" in e.raw_text for e in result.exercises)


def test_a_style_that_only_the_list_level_points_to_numbers_its_paragraphs(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1)", 1), ("lowerLetter", "%2)", 1)], link_styles=["Questao", "Opcao"])], [(1, 0, None)])
    style_with_numbering(document, "Questao")
    style_with_numbering(document, "Opcao")
    document.add_paragraph("Quanto é 2 + 2?", style="Questao")
    for text in ("3", "4"):
        document.add_paragraph(text, style="Opcao")
    path = tmp_path / "vinculo.docx"
    document.save(path)

    assert texts(path) == ["1) Quanto é 2 + 2?", "a) 3", "b) 4"]
    assert [len(e.alternatives) for e in run_file(path).exercises] == [2]


def test_a_decimal_heading_label_is_dropped_but_a_lettered_one_is_kept(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1), ("lowerLetter", "%2)", 1)])], [(1, 0, None)])
    heading = document.styles["Heading 2"]
    heading.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr>'))
    document.add_paragraph("Quanto é 2 + 2?", style="Heading 2")
    path = tmp_path / "letra.docx"
    document.save(path)

    assert texts(path) == ["a) Quanto é 2 + 2?"]


def test_a_dotted_heading_label_is_kept_because_chapter_item_numbers_are_read_as_a_chain(tmp_path):
    document = new_document([abstract(0, [("decimal", "%1.", 1), ("decimal", "%1.%2", 1)])], [(1, 0, None)])
    heading = document.styles["Heading 2"]
    heading.element.get_or_add_pPr().append(parse_xml(f'<w:numPr {W}><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr>'))
    document.add_paragraph("Sistemas de numeração", style="Heading 2")
    path = tmp_path / "pontilhado.docx"
    document.save(path)

    assert texts(path) == ["1.1 Sistemas de numeração"]
