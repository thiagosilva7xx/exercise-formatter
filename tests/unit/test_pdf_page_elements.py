"""Critérios de elemento repetido de página (``extraction/pdf_page_elements.py``),
sem PDF: as linhas e imagens são montadas à mão, com a posição vertical
como fração da altura da página."""

from exercise_formatter.extraction.pdf_page_elements import (
    PageImage,
    PageText,
    normalize,
    repeated_images,
    repeated_texts,
)

TOP = (0.03, 0.05)
BOTTOM = (0.95, 0.97)
MIDDLE = (0.40, 0.42)


def _texts(entries):
    return [PageText(page, text, *pos) for page, text, pos in entries]


def _on_pages(text, pos, pages):
    return [(page, text, pos) for page in pages]




def test_a_header_in_the_top_band_on_every_page_is_repeated():
    lines = _texts(_on_pages("Lista de Física", TOP, range(4)))
    assert repeated_texts(lines, page_count=4) == {0, 1, 2, 3}


def test_a_footer_in_the_bottom_band_is_repeated():
    lines = _texts(_on_pages("Prof. Fulano", BOTTOM, range(4)))
    assert repeated_texts(lines, page_count=4) == {0, 1, 2, 3}


def test_the_same_text_in_the_middle_of_the_page_stays():
    lines = _texts(_on_pages("Prof. Fulano", MIDDLE, range(4)))
    assert repeated_texts(lines, page_count=4) == set()


def test_band_and_middle_occurrences_are_counted_separately():

    lines = _texts(_on_pages("Thiago Silva", BOTTOM, [1, 2, 3]) + [(0, "Thiago Silva", MIDDLE)])
    assert repeated_texts(lines, page_count=4) == {0, 1, 2}


def test_the_same_text_in_different_bands_is_not_one_group():
    lines = _texts(_on_pages("Física", TOP, [0, 1]) + _on_pages("Física", BOTTOM, [2, 3]))
    assert repeated_texts(lines, page_count=4) == set()


def test_less_than_half_of_the_pages_stays():
    lines = _texts(_on_pages("Cabeçalho", TOP, range(3)))
    assert repeated_texts(lines, page_count=7) == set()


def test_exactly_half_of_the_pages_is_enough():
    lines = _texts(_on_pages("Cabeçalho", TOP, range(3)))
    assert repeated_texts(lines, page_count=6) == {0, 1, 2}


def test_fewer_than_three_pages_never_count_as_repeated():

    lines = _texts(_on_pages("Título", TOP, range(2)))
    assert repeated_texts(lines, page_count=2) == set()


def test_numbers_are_normalized_so_page_counters_group_together():
    lines = _texts([(n, f"{n + 1} / 52", BOTTOM) for n in range(4)])
    assert repeated_texts(lines, page_count=4) == {0, 1, 2, 3}
    assert normalize("  12 /   52 ") == "# / #"


def test_page_numbers_alone_are_repeated():
    lines = _texts([(n, str(n + 1), BOTTOM) for n in range(4)])
    assert repeated_texts(lines, page_count=4) == {0, 1, 2, 3}


def test_page_numbers_that_do_not_start_at_one_still_group():
    lines = _texts([(n, str(n + 5), BOTTOM) for n in range(4)])
    assert repeated_texts(lines, page_count=4) == {0, 1, 2, 3}


def test_section_numbers_at_the_top_are_not_page_numbers():

    page_numbers = [(n, str(n + 1), BOTTOM) for n in range(8)]
    sections = [(1, "2", TOP), (3, "3", TOP), (5, "4", TOP), (6, "5", TOP), (7, "6", TOP)]
    lines = _texts(page_numbers + sections)

    assert repeated_texts(lines, page_count=8) == set(range(8))


def test_a_stray_digit_near_the_border_stays_while_page_numbers_go():

    page_numbers = [(n, str(n + 1), BOTTOM) for n in range(10)]
    stray = [(9, "3", (0.885, 0.893))]
    lines = _texts(page_numbers + stray)

    assert repeated_texts(lines, page_count=10) == set(range(10))


def test_an_exercise_marker_is_never_removed_even_if_it_repeats_in_the_band():

    for marker in ("Questão {}", "{}. Calcule", "{}) Calcule", "0{} - Calcule", "Exercício {}."):
        lines = _texts([(n, marker.format(n + 1), TOP) for n in range(4)])
        assert repeated_texts(lines, page_count=4) == set(), marker


def test_an_alternative_marker_is_never_removed():
    lines = _texts(_on_pages("a) Sim", BOTTOM, range(4)))
    assert repeated_texts(lines, page_count=4) == set()


def test_blank_lines_are_ignored():
    lines = _texts(_on_pages("   ", TOP, range(4)))
    assert repeated_texts(lines, page_count=4) == set()


def test_a_line_crossing_the_band_edge_is_not_in_the_band():
    lines = _texts(_on_pages("Cabeçalho", (0.10, 0.13), range(4)))
    assert repeated_texts(lines, page_count=4) == set()


def test_a_line_ending_exactly_at_the_band_edge_is_in_the_band():
    lines = _texts(_on_pages("Cabeçalho", (0.10, 0.12), range(4)) + _on_pages("Rodapé", (0.88, 0.90), range(4)))
    assert repeated_texts(lines, page_count=4) == set(range(8))




def _images(entries):
    return [PageImage(page, source, *pos) for page, source, pos in entries]


def test_the_same_image_in_the_band_on_three_pages_is_decorative():
    images = _images([(n, b"barra", TOP) for n in range(3)])
    assert repeated_images(images) == {0, 1, 2}


def test_the_same_image_in_the_band_on_two_pages_stays():
    images = _images([(n, b"barra", TOP) for n in range(2)])
    assert repeated_images(images) == set()


def test_the_same_content_image_in_the_middle_of_the_text_stays():
    images = _images([(n, b"figura", MIDDLE) for n in range(10)])
    assert repeated_images(images) == set()


def test_only_the_band_occurrences_of_a_repeated_image_are_removed():
    images = _images([(n, b"logo", TOP) for n in range(3)] + [(5, b"logo", MIDDLE)])
    assert repeated_images(images) == {0, 1, 2}


def test_different_bytes_are_different_images():
    images = _images([(0, b"a", TOP), (1, b"b", TOP), (2, b"c", TOP)])
    assert repeated_images(images) == set()


def test_repeated_on_the_same_page_does_not_count_as_three_pages():
    images = _images([(0, b"x", TOP), (0, b"x", BOTTOM), (0, b"x", TOP), (1, b"x", TOP)])
    assert repeated_images(images) == set()



THIN_RULE = (0.123, 0.132)


def test_the_thin_rule_under_the_slide_title_is_in_the_image_band():
    images = _images([(n, b"filete", THIN_RULE) for n in range(3)])
    assert repeated_images(images) == {0, 1, 2}


def test_the_image_band_ends_at_15_percent_on_both_sides():
    inside = _images([(n, b"a", (0.14, 0.15)) for n in range(3)] + [(n, b"b", (0.85, 0.86)) for n in range(3)])
    outside = _images([(n, b"c", (0.14, 0.151)) for n in range(3)] + [(n, b"d", (0.849, 0.86)) for n in range(3)])
    assert repeated_images(inside) == set(range(6))
    assert repeated_images(outside) == set()


def test_text_keeps_the_12_percent_band():

    lines = _texts(_on_pages("Cabeçalho", THIN_RULE, range(4)) + _on_pages("Rodapé", (0.86, 0.87), range(4)))
    assert repeated_texts(lines, page_count=4) == set()
