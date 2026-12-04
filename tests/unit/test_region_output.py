"""Saída dos recortes de região (etapa 4): como as fórmulas e figuras
recortadas de um PDF vão para o Word (e daí para o PDF), conforme as opções
``ExamLayout.math`` e ``ExamLayout.figures`` — no gerador, na CLI e na GUI."""

import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx")
pymupdf = pytest.importorskip("pymupdf")

import docx  # noqa: E402

from exercise_formatter.domain.models import (  # noqa: E402
    Exercise,
    ExerciseDocument,
    ExerciseType,
    ImageBlock,
    Region,
    RegionKind,
    RegionMode,
    SourcePosition,
    Statement,
    TextBlock,
)
from exercise_formatter.gui_model import MATH_CHOICES, math_from_choice  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, write_docx  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
FORMULAS = FIXTURES / "pdf" / "test_formula_regions.pdf"
FIGURES = FIXTURES / "pdf" / "test_vector_figures.pdf"


def _export(document, tmp_path, **options):
    target = tmp_path / "prova.docx"
    write_docx(document, target, ExamLayout(**options))
    return docx.Document(str(target)), target


def _alt_texts(opened) -> list[str]:
    return [shape._inline.docPr.get("descr") for shape in opened.inline_shapes]


def _text(opened) -> str:
    return "\n".join(p.text for p in opened.paragraphs)




def test_the_defaults_are_automatic_and_figures_as_images():
    layout = ExamLayout()
    assert (layout.math, layout.figures) == (MathDisplay.AUTO, True)


def test_the_math_option_accepts_its_text_and_refuses_anything_else():
    assert ExamLayout(math="images").math is MathDisplay.IMAGES
    with pytest.raises(ValueError):
        ExamLayout(math="latex")




def test_automatic_shows_display_formulas_as_images_with_alt_text(tmp_path):
    document = run_file(FORMULAS)
    opened, _ = _export(document, tmp_path)

    assert _alt_texts(opened) == [r.alt_text for r in document.regions.values()]
    assert document.regions["region2"].unresolved == ("estrutura empilhada",)
    text = _text(opened)
    assert "entao a media vale" not in text
    assert "n + 1" not in text
    assert "a) " in text and "b) " in text


def test_the_image_has_the_size_of_the_region_on_the_page(tmp_path):
    document = run_file(FORMULAS)
    opened, _ = _export(document, tmp_path)

    x0, _, x1, _ = document.regions["region1"].bbox
    assert opened.inline_shapes[0].width == round((x1 - x0) * 12700)


def test_text_only_writes_the_text_of_every_region(tmp_path):
    document = run_file(FORMULAS)
    opened, _ = _export(document, tmp_path, math="text")

    assert len(opened.inline_shapes) == 0
    text = _text(opened)
    assert "f(n) =\nn + 1\n2" in text and "x + y = 1" in text and "x = 2y + 3" in text


def test_images_turns_the_inline_formula_into_the_picture_of_its_line(tmp_path):
    document = run_file(FORMULAS)
    opened, _ = _export(document, tmp_path, math="images")

    inline = document.regions["region2"]
    assert inline.alt_text in _alt_texts(opened)
    assert len(opened.inline_shapes) == 4
    assert "entao a media vale" not in _text(opened)
    [line] = [s for s in opened.inline_shapes if s._inline.docPr.get("descr") == inline.alt_text]
    x0, _, x1, _ = inline.bbox
    assert line.width == round((x1 - x0) * 12700)




def test_figures_go_as_images_with_their_labels_as_alt_text(tmp_path):
    document = run_file(FIGURES)
    opened, _ = _export(document, tmp_path)

    alts = _alt_texts(opened)
    assert "P r1 (i)" in alts and "x 1 y 2" in alts


def test_without_figures_their_labels_go_as_text(tmp_path):
    document = run_file(FIGURES)
    opened, _ = _export(document, tmp_path, figures=False)

    assert "P r1 (i)" not in _alt_texts(opened) and "x 1 y 2" not in _alt_texts(opened)
    text = _text(opened)
    assert "P\nr1\n(i)" in text and "x\n1\ny\n2" in text


def test_figures_do_not_depend_on_the_math_option(tmp_path):
    document = run_file(FIGURES)
    opened, _ = _export(document, tmp_path, math="text")
    assert "P r1 (i)" in _alt_texts(opened)




def _wide_region_document() -> ExerciseDocument:
    import base64

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    from exercise_formatter.domain.models import DocumentImage

    position = SourcePosition(0, 1, 1, 1)
    region = Region(RegionKind.FIGURE, RegionMode.DISPLAY, 1, (50, 100, 550, 200), "eixo", "eixo", "crop.png")
    exercise = Exercise(
        identifier="1",
        exercise_type=ExerciseType.OPEN,
        statement=Statement(
            blocks=[ImageBlock(image="crop.png", width_emu=500 * 12700, height_emu=100 * 12700, region="region1")],
            position=position,
        ),
        alternatives=[],
        raw_text="",
        position=position,
    )
    return ExerciseDocument(
        source_path="x.pdf",
        source_format="pdf",
        exercises=[exercise],
        images={"crop.png": DocumentImage("crop.png", "image/png", png)},
        regions={"region1": region},
    )


def test_a_region_wider_than_the_column_is_shrunk_to_it(tmp_path):
    opened, _ = _export(_wide_region_document(), tmp_path, columns=2)
    [shape] = opened.inline_shapes
    assert shape.width < 500 * 12700
    assert shape.height == pytest.approx(shape.width / 5, rel=0.01)


@pytest.mark.parametrize("options", [{"math": "text"}, {"math": "images"}, {"figures": False}])
def test_a_document_without_regions_is_the_same_with_any_option(tmp_path, options):
    document = run_file(FIXTURES / "docx" / "test_mixed_styles.docx")
    _, default = _export(document, tmp_path)
    other = tmp_path / "outro.docx"
    write_docx(document, other, ExamLayout(**options))
    with zipfile.ZipFile(default) as a, zipfile.ZipFile(other) as b:
        assert a.read("word/document.xml") == b.read("word/document.xml")




def test_the_cli_passes_the_options_to_the_word(tmp_path):
    from exercise_formatter.cli import main

    target = tmp_path / "prova.docx"
    assert main([str(FORMULAS), "--output-docx", str(target), "--math", "images"]) == 0
    assert len(docx.Document(str(target)).inline_shapes) == 4

    assert main([str(FIGURES), "--output-docx", str(target), "--no-figures"]) == 0
    assert "P r1 (i)" not in _alt_texts(docx.Document(str(target)))


@pytest.mark.parametrize("option", [["--math", "text"], ["--figures"], ["--no-figures"]])
def test_the_cli_refuses_the_options_without_a_document_output(option, capsys):
    from exercise_formatter.cli import main

    with pytest.raises(SystemExit) as raised:
        main([str(FORMULAS), *option])
    assert raised.value.code == 2
    assert "só tem efeito com --output-docx ou --output-pdf" in capsys.readouterr().err




def test_the_math_choices_map_to_the_writer_values():
    assert MATH_CHOICES[0] == "automático"
    assert [math_from_choice(c) for c in MATH_CHOICES] == [m.value for m in MathDisplay]
    with pytest.raises(ValueError, match="fórmulas"):
        math_from_choice("tudo")


def test_the_window_has_the_controls_and_keeps_the_choices_as_export_options(gui_app):
    app = gui_app
    options = app.controller.options
    assert list(app.math_box["values"]) == list(MATH_CHOICES)
    assert (options.columns, options.math, options.figures) == (1, "auto", True)

    app.math_var.set("imagens")
    app.on_math_chosen()
    app.figures_var.set(False)
    app.on_options_changed()
    app.columns_var.set("2 colunas")
    app.on_columns_chosen()
    assert (options.columns, options.math, options.figures) == (2, "images", False)


def test_the_export_area_explains_the_math_and_figure_options(gui_app):
    from exercise_formatter.gui_model import FIGURES_HELP, MATH_HELP

    text = gui_app.math_help.cget("text")
    assert MATH_HELP in text and FIGURES_HELP in text


def test_the_word_export_of_the_window_uses_the_choices(gui_app, tmp_path):
    app = gui_app
    app.open_path(str(FORMULAS))
    app.controller.options.output_dir = str(tmp_path)
    app.math_var.set("só texto")
    app.on_math_chosen()
    app.generate()

    target = app.last_result.files[0].path
    assert len(docx.Document(target).inline_shapes) == 0
