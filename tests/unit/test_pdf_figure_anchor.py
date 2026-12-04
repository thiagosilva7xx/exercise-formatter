"""A figura entra entre dois parágrafos: nunca dentro de um. E o item cujas linhas o PyMuPDF dividiu em dois blocos
(o rótulo "A)" numa linha, o resto recuado) é **um** parágrafo.

O caso real (lista de MHS, questão 1): a figura do pêndulo fica à **direita** dos itens A e B, e o texto deles é mais
estreito por causa dela. A linha de texto mais próxima acima da figura era "…o dobro da" (no meio do item B), e a
figura entrava ali, dividindo a frase. Os fixtures abaixo são PDFs gerados por código com essa geometria.
"""

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.models import Confidence, ImageBlock  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_units import (  # noqa: E402
    continuation_joins,
    lateral_lines,
    paragraph_units,
    snap_after,
    snap_before,
)
from exercise_formatter.extraction.pdf_regions import Line, Span  # noqa: E402
from exercise_formatter.parsing.docx_parser import BESIDE_TEXT_ISSUE, parse_docx_document_full  # noqa: E402

SIZE = 10.9
ITEM_A = [
    "a) Explique a atuacao da forca restauradora no pendulo e como variam a",
    "intensidade dessa forca e a aceleracao da esfera a medida que ela se",
    "desloca do equilibrio em direcao a um extremo.",
]
ITEM_B = [
    "b) Suponha que o relogio seja levado para a Lua, onde a gravidade e menor",
    "que a da Terra, e que a esfera seja substituida por outra com o dobro da",
    "massa. Analise qualitativamente o impacto dessas alteracoes no periodo.",
]


def _figure(page, top, bottom, left=430):

    page.draw_line((left, top), (left + 110, top), width=1)
    page.draw_line((left + 55, top), (left + 20, bottom - 12), width=1)
    page.draw_circle((left + 20, bottom - 6), 6, width=1)
    page.draw_line((left + 5, bottom), (left + 105, bottom), width=0.6)
    page.draw_line((left + 55, top), (left + 55, bottom), width=0.4)


RIGHT = 396.0


def _justify(text, left, right=RIGHT):

    words = text.split()
    natural = pymupdf.get_text_length(" ".join(words), fontsize=SIZE, fontname="helv")
    space = pymupdf.get_text_length(" ", fontsize=SIZE, fontname="helv")
    extra = max(int((right - left - natural) / space), 0)
    gaps = len(words) - 1
    return "".join(word + " " * (1 + extra // gaps + (1 if index < extra % gaps else 0)) for index, word in enumerate(words[:-1])) + words[-1]


def _write(page, x, y, lines, step=13.4):

    for number, text in enumerate(lines):
        left = x if number == 0 else 71
        shown = _justify(text, left) if number < len(lines) - 1 else text
        page.insert_text((left, y + step * number), shown, fontsize=SIZE, fontname="helv")
    return y + step * len(lines)


def _pdf(tmp_path, name, figure, items=(ITEM_A, ITEM_B), statement="1. Um relogio funciona por meio de um pendulo simples."):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), statement, fontsize=SIZE, fontname="helv")
    y = 150
    for item in items:
        y = _write(page, 56, y, item) + 12
    page.insert_text((56, y + 30), "2. Uma segunda questao, sem figura.", fontsize=SIZE, fontname="helv")
    if figure:
        _figure(page, *figure)
    path = tmp_path / name
    doc.save(path)
    return path


def _exercises(path):
    rich = PdfExtractor(path).extract()
    exercises, _preamble, _sections = parse_docx_document_full(rich)
    return rich, exercises


def _text(blocks):
    return "".join(getattr(block, "text", "") for block in blocks)


def _has_image(alternative):
    return any(isinstance(block, ImageBlock) for block in alternative.blocks)




def test_the_fixture_really_splits_the_item_in_two_blocks(tmp_path):
    path = _pdf(tmp_path, "sem_figura.pdf", None)
    page = pymupdf.open(path)[0]
    texts = [" ".join(span["text"] for line in block["lines"] for span in line["spans"]) for block in page.get_text("dict")["blocks"]]
    assert any(text.startswith("a) Explique") and "intensidade" not in text for text in texts)


def test_an_item_split_in_two_blocks_by_its_hanging_indent_is_one_paragraph(tmp_path):
    _, [first, _second] = _exercises(_pdf(tmp_path, "item.pdf", None))
    a, b = first.alternatives
    assert "\n" not in _text(a.blocks) and "\n" not in _text(b.blocks)
    assert _text(a.blocks).startswith("Explique a atuacao") and "como variam a intensidade dessa forca" in _text(a.blocks)
    assert "dobro da massa. Analise" in _text(b.blocks)


def test_a_short_last_line_ends_the_paragraph_and_a_capital_letter_starts_another(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Enunciado de uma questao.", fontsize=SIZE, fontname="helv")
    page.insert_text((56, 150), "a) Primeiro item com a linha curta", fontsize=SIZE, fontname="helv")
    page.insert_text((71, 163.4), "e a continuacao recuada que chega bem mais longe que a de cima", fontsize=SIZE, fontname="helv")
    page.insert_text((56, 200), _justify("b) Segundo item que chega ate a borda da faixa de texto do documento", 56), fontsize=SIZE, fontname="helv")
    page.insert_text((71, 213.4), "Maiuscula na continuacao nao une os blocos de forma alguma", fontsize=SIZE, fontname="helv")
    path = tmp_path / "curtas.pdf"
    doc.save(path)
    _, [exercise] = _exercises(path)
    a, b = exercise.alternatives
    assert chr(10) in _text(a.blocks) and chr(10) in _text(b.blocks)




def test_a_figure_beside_two_items_goes_after_the_second_one_and_splits_nothing(tmp_path):
    rich, [first, second] = _exercises(_pdf(tmp_path, "lateral.pdf", (152, 262)))
    a, b = first.alternatives
    assert not _has_image(a) and _has_image(b)
    assert isinstance(b.blocks[-1], ImageBlock)
    assert "como variam a intensidade" in _text(a.blocks) and "dobro da massa. Analise" in _text(b.blocks)
    assert BESIDE_TEXT_ISSUE in first.issues and first.confidence != Confidence.HIGH
    assert any(region.beside_text for region in rich.regions.values())
    assert not _has_image(second.alternatives[0]) if second.alternatives else True


def test_a_figure_beside_only_the_first_item_goes_after_it_and_before_the_next_marker(tmp_path):
    _, [first, _second] = _exercises(_pdf(tmp_path, "so_a.pdf", (150, 180)))
    a, b = first.alternatives
    assert isinstance(a.blocks[-1], ImageBlock) and not _has_image(b)
    assert "dobro da massa. Analise" in _text(b.blocks) and BESIDE_TEXT_ISSUE in first.issues


def test_the_fixture_without_the_issue_when_there_is_no_text_beside_the_figure(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Observe a figura abaixo.", fontsize=SIZE, fontname="helv")
    _figure(page, 160, 260, left=250)
    page.insert_text((56, 300), "a) primeira alternativa", fontsize=SIZE, fontname="helv")
    path = tmp_path / "sem_texto_ao_lado.pdf"
    doc.save(path)
    rich, [exercise] = _exercises(path)
    assert not any(region.beside_text for region in rich.regions.values())
    assert BESIDE_TEXT_ISSUE not in exercise.issues


def test_a_figure_whose_next_line_is_in_the_middle_of_a_paragraph_goes_before_it_and_not_inside(tmp_path):

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Leia o enunciado, que continua depois da figura.", fontsize=SIZE, fontname="helv")
    for number, text in enumerate(["a) um paragrafo comprido que desce por tres linhas inteiras e que a", "figura cobre as duas primeiras, sem ter nada ao lado, porque ela e larga", "e o paragrafo termina so aqui."]):
        page.insert_text((56, 150 + 13.4 * number), text, fontsize=SIZE, fontname="helv")
    page.insert_text((56, 230), "2. Outra questao.", fontsize=SIZE, fontname="helv")
    _figure(page, 135, 162, left=300)
    path = tmp_path / "meio.pdf"
    doc.save(path)
    rich, [exercise, _other] = _exercises(path)
    [alternative] = exercise.alternatives
    assert any(isinstance(block, ImageBlock) for block in exercise.statement.blocks)
    assert not _has_image(alternative)
    assert "figura cobre as duas primeiras" in _text(alternative.blocks) and "termina so aqui" in _text(alternative.blocks)




def _text_block(index, lines):
    return {
        "type": 0,
        "lines": [{"bbox": bbox, "spans": [{"text": text, "size": SIZE}]} for bbox, text in lines],
        "number": index,
    }


def test_blocks_that_continue_the_previous_one_are_joined_only_with_the_local_right_edge():
    first = _text_block(0, [((56, 209, 396, 220), "a) Explique a atuacao e como variam a")])
    second = _text_block(1, [((71, 222.5, 396, 233.5), "intensidade dessa forca e a aceleracao"), ((71, 236, 366, 247), "desloca do equilibrio.")])
    assert continuation_joins(0, [first, second], set()) == {1: 0}
    narrow = _text_block(0, [((56, 209, 300, 220), "a) Explique a atuacao e como variam a")])
    assert continuation_joins(0, [narrow, second], set()) == {}
    upper = _text_block(1, [((71, 222.5, 396, 233.5), "Intensidade dessa forca")])
    assert continuation_joins(0, [first, upper], set()) == {}
    far = _text_block(1, [((71, 260, 396, 271), "intensidade dessa forca")])
    assert continuation_joins(0, [first, far], set()) == {}


def test_a_figure_anchored_on_the_middle_line_of_a_paragraph_snaps_to_its_edge():
    lines = [Line((0, i), (56, 100 + 14 * i, 300, 112 + 14 * i), (Span("texto de uma linha qualquer" + ("." if i == 3 else ""), (56, 100, 300, 112), False),)) for i in range(4)]
    units = paragraph_units(lines, {})
    assert len(units) == 1
    unit_of = {line.key: 0 for line in lines}
    assert snap_before(units, unit_of, (0, 0), (0, 0, 10, 10)) == ("before", (0, 0))
    assert snap_before(units, unit_of, (0, 2), (300, 80, 400, 120)) == ("before", (0, 0))
    assert snap_before(units, unit_of, (0, 2), (300, 130, 400, 170)) == ("after", (0, 3))
    assert snap_after(units, unit_of, (0, 1)) == (0, 3)


def test_only_wide_enough_lines_beside_the_figure_are_lateral():
    figure = (420, 200, 560, 300)
    beside = Line((0, 0), (56, 210, 396, 221), (Span("texto ao lado da figura", (56, 210, 396, 221), False),))
    label = Line((1, 0), (56, 230, 70, 241), (Span("12", (56, 230, 70, 241), False),))
    above = Line((2, 0), (56, 100, 396, 111), (Span("texto bem acima da figura", (56, 100, 396, 111), False),))
    under = Line((3, 0), (430, 310, 560, 321), (Span("texto embaixo da figura", (430, 310, 560, 321), False),))
    assert lateral_lines(figure, [beside, label, above, under]) == [beside]




def test_the_anchor_goes_past_the_pieces_that_travel_with_the_paragraph_and_back_before_them():
    from exercise_formatter.extraction.pdf_units import extend_anchor

    def unit(index, y):
        return [Line((index, 0), (56, y, 300, y + 12), (Span("texto", (56, y, 300, y + 12), False),))]

    units = [unit(0, 100), unit(1, 112), unit(2, 160), unit(3, 200)]
    unit_of = {line.key: index for index, one in enumerate(units) for line in one}
    glued = lambda upper, lower: (upper[-1].key[0], lower[0].key[0]) in {(0, 1), (1, 2)}
    assert extend_anchor(units, unit_of, "after", (0, 0), glued) == (2, 0)
    assert extend_anchor(units, unit_of, "after", (3, 0), glued) == (3, 0)
    assert extend_anchor(units, unit_of, "before", (2, 0), glued) == (0, 0)
    assert extend_anchor(units, unit_of, "before", (3, 0), glued) == (3, 0)
    assert extend_anchor(units, unit_of, "after", (9, 9), glued) == (9, 9)


def test_a_figure_beside_a_paragraph_goes_after_the_fragment_that_hangs_under_its_last_line(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Um relogio funciona por meio de um pendulo simples.", fontsize=SIZE, fontname="helv")
    _write(page, 56, 150, ITEM_A)
    page.insert_text((200, 190), "7", fontsize=8, fontname="helv")
    page.insert_text((56, 240), "2. Uma segunda questao, sem figura.", fontsize=SIZE, fontname="helv")
    _figure(page, 148, 178)
    path = tmp_path / "fragmento.pdf"
    doc.save(path)
    _, [first, _second] = _exercises(path)
    [a] = first.alternatives
    assert isinstance(a.blocks[-1], ImageBlock)
    texts = [block.text for block in a.blocks if hasattr(block, "text") and block.text.strip()]
    assert texts[-1] == "7"


def _stroke(x0, y0, x1, y1):
    from exercise_formatter.extraction.pdf_regions import Drawing

    horizontal = abs(y1 - y0) < 1
    return Drawing((x0, y0, x1, y1), False, True, 1 if horizontal else 0, 0 if horizontal else 1)


def test_four_loose_strokes_that_meet_at_the_corners_are_a_rectangle():
    from exercise_formatter.extraction.pdf_regions import _rectangle_of_strokes

    box = [_stroke(150, 120, 165, 120), _stroke(150, 120, 150, 148), _stroke(165, 120, 165, 148), _stroke(150, 148, 165, 148)]
    assert _rectangle_of_strokes([*box, _stroke(123, 135, 134, 135)]) == ((150, 120, 165, 148), {0, 1, 2, 3})
    assert _rectangle_of_strokes(box[:3]) is None
    shifted = [box[0], box[1], _stroke(170, 120, 170, 148), box[3]]
    assert _rectangle_of_strokes(shifted) is None


def test_a_frame_drawn_with_four_strokes_around_text_is_not_a_figure(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Calcule a probabilidade e destaque a resposta final do problema.", fontsize=SIZE, fontname="helv")
    page.insert_text((56, 150), "A probabilidade e", fontsize=SIZE, fontname="helv")
    page.insert_text((150, 132), "abc", fontsize=SIZE, fontname="helv")
    page.insert_text((160, 148), "1", fontsize=SIZE, fontname="helv")
    page.draw_line((160, 151), (166, 151), width=0.4)
    page.insert_text((160, 163), "5", fontsize=SIZE, fontname="helv")
    for a, b in (((150, 135), (168, 135)), ((150, 135), (150, 168)), ((168, 135), (168, 168)), ((150, 168), (168, 168))):
        page.draw_line(a, b, width=0.4)
    page.insert_text((56, 220), "2. Outra questao.", fontsize=SIZE, fontname="helv")
    path = tmp_path / "moldura.pdf"
    doc.save(path)
    rich, _exercises_ = _exercises(path)
    assert not [region for region in rich.regions.values() if region.kind.value == "figure"]


def test_the_footer_icons_of_a_slide_do_not_join_a_boxed_answer_above_them_as_a_figure(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Calcule o perimetro de contaminacao e destaque a resposta.", fontsize=SIZE, fontname="helv")
    page.insert_text((56, 726), "O perimetro e", fontsize=SIZE, fontname="helv")
    page.insert_text((160, 726), "18", fontsize=SIZE, fontname="helv")
    for a, b in (((156, 714), (180, 714)), ((156, 714), (156, 730)), ((180, 714), (180, 730)), ((156, 730), (180, 730))):
        page.draw_line(a, b, width=0.4)
    for x in (150, 175, 200, 225):
        page.draw_rect(pymupdf.Rect(x, 745, x + 16, 748), fill=(0, 0, 0))
    path = tmp_path / "slide.pdf"
    doc.save(path)
    rich = PdfExtractor(path).extract()
    assert not [region for region in rich.regions.values() if region.kind.value == "figure"]




def _colon_page(tmp_path, name, first_line, second_line, with_figure):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. " + first_line, fontsize=SIZE, fontname="helv")
    page.insert_text((56, 133.4), second_line, fontsize=SIZE, fontname="helv")
    page.insert_text((56, 190), "2. Uma segunda questao, sem figura.", fontsize=SIZE, fontname="helv")
    if with_figure:
        _figure(page, 108, 142)
    path = tmp_path / name
    doc.save(path)
    return path


def test_a_colon_in_the_middle_of_a_sentence_does_not_end_the_paragraph_and_the_figure_goes_after_it(tmp_path):
    first = _justify("Simetrico de (a, b) em relacao ao eixo x: (a, -b); ao eixo y:", 56 + pymupdf.get_text_length("1. ", fontsize=SIZE, fontname="helv"))
    path = _colon_page(tmp_path, "dois_pontos.pdf", first, "(-a, b); a origem: (-a, -b); a bissetriz y = x: (b, a).", True)
    rich, [exercise, _second] = _exercises(path)
    text = " ".join(_text(exercise.statement.blocks).split(" "))
    assert "ao eixo y: (-a, b); a origem" in " ".join(text.split()) and chr(10) not in text.strip()
    assert isinstance(exercise.statement.blocks[-1], ImageBlock)
    assert BESIDE_TEXT_ISSUE in exercise.issues


def test_a_short_line_that_ends_in_a_colon_still_ends_the_paragraph(tmp_path):
    path = _colon_page(tmp_path, "dados.pdf", "Dados:", "x = 3 e y = 5 para o calculo pedido a seguir.", False)
    _, [exercise, _second] = _exercises(path)
    assert chr(10) in _text(exercise.statement.blocks).strip()


def test_soft_colon_lines_geometry():
    from exercise_formatter.extraction.pdf_units import soft_colon_lines

    def block(*lines):
        return {"type": 0, "lines": [{"bbox": bbox, "spans": [{"text": text, "size": SIZE}]} for bbox, text in lines]}

    wide = ((56, 100, 300, 112), "ao eixo y:")
    assert soft_colon_lines(0, [block(wide, ((56, 113, 200, 125), "(-a, b); a origem."))], set()) == {(0, 0)}
    assert soft_colon_lines(0, [block(wide, ((70, 113, 200, 125), "recuada"))], set()) == set()
    assert soft_colon_lines(0, [block(wide, ((56, 113, 200, 125), "a) marcador"))], set()) == set()
    assert soft_colon_lines(0, [block(((56, 100, 120, 112), "Dados:"), ((56, 113, 300, 125), "x = 3 e y = 5."))], set()) == set()


def test_a_boxed_answer_whose_bottom_stroke_sits_in_the_margin_band_is_still_a_frame_and_not_a_figure(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 120), "1. Calcule a razao e destaque a resposta final do problema.", fontsize=SIZE, fontname="helv")
    page.insert_text((160, 742), "1", fontsize=SIZE, fontname="helv")
    page.draw_line((160, 745), (166, 745), width=0.4)
    page.insert_text((160, 757), "3", fontsize=SIZE, fontname="helv")
    for a, b in (((150, 729), (168, 729)), ((150, 729), (150, 762)), ((168, 729), (168, 762)), ((150, 762), (168, 762))):
        page.draw_line(a, b, width=0.4)
    path = tmp_path / "faixa.pdf"
    doc.save(path)
    rich = PdfExtractor(path).extract()
    assert not [region for region in rich.regions.values() if region.kind.value == "figure"]
