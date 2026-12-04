"""O texto de uma região **display** (fórmula em destaque ou figura) fica no JSON e no lugar da imagem quando se exporta
com texto (``--math text``, ``--no-figures``). Se esse texto tem U+FFFD ou caracteres restaurados por tabela de fonte,
o exercício diz isso (confiança média). Em modo imagem a troca é irrelevante (a imagem mostra o glifo real), e
a fórmula **inline**, cujo texto já está no fluxo, não é contada duas vezes."""

import pytest

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, ExerciseDocument, Region, RegionKind, RegionMode
from exercise_formatter.parsing.docx_parser import (
    parse_docx_document,
    region_restored_issue,
    region_unmapped_issue,
    restored_characters_issue,
)
from exercise_formatter.pipeline.json_export import document_to_dict

FFFD = "�"


def _region(kind=RegionKind.FORMULA, mode=RegionMode.DISPLAY, text="x", restored=()):
    return Region(kind, mode, 1, (0, 0, 10, 10), text, text, "r1", restored=tuple(restored))


def _paragraphs(*lines):
    return [RawParagraph(runs=[RawRun(text=line)]) for line in lines]


def _document(region, lead="1. Calcule "):
    return RichRawDocument(
        source_path="x.pdf",
        paragraphs=[RawParagraph(runs=[RawRun(text=lead), ImageRun(image="r1", region="r1")]), *_paragraphs("a) 1", "b) 2")],
        regions={"r1": region},
    )


@pytest.mark.parametrize("kind", [RegionKind.FORMULA, RegionKind.FIGURE])
def test_a_display_region_with_restored_characters_flags_the_exercise(kind):
    [exercise], _ = parse_docx_document(_document(_region(kind, text="Veri fica", restored=["fi", "—"])))
    assert region_restored_issue(["fi", "—"]) in exercise.issues
    assert exercise.confidence == Confidence.MEDIUM


@pytest.mark.parametrize("kind", [RegionKind.FORMULA, RegionKind.FIGURE])
def test_a_display_region_with_a_replacement_character_flags_the_exercise(kind):
    [exercise], _ = parse_docx_document(_document(_region(kind, text=f"f(n) = {FFFD}")))
    assert region_unmapped_issue(1) in exercise.issues and exercise.confidence == Confidence.MEDIUM


def test_the_restored_message_is_the_font_table_one_with_the_region_context():
    assert region_restored_issue(["fi"]).startswith(restored_characters_issue(["fi"])) and "recortes de região" in region_restored_issue(["fi"])


def test_a_clean_region_adds_neither_warning():
    [exercise], _ = parse_docx_document(_document(_region(text="f(n) = 1")))
    assert not any("recortes de região" in i for i in exercise.issues)


def test_an_inline_region_is_not_counted_by_the_region_warning():
    inline = _region(mode=RegionMode.INLINE, text="x", restored=["fi"])
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="1. Seja "), RawRun(text="x", restored=("fi",), region="r1")]),
            *_paragraphs("a) 1", "b) 2"),
        ],
        regions={"r1": inline},
    )
    [exercise], _ = parse_docx_document(document)
    assert exercise.issues == [restored_characters_issue(["fi"])]


def test_the_preamble_counts_the_restored_characters_of_a_display_region():
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[RawParagraph(runs=[RawRun(text="Teoria "), ImageRun(image="r1", region="r1")]), *_paragraphs("1. Primeiro", "a) 1", "b) 2")],
        regions={"r1": _region(restored=["ffi"])},
    )
    _, preamble = parse_docx_document(document)
    assert region_restored_issue(["ffi"]) in preamble.issues


def test_the_exercise_has_the_warning_in_the_json_and_the_text_mode_word_has_the_region_text(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import ExamLayout, write_docx

    region = _region(RegionKind.FIGURE, text=f"rótulo {FFFD} e fi", restored=["fi"])
    exercises, preamble = parse_docx_document(_document(region))
    document = ExerciseDocument(source_path="x.pdf", source_format="pdf", exercises=exercises, preamble=preamble, regions={"r1": region})

    issues = document_to_dict(document)["exercises"][0]["issues"]
    assert region_unmapped_issue(1) in issues and region_restored_issue(["fi"]) in issues

    target = tmp_path / "texto.docx"
    write_docx(document, target, ExamLayout(figures=False))
    assert f"rótulo {FFFD} e fi" in "\n".join(p.text for p in docx.Document(str(target)).paragraphs)


def test_the_region_spans_carry_what_the_font_table_restored():
    pytest.importorskip("pymupdf")
    from exercise_formatter.extraction import pdf as pdf_module

    block = {"type": 0, "lines": [{"bbox": (0, 0, 50, 10), "spans": [
        {"text": "Verificacao", "bbox": (0, 0, 40, 10), "font": "Arial", "size": 10, "origin": (0, 8), "restored": ("fi",)},
        {"text": " ok", "bbox": (40, 0, 50, 10), "font": "Arial", "size": 10, "origin": (40, 8)},
    ]}]}
    (line,) = pdf_module._region_lines(0, [block], set(), False)
    assert [span.restored for span in line.spans] == [("fi",), ()]
