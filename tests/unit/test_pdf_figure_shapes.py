"""Figuras vetoriais de formas preenchidas (P3 de um teste real) e o posicionamento por coluna (P2).

A geometria (``extraction/pdf_regions``), sem PDF, e depois o caminho inteiro com PDFs gerados por código.
O que se quer: a lousa de uma questão, as etiquetas com preço, o quadro com moldura, o mostrador de um
relógio, a balança e a malha de quadradinhos viram figura **sem** aceitar de volta o que já era rejeitado
(a moldura de página, a barra de título, o número num círculo, a caixa de resposta, o que é só da margem)."""

import pytest

from exercise_formatter.extraction import pdf_regions as R
from exercise_formatter.extraction.pdf_regions import Drawing, Line, Span, column_of, figure_regions, page_columns

PAGE_HEIGHT = 842.0
PAGE_WIDTH = 595.0


def _line(key, bbox, text):
    return Line(key, bbox, (Span(text, bbox, False),))


def _shape(x0, y0, x1, y1, closed=True, straight=True, horizontal=2, vertical=2, filled=True):
    return Drawing((x0, y0, x1, y1), closed, straight, horizontal, vertical, filled)


def _round(x0, y0, x1, y1):

    return Drawing((x0, y0, x1, y1), True, False, 0, 0, True)


def _thin(x0, y0, x1, y1):
    return Drawing((x0, y0, x1, y1), False, True, 1 if y1 - y0 < 1 else 0, 1 if x1 - x0 < 1 else 0, False)


def _regions(lines, shapes, **kwargs):
    return figure_regions(lines, shapes, PAGE_HEIGHT, PAGE_WIDTH, **kwargs)




def test_a_filled_board_with_lines_of_text_is_a_figure_with_its_text():

    board = _round(333, 106, 514, 197)
    texts = [
        _line((i, 0), (351, 119 + 20 * i, 431, 131 + 20 * i), f"({'I' * (i + 1)}) {i + 1} + 7 = {i + 20}") for i in range(4)
    ]
    [figure] = _regions(texts, [board])

    assert figure.bbox[:2] == (333, 106) and len(figure.members) == 4


def test_label_tags_with_a_price_are_one_figure():

    tags = [_round(83, 344, 164, 379), _round(179, 344, 261, 379)]
    texts = [
        _line((0, 0), (100, 348, 150, 358), "mochila"), _line((0, 1), (95, 362, 155, 372), "R$ 240,00"),
        _line((1, 0), (195, 348, 245, 358), "desconto"), _line((1, 1), (205, 362, 235, 372), "15 %"),
    ]
    [figure] = _regions(texts, tags)

    assert len(figure.members) == 4 and figure.bbox[0] <= 83 and figure.bbox[2] >= 261


def test_a_framed_board_with_labels_outside_is_a_figure():

    shapes = [_shape(106, 618, 208, 673), _shape(112, 624, 203, 667)]
    texts = [
        _line((0, 0), (140, 640, 175, 652), "quadro"), _line((1, 0), (140, 600, 175, 612), "1,5 m"),
        _line((2, 0), (210, 640, 245, 652), "80 cm"),
    ]
    [figure] = _regions(texts, shapes)

    assert {line.text for line in figure.members} == {"quadro", "1,5 m", "80 cm"}


def test_a_clock_face_with_the_numbers_inside_is_a_figure_even_at_the_top_of_the_page():

    face = _round(390, 88, 458, 156)
    ticks = [_thin(424, 88, 424, 91), _thin(399, 99, 401, 101)]
    texts = [_line((i, 0), (410 + 4 * (i % 4), 100 + 8 * (i // 4), 418 + 4 * (i % 4), 108 + 8 * (i // 4)), str(i + 1)) for i in range(12)]
    [figure] = _regions(texts, [face, *ticks])

    assert figure.bbox[1] <= 88 and len(figure.members) == 12


def test_a_figure_that_starts_in_the_margin_band_keeps_its_top():

    rows = [_shape(103 + 14 * i, 86, 113 + 14 * i, 96) for i in range(8)] + [_shape(103, 98, 240, 120)]
    [figure] = _regions([], rows)

    assert figure.bbox[1] == 86


def test_a_scale_a_number_grid_and_a_row_of_icons_are_figures():
    scale = [_shape(100, 300 + 14 * i, 220, 312 + 14 * i) for i in range(2)] + [_thin(100, 330, 220, 330)]
    grid = [_shape(373 + 10 * c, 644 + 10 * r, 383 + 10 * c, 654 + 10 * r) for r in range(10) for c in range(10)]
    icons = [_round(60 + 30 * i, 500, 82 + 30 * i, 524) for i in range(4)]
    assert len(_regions([], scale)) == 1 and len(_regions([], grid)) == 1 and len(_regions([], icons)) == 1




def test_a_filled_title_bar_with_text_is_not_a_figure():
    bar = _shape(72, 110, 523, 140)
    assert _regions([_line((0, 0), (90, 118, 300, 132), "Lista de Geometria")], [bar]) == []


def test_an_outline_title_box_with_text_is_still_a_frame():
    box = _shape(72, 110, 523, 160, filled=False)
    assert _regions([_line((0, 0), (90, 130, 300, 142), "Lista de Geometria")], [box]) == []


def test_a_number_in_a_circle_is_not_a_figure():
    badge = _round(300, 300, 322, 322)
    assert _regions([_line((0, 0), (306, 305, 316, 317), "7")], [badge]) == []


def test_a_wide_filled_strip_with_text_is_not_a_figure():
    strip = _shape(325, 186, 523, 200)
    assert _regions([_line((0, 0), (380, 188, 470, 198), "fita de 4,8 m")], [strip]) == []


def test_the_page_frame_and_the_header_rule_stay_out():
    border = _shape(30, 30, 565, 812, filled=False, closed=True)
    rule = _thin(72, 50, 523, 50)
    assert _regions([], [border, rule]) == []


def test_drawings_that_are_all_inside_the_margin_band_are_page_elements():
    icons = [_round(60 + 30 * i, 790, 82 + 30 * i, 812) for i in range(4)]
    assert _regions([], icons) == []


def test_an_answer_box_drawn_in_four_strokes_is_not_a_figure():
    strokes = [_thin(100, 300, 220, 300), _thin(100, 330, 220, 330), _thin(100, 300, 100, 330), _thin(220, 300, 220, 330)]
    assert _regions([_line((0, 0), (130, 308, 200, 322), "resposta")], strokes) == []


def test_many_filled_cells_with_text_are_a_table_not_a_figure():
    cells = [_shape(100 + 60 * c, 300 + 24 * r, 160 + 60 * c, 324 + 24 * r) for r in range(3) for c in range(3)]
    texts = [_line((i, 0), (110 + 60 * (i % 3), 306 + 24 * (i // 3), 150 + 60 * (i % 3), 318 + 24 * (i // 3)), f"c{i}") for i in range(9)]
    rejected = []
    assert _regions(texts, cells, rejected=rejected) == []
    assert rejected and rejected[0].reason == "tabela de células" and len(rejected[0].lines) == 9


def test_text_inside_a_rejected_drawing_is_reported_but_one_line_is_not():
    strip = _shape(325, 186, 523, 200)
    rejected = []
    _regions([_line((0, 0), (380, 188, 470, 198), "fita de 4,8 m")], [strip], rejected=rejected)
    assert rejected == []

    two = _shape(100, 300, 400, 330, filled=False)
    rejected = []
    _regions([_line((0, 0), (110, 303, 200, 313), "primeira"), _line((1, 0), (110, 316, 200, 326), "segunda")], [two], rejected=rejected)
    assert [len(item.lines) for item in rejected] == [2] and rejected[0].reason == "moldura"


def test_text_inside_a_drawing_that_became_a_figure_is_a_member_and_not_reported():
    board = _round(333, 106, 514, 197)
    texts = [_line((i, 0), (351, 119 + 20 * i, 431, 131 + 20 * i), f"{i} + 7 = {i + 7}") for i in range(3)]
    rejected = []
    [figure] = _regions(texts, [board], rejected=rejected)
    assert len(figure.members) == 3 and rejected == []


def test_the_named_thresholds_are_the_documented_ones():
    assert (R.FRAME_FIGURE_MIN_AREA, R.FRAME_FIGURE_MAX_ASPECT, R.FRAME_FIGURE_MAX_PAGE_SHARE) == (1200.0, 4.0, 0.25)
    assert (R.FRAME_FIGURE_MAX_PIECES, R.BAR_ASPECT, R.SUSPECT_MIN_LINES, R.FRAME_FIGURE_MAX_WORDS) == (4, 8.0, 2, 1)




def _column_lines(x0, x1, count=6, start=0):
    return [_line((start + i, 0), (x0, 100 + 16 * i, x1, 111 + 16 * i), "uma linha de corpo do texto") for i in range(count)]


def test_two_columns_are_found_from_the_left_margins_of_the_text():
    columns = page_columns([*_column_lines(57, 286), *_column_lines(309, 539, start=10)], PAGE_WIDTH)
    assert columns == [(57, 286), (309, 539)]


@pytest.mark.parametrize(
    "lines, width",
    [
        (_column_lines(72, 520), PAGE_WIDTH),
        ([*_column_lines(72, 520, 6), *_column_lines(87, 520, 5, start=10)], PAGE_WIDTH),
        ([*_column_lines(57, 286, 3), *_column_lines(309, 539, 3, start=10)], PAGE_WIDTH),
        ([*_column_lines(57, 400), *_column_lines(309, 539, start=10)], PAGE_WIDTH),
        (_column_lines(57, 286), None),
        ([], PAGE_WIDTH),
    ],
)
def test_a_page_without_two_clear_columns_has_none(lines, width):
    assert page_columns(lines, width) == []


def test_short_labels_and_numbers_do_not_make_a_column():
    labels = [_line((i, 0), (400, 100 + 14 * i, 410, 110 + 14 * i), str(i)) for i in range(8)]
    assert page_columns([*_column_lines(57, 286), *labels], PAGE_WIDTH) == []


def test_a_box_belongs_to_the_column_it_is_in_and_a_wide_one_to_none():
    columns = [(57, 286), (309, 539)]
    assert column_of((60, 300, 120, 360), columns) == 0 and column_of((330, 300, 400, 360), columns) == 1
    assert column_of((60, 300, 539, 360), columns) is None
    assert column_of((60, 300, 120, 360), []) is None




def _pdf(tmp_path, left, right, figures, name="duas_colunas.pdf"):

    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x, lines in ((57, left), (309, right)):
        for y, text in lines:
            page.insert_text((x, y), text, fontsize=11, fontname="helv")
    for x0, y0, x1, y1 in figures:
        shape = page.new_shape()
        shape.draw_rect(pymupdf.Rect(x0, y0, x1, y1))
        shape.finish(fill=(0.7, 0.85, 1.0), color=(0, 0, 0))
        shape.draw_circle(pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2), 8)
        shape.finish(fill=(1, 0.5, 0.5), color=(0, 0, 0))
        shape.commit()
    path = tmp_path / name
    doc.save(path)
    return path


def _homes(document):

    return {
        e.identifier: sum(1 for part in (e.statement, *e.alternatives) for b in part.blocks if getattr(b, "region", None))
        for e in document.exercises
    }


LEFT = [
    (120, "Questão 01: Qual figura da esquerda?"), (136, "Considere a figura abaixo e responda."),
    (330, "a) 1"), (346, "b) 2"),
    (400, "Questão 02: Outra da esquerda?"), (416, "a) 3"), (432, "b) 4"),
    (448, "Fim do texto da primeira coluna."),
]
RIGHT = [
    (120, "Questão 03: Qual figura da direita?"), (136, "Considere a figura abaixo e responda."),
    (330, "a) 5"), (346, "b) 6"),
    (400, "Questão 04: Outra da direita?"), (416, "a) 7"), (432, "b) 8"),
    (448, "Fim do texto da segunda coluna."),
]


def test_a_figure_of_the_right_column_goes_with_the_right_column_exercise(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    path = _pdf(tmp_path, LEFT, RIGHT, [(380, 180, 480, 280)])
    homes = _homes(run_file(path))

    assert homes == {"01": 0, "02": 0, "03": 1, "04": 0}


def test_each_column_keeps_its_own_figure(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    path = _pdf(tmp_path, LEFT, RIGHT, [(100, 180, 200, 280), (380, 180, 480, 280), (380, 470, 480, 540)])
    homes = _homes(run_file(path))

    assert homes["01"] == 1 and homes["03"] == 1 and homes["02"] == 0
    assert homes["04"] == 1


def test_a_figure_at_the_end_of_the_left_column_stays_in_the_left_column(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    path = _pdf(tmp_path, LEFT, RIGHT, [(100, 470, 200, 540)])
    homes = _homes(run_file(path))

    assert homes["02"] == 1 and homes["03"] == 0 and homes["04"] == 0


def test_a_single_column_page_keeps_the_old_placement(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    path = _pdf(tmp_path, [*LEFT[:2], (300, "a) 1"), (316, "b) 2"), (340, "Questão 02: Outra?"), (356, "a) 3"), (372, "b) 4")], [],
                [(100, 180, 200, 280)], name="uma_coluna.pdf")
    assert _homes(run_file(path)) == {"01": 1, "02": 0}


def test_text_inside_an_unrecognized_table_of_cells_stays_text_and_raises_an_issue(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.parsing.inline_alternatives import ISSUE  # noqa: F401  (só para garantir o pacote)
    from exercise_formatter.pipeline.pipeline import run_file

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 120), "Questão 01: Leia a tabela de células preenchidas.", fontsize=11, fontname="helv")
    for r in range(3):
        for c in range(3):
            rect = pymupdf.Rect(100 + 70 * c, 200 + 30 * r, 170 + 70 * c, 230 + 30 * r)
            shape = page.new_shape()
            shape.draw_rect(rect)
            shape.finish(fill=(0.9, 0.9, 0.6), color=(0, 0, 0))
            shape.commit()
            page.insert_text((rect.x0 + 8, rect.y0 + 20), f"cel{r}{c}", fontsize=10, fontname="helv")
    page.insert_text((72, 360), "a) 1", fontsize=11, fontname="helv")
    page.insert_text((72, 376), "b) 2", fontsize=11, fontname="helv")
    path = tmp_path / "tabela.pdf"
    doc.save(path)

    document = run_file(path)
    [exercise] = document.exercises
    text = " ".join(b.text for b in exercise.statement.blocks if hasattr(b, "text"))

    assert "cel00" in text and "cel22" in text
    assert any("texto possivelmente pertence a figura vetorial não reconhecida" in issue for issue in exercise.issues)
    assert not any(getattr(b, "region", None) for b in exercise.statement.blocks)




def test_a_huge_filled_shape_with_text_is_not_a_figure():

    huge = _round(60, 100, 460, 520)
    assert _regions([_line((0, 0), (100, 200, 300, 212), "um texto dentro da caixa grande")], [huge]) == []


def test_a_wide_rounded_strip_with_text_is_not_a_figure():
    strip = _round(325, 186, 523, 200)
    assert _regions([_line((0, 0), (380, 188, 470, 198), "fita de 4,8 m")], [strip]) == []


def test_a_header_bar_in_the_margin_band_does_not_stretch_a_figure_below_it():
    bar = _round(72, 60, 523, 70)
    figure = _round(200, 78, 300, 160)
    [found] = _regions([], [bar, figure])
    assert found.bbox[1] >= 78 and found.drawings == [1]


def test_text_that_is_a_label_of_an_accepted_figure_is_not_reported_as_suspect():
    node = _shape(250, 250, 290, 280, filled=False)
    base = _shape(200, 220, 340, 300, closed=False, straight=False, filled=False)
    texts = [_line((0, 0), (255, 255, 285, 265), "um"), _line((0, 1), (255, 266, 285, 276), "dois")]
    rejected = []
    figures = _regions(texts, [base, node], rejected=rejected)
    assert len(figures) == 1 and len(figures[0].members) == 2 and rejected == []


def test_two_narrow_groups_close_together_are_not_columns():
    narrow_left = [_line((i, 0), (57, 100 + 16 * i, 100, 111 + 16 * i), "uma linha de corpo do texto") for i in range(6)]
    narrow_right = [_line((10 + i, 0), (110, 100 + 16 * i, 150, 111 + 16 * i), "uma linha de corpo do texto") for i in range(6)]
    assert page_columns([*narrow_left, *narrow_right], PAGE_WIDTH) == []


def test_a_box_that_only_touches_the_next_column_belongs_to_its_own():
    columns = [(57, 286), (309, 539)]
    assert column_of((222, 300, 314, 360), columns) == 0


def test_a_full_width_line_after_both_columns_does_not_take_a_column_figure(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x, lines in ((57, LEFT), (309, RIGHT)):
        for y, text in lines:
            page.insert_text((x, y), text, fontsize=11, fontname="helv")
    page.insert_text((57, 700), "Uma linha que atravessa a página inteira e vem depois das duas colunas.", fontsize=11, fontname="helv")
    shape = page.new_shape()
    shape.draw_rect(pymupdf.Rect(100, 470, 200, 540))
    shape.finish(fill=(0.7, 0.85, 1.0), color=(0, 0, 0))
    shape.draw_circle(pymupdf.Point(150, 505), 8)
    shape.finish(fill=(1, 0.5, 0.5), color=(0, 0, 0))
    shape.commit()
    path = tmp_path / "largura.pdf"
    doc.save(path)

    homes = _homes(run_file(path))
    assert homes["02"] == 1 and homes["04"] == 0


def test_a_figure_beside_all_the_text_of_its_column_falls_back_to_the_native_order(tmp_path):

    from exercise_formatter.pipeline.pipeline import run_file

    more = [(500, "Questão 05: Mais uma da direita?"), (516, "a) 9"), (532, "b) 10"), (548, "Fim do texto.")]
    path = _pdf(tmp_path, LEFT, RIGHT + more, [(200, 90, 240, 470)], name="ao_lado.pdf")
    homes = _homes(run_file(path))

    assert homes["04"] == 1 and homes["05"] == 0


def test_a_figure_beside_all_the_text_and_with_nothing_below_goes_to_the_end_of_the_page(tmp_path):
    from exercise_formatter.pipeline.pipeline import run_file

    path = _pdf(tmp_path, LEFT, RIGHT, [(200, 90, 240, 470)], name="ao_lado_sem_nada.pdf")
    assert sum(_homes(run_file(path)).values()) == 1


def test_a_full_width_title_does_not_hide_the_columns():
    title = _line((99, 0), (57, 60, 530, 74), "Um título de página inteira que atravessa as duas colunas do texto")
    columns = page_columns([title, *_column_lines(57, 286), *_column_lines(309, 539, start=10)], PAGE_WIDTH)
    assert columns == [(57, 286), (309, 539)]


def test_a_filled_text_box_with_a_lot_of_prose_stays_a_frame_and_does_not_swallow_the_figure_beside_it():

    box = _round(65, 259, 335, 404)
    texts = [_line((i, 0), (80, 270 + 14 * i, 320, 282 + 14 * i), "uma linha de prosa do enunciado dentro da caixa") for i in range(5)]
    axes = [_thin(377, 329, 500, 329), _thin(435, 273, 435, 382), _round(406, 290, 464, 367)]
    figures = _regions(texts, [box, *axes])
    assert len(figures) == 1 and figures[0].bbox[0] >= 377


def test_a_box_with_two_words_of_text_is_a_text_box_and_one_word_is_a_label():

    tag = _round(83, 344, 164, 379)
    assert len(_regions([_line((0, 0), (100, 352, 150, 362), "mochila"), _line((0, 1), (95, 364, 155, 374), "R$ 240,00")], [tag])) == 1
    note = _round(358, 183, 550, 234)
    two_words = [_line((0, 0), (370, 190, 450, 202), "Sem pressa"), _line((0, 1), (370, 206, 440, 218), "R$ 5,00")]
    assert _regions(two_words, [note]) == []


def test_roman_numerals_and_symbols_are_not_words():
    assert R._words_inside((0, 0, 100, 100), [_line((0, 0), (10, 10, 40, 20), "(III) R$ 240,00")]) == 0
    assert R._words_inside((0, 0, 100, 100), [_line((0, 0), (10, 10, 40, 20), "mochila de 15 %")]) == 1
    assert R._words_inside((0, 0, 100, 100), [_line((0, 0), (200, 10, 240, 20), "mochila")]) == 0




SISTERS = _round(365, 457, 384, 504)


def test_a_label_beside_the_figure_at_its_height_belongs_to_it():
    first = _line((0, 0), (397, 457, 479, 467), "hoje: juntas, 30 anos")
    second = _line((1, 0), (397, 494, 469, 504), "daqui a 12 anos: ?")
    [figure] = _regions([first, second], [SISTERS])
    assert {line.text for line in figure.members} == {"hoje: juntas, 30 anos", "daqui a 12 anos: ?"}


@pytest.mark.parametrize(
    "bbox, text",
    [
        ((397, 457, 479, 467), "uma frase que termina com ponto final."),
        ((397, 457, 640, 467), "um texto de rótulo comprido demais para ser um rótulo"),
        ((420, 457, 502, 467), "hoje: juntas, 30 anos"),
        ((397, 520, 479, 530), "hoje: juntas, 30 anos"),
    ],
)
def test_a_long_line_that_is_a_sentence_too_long_far_or_off_the_height_is_not_a_label(bbox, text):
    [figure] = _regions([_line((0, 0), bbox, text)], [SISTERS])
    assert figure.members == []


def test_a_long_line_in_the_same_visual_row_as_prose_is_not_a_label():
    prose = _line((1, 0), (60, 458, 355, 468), "um parágrafo de prosa que corre na mesma linha visual da figura")
    side = _line((0, 0), (397, 457, 479, 467), "hoje: juntas, 30 anos")
    [figure] = _regions([prose, side], [SISTERS])
    assert figure.members == []


@pytest.mark.parametrize("text", ["Questão 02: Outra da esquerda?", "a) um dos itens", "3. Calcule o valor"])
def test_an_exercise_or_alternative_marker_beside_the_figure_is_never_its_label(text):
    [figure] = _regions([_line((0, 0), (397, 457, 479, 467), text)], [SISTERS])
    assert figure.members == []


def test_a_text_shape_that_stretches_the_group_into_too_much_prose_is_left_out_and_the_figure_stays():

    figure = _round(100, 100, 200, 140)
    piece = _round(150, 142, 250, 172)
    prose = [_line((i, 0), (205, 105 + 13 * i, 248, 115 + 13 * i), "uma linha longa de prosa ao lado, com cinquenta e tantos") for i in range(3)]
    texts = [_line((9, 0), (216, 150, 236, 160), "ok"), *prose]
    figures = _regions(texts, [figure, piece])

    assert len(figures) == 1 and figures[0].drawings == [0] and figures[0].bbox[2] <= 203
    assert figures[0].members == []


def test_the_text_of_a_left_out_shape_is_reported_as_possible_figure_text():
    figure = _round(100, 100, 200, 140)
    piece = _round(150, 142, 250, 172)
    prose = [_line((i, 0), (205, 105 + 13 * i, 248, 115 + 13 * i), "uma linha longa de prosa ao lado, com cinquenta e tantos") for i in range(3)]
    texts = [_line((9, 0), (216, 146, 236, 154), "ok"), _line((9, 1), (216, 158, 236, 166), "ao"), *prose]
    rejected = []
    figures = _regions(texts, [figure, piece], rejected=rejected)
    assert len(figures) == 1 and [(r.reason, len(r.lines)) for r in rejected] == [("moldura", 2)]


@pytest.mark.parametrize(
    "texts",
    [
        ["uma linha que passa de trinta e dois caracteres de texto", "outra"],
        ["x" * 31, "y" * 31, "z" * 31, "w" * 31],
    ],
)
def test_a_frame_with_long_lines_or_a_lot_of_text_is_not_reported_as_figure_text(texts):
    frame = _shape(100, 300, 400, 420, filled=False)
    lines = [_line((i, 0), (110, 305 + 14 * i, 390, 316 + 14 * i), text) for i, text in enumerate(texts)]
    rejected = []
    assert _regions(lines, [frame], rejected=rejected) == [] and rejected == []
