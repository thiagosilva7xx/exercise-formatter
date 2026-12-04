"""Queda elegante para imagem: a fórmula inline cujo texto não resolveu bem.

Em modo automático, uma linha inline com U+FFFD, peças empilhadas, uma peça da CMEX10 ou um
símbolo de fonte matemática sem mapeamento sai como a imagem da linha inteira; a que
resolveu bem continua texto. O texto fica no JSON e no texto alternativo, e cada troca
tem aviso e confiança média.
"""

import sys
import zipfile
from pathlib import Path

import pytest

from exercise_formatter.domain.models import (
    Confidence,
    Region,
    RegionKind,
    RegionMode,
    TextBlock,
)
from exercise_formatter.extraction import pdf_regions
from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, _inline_as_image
from exercise_formatter.parsing.docx_parser import _unresolved_inline, unresolved_inline_issue

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_inline_fallback.pdf"


def _span(text, is_math=False, big=False):
    return pdf_regions.Span(text, (0.0, 0.0, 1.0, 1.0), is_math, big)



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction import pdf as pdf_module  # noqa: E402


def test_clean_spans_are_resolved():
    assert pdf_module.unresolved_reasons([_span("x + y = z", True), _span(" e ", False)], stacked=False) == ()


def test_a_replacement_character_is_unresolved():
    reasons = pdf_module.unresolved_reasons([_span("x + �", True)], stacked=False)
    assert reasons == (pdf_module.UNRESOLVED_REPLACEMENT,)
    assert pdf_module.unresolved_reasons([_span("texto �", False)], stacked=False) == reasons


def test_a_stacked_structure_is_unresolved():
    assert pdf_module.unresolved_reasons([_span("1", True)], stacked=True) == (pdf_module.UNRESOLVED_STACKED,)


def test_a_big_symbol_piece_is_unresolved():
    assert pdf_module.unresolved_reasons([_span("X", True, big=True)], stacked=False) == (
        pdf_module.UNRESOLVED_BIG_SYMBOL,
    )


def test_a_private_use_symbol_in_a_math_font_is_unresolved_but_not_in_plain_text():
    assert pdf_module.unresolved_reasons([_span("", True)], stacked=False) == (pdf_module.UNRESOLVED_UNMAPPED,)
    assert pdf_module.unresolved_reasons([_span("", False)], stacked=False) == ()


def test_every_reason_is_reported_in_order():
    spans = [_span("�", True, big=True)]
    assert pdf_module.unresolved_reasons(spans, stacked=True) == (
        pdf_module.UNRESOLVED_REPLACEMENT,
        pdf_module.UNRESOLVED_STACKED,
        pdf_module.UNRESOLVED_BIG_SYMBOL,
        pdf_module.UNRESOLVED_UNMAPPED,
    )


def test_the_big_symbol_font_is_cmex_only():
    assert pdf_module._is_big_symbol({"font": "ABCDEF+CMEX10"})
    assert pdf_module._is_big_symbol({"font": "cmex7"})
    assert not pdf_module._is_big_symbol({"font": "CMSY10"})
    assert not pdf_module._is_big_symbol({})


def test_a_marker_cut_keeps_the_big_symbol_flag():
    line = pdf_regions.Line(
        (0, 0), (0, 0, 20, 10), (pdf_regions.Span("a) X", (0.0, 0.0, 20.0, 10.0), True, True),)
    )
    marker = pdf_regions.leading_marker(line)
    assert [span.big_symbol for span in marker.split(line)[1]] == [True]




def _region(unresolved=()):
    return Region(
        kind=RegionKind.FORMULA, mode=RegionMode.INLINE, page=1, bbox=(0, 0, 1, 1), text="x", alt_text="x",
        image="i", unresolved=unresolved,
    )


def test_the_writer_decision_table():
    bad, good = _region(("U+FFFD",)), _region()
    for math, region, expected in (
        (MathDisplay.AUTO, bad, True), (MathDisplay.AUTO, good, False),
        (MathDisplay.TEXT, bad, False), (MathDisplay.TEXT, good, False),
        (MathDisplay.IMAGES, bad, True), (MathDisplay.IMAGES, good, True),
    ):
        assert _inline_as_image(region, ExamLayout(math=math)) is expected, (math, region.unresolved)




def test_the_issue_counts_the_regions_and_the_reasons():
    found = [_region(("U+FFFD", "estrutura empilhada")), _region(("estrutura empilhada",))]
    message = unresolved_inline_issue(found)
    assert message.startswith("2 fórmula(s) inline com texto não resolvido [U+FFFD (1), estrutura empilhada (2)]")
    assert "imagem" in message and "JSON" in message


def test_each_region_is_counted_once_however_many_blocks_point_to_it():
    regions = {"r1": _region(("U+FFFD",)), "r2": _region()}
    blocks = [TextBlock(text="a", region="r1"), TextBlock(text="b", region="r1"), TextBlock(text="c", region="r2"),
              TextBlock(text="d")]
    assert _unresolved_inline(blocks, regions) == [regions["r1"]]



docx = pytest.importorskip("docx")

from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _export(document, tmp_path, **options):
    target = tmp_path / "prova.docx"
    write_docx(document, target, ExamLayout(**options))
    return docx.Document(str(target)), target


def _alt_texts(opened):
    return [shape._inline.docPr.get("descr") for shape in opened.inline_shapes]


def _text(opened):
    return "\n".join(p.text for p in opened.paragraphs)


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture
    from exercise_formatter.extraction.pdf import PdfExtractor

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_inline_fallback_document().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(FIXTURE).extract()
    assert new.paragraphs == old.paragraphs and new.regions == old.regions


def test_each_fixture_region_has_its_reason():
    document = run_file(FIXTURE)
    assert [(r.mode, r.unresolved) for r in document.regions.values()] == [
        (RegionMode.INLINE, ()),
        (RegionMode.INLINE, ("estrutura empilhada",)),
        (RegionMode.INLINE, ("peça de fonte matemática",)),
        (RegionMode.INLINE, ("U+FFFD",)),
    ]


def test_automatic_turns_only_the_unresolved_lines_into_images(tmp_path):
    document = run_file(FIXTURE)
    opened, _ = _export(document, tmp_path)

    regions = list(document.regions.values())
    assert _alt_texts(opened) == [r.alt_text for r in regions[1:]]
    text = _text(opened)
    assert "Se x + y = z + 2w - 3 entao a conta fecha." in text
    for gone in ("A media vale", "A soma", "O valor"):
        assert gone not in text


def test_the_text_of_a_replaced_line_stays_in_the_alt_text_and_the_json(tmp_path):
    document = run_file(FIXTURE)
    opened, _ = _export(document, tmp_path)

    assert "�" in _alt_texts(opened)[2]
    payload = document_to_dict(document)
    assert [payload["regions"][key]["unresolved"] for key in sorted(payload["regions"])] == [
        [], ["estrutura empilhada"], ["peça de fonte matemática"], ["U+FFFD"],
    ]
    assert "�" in payload["regions"]["region4"]["text"]
    texts = ["".join(b["text"] for b in e["statement"]["blocks"] if b["type"] == "text") for e in payload["exercises"]]
    assert "O valor x + � = z + 2w resta." in texts[3]


def test_text_only_and_images_modes_are_unchanged(tmp_path):
    document = run_file(FIXTURE)
    only_text, _ = _export(document, tmp_path, math="text")
    assert len(only_text.inline_shapes) == 0 and "A soma" in _text(only_text)
    images, _ = _export(document, tmp_path, math="images")
    assert len(images.inline_shapes) == 4


def test_no_replaced_line_leaves_a_replacement_character_in_the_displayed_text(tmp_path):
    document = run_file(FIXTURE)
    opened, _ = _export(document, tmp_path)
    assert "�" not in _text(opened)


def test_each_replacement_is_an_issue_with_medium_confidence():
    document = run_file(FIXTURE)
    resolved, *unresolved = document.exercises
    assert not any("não resolvido" in issue for issue in resolved.issues)
    for exercise, region in zip(unresolved, list(document.regions.values())[1:]):
        assert unresolved_inline_issue([region]) in exercise.issues
        assert exercise.confidence is Confidence.MEDIUM


def test_the_word_file_opens_with_the_images(tmp_path):
    _, target = _export(run_file(FIXTURE), tmp_path)
    with zipfile.ZipFile(target) as package:
        assert sum(name.startswith("word/media/") for name in package.namelist()) == 3


def test_an_unresolved_line_in_the_preamble_is_flagged_there():
    from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
    from exercise_formatter.parsing.docx_parser import parse_docx_document_full

    region = _region(("estrutura empilhada",))
    paragraphs = [
        RawParagraph(runs=[RawRun(text="Prova de x + y", region="r1")], page=1),
        RawParagraph(runs=[RawRun(text="1. Primeiro")], page=1),
    ]
    document = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, regions={"r1": region})
    exercises, preamble, _ = parse_docx_document_full(document)

    assert preamble.issues == [unresolved_inline_issue([region])]
    assert exercises[0].issues == []


def test_an_unresolved_line_in_an_alternative_is_counted_in_its_exercise():
    from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
    from exercise_formatter.parsing.docx_parser import parse_docx_document_full

    region = _region(("U+FFFD",))
    paragraphs = [
        RawParagraph(runs=[RawRun(text="1. Qual?")], page=1),
        RawParagraph(runs=[RawRun(text="a) x + y", region="r1")], page=1),
        RawParagraph(runs=[RawRun(text="b) z")], page=1),
    ]
    document = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, regions={"r1": region})
    exercises, _, _ = parse_docx_document_full(document)

    assert exercises[0].issues == [unresolved_inline_issue([region])]
    assert exercises[0].confidence is Confidence.MEDIUM


def test_two_unresolved_lines_of_one_exercise_are_counted_together():
    from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
    from exercise_formatter.parsing.docx_parser import parse_docx_document_full

    first, second = _region(("U+FFFD",)), _region(("estrutura empilhada",))
    paragraphs = [
        RawParagraph(runs=[RawRun(text="1. Sejam", region="r1"), RawRun(text=" x", region="r1")], page=1),
        RawParagraph(runs=[RawRun(text="e y", region="r2")], page=1),
    ]
    document = RichRawDocument(source_path="x.pdf", paragraphs=paragraphs, regions={"r1": first, "r2": second})
    exercises, _, _ = parse_docx_document_full(document)

    assert exercises[0].issues == [unresolved_inline_issue([first, second])]
    assert exercises[0].issues[0].startswith("2 fórmula(s) inline")
