"""Modelos de prova (.docx) gerados por código, para os testes do modelo por documento."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt

LOGO = "logo.png"


def fake_png(path: Path, size: int = 8) -> Path:

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + b"\x80" * size for _ in range(size))
    data = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(data)
    return path


def _add_style(document, name: str, bold: bool = False, size: int = 12, font: str = "Arial") -> None:
    style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = document.styles["Normal"]
    style.font.name = font
    style.font.size = Pt(size)
    style.font.bold = bold
    style.paragraph_format.space_after = Pt(6)


def _page_border(document) -> None:
    sides = "".join(
        f'<w:{side} w:val="single" w:sz="12" w:space="24" w:color="000000"/>'
        for side in ("top", "left", "bottom", "right")
    )
    for section in document.sections:
        borders = parse_xml(f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">{sides}</w:pgBorders>')
        section._sectPr.find(qn("w:pgMar")).addnext(borders)


def _field_run(paragraph, instruction: str) -> None:
    paragraph._p.append(
        parse_xml(
            f'<w:fldSimple {nsdecls("w")} w:instr=" {instruction} "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
        )
    )


def _example_questions(document, count: int = 3, plain: bool = False) -> None:

    for number in range(1, count + 1):
        paragraph = document.add_paragraph()
        marker = paragraph.add_run(f"{number}. ")
        text = paragraph.add_run(f"Quanto vale {number} + {number}?")
        for alternative in ("a) um", "b) dois"):
            line = document.add_paragraph()
            line.add_run(alternative)
            if not plain:
                line.paragraph_format.left_indent = Cm(1)
                line.runs[0].font.size = Pt(11)
                line.runs[0].font.name = "Arial"
        if not plain:
            marker.bold = True
            for run in (marker, text):
                run.font.name, run.font.size = "Arial", Pt(12)
            paragraph.paragraph_format.space_after = Pt(4)


def build_model_a(path: Path, tokens: bool = True) -> Path:

    document = docx.Document()
    for section in document.sections:
        section.left_margin = section.right_margin = Cm(2.5)
        section.top_margin = section.bottom_margin = Cm(2.0)
        section.different_first_page_header_footer = True
    _add_style(document, "Questão", bold=False)
    _add_style(document, "Alternativa", size=11)
    _page_border(document)
    section = document.sections[0]

    header = section.header
    header.paragraphs[0].text = (
        "Colégio Modelo — Prova de {disciplina} — Prof. {docente}" if tokens else "Colégio Modelo — Prova"
    )
    table = header.add_table(1, 2, Cm(16))
    table.cell(0, 0).text = "Estudante: ______"
    logo = fake_png(path.parent / LOGO)
    table.cell(0, 1).paragraphs[0].add_run().add_picture(str(logo), width=Cm(1))
    section.first_page_header.paragraphs[0].text = "PRIMEIRA PÁGINA — Turma {turma}" if tokens else "PRIMEIRA PÁGINA"

    footer = section.footer.paragraphs[0]
    footer.add_run("Página ")
    _field_run(footer, "PAGE")
    footer.add_run(" de ")
    _field_run(footer, "NUMPAGES")
    section.first_page_footer.paragraphs[0].text = (
        "Rodapé da primeira página — {cidade}, {data}" if tokens else "Rodapé da primeira página"
    )

    document.add_paragraph("PROVA BIMESTRAL")
    document.add_paragraph("Série: {serie}    Estudante: ______")
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Boa prova!")
    document.save(str(path))
    return path


def build_model_b(path: Path) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA DE MATEMÁTICA")
    document.add_paragraph("Responda com atenção.")
    document.add_paragraph("")
    _example_questions(document)
    document.add_paragraph("")
    document.add_paragraph("Boa prova!")
    document.save(str(path))
    return path


def build_model_c(path: Path) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA")
    table = document.add_table(1, 1)
    cell = table.cell(0, 0)
    cell.paragraphs[0].text = "1. Quanto vale 1 + 1?"
    cell.add_paragraph("a) um")
    cell.add_paragraph("b) dois")
    document.add_paragraph("Fim.")
    document.save(str(path))
    return path


def build_model_d(path: Path) -> Path:
    document = docx.Document()
    section = document.sections[0]
    header = section.header.paragraphs[0]
    header.add_run("Prof. {doc").bold = True
    header.add_run("ente} - ")
    header.add_run("Turma: {tur")
    header.add_run("ma}")
    footer = section.footer.paragraphs[0]
    for piece in ("Série: {", "serie", "} / {", "cidade", "}"):
        footer.add_run(piece)
    paragraph = document.add_paragraph()
    paragraph.add_run("Estudante: {estu").italic = True
    paragraph.add_run("dante}")
    document.add_paragraph("Data: {data}   Disciplina: {disciplina}   Outro: {foo}")
    document.add_paragraph("{{QUESTOES}}")
    document.save(str(path))
    return path


def build_model_e(path: Path) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph("{{QUESTÕES}}")
    document.add_paragraph("")
    _example_questions(document, count=2)
    document.save(str(path))
    return path


def build_model_f(path: Path) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA")
    for number in (1, 2):
        document.add_paragraph(f"{number}. Quanto vale {number}?")
        document.add_paragraph("a) um")
        document.add_paragraph("b) dois")
    table = document.add_table(1, 1)
    table.cell(0, 0).text = "PARTE II"
    for number in (3, 4):
        document.add_paragraph(f"{number}. Quanto vale {number}?")
        document.add_paragraph("a) um")
        document.add_paragraph("b) dois")
    document.save(str(path))
    return path


TEXT_BOX = (
    f'<w:r {nsdecls("w")} xmlns:v="urn:schemas-microsoft-com:vml"><w:pict>'
    '<v:shape id="caixa1" style="width:300pt;height:150pt"><v:textbox><w:txbxContent>'
    "<w:p><w:r><w:t>1. Quanto vale 1 + 1?</w:t></w:r></w:p>"
    "<w:p><w:r><w:t>a) um</w:t></w:r></w:p><w:p><w:r><w:t>b) dois</w:t></w:r></w:p>"
    "</w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
)


def build_model_g(path: Path) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph()._p.append(parse_xml(TEXT_BOX))
    document.save(str(path))
    return path


def build_model_empty(path: Path) -> Path:

    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "Prof. {docente}"
    document.save(str(path))
    return path


def build_model_no_questions(path: Path) -> Path:

    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph("Instruções gerais.")
    document.save(str(path))
    return path
