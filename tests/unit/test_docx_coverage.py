"""O DOCX de entrada: nada some em silêncio. Tabelas (também aninhadas), controles de conteúdo, revisões rastreadas,
marcas inteligentes, campos, hiperlinks, caixas de texto e as partes que não são lidas (cabeçalho, rodapé, notas) entram
no texto extraído ou ficam registrados. Os documentos são montados por código, com XML sintético."""

import zipfile

import pytest

docx = pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402

from exercise_formatter.domain.document import (  # noqa: E402
    NOTE_DELETED,
    NOTE_TABLE,
    NOTE_TEXTBOX,
    ImageRun,
    RawRun,
)
from exercise_formatter.domain.models import Confidence, DiscardedKind  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

NAMESPACES = (
    f'{nsdecls("w")} xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
)


def _xml(fragment: str):

    return parse_xml(fragment.replace("NS", NAMESPACES, 1))


def _extract(tmp_path, build):
    document = docx.Document()
    build(document)
    path = tmp_path / "entrada.docx"
    document.save(str(path))
    return path, DocxExtractor(path).extract()


def _text(paragraph) -> str:
    return "".join(r.text for r in paragraph.runs if isinstance(r, RawRun))


def _texts(extracted) -> list[str]:
    return [_text(p) for p in extracted.paragraphs]


def _drawing(width: int) -> str:
    return f'<w:drawing><wp:inline><wp:extent cx="{width}" cy="{width}"/></wp:inline></w:drawing>'




def test_the_cells_of_a_table_are_extracted_in_reading_order_between_the_body_paragraphs(tmp_path):
    def build(document):
        document.add_paragraph("antes")
        table = document.add_table(rows=2, cols=2)
        for (row, column), text in {(0, 0): "A1", (0, 1): "B1", (1, 0): "A2", (1, 1): "B2"}.items():
            table.cell(row, column).text = text
        document.add_paragraph("depois")

    _, extracted = _extract(tmp_path, build)
    assert _texts(extracted) == ["antes", "A1", "B1", "A2", "B2", "depois"]
    assert [p.notes for p in extracted.paragraphs] == [(), *[(NOTE_TABLE,)] * 4, ()]


def test_a_nested_table_is_read_inside_its_cell(tmp_path):
    def build(document):
        outer = document.add_table(rows=1, cols=2)
        outer.cell(0, 0).text = "externa1"
        inner = outer.cell(0, 1).add_table(rows=1, cols=2)
        inner.cell(0, 0).text = "interna1"
        inner.cell(0, 1).text = "interna2"
        document.add_paragraph("fim")

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["externa1", "interna1", "interna2", "fim"]
    assert all(NOTE_TABLE in p.notes for p in extracted.paragraphs if _text(p) not in ("", "fim"))


def test_a_block_content_control_is_read(tmp_path):
    def build(document):
        document.add_paragraph("antes")
        document.element.body.insert(
            1, _xml("<w:sdt NS><w:sdtContent><w:p><w:r><w:t>dentro do controle</w:t></w:r></w:p></w:sdtContent></w:sdt>")
        )
        document.add_paragraph("depois")

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["antes", "dentro do controle", "depois"]




@pytest.mark.parametrize(
    "container",
    [
        '<w:ins NS w:id="1" w:author="a"><w:r><w:t>DENTRO</w:t></w:r></w:ins>',
        '<w:moveTo NS w:id="1" w:author="a"><w:r><w:t>DENTRO</w:t></w:r></w:moveTo>',
        '<w:smartTag NS w:uri="u" w:element="e"><w:r><w:t>DENTRO</w:t></w:r></w:smartTag>',
        '<w:fldSimple NS w:instr="PAGE"><w:r><w:t>DENTRO</w:t></w:r></w:fldSimple>',
        "<w:sdt NS><w:sdtContent><w:r><w:t>DENTRO</w:t></w:r></w:sdtContent></w:sdt>",
        "<w:hyperlink NS><w:r><w:t>DENTRO</w:t></w:r></w:hyperlink>",
        '<w:ins NS w:id="1" w:author="a"><w:smartTag w:uri="u" w:element="e"><w:r><w:t>DENTRO</w:t></w:r></w:smartTag></w:ins>',
    ],
    ids=["ins", "moveTo", "smartTag", "fldSimple", "sdt", "hyperlink", "ins_com_smartTag"],
)
def test_text_inside_inline_containers_is_extracted_in_place(tmp_path, container):
    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("ANTES ")
        paragraph._p.append(_xml(container))
        paragraph.add_run(" DEPOIS")

    _, extracted = _extract(tmp_path, build)
    assert _texts(extracted)[0] == "ANTES DENTRO DEPOIS"


@pytest.mark.parametrize("tag", ["del", "moveFrom"])
def test_deleted_text_is_not_extracted_but_the_paragraph_says_so(tmp_path, tag):
    def build(document):
        paragraph = document.add_paragraph("fica")
        paragraph._p.append(
            _xml(f'<w:{tag} NS w:id="1" w:author="a"><w:r><w:delText>SUMIU</w:delText></w:r></w:{tag}>')
        )

    _, extracted = _extract(tmp_path, build)
    assert _texts(extracted)[0] == "fica" and NOTE_DELETED in extracted.paragraphs[0].notes




def _box(text: str) -> str:
    return f"<w:txbxContent><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:txbxContent>"


def _alternate_box(text: str) -> str:

    return (
        "<w:r NS><mc:AlternateContent>"
        f'<mc:Choice Requires="wps"><w:drawing><wps:txbx>{_box(text)}</wps:txbx></w:drawing></mc:Choice>'
        f"<mc:Fallback><w:pict><v:textbox>{_box(text)}</v:textbox></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )


def _vml_box(text: str) -> str:
    return f"<w:r NS><w:pict><v:textbox>{_box(text)}</v:textbox></w:pict></w:r>"


def test_text_box_text_comes_right_after_the_anchor_paragraph_once(tmp_path):
    def build(document):
        paragraph = document.add_paragraph("âncora")
        paragraph._p.append(_xml(_alternate_box("TEXTO DA CAIXA")))
        document.add_paragraph("seguinte")

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["âncora", "TEXTO DA CAIXA", "seguinte"]
    assert NOTE_TEXTBOX in extracted.paragraphs[1].notes and NOTE_TEXTBOX not in extracted.paragraphs[0].notes


def test_a_vml_only_text_box_is_read(tmp_path):
    def build(document):
        document.add_paragraph("âncora")._p.append(_xml(_vml_box("SO VML")))

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["âncora", "SO VML"]


def test_a_text_box_inside_a_table_cell_is_read(tmp_path):
    def build(document):
        paragraph = document.add_table(rows=1, cols=1).cell(0, 0).paragraphs[0]
        paragraph.add_run("célula")
        paragraph._p.append(_xml(_vml_box("CAIXA NA CELULA")))

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["célula", "CAIXA NA CELULA"]


def test_a_fallback_without_a_choice_is_still_read(tmp_path):
    def build(document):
        document.add_paragraph("âncora")._p.append(_xml(
            f"<w:r NS><mc:AlternateContent><mc:Fallback><w:pict><v:textbox>{_box('SO FALLBACK')}</v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r>"
        ))

    _, extracted = _extract(tmp_path, build)
    assert [t for t in _texts(extracted) if t] == ["âncora", "SO FALLBACK"]


def test_drawings_in_one_run_keep_their_order_without_duplicating_or_losing_any(tmp_path):

    def build(document):
        document.add_paragraph()._p.append(_xml(
            "<w:r NS><w:t>a</w:t>"
            f'<mc:AlternateContent><mc:Choice Requires="wps">{_drawing(111)}</mc:Choice>'
            "<mc:Fallback><w:pict/></mc:Fallback></mc:AlternateContent>"
            f"<w:t>b</w:t>{_drawing(222)}<w:t>c</w:t></w:r>"
        ))

    _, extracted = _extract(tmp_path, build)
    items = [("img", r.width_emu) if isinstance(r, ImageRun) else ("txt", r.text) for r in extracted.paragraphs[0].runs]
    assert items == [("txt", "a"), ("img", 111), ("txt", "b"), ("img", 222), ("txt", "c")]


def test_an_image_inside_a_text_box_belongs_to_the_box_paragraph_not_the_anchor(tmp_path):
    def build(document):
        document.add_paragraph("âncora")._p.append(_xml(
            f"<w:r NS><w:drawing><wps:txbx><w:txbxContent><w:p><w:r>{_drawing(333)}</w:r></w:p></w:txbxContent></wps:txbx></w:drawing></w:r>"
        ))

    _, extracted = _extract(tmp_path, build)
    assert [r.width_emu for r in extracted.paragraphs[1].runs if isinstance(r, ImageRun)] == [333]
    assert len([r for r in extracted.paragraphs[0].runs if isinstance(r, ImageRun)]) == 1




def _add_part(source, destination, name, content_type, relationship, xml: bytes):
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"</Types>", f'<Override PartName="/{name}" ContentType="{content_type}"/></Types>'.encode())
            if item.filename == "word/_rels/document.xml.rels":
                kind = f"http://schemas.openxmlformats.org/officeDocument/2006/relationships/{relationship}"
                data = data.replace(
                    b"</Relationships>",
                    f'<Relationship Id="rIdX1" Type="{kind}" Target="{name[5:]}"/></Relationships>'.encode(),
                )
            zout.writestr(item, data)
        zout.writestr(name, xml)


def _part_xml(root: str, text: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f"<w:{root} {nsdecls('w')}><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:{root}>"
    ).encode()


_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml."


@pytest.mark.parametrize(
    "name, root, content_type, relationship",
    [
        ("word/footnotes.xml", "footnotes", _TYPE + "footnotes+xml", "footnotes"),
        ("word/endnotes.xml", "endnotes", _TYPE + "endnotes+xml", "endnotes"),
        ("word/header7.xml", "hdr", _TYPE + "header+xml", "header"),
        ("word/footer7.xml", "ftr", _TYPE + "footer+xml", "footer"),
    ],
)
def test_the_parts_that_are_not_read_are_recorded_as_discarded(tmp_path, name, root, content_type, relationship):
    base, _ = _extract(tmp_path, lambda d: d.add_paragraph("corpo"))
    path = tmp_path / "com_parte.docx"
    _add_part(base, path, name, content_type, relationship, _part_xml(root, "TEXTO DA PARTE"))

    extracted = DocxExtractor(path).extract()

    assert _texts(extracted) == ["corpo"]
    assert [(d.kind, d.normalized) for d in extracted.discarded] == [(DiscardedKind.DOCX_PART, name)]
    assert "TEXTO DA PARTE" in extracted.discarded[0].example


def test_empty_notes_and_headers_are_not_reported(tmp_path):
    base, _ = _extract(tmp_path, lambda d: d.add_paragraph("corpo"))
    path = tmp_path / "vazias.docx"
    separator = (
        f'<?xml version="1.0"?><w:footnotes {nsdecls("w")}><w:footnote w:type="separator" w:id="-1">'
        "<w:p><w:r><w:separator/></w:r></w:p></w:footnote></w:footnotes>"
    ).encode()
    _add_part(base, path, "word/footnotes.xml", _TYPE + "footnotes+xml", "footnotes", separator)
    assert DocxExtractor(path).extract().discarded == []




def _exam(tmp_path, build):
    document = docx.Document()
    build(document)
    path = tmp_path / "prova.docx"
    document.save(str(path))
    return run_file(path)


def test_an_exercise_with_text_from_a_table_is_flagged_and_loses_confidence(tmp_path):
    def build(document):
        document.add_paragraph("1. Quanto vale 1 + 1?")
        row = document.add_table(rows=1, cols=2).rows[0]
        row.cells[0].text = "a) um"
        row.cells[1].text = "b) dois"
        document.add_paragraph("2. Quanto vale 2 + 2?")
        document.add_paragraph("a) quatro")
        document.add_paragraph("b) cinco")

    first, second = _exam(tmp_path, build).exercises
    assert "texto de tabela linearizado: confira a ordem" in first.issues and first.confidence == Confidence.MEDIUM
    assert not any("tabela" in i for i in second.issues) and [a.label for a in first.alternatives] == ["A", "B"]


def test_an_exercise_with_a_text_box_and_one_with_deleted_text_are_flagged(tmp_path):
    def build(document):
        document.add_paragraph("1. Observe o quadro e responda.")._p.append(_xml(_alternate_box("QUADRO")))
        document.add_paragraph("a) sim")
        document.add_paragraph("b) não")
        document.add_paragraph("2. Quanto vale 2 + 2?")._p.append(
            _xml('<w:del NS w:id="1" w:author="a"><w:r><w:delText>velho</w:delText></w:r></w:del>')
        )
        document.add_paragraph("a) quatro")
        document.add_paragraph("b) cinco")

    first, second = _exam(tmp_path, build).exercises
    assert any(i.startswith("texto de caixa de texto") for i in first.issues)
    assert "texto excluído por alteração rastreada ignorado" in second.issues
