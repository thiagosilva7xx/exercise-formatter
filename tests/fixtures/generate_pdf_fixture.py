"""Gera os fixtures PDF usados por ``tests/unit/test_pdf_extractor.py``."""

import argparse
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pymupdf

DESTINATION_DIR = Path(__file__).parent / "pdf"
BASIC_DESTINATION = DESTINATION_DIR / "test_basic.pdf"
TWO_COLUMNS_DESTINATION = DESTINATION_DIR / "test_two_columns.pdf"
SCANNED_DESTINATION = DESTINATION_DIR / "test_scanned.pdf"
ENCRYPTED_DESTINATION = DESTINATION_DIR / "test_encrypted.pdf"
IMAGE_AND_MATH_DESTINATION = DESTINATION_DIR / "test_image_and_math.pdf"
MASKED_IMAGE_DESTINATION = DESTINATION_DIR / "test_masked_image.pdf"
REPEATED_ELEMENTS_DESTINATION = DESTINATION_DIR / "test_repeated_elements.pdf"
ANSWER_KEY_DESTINATION = DESTINATION_DIR / "test_answer_key.pdf"
JPEG_FORMATS_DESTINATION = DESTINATION_DIR / "test_jpeg_formats.pdf"
CONTROL_CHARACTERS_DESTINATION = DESTINATION_DIR / "test_control_characters.pdf"
FORMULA_REGIONS_DESTINATION = DESTINATION_DIR / "test_formula_regions.pdf"
VECTOR_FIGURES_DESTINATION = DESTINATION_DIR / "test_vector_figures.pdf"
SOLUTIONS_DESTINATION = DESTINATION_DIR / "test_solutions.pdf"
UNDEFINED_LISTS_DESTINATION = DESTINATION_DIR / "test_undefined_lists.pdf"
MATH_SYMBOLS_DESTINATION = DESTINATION_DIR / "test_math_symbols.pdf"
SECTION_TITLES_DESTINATION = DESTINATION_DIR / "test_section_titles.pdf"
FALSE_MARKERS_DESTINATION = DESTINATION_DIR / "test_false_markers.pdf"
SCRIPTS_DESTINATION = DESTINATION_DIR / "test_scripts.pdf"
INLINE_FALLBACK_DESTINATION = DESTINATION_DIR / "test_inline_fallback.pdf"
FORMULA_FRAMES_DESTINATION = DESTINATION_DIR / "test_formula_frames.pdf"
FONT_CODES_DESTINATION = DESTINATION_DIR / "test_font_codes.pdf"
FONT_CODES_UNKNOWN_DESTINATION = DESTINATION_DIR / "test_font_codes_unknown.pdf"

ENCRYPTED_FIXTURE_PASSWORD = "senha-de-teste"

_FONT_SIZE = 11
_LINE_HEIGHT = 16


def build_basic_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72

    def line(text: str, fontname: str = "Helvetica", x: float = 72) -> None:
        nonlocal y
        page.insert_text((x, y), text, fontname=fontname, fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    def mixed(parts: list[tuple[str, str]], x: float = 72) -> None:
        nonlocal y
        cursor = x
        for text, fontname in parts:
            page.insert_text((cursor, y), text, fontname=fontname, fontsize=_FONT_SIZE)
            cursor += pymupdf.get_text_length(text, fontname=fontname, fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    line("1. Qual e a capital do Brasil")
    line("a) Rio de Janeiro")
    line("b) Brasilia")
    line("c) Sao Paulo")

    y += 2 * _LINE_HEIGHT

    line("2. Qual e o rio que corta a cidade de")
    mixed([("Manaus, no estado do ", "Helvetica"), ("Amazonas", "Helvetica-Bold"), ("?", "Helvetica")])
    mixed([("a) Rio ", "Helvetica"), ("Negro", "Times-Italic")])
    line("b) Rio Solimoes")

    return doc


def build_two_columns_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()

    def at(x: float, y: float, text: str) -> None:
        page.insert_text((x, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)

    at(72, 72, "1. Exercicio da coluna 1, no topo.")
    at(72, 72 + _LINE_HEIGHT, "a) Primeira alternativa")
    at(72, 400, "2. Exercicio da coluna 1, na base.")
    at(72, 400 + _LINE_HEIGHT, "a) Outra alternativa")

    at(320, 72, "3. Exercicio da coluna 2, no topo.")
    at(320, 72 + _LINE_HEIGHT, "a) Terceira alternativa")
    at(320, 400, "4. Exercicio da coluna 2, na base.")
    at(320, 400 + _LINE_HEIGHT, "a) Quarta alternativa")

    return doc


def build_scanned_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
    pixmap.clear_with(128)
    page.insert_image(pymupdf.Rect(72, 72, 300, 300), pixmap=pixmap)
    return doc


def build_encrypted_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "1. Enunciado protegido por senha.", fontname="Helvetica", fontsize=_FONT_SIZE)
    return doc


def save_encrypted(doc: pymupdf.Document, destination: Path) -> None:

    doc.save(
        destination,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw=ENCRYPTED_FIXTURE_PASSWORD,
        owner_pw=ENCRYPTED_FIXTURE_PASSWORD + "-owner",
    )


def build_image_and_math_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72

    def line(text: str, fontname: str = "Helvetica", x: float = 72) -> None:
        nonlocal y
        page.insert_text((x, y), text, fontname=fontname, fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    def mixed(parts: list[tuple[str, str]], x: float = 72) -> None:
        nonlocal y
        cursor = x
        for text, fontname in parts:
            page.insert_text((cursor, y), text, fontname=fontname, fontsize=_FONT_SIZE)
            cursor += pymupdf.get_text_length(text, fontname=fontname, fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    line("1. Observe a figura abaixo:")
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20), False)
    pixmap.clear_with(96)
    page.insert_image(pymupdf.Rect(72, y, 112, y + 20), pixmap=pixmap)
    y += 30
    page.insert_image(pymupdf.Rect(72, y, 112, y + 20), pixmap=pixmap)
    y += 30
    line("a) Primeira alternativa")
    line("b) Segunda alternativa")

    y += 2 * _LINE_HEIGHT

    mixed([("2. A soma dos angulos vale ", "Helvetica"), ("pqr", "Symbol"), (".", "Helvetica")])
    line("a) Primeira alternativa")
    line("b) Segunda alternativa")

    return doc


def build_masked_image_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "1. Observe a figura:", fontname="Helvetica", fontsize=_FONT_SIZE)
    base = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20), False)
    base.clear_with(0)
    mask = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 40, 20), False)
    mask.clear_with(0)
    mask.set_rect(pymupdf.IRect(0, 0, 20, 20), (255,))
    page.insert_image(
        pymupdf.Rect(72, 90, 152, 130), stream=base.tobytes("png"), mask=mask.tobytes("png")
    )
    page.insert_text((72, 150), "a) Primeira alternativa", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.insert_text((72, 166), "b) Segunda alternativa", fontname="Helvetica", fontsize=_FONT_SIZE)
    return doc


def _solid_png(width: int, height: int, value: int) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    pixmap.clear_with(value)
    return pixmap.tobytes("png")


def build_repeated_elements_document() -> pymupdf.Document:
    doc = pymupdf.open()
    decorative = _solid_png(60, 4, 40)
    content = _solid_png(30, 15, 160)
    for number in range(1, 5):
        page = doc.new_page()

        def text(y: float, value: str, x: float = 72) -> None:
            page.insert_text((x, y), value, fontname="Helvetica", fontsize=_FONT_SIZE)

        text(40, "Lista de Fisica - Ondas")
        page.insert_image(pymupdf.Rect(0, 50, 595, 58), stream=decorative)
        text(90, f"Questao {number}")
        text(140, f"Observe a figura da questao {number}")
        page.insert_image(pymupdf.Rect(72, 160, 132, 190), stream=content)
        text(220, "a) primeira alternativa")
        text(236, "b) segunda alternativa sem ponto final")
        text(800, "Prof. Fulano de Tal")
        text(820, str(number), x=290)
        text(820, f"Pagina {number} de 4", x=460)
    return doc


def build_answer_key_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 200

    def line(text: str) -> None:
        nonlocal y
        page.insert_text((72, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    line("Lista de Geografia - 1o bimestre")
    y += _LINE_HEIGHT
    for number, question in enumerate(
        ("Qual e a capital do Brasil?", "Qual e o maior rio do mundo?", "Qual e o maior oceano?"), 1
    ):
        line(f"{number}. {question}")
        line("a) Primeira opcao")
        line("b) Segunda opcao")
        line("c) Terceira opcao")
    y += _LINE_HEIGHT
    line("Gabarito")
    for answer in ("1. B", "2. A", "3. C"):
        line(answer)
    return doc


_SYMBOL_WITHOUT_MAP = (
    "<</Type/Font/Subtype/Type1/BaseFont/SymbolMT/FirstChar 17/LastChar 31/Widths["
    + " ".join(["549"] * 15)
    + "]/Encoding<</Type/Encoding/BaseEncoding/WinAnsiEncoding/Differences[17/g187 30/g16 31/g32]>>>>"
)
_CMEX_WITHOUT_ENCODING = (
    "<</Type/Font/Subtype/Type1/BaseFont/CMEX10/FirstChar 0/LastChar 20/Widths[" + " ".join(["500"] * 21) + "]>>"
)


def build_control_characters_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 200), "1. Considere a lista:", fontname="Helvetica", fontsize=_FONT_SIZE)
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    for name, obj in (("FSym", _SYMBOL_WITHOUT_MAP), ("FCmex", _CMEX_WITHOUT_ENCODING)):
        xref = doc.get_new_xref()
        doc.update_object(xref, obj)
        doc.xref_set_key(resources, f"Font/{name}", f"{xref} 0 R")

    def text(y: float, *parts: tuple[str, bytes]) -> bytes:
        shown = b"".join(f"/{font} {_FONT_SIZE} Tf ".encode() + chunk + b" Tj " for font, chunk in parts)
        return f"BT 72 {page.rect.height - y} Td ".encode() + shown + b"ET\n"

    stream = b"".join((
        text(216, ("FSym", b"<1f>"), ("Helvetica", b"( primeiro item)")),
        text(232, ("FSym", b"<1f>"), ("Helvetica", b"( segundo item)")),
        text(248, ("Helvetica", rb"(a\) A = )"), ("FCmex", b"<12>"), ("Helvetica", b"(2 + 3)"), ("FCmex", b"<13>")),
        text(264, ("Helvetica", rb"(b\) B = 4)")),
        text(296, ("Helvetica", b"(2. Exercicio sem simbolo:)")),
        text(312, ("Helvetica", rb"(a\) sim)")),
        text(328, ("Helvetica", rb"(b\) nao)")),
    ))
    contents = doc.get_new_xref()
    doc.update_object(contents, "<<>>")
    doc.update_stream(contents, stream)
    existing = doc.xref_get_key(page.xref, "Contents")[1].strip("[]")
    doc.xref_set_key(page.xref, "Contents", f"[{existing} {contents} 0 R]")
    return doc


_TEX_FONT = "<</Type/Font/Subtype/Type1/BaseFont/{name}/Encoding/WinAnsiEncoding>>"


def _content_page(doc: pymupdf.Document, fonts: dict[str, str]):

    page = doc.new_page()
    page.insert_text((72, 60), " ", fontname="Helvetica", fontsize=_FONT_SIZE)
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    for name, base in fonts.items():
        xref = doc.get_new_xref()
        doc.update_object(xref, _TEX_FONT.format(name=base))
        doc.xref_set_key(resources, f"Font/{name}", f"{xref} 0 R")

    def text(x: float, y: float, *parts: tuple[str, str], size: float = _FONT_SIZE) -> bytes:
        shown = b"".join(
            f"/{font} {size} Tf ".encode() + b"(" + chunk.replace(")", "\\)").replace("(", "\\(").encode("latin-1")
            + b") Tj "
            for font, chunk in parts
        )
        return f"BT {x} {page.rect.height - y} Td ".encode() + shown + b"ET\n"

    return page, text


def _append_content(doc: pymupdf.Document, page, stream: bytes) -> None:
    contents = doc.get_new_xref()
    doc.update_object(contents, "<<>>")
    doc.update_stream(contents, stream)
    existing = doc.xref_get_key(page.xref, "Contents")[1].strip("[]")
    doc.xref_set_key(page.xref, "Contents", f"[{existing} {contents} 0 R]")


def build_formula_regions_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page, text = _content_page(doc, {"FI": "CMMI10", "FR": "CMR10"})
    H = "Helvetica"
    stream = b"".join((
        text(72, 200, (H, "1. Calcule o valor de:")),
        text(200, 236, ("FI", "f"), ("FR", "("), ("FI", "n"), ("FR", ") =")),
        text(240, 229, ("FI", "n"), ("FR", " + 1")),
        text(250, 244, ("FR", "2")),
        text(72, 270, (H, "a) sim")),
        text(72, 286, (H, "b) nao")),
        text(72, 330, (H, "2. Se x = "), ("FI", "n"), (H, ", entao a media vale ")),
        text(230, 323, ("FR", "1")),
        text(230, 338, ("FR", "2")),
        text(242, 330, (H, " do total de alunos da turma.")),
        text(72, 356, (H, "a) 1")),
        text(72, 372, (H, "b) 2")),
        text(72, 410, (H, "3. Resolva o sistema:")),
        text(72, 440, (H, "a) "), ("FI", "x"), ("FR", " + "), ("FI", "y"), ("FR", " = 1")),
        text(72, 470, (H, "b) "), ("FI", "x"), ("FR", " = 2"), ("FI", "y"), ("FR", " + 3")),
    ))
    _append_content(doc, page, stream)
    page.draw_rect(pymupdf.Rect(238, 232, 268, 232.6), color=None, fill=(0, 0, 0))
    page.draw_rect(pymupdf.Rect(228, 326, 236, 326.6), color=None, fill=(0, 0, 0))
    return doc


def build_vector_figures_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()

    def line(x: float, y: float, text: str) -> None:
        page.insert_text((x, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)

    page.draw_line((72, 50), (523, 50), color=(0, 0, 0), width=0.4)
    page.draw_rect(pymupdf.Rect(72, 110, 523, 160), color=(0, 0, 0), fill=(0.85, 0.95, 0.85))
    line(90, 140, "Lista de Geometria - Figuras")

    line(72, 200, "1. Observe a figura e responda:")
    page.draw_polyline([(200, 300), (260, 220), (320, 300), (200, 300)], color=(0, 0, 0), width=1)
    page.draw_circle((260, 275), 12, color=(0, 0, 1), width=1)
    line(256, 279, "P")
    line(326, 262, "r1")
    line(252, 316, "(i)")
    line(72, 340, "a) 3")
    line(72, 356, "b) 4")

    line(72, 400, "2. Complete a tabela:")
    for y in (410, 430, 450):
        page.draw_line((200, y), (320, y), color=(0, 0, 0), width=0.6)
    for x in (200, 260, 320):
        page.draw_line((x, 410), (x, 450), color=(0, 0, 0), width=0.6)
    line(225, 424, "x")
    line(285, 424, "1")
    line(225, 444, "y")
    line(285, 444, "2")
    line(72, 476, "a) sim")
    line(72, 492, "b) nao")

    line(72, 530, "3. Leia o texto sublinhado com cuidado.")
    start = 72 + pymupdf.get_text_length("3. Leia o texto ", fontname="Helvetica", fontsize=_FONT_SIZE)
    width = pymupdf.get_text_length("sublinhado", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.draw_line((start, 532), (start + width / 2, 532), color=(0, 0, 0), width=0.5)
    page.draw_line((start + width / 2, 532), (start + width, 532), color=(0, 0, 0), width=0.5)
    line(72, 548, "a) lido")
    line(72, 564, "b) nao lido")

    line(72, 600, "4. Observe a foto:")
    page.insert_image(pymupdf.Rect(200, 610, 280, 650), stream=_solid_png(40, 20, 150))
    page.draw_rect(pymupdf.Rect(198, 608, 282, 652), color=(0, 0, 0), width=1)
    line(72, 676, "a) clara")
    line(72, 692, "b) escura")
    return doc


def _title(page, y: float, text: str) -> None:

    page.insert_text((72, y), text, fontname="Helvetica-Bold", fontsize=14)


_TO_UNICODE_BAR = (
    b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Adobe-Identity-UCS def "
    b"/CMapType 2 def 1 begincodespacerange <00> <FF> endcodespacerange "
    b"1 beginbfchar <36> <0338> endbfchar endcmap CMapName currentdict /CMap defineresource pop end end"
)


def build_math_symbols_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page, text = _content_page(doc, {"FI": "CMMI10", "FR": "CMR10", "FB": "MSBM10", "FA": "MSAM10"})
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    cmap = doc.get_new_xref()
    doc.update_object(cmap, "<<>>")
    doc.update_stream(cmap, _TO_UNICODE_BAR)
    bar_font = doc.get_new_xref()
    doc.update_object(
        bar_font,
        f"<</Type/Font/Subtype/Type1/BaseFont/CMSY10/FirstChar 54/LastChar 54/Widths[0]/ToUnicode {cmap} 0 R>>",
    )
    doc.xref_set_key(resources, "Font/FS", f"{bar_font} 0 R")
    H = "Helvetica"
    stream = b"".join((
        text(72, 200, (H, "1. Sabe-se que "), ("FI", "q"), ("FS", "6"), ("FR", " = 1"), (H, ", e que x pertence a "),
             ("FB", "R"), (H, ".")),
        text(72, 230, (H, "a) sim")),
        text(72, 246, (H, "b) nao")),
        text(72, 290, (H, "2. Vale "), ("FR", "2 + 3"), (H, " e tambem x "), ("FA", "N"), (H, " y.")),
        text(72, 320, (H, "a) 5")),
        text(72, 336, (H, "b) 6")),
    ))
    _append_content(doc, page, stream)
    return doc


def build_section_titles_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()

    def line(y: float, text: str) -> None:
        page.insert_text((72, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)

    _title(page, 150, "Lista de Exercicios")
    line(180, "Resolva com atencao as questoes abaixo.")
    line(230, "1. Quanto e 2 + 2?")
    line(246, "a) 3")
    line(262, "b) 4")
    line(310, "2. Discuta a afirmacao dada em aula.")
    page.insert_text((72, 350), "Explique com suas palavras", fontname="Helvetica-Bold", fontsize=_FONT_SIZE)
    line(390, "e justifique cada passo.")

    page = doc.new_page()
    _title(page, 150, "Gabarito")
    page.insert_text((72, 180), "Confira antes de usar.", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.insert_text((72, 230), "1. Resposta: letra b.", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.insert_text((72, 270), "2. Resposta: ver o texto.", fontname="Helvetica", fontsize=_FONT_SIZE)
    _title(page, 340, "Apendice")
    page.insert_text((72, 370), "Texto final do apendice.", fontname="Helvetica", fontsize=_FONT_SIZE)
    return doc


_SCRIPT_SIZE = 7.5


_UNMAPPED_MATH_ITALIC = (
    "<</Type/Font/Subtype/Type1/BaseFont/CMMI10/FirstChar 0/LastChar 2/Widths[500 500 500]>>"
)


def build_inline_fallback_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page, text = _content_page(doc, {"FI": "CMMI10", "FR": "CMR10", "FX": "CMEX10"})
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    unmapped = doc.get_new_xref()
    doc.update_object(unmapped, _UNMAPPED_MATH_ITALIC)
    doc.xref_set_key(resources, "Font/FN", f"{unmapped} 0 R")
    H = "Helvetica"
    stream = b"".join((
        text(72, 100, (H, "1. Se "), ("FI", "x"), ("FR", " + "), ("FI", "y"), ("FR", " = "), ("FI", "z"),
             ("FR", " + 2"), ("FI", "w"), ("FR", " - 3"), (H, " entao a conta fecha.")),
        text(72, 160, (H, "2. A media vale ")),
        text(172, 153, ("FR", "1")),
        text(172, 168, ("FR", "2")),
        text(184, 160, (H, " do total.")),
        text(72, 220, (H, "3. A soma "), ("FX", "X"), ("FI", "i"), ("FR", " = 1"), ("FI", " a"), ("FR", " + "),
             ("FI", "b"), ("FR", " + 4"), (H, " segue.")),
        text(72, 280, (H, "4. O valor "), ("FI", "x"), ("FR", " + "), ("FN", ""), ("FR", " = "), ("FI", "z"),
             ("FR", " + 2"), ("FI", "w"), (H, " resta.")),
    ))
    _append_content(doc, page, stream)
    return doc


def build_formula_frames_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page, text = _content_page(doc, {"FI": "CMMI10", "FR": "CMR10"})
    H = "Helvetica"
    math = (("FI", "x"), ("FR", " + "), ("FI", "y"), ("FR", " = "), ("FI", "z"), ("FR", " + 2"), ("FI", "w"))
    stream = b"".join((
        text(72, 100, (H, "1. Se vale ")),
        text(128, 100, *math),
        text(196, 100, (H, " entao fecha.")),
        text(72, 180, (H, "2. Calcule:")),
        text(200, 210, *math),
        text(72, 290, (H, "3. Responda:")),
        text(150, 320, (H, "Resposta final:")),
        text(200, 345, *math),
        text(72, 420, (H, "4. Observe:")),
        text(200, 450, *math),
    ))
    _append_content(doc, page, stream)
    frame = dict(color=(0, 0, 0), width=0.4)
    page.draw_rect(pymupdf.Rect(125, 86, 195, 106), **frame)
    page.draw_rect(pymupdf.Rect(194, 198, 262, 216), **frame)
    page.draw_rect(pymupdf.Rect(140, 305, 300, 351), **frame)
    page.draw_rect(pymupdf.Rect(194, 438, 262, 456), color=None, fill=(0.9, 0.9, 0.9))
    return doc


def _type3_text_font(doc: pymupdf.Document, codes: list[int]) -> int:

    procs = {}
    for code in codes:
        xref = doc.get_new_xref()
        doc.update_object(xref, "<<>>")
        doc.update_stream(xref, b"600 0 0 0 500 700 d1 0 0 500 700 re f")
        procs[code] = xref
    char_procs = doc.get_new_xref()
    doc.update_object(char_procs, "<<" + " ".join(f"/a{code} {xref} 0 R" for code, xref in procs.items()) + ">>")
    encoding = doc.get_new_xref()
    doc.update_object(
        encoding, "<</Type/Encoding/Differences[" + " ".join(f"{code} /a{code}" for code in codes) + "]>>"
    )
    first, last = codes[0], codes[-1]
    widths = " ".join("600" if code in procs else "0" for code in range(first, last + 1))
    font = doc.get_new_xref()
    doc.update_object(
        font,
        f"<</Type/Font/Subtype/Type3/Name/F42/FontMatrix[.001 0 0 .001 0 0]/FontBBox[0 0 600 700]"
        f"/CharProcs {char_procs} 0 R/Encoding {encoding} 0 R/FirstChar {first}/LastChar {last}/Widths[{widths}]"
        "/Resources<<>>>>",
    )
    return font


def build_font_codes_document(t1: bool = True) -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 60), " ", fontname="Helvetica", fontsize=_FONT_SIZE)
    ascii_codes = list(range(0x20, 0x7F))
    controls = [0x05, 0x10, 0x11, 0x15, 0x16, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F]
    accents = [0xE3, 0xE7] if t1 else []
    font = _type3_text_font(doc, sorted(controls + ascii_codes + accents))
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    doc.xref_set_key(resources, "Font/F42", f"{font} 0 R")
    a_tilde, c_cedilla = (b"\xe3", b"\xe7") if t1 else (b"a", b"c")
    lines = (
        (100, b"1. Veri\x1cca" + c_cedilla + a_tilde + b"o: \x10aspas\x11 e \x16 fim."),
        (130, b"2. Intervalo 3\x155; o\x1ber, \x1dor, o\x1ece, ba\x1fe."),
        (160, b"3. Acento \x05 solto."),
    )
    stream = b"".join(
        f"BT /F42 11 Tf 72 {page.rect.height - y} Td <".encode() + text.hex().encode() + b"> Tj ET\n"
        for y, text in lines
    )
    contents = doc.get_new_xref()
    doc.update_object(contents, "<<>>")
    doc.update_stream(contents, stream)
    existing = doc.xref_get_key(page.xref, "Contents")[1].strip("[]")
    doc.xref_set_key(page.xref, "Contents", f"[{existing} {contents} 0 R]")
    return doc


def build_scripts_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()

    def piece(x: float, y: float, text: str, size: float = _FONT_SIZE, shift: float = 0.0) -> float:
        page.insert_text((x, y - shift), text, fontname="Helvetica", fontsize=size)
        return x + pymupdf.get_text_length(text, fontname="Helvetica", fontsize=size)

    x = piece(72, 100, "1. Seja a")
    x = piece(x, 100, "n+1", _SCRIPT_SIZE, shift=-2.0)
    x = piece(x, 100, " = 3")
    x = piece(x, 100, "n-1", _SCRIPT_SIZE, shift=4.0)
    x = piece(x, 100, " e H")
    x = piece(x, 100, "2", _SCRIPT_SIZE, shift=-2.0)
    piece(x, 100, "O.")

    x = piece(72, 160, "2. Calcule x =")
    x = piece(x, 160, "3", _SCRIPT_SIZE, shift=4.0)
    x = piece(x, 160, " y ")
    piece(x, 160, "5", _SCRIPT_SIZE, shift=4.0)
    x = piece(72, 190, "a) ")
    piece(x, 190, "1", _SCRIPT_SIZE, shift=4.0)
    piece(72, 220, "b) Fim.")

    x = piece(72, 780, "1", 6.5, shift=4.0)
    piece(x, 780, " Nota de rodape.", 9.0)
    piece(300, 820, "2")
    return doc


def build_false_markers_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()

    def line(x: float, y: float, text: str) -> None:
        page.insert_text((x, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)

    def bar(x0: float, x1: float, y: float) -> None:
        page.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=0.5)

    line(72, 100, "1. Calcule a razao entre os termos.")
    line(72, 130, "A razao vale")
    line(160, 128, "7")
    bar(156, 172, 133)
    line(158, 146, "81.")
    line(72, 200, "2. Simplifique a expressao.")
    line(72, 230, "Resultado:")
    line(140, 228, "1")
    bar(136, 160, 233)
    line(138, 246, "100. Assim, o valor cai.")
    bar(72, 523, 290)
    line(72, 304, "3.")
    line(72, 320, "Resolva sem calculadora.")
    return doc


def build_solutions_document() -> pymupdf.Document:

    doc = pymupdf.open()
    page = doc.new_page()

    def line(y: float, text: str) -> None:
        page.insert_text((72, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)

    _title(page, 150, "Exercicios - Enunciados")
    line(200, "1. Quanto e 2 + 2?")
    line(216, "a) 3")
    line(232, "b) 4")
    line(270, "2. Determine uma solucao da equacao x + 1 = 3.")
    line(286, "a) x = 1")
    line(302, "b) x = 2")
    page.insert_text((72, 340), "Resposta:", fontname="Helvetica-Bold", fontsize=_FONT_SIZE)
    line(380, "3. Escreva a ")
    page.insert_text(
        (72 + pymupdf.get_text_length("3. Escreva a ", fontname="Helvetica", fontsize=_FONT_SIZE), 380),
        "Solucao", fontname="Helvetica-Bold", fontsize=_FONT_SIZE,
    )
    line(396, "a) sim")
    line(412, "b) nao")

    page = doc.new_page()
    _title(page, 150, "Exercicios - Solucoes")
    page.insert_text((72, 200), "1. Resolucao: 2 + 2 = 4, letra b.", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.insert_text((72, 230), "2. Resolucao: x = 2, letra b.", fontname="Helvetica", fontsize=_FONT_SIZE)
    page.insert_text((72, 260), "3. Resolucao: sim.", fontname="Helvetica", fontsize=_FONT_SIZE)
    return doc


def build_undefined_lists_document() -> pymupdf.Document:

    doc = pymupdf.open()
    for page_lines in (
        ("1. Primeiro", "2. Segundo", "3. Terceiro"),
        ("1. Outra lista", "2. Segundo da outra"),
    ):
        page = doc.new_page()
        y = 150
        for text in page_lines:
            page.insert_text((72, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)
            y += 40
    return doc


def _two_halves(colorspace, left: tuple, right: tuple) -> pymupdf.Pixmap:

    pixmap = pymupdf.Pixmap(colorspace, pymupdf.IRect(0, 0, 40, 20), False)
    pixmap.set_rect(pymupdf.IRect(0, 0, 20, 20), left)
    pixmap.set_rect(pymupdf.IRect(20, 0, 40, 20), right)
    return pixmap


def adobe_gray_jpeg(left: int, right: int) -> bytes:

    jfif = _two_halves(pymupdf.csGRAY, (left,), (right,)).tobytes("jpg")
    assert jfif[2:4] == b"\xff\xe0"
    app0_end = 4 + int.from_bytes(jfif[4:6], "big")
    adobe = b"\xff\xee\x00\x0eAdobe\x00\x64\x00\x00\x00\x00\x00"
    return jfif[:2] + adobe + jfif[app0_end:]


def adobe_cmyk_jpeg() -> bytes:

    import io

    from PIL import Image

    image = Image.new("CMYK", (40, 20))
    image.paste((255, 0, 0, 0), (0, 0, 20, 20))
    image.paste((0, 255, 0, 0), (20, 0, 40, 20))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


def build_jpeg_formats_document() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 200

    def line(text: str) -> None:
        nonlocal y
        page.insert_text((72, y), text, fontname="Helvetica", fontsize=_FONT_SIZE)
        y += _LINE_HEIGHT

    def image(data: bytes) -> int:
        nonlocal y
        xref = page.insert_image(pymupdf.Rect(72, y, 152, y + 40), stream=data)
        y += 50
        return xref

    line("1. Observe as figuras:")
    image(adobe_gray_jpeg(40, 220))
    image(adobe_cmyk_jpeg())
    inverted = image(adobe_gray_jpeg(60, 200))
    doc.xref_set_key(inverted, "Decode", "[1 0]")
    image(_two_halves(pymupdf.csGRAY, (30, ), (230, )).tobytes("jpg"))
    line("a) Primeira alternativa")
    line("b) Segunda alternativa")
    return doc


PRODUCER_SOURCES = ("test_exam", "test_mixed_styles")
DOCX_DIR = Path(__file__).parent / "docx"
PROJECT_SOFFICE = Path(__file__).resolve().parents[2] / "build" / "libreoffice" / "program" / "soffice.exe"




def word_available() -> bool:

    try:
        import winreg
    except ImportError:
        return False
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
    except OSError:
        return False
    return True


def word_to_pdf(pairs: list[tuple[Path, Path]]) -> None:

    conversions = "; ".join(
        f"$d = $w.Documents.Open('{source.resolve()}', $false, $true); "
        f"$d.SaveAs2('{destination.resolve()}', 17); $d.Close($false)"
        for source, destination in pairs
    )
    script = (
        "$w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.DisplayAlerts = 0; "
        f"try {{ {conversions} }} finally {{ $w.Quit() }}"
    )
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], check=True, timeout=300)



FREE_FONTS = {
    "Caladea": ("Caladea-Regular", "Caladea-Bold", "Caladea-Italic", "Caladea-BoldItalic"),
    "Carlito": ("Carlito-Regular", "Carlito-Bold", "Carlito-Italic", "Carlito-BoldItalic"),
    "Liberation Serif": (
        "LiberationSerif-Regular", "LiberationSerif-Bold", "LiberationSerif-Italic", "LiberationSerif-BoldItalic",
    ),
    "DejaVu Math TeX Gyre": ("DejaVuMathTeXGyre",),
}
_EMBED_SLOTS = ("Regular", "Bold", "Italic", "BoldItalic")
THEME_REPLACEMENTS = {"minor": "Caladea", "major": "Carlito"}
MATH_FONT = "DejaVu Math TeX Gyre"
FORMULA_FONT_REPLACEMENT = ("Times New Roman", "Liberation Serif")

_FONT_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font"
_OBFUSCATED_FONT = "application/vnd.openxmlformats-officedocument.obfuscatedFont"


def _font_key(index: int) -> str:

    return "{" + f"{index:08X}-0000-4000-8000-{index:012X}" + "}"


def obfuscate_font(data: bytes, key: str) -> bytes:

    guid = bytes.fromhex(key.strip("{}").replace("-", ""))[::-1]
    return bytes(b ^ guid[i % 16] for i, b in enumerate(data[:32])) + data[32:]


def _explicit_theme_font(match: re.Match) -> str:
    font = THEME_REPLACEMENTS["major" if "major" in match.group(0) else "minor"]
    return f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}" w:eastAsia="{font}"/>'


def free_fonts_docx(source: Path, destination: Path, fonts_dir: Path) -> None:

    font_entries, relationships, parts = [], [], {}
    index = 0
    for family, files in FREE_FONTS.items():
        embeds = []
        for slot, stem in zip(_EMBED_SLOTS, files):
            index += 1
            key = _font_key(index)
            parts[f"word/fonts/font{index}.odttf"] = obfuscate_font((fonts_dir / f"{stem}.ttf").read_bytes(), key)
            relationships.append(
                f'<Relationship Id="rIdFont{index}" Type="{_FONT_RELATIONSHIP}" Target="fonts/font{index}.odttf"/>'
            )
            embeds.append(f'<w:embed{slot} r:id="rIdFont{index}" w:fontKey="{key}"/>')
        font_entries.append(f'<w:font w:name="{family}">{"".join(embeds)}</w:font>')

    with zipfile.ZipFile(source) as original, zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as copy:
        for item in original.infolist():
            data = original.read(item.filename)
            if item.filename in ("word/styles.xml", "word/stylesWithEffects.xml"):
                data = re.sub(r'<w:rFonts [^>]*Theme="[^"]*"[^>]*/>', _explicit_theme_font, data.decode()).encode()
            elif item.filename == "word/document.xml":
                data = data.replace(b'"Cambria Math"', f'"{MATH_FONT}"'.encode())
            elif item.filename == "word/fontTable.xml":
                data = data.replace(b"</w:fonts>", "".join(font_entries).encode() + b"</w:fonts>")
            elif item.filename == "[Content_Types].xml":
                data = data.replace(
                    b"<Default ", f'<Default Extension="odttf" ContentType="{_OBFUSCATED_FONT}"/><Default '.encode(), 1
                )
            copy.writestr(item, data)
        copy.writestr(
            "word/_rels/fontTable.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(relationships)
            + "</Relationships>",
        )
        for name, data in parts.items():
            copy.writestr(name, data)


def _replacement_table_profile(profile: Path) -> None:

    replaced, substitute = FORMULA_FONT_REPLACEMENT
    (profile / "user").mkdir(parents=True)
    (profile / "user" / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry"'
        ' xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
        '<item oor:path="/org.openoffice.Office.Common/Font/Substitution">'
        '<prop oor:name="Replacement" oor:op="fuse"><value>true</value></prop></item>\n'
        '<item oor:path="/org.openoffice.Office.Common/Font/Substitution/FontPairs">'
        '<node oor:name="_0" oor:op="replace">'
        '<prop oor:name="Always" oor:op="fuse"><value>true</value></prop>'
        '<prop oor:name="OnScreenOnly" oor:op="fuse"><value>false</value></prop>'
        f'<prop oor:name="ReplaceFont" oor:op="fuse"><value>{replaced}</value></prop>'
        f'<prop oor:name="SubstituteFont" oor:op="fuse"><value>{substitute}</value></prop>'
        "</node></item>\n"
        "</oor:items>\n",
        encoding="utf-8",
    )


def libreoffice_fonts_dir(soffice: Path) -> Path:

    root = Path(soffice).resolve().parents[1]
    for candidate in (root / "Fonts", root / "share" / "fonts" / "truetype"):
        if (candidate / "Caladea-Regular.ttf").is_file():
            return candidate
    raise FileNotFoundError(f"fontes livres do LibreOffice não encontradas ao lado de {soffice}")


def libreoffice_to_pdf(sources: list[Path], destination_dir: Path, soffice: Path) -> list[Path]:

    fonts_dir = libreoffice_fonts_dir(soffice)
    produced = []
    with tempfile.TemporaryDirectory(prefix="fixture_libreoffice_", ignore_cleanup_errors=True) as work:
        work_dir = Path(work)
        profile = work_dir / "perfil"
        _replacement_table_profile(profile)
        for source in sources:
            copy = work_dir / f"{source.stem}_libreoffice.docx"
            free_fonts_docx(source, copy, fonts_dir)
            subprocess.run(
                [
                    str(soffice), "--headless", "--norestore", "--nolockcheck", "--nodefault",
                    f"-env:UserInstallation={profile.as_uri()}",
                    "--convert-to", "pdf", "--outdir", str(destination_dir), str(copy),
                ],
                check=True, capture_output=True, timeout=300,
            )
            produced.append(destination_dir / f"{copy.stem}.pdf")
    return produced


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--libreoffice", action="store_true", help="gera os PDFs do LibreOffice (só com fontes livres)"
    )
    parser.add_argument("--soffice", help="caminho do soffice (senão, o da cópia do projeto em build/libreoffice)")
    args = parser.parse_args(argv)
    DESTINATION_DIR.mkdir(parents=True, exist_ok=True)
    if args.libreoffice:
        soffice = Path(args.soffice) if args.soffice else PROJECT_SOFFICE
        libreoffice_to_pdf([DOCX_DIR / f"{name}.docx" for name in PRODUCER_SOURCES], DESTINATION_DIR, soffice)
        return
    build_basic_document().save(BASIC_DESTINATION)
    build_two_columns_document().save(TWO_COLUMNS_DESTINATION)
    build_scanned_document().save(SCANNED_DESTINATION)
    save_encrypted(build_encrypted_document(), ENCRYPTED_DESTINATION)
    build_image_and_math_document().save(IMAGE_AND_MATH_DESTINATION)
    build_masked_image_document().save(MASKED_IMAGE_DESTINATION)
    build_repeated_elements_document().save(REPEATED_ELEMENTS_DESTINATION)
    build_answer_key_document().save(ANSWER_KEY_DESTINATION)
    build_jpeg_formats_document().save(JPEG_FORMATS_DESTINATION)
    build_control_characters_document().save(CONTROL_CHARACTERS_DESTINATION)
    build_formula_regions_document().save(FORMULA_REGIONS_DESTINATION)
    build_vector_figures_document().save(VECTOR_FIGURES_DESTINATION)
    build_solutions_document().save(SOLUTIONS_DESTINATION)
    build_undefined_lists_document().save(UNDEFINED_LISTS_DESTINATION)
    build_math_symbols_document().save(MATH_SYMBOLS_DESTINATION)
    build_section_titles_document().save(SECTION_TITLES_DESTINATION)
    build_false_markers_document().save(FALSE_MARKERS_DESTINATION)
    build_scripts_document().save(SCRIPTS_DESTINATION)
    build_inline_fallback_document().save(INLINE_FALLBACK_DESTINATION)
    build_formula_frames_document().save(FORMULA_FRAMES_DESTINATION)
    build_font_codes_document().save(FONT_CODES_DESTINATION)
    build_font_codes_document(t1=False).save(FONT_CODES_UNKNOWN_DESTINATION)


if __name__ == "__main__":
    main()
