"""PDF de entrada na interface gráfica: o que foi retirado como elemento
repetido de página aparece na linha de status e no detalhe do arquivo.

A parte pura (``gui_model``) roda sem janela; a parte de eventos cria uma
janela Tk real, oculta, e é pulada sem display.
"""

from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.gui_model import (
    DISCARDED_HEADER,
    build_view,
    discarded_lines,
    page_ranges,
    segments_text,
)
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.messages import discarded_message
from exercise_formatter.pipeline.pipeline import run_file

PDF = Path(__file__).parent.parent / "fixtures" / "pdf"
REPEATED = PDF / "test_repeated_elements.pdf"




@pytest.mark.parametrize(
    "pages,expected",
    [
        ([1], "1"),
        ([1, 2, 3], "1–3"),
        ([1, 2, 3, 5, 7, 8], "1–3, 5, 7–8"),
        ([5, 3, 4, 3], "3–5"),
        ([], ""),
    ],
)
def test_page_ranges(pages, expected):
    assert page_ranges(pages) == expected


def test_one_line_per_discarded_element():
    entries = [
        {"kind": "header_footer", "count": 52, "normalized": "Thiago Silva", "example": "Thiago Silva", "pages": list(range(1, 53))},
        {"kind": "header_footer", "count": 3, "normalized": "# / #", "example": "1 / 52", "pages": [1, 2, 4]},
        {"kind": "page_number", "count": 2, "normalized": "#", "example": "1 ", "pages": [1, 2]},
        {"kind": "decorative_image", "count": 3, "image": "page1_image0.png", "pages": [1, 2, 3]},
    ]

    assert discarded_lines(entries) == (
        'cabeçalho/rodapé ×52: "Thiago Silva" — página(s) 1–52',
        'cabeçalho/rodapé ×3: "1 / 52" (forma "# / #") — página(s) 1–2, 4',
        'número de página ×2: "1" (forma "#") — página(s) 1–2',
        "imagem decorativa ×3: imagem page1_image0.png — página(s) 1–3",
    )


def test_the_view_lists_what_was_discarded_and_the_file_detail_ends_with_it():
    view = build_view(document_to_dict(run_file(REPEATED)))

    assert len(view.discarded) == 5
    detail = segments_text(view.file_detail_segments)
    assert detail.startswith(DISCARDED_HEADER)
    assert '"Prof. Fulano de Tal"' in detail
    assert "imagem decorativa ×4" in detail


def test_with_a_preamble_the_file_detail_is_the_preamble_then_the_list():
    payload = document_to_dict(run_file(REPEATED))
    payload["preamble"] = {"blocks": [{"type": "text", "text": "Cabeçalho da prova"}]}
    view = build_view(payload)

    assert segments_text(view.file_detail_segments).startswith("Cabeçalho da prova\n\n" + DISCARDED_HEADER)


def test_nothing_discarded_leaves_the_file_detail_as_the_preamble():
    view = build_view(document_to_dict(run_file(PDF / "test_basic.pdf")))

    assert view.discarded == ()
    assert view.file_detail_segments == view.preamble_segments




def _process(app, path):
    pytest.importorskip("tkinter")
    app.open_path(str(path))
    app.root.update()


def test_a_pdf_is_processed_in_the_window(gui_app):
    _process(gui_app, PDF / "test_basic.pdf")

    assert [gui_app.table.set(i, "numero") for i in gui_app.table.get_children()] == ["1", "2"]


def test_the_status_line_says_what_was_read_and_the_warnings_panel_what_was_discarded(gui_app):
    _process(gui_app, REPEATED)

    assert gui_app.status_var.get().startswith("test_repeated_elements.pdf: 4 exercício(s)")
    assert discarded_message(run_file(REPEATED).discarded) in " ".join(gui_app.controller.warnings())
    assert gui_app.warnings_button.cget("text").endswith("(1)")


def test_selecting_the_file_shows_the_discarded_elements(gui_app):
    _process(gui_app, REPEATED)
    gui_app.files_tree.selection_set("1")
    gui_app.root.update()

    detail = gui_app.file_detail_text.get("1.0", "end-1c")
    assert DISCARDED_HEADER in detail
    assert '"Lista de Fisica - Ondas"' in detail


def test_there_is_no_discard_notice_when_nothing_was_discarded(gui_app):
    _process(gui_app, PDF / "test_basic.pdf")

    assert "elemento(s) repetido(s)" not in " ".join(gui_app.controller.warnings())
