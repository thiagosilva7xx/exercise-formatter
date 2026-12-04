"""Imagens desenhadas na tela, no lugar do texto ``[imagem]``.

Camada de apresentação: nada aqui muda o pipeline, o domínio ou o JSON — os
bytes já vinham da Etapa 2. O que se verifica é a decodificação e o
redimensionamento (parte pura, sem janela), e depois o desenho de fato num
``tk.Text``.

O fallback é a regra mais importante: se não der para desenhar, volta o
``[imagem]`` de antes. A tela nunca quebra por causa de uma figura.
"""

import io
import sys
from pathlib import Path

import pytest

from exercise_formatter.gui_model import (
    IMAGE_PLACEHOLDER,
    MAX_IMAGE_SIDE,
    ImageSegment,
    RenderedImage,
    TextSegment,
    blocks_segments,
    build_view,
    display_size,
    render_image,
    segments_text,
)
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.pipeline import run_file

FIXTURES = Path(__file__).parent.parent / "fixtures"
IMAGE_FIXTURE = FIXTURES / "docx" / "test_images.docx"

Image = pytest.importorskip("PIL.Image", reason="Pillow não instalado (extra 'gui')")


def make_image(fmt: str, size=(40, 30), color=(200, 30, 30), mode="RGB") -> bytes:

    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, format=fmt)
    return buffer.getvalue()




def test_small_images_are_not_enlarged():

    assert display_size(15, 37) == (15, 37)
    assert display_size(1, 1) == (1, 1)


def test_an_image_exactly_at_the_limit_is_untouched():
    assert display_size(MAX_IMAGE_SIDE, MAX_IMAGE_SIDE) == (MAX_IMAGE_SIDE, MAX_IMAGE_SIDE)
    assert display_size(MAX_IMAGE_SIDE, 10) == (MAX_IMAGE_SIDE, 10)


def test_a_large_image_is_reduced_to_the_limit_keeping_the_ratio():

    width, height = display_size(339, 660)

    assert max(width, height) == MAX_IMAGE_SIDE
    assert (width, height) == (164, 320)
    assert abs(width / height - 339 / 660) < 0.01


@pytest.mark.parametrize(
    "size,expected",
    [((640, 320), (320, 160)), ((320, 640), (160, 320)), ((1000, 1000), (320, 320))],
)
def test_the_longest_side_is_what_is_limited(size, expected):
    assert display_size(*size) == expected


def test_a_very_wide_image_keeps_at_least_one_pixel():

    width, height = display_size(2000, 3)

    assert (width, height) == (MAX_IMAGE_SIDE, 1)


def test_the_limit_is_configurable():
    assert display_size(800, 400, max_side=100) == (100, 50)


def test_degenerate_sizes_do_not_crash():
    assert display_size(0, 0) == (0, 0)
    assert display_size(-5, 10) == (-5, 10)




def test_a_png_is_decoded_to_a_png_at_its_own_size():
    rendered = render_image(make_image("PNG", size=(40, 30)))

    assert isinstance(rendered, RenderedImage)
    assert (rendered.width, rendered.height) == (40, 30)
    assert (rendered.original_width, rendered.original_height) == (40, 30)
    assert rendered.png.startswith(b"\x89PNG\r\n\x1a\n")


def test_a_jpeg_is_decoded_too():

    data = make_image("JPEG", size=(60, 45))

    assert data[:3] == b"\xff\xd8\xff"
    rendered = render_image(data)

    assert rendered is not None
    assert (rendered.width, rendered.height) == (60, 45)
    assert rendered.png.startswith(b"\x89PNG\r\n\x1a\n")


def test_tkinter_alone_cannot_read_the_jpeg_that_pillow_reads():

    tk = pytest.importorskip("tkinter")
    data = make_image("JPEG")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display")
    root.withdraw()
    try:
        with pytest.raises(tk.TclError):
            tk.PhotoImage(data=data, master=root)
        photo = tk.PhotoImage(data=render_image(data).png, master=root)
        assert (photo.width(), photo.height()) == (40, 30)
    finally:
        root.destroy()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "GIF", "BMP", "TIFF"])
def test_several_formats_are_decoded(fmt):
    rendered = render_image(make_image(fmt))

    assert rendered is not None
    assert rendered.png.startswith(b"\x89PNG\r\n\x1a\n")


def test_a_cmyk_jpeg_is_converted_instead_of_failing():

    rendered = render_image(make_image("JPEG", mode="CMYK", color=(0, 0, 0, 0)))

    assert rendered is not None


def test_a_large_image_is_resized_when_decoded():
    rendered = render_image(make_image("PNG", size=(800, 400)))

    assert (rendered.width, rendered.height) == (320, 160)
    assert (rendered.original_width, rendered.original_height) == (800, 400)




@pytest.mark.parametrize(
    "data",
    [b"", b"nao sou uma imagem", b"\x89PNG\r\n\x1a\n" + b"lixo" * 10, bytes(range(256))],
    ids=["vazio", "texto", "png_truncado", "bytes_aleatorios"],
)
def test_undecodable_data_returns_none_instead_of_raising(data):
    assert render_image(data) is None


def test_without_pillow_it_returns_none(monkeypatch):

    import exercise_formatter.gui_model as gui_model

    monkeypatch.setattr(gui_model, "Image", None)

    assert gui_model.render_image(make_image("PNG")) is None




def test_an_image_becomes_its_own_segment_between_the_texts():
    blocks = [
        {"type": "text", "text": "antes "},
        {"type": "image", "image": "word/media/image1.png"},
        {"type": "text", "text": " depois"},
    ]

    segments = blocks_segments(blocks)

    assert segments == (
        TextSegment("antes "),
        ImageSegment(key="word/media/image1.png"),
        TextSegment(" depois"),
    )


def test_neighbouring_texts_are_joined_into_one_segment():
    blocks = [
        {"type": "text", "text": "a"},
        {"type": "text", "text": "b"},
        {"type": "equation", "xml": "<m:oMath/>", "is_display": False},
        {"type": "image", "image": "x.png"},
    ]

    assert blocks_segments(blocks) == (
        TextSegment("ab[equação]"),
        ImageSegment(key="x.png"),
    )


def test_the_text_of_the_segments_is_what_it_always_was():

    segments = blocks_segments(
        [{"type": "text", "text": "a "}, {"type": "image", "image": "x.png"}]
    )

    assert segments_text(segments) == f"a {IMAGE_PLACEHOLDER}"


def test_the_view_keeps_text_and_segments_in_agreement():
    view = build_view(document_to_dict(run_file(IMAGE_FIXTURE)))

    assert view.preamble_text == segments_text(view.preamble_segments)
    for row in view.rows:
        assert row.detail == segments_text(row.detail_segments)
        assert row.statement.full_text == segments_text(row.statement.segments)
        for alternative in row.alternatives:
            assert alternative.full_text == segments_text(alternative.segments)


def test_the_view_carries_the_image_bytes_by_key():
    view = build_view(document_to_dict(run_file(IMAGE_FIXTURE)))

    assert set(view.images) == {"word/media/image1.png", "word/media/image2.gif"}
    assert view.images["word/media/image1.png"].startswith(b"\x89PNG")
    assert view.images["word/media/image2.gif"].startswith(b"GIF")

    chaves = {
        s.key for s in view.rows[0].detail_segments if isinstance(s, ImageSegment)
    }
    assert chaves == {"word/media/image1.png"}
    assert all(chave in view.images for chave in chaves)


def test_a_txt_has_no_images_to_draw():
    view = build_view(document_to_dict(run_file(FIXTURES / "txt" / "prova_completa_dot.txt")))

    assert view.images == {}
    assert not any(
        isinstance(s, ImageSegment) for row in view.rows for s in row.detail_segments
    )



tk = pytest.importorskip("tkinter", reason="sem Tkinter")

import exercise_formatter.gui as gui  # noqa: E402
import exercise_formatter.gui_controller as gui_controller  # noqa: E402


def _process(app, path):
    app.open_path(str(path))
    app.root.update()


def _select(app, ref="1:0"):
    app.table.selection_set(ref)
    app.root.update()


def _select_file(app, number="1"):
    app.files_tree.selection_set(number)
    app.root.update()


def _text(widget) -> str:
    return widget.get("1.0", "end-1c")


def _drawn(widget) -> int:

    return len(widget.image_names())


def test_images_are_drawn_in_the_detail_panel(gui_app):
    app = gui_app
    _process(app, IMAGE_FIXTURE)

    _select(app)

    assert _drawn(app.detail_text) == 3


def test_the_placeholder_is_replaced_by_the_drawing(gui_app):
    app = gui_app
    _process(app, IMAGE_FIXTURE)

    _select(app)

    assert IMAGE_PLACEHOLDER not in _text(app.detail_text)
    assert "Qual é o valor de" in _text(app.detail_text)


def test_images_are_drawn_in_the_file_panel(gui_app):
    app = gui_app
    _process(app, IMAGE_FIXTURE)

    _select_file(app)

    assert _drawn(app.file_detail_text) == 1
    assert IMAGE_PLACEHOLDER not in _text(app.file_detail_text)
    assert "PROVA COM IMAGENS" in _text(app.file_detail_text)


def test_an_alternative_that_is_only_an_image_is_a_segment_the_panel_draws(gui_app):
    app = gui_app
    _process(app, IMAGE_FIXTURE)

    segments = app.controller.detail_segments((1, 0))
    labels = [i for i, seg in enumerate(segments) if isinstance(seg, TextSegment) and seg.text.endswith("A) ")]
    assert labels and isinstance(segments[labels[0] + 1], ImageSegment)


def test_references_are_kept_alive(gui_app):

    import gc

    app = gui_app
    _process(app, IMAGE_FIXTURE)
    _select(app)

    assert len(app._photos[app.detail_text]) == 3
    gc.collect()
    app.root.update()

    assert _drawn(app.detail_text) == 3


def test_references_are_replaced_not_accumulated(gui_app):

    app = gui_app
    _process(app, IMAGE_FIXTURE)

    _select(app, "1:0")
    assert len(app._photos[app.detail_text]) == 3

    _select(app, "1:2")
    assert app._photos[app.detail_text] == []
    assert _drawn(app.detail_text) == 0

    for _ in range(5):
        _select(app, "1:1")
        _select(app, "1:0")
    assert len(app._photos[app.detail_text]) == 3


def test_the_same_image_is_decoded_once_per_document(gui_app, monkeypatch):

    chamadas = []
    original = gui_controller.render_image
    monkeypatch.setattr(
        gui_controller, "render_image", lambda data, *a, **k: chamadas.append(data) or original(data, *a, **k)
    )
    app = gui_app

    _process(app, IMAGE_FIXTURE)
    _select(app, "1:0")
    depois_do_primeiro = len(chamadas)
    _select(app, "1:1")
    _select(app, "1:0")

    assert depois_do_primeiro == 1
    assert len(chamadas) == 2


def _png_de_uma_cor(largura, altura, cor: bytes) -> bytes:
    import struct
    import zlib

    def chunk(tipo, dados):
        return (
            struct.pack(">I", len(dados))
            + tipo
            + dados
            + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
        )

    linhas = b"".join(b"\x00" + cor * largura for _ in range(altura))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(linhas))
        + chunk(b"IEND", b"")
    )


def test_the_same_key_in_two_documents_is_not_confused(gui_app, tmp_path):

    docx = pytest.importorskip("docx")
    from io import BytesIO

    app = gui_app
    outro = docx.Document()
    outro.add_paragraph("Outra prova")
    paragrafo = outro.add_paragraph()
    paragrafo.add_run("1. Veja ")
    paragrafo.add_run().add_picture(BytesIO(_png_de_uma_cor(4, 4, b"\xff\x00\x00")))
    outro.add_paragraph("a) sim")
    outro.add_paragraph("b) não")
    caminho = tmp_path / "outra.docx"
    outro.save(caminho)

    _process(app, IMAGE_FIXTURE)
    _process(app, caminho)
    chave = "word/media/image1.png"
    _select(app, "1:0")
    _select(app, "2:0")

    primeiro, segundo = app.controller._rendered[(1, chave)], app.controller._rendered[(2, chave)]
    assert primeiro is not None and segundo is not None
    assert (primeiro.width, primeiro.height) != (segundo.width, segundo.height)


def test_removing_a_document_drops_its_images(gui_app):
    app = gui_app
    _process(app, IMAGE_FIXTURE)
    _select_file(app)
    assert any(key[0] == 1 for key in app.controller._rendered)

    app.remove_selected_file()

    assert not any(key[0] == 1 for key in app.controller._rendered)
    assert app._photos[app.file_detail_text] == []


def test_processing_a_document_again_decodes_its_images_again(gui_app, monkeypatch):

    chamadas = []
    original = gui_controller.render_image
    monkeypatch.setattr(
        gui_controller, "render_image", lambda data, *a, **k: chamadas.append(data) or original(data, *a, **k)
    )
    app = gui_app

    _process(app, IMAGE_FIXTURE)
    _select_file(app)
    antes = len(chamadas)
    _process(app, IMAGE_FIXTURE)
    _select_file(app)

    assert antes > 0
    assert len(chamadas) == 2 * antes


def test_an_undecodable_image_falls_back_to_the_placeholder(gui_app, monkeypatch):

    monkeypatch.setattr(gui_controller, "render_image", lambda data, *a, **k: None)
    app = gui_app

    _process(app, IMAGE_FIXTURE)
    _select(app)
    _select_file(app)

    assert _drawn(app.detail_text) == 0
    assert _text(app.detail_text).count(IMAGE_PLACEHOLDER) == 3
    assert IMAGE_PLACEHOLDER in _text(app.file_detail_text)
    assert not app.dialogs.errors


def test_a_failure_creating_the_photo_falls_back_too(gui_app, monkeypatch):
    def explode(*args, **kwargs):
        raise tk.TclError("formato recusado pelo Tk")

    monkeypatch.setattr(gui.tk, "PhotoImage", explode)
    app = gui_app

    _process(app, IMAGE_FIXTURE)
    _select(app)

    assert _drawn(app.detail_text) == 0
    assert IMAGE_PLACEHOLDER in _text(app.detail_text)


def test_a_txt_draws_nothing_and_keeps_working(gui_app):
    app = gui_app
    _process(app, FIXTURES / "txt" / "prova_completa_dot.txt")
    _select(app)

    assert _drawn(app.detail_text) == 0
    assert "Qual é o maior bioma" in _text(app.detail_text)
