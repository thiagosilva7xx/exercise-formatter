"""Exercício vazio e U+FFFD: nenhum passa sem aviso.

No roteiro de LaTeX de validação, os exercícios "sem conteúdo ou só com subitens"
eram de três tipos: "Exercício 5." sozinho na linha, com os subitens (a), (b), (c)
logo abaixo (um exercício de partes, sem enunciado comum); um "81." ou "100." — o
denominador de uma fração, que o parser lê como marcador de exercício; e um
exercício só de imagem. Os três já tinham aviso ("enunciado vazio", ou o da
imagem), e este arquivo os fixa. O que faltava: o U+FFFD que o **próprio MuPDF**
devolve para um glifo sem Unicode (só o que a leitura trocava era contado), e o
U+FFFD que está no texto de uma região recortada, que não está no fluxo.
"""

import pytest

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, Region, RegionKind, RegionMode
from exercise_formatter.parsing.docx_parser import (
    parse_docx_document,
    region_unmapped_issue,
    unmapped_characters_issue,
)

FFFD = "�"


def _paragraphs(*texts):
    return [RawParagraph(runs=[RawRun(text=t)]) for t in texts]




def test_an_exercise_marker_alone_with_its_parts_below_has_a_warning():

    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=_paragraphs(
        "Exercício 5.", "(a) De acordo com a definição, desenhe", "(b) Quais pontos pertencem",
        "Exercício 6. Calcule x", "a) 1", "b) 2",
    )))
    assert exercises[0].statement.blocks == [] or "".join(b.text for b in exercises[0].statement.blocks) == ""
    assert any("enunciado vazio" in issue for issue in exercises[0].issues)
    assert exercises[0].confidence == Confidence.LOW


def test_a_fraction_denominator_read_as_a_marker_is_an_empty_exercise_with_a_warning():

    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=_paragraphs(
        "5. Pontos do conjunto", "a) 1", "b) 2", "81.", "6. Seguinte", "a) 1", "b) 2",
    )))
    [empty] = [e for e in exercises if e.identifier == "81"]
    assert any("enunciado vazio" in i for i in empty.issues) and any("fora de sequência" in i for i in empty.issues)
    assert empty.confidence == Confidence.LOW


def test_an_exercise_with_nothing_at_all_has_a_warning():
    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=_paragraphs(
        "1. Primeiro", "a) 1", "b) 2", "2.", "3. Terceiro", "a) 1", "b) 2",
    )))
    assert exercises[1].raw_text.strip() == "2." and exercises[1].issues




def test_a_replacement_character_that_the_pdf_already_has_is_counted():

    from exercise_formatter.extraction.pdf import _pdf_span

    span = _pdf_span({"font": "Helvetica", "text": f"a{FFFD}b\x1f"})
    assert span.text == f"a{FFFD}b{FFFD}" and span.unmapped_offsets == (1, 3)


def test_a_native_replacement_character_gets_the_exercise_warning():
    from exercise_formatter.extraction.pdf import _ImageCollector, _extract_paragraphs

    block = {"type": 0, "lines": [
        {"bbox": (72, 200, 300, 212), "spans": [{"text": f"1. Some{FFFD}e{FFFD} x", "font": "Helvetica"}]},
        {"bbox": (72, 220, 300, 232), "spans": [{"text": "a) 1", "font": "Helvetica"}]},
        {"bbox": (72, 240, 300, 252), "spans": [{"text": "b) 2", "font": "Helvetica"}]},
    ]}
    paragraphs, _, _ = _extract_paragraphs([(800, [block], {})], _ImageCollector())
    [exercise], _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=paragraphs))

    assert unmapped_characters_issue(2) in exercise.issues
    assert exercise.confidence == Confidence.MEDIUM


def _region(text):
    return Region(RegionKind.FORMULA, RegionMode.DISPLAY, 1, (0, 0, 10, 10), text, text, "r1")


def test_a_replacement_character_in_the_text_of_a_region_gets_a_warning():
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="1. Calcule "), ImageRun(image="r1", region="r1")]),
            *_paragraphs("a) 1", "b) 2"),
        ],
        regions={"r1": _region(f"f(n) = {FFFD}\n{FFFD}")},
    )
    [exercise], _ = parse_docx_document(document)

    assert region_unmapped_issue(2) in exercise.issues
    assert exercise.confidence == Confidence.MEDIUM


def test_a_region_without_the_character_adds_no_such_warning():
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[RawParagraph(runs=[RawRun(text="1. Calcule "), ImageRun(image="r1", region="r1")]), *_paragraphs("a) 1", "b) 2")],
        regions={"r1": _region("f(n) = 1")},
    )
    [exercise], _ = parse_docx_document(document)
    assert not any("recortes de região" in i for i in exercise.issues)


def test_an_inline_region_is_not_counted_twice():

    from exercise_formatter.domain.models import RegionMode as Mode

    inline = Region(RegionKind.FORMULA, Mode.INLINE, 1, (0, 0, 10, 10), f"x{FFFD}", f"x{FFFD}", "r1")
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="1. Seja "), RawRun(text=f"x{FFFD}", unmapped_offsets=(1,), region="r1")]),
            *_paragraphs("a) 1", "b) 2"),
        ],
        regions={"r1": inline},
    )
    [exercise], _ = parse_docx_document(document)
    assert unmapped_characters_issue(1) in exercise.issues
    assert not any("recortes de região" in i for i in exercise.issues)


def test_the_preamble_counts_the_region_replacement_characters_too():
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="Teoria "), ImageRun(image="r1", region="r1")]),
            *_paragraphs("1. Primeiro", "a) 1", "b) 2"),
        ],
        regions={"r1": _region(f"{FFFD}{FFFD}{FFFD}")},
    )
    _, preamble = parse_docx_document(document)
    assert region_unmapped_issue(3) in preamble.issues


def test_an_inline_region_in_the_preamble_is_not_counted_twice_either():
    inline = Region(RegionKind.FORMULA, RegionMode.INLINE, 1, (0, 0, 10, 10), f"x{FFFD}", f"x{FFFD}", "r1")
    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="Seja "), RawRun(text=f"x{FFFD}", unmapped_offsets=(1,), region="r1")]),
            *_paragraphs("1. Primeiro", "a) 1", "b) 2"),
        ],
        regions={"r1": inline},
    )
    _, preamble = parse_docx_document(document)
    assert unmapped_characters_issue(1) in preamble.issues
    assert not any("recortes de região" in i for i in preamble.issues)
