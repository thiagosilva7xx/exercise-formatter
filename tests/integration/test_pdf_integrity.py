"""Invariantes de conteúdo para *qualquer* PDF, sobre todos os fixtures."""

import re
import unicodedata
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import ImageRun
from exercise_formatter.extraction.pdf import PdfExtractor
from exercise_formatter.extraction.pdf_page_elements import normalize
from exercise_formatter.parsing.docx_parser import (
    INLINE_OBJECT_PLACEHOLDER,
    document_text,
    parse_docx_document_full,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf"
READABLE = sorted(
    p.name
    for p in FIXTURES.glob("*.pdf")
    if p.name not in {"test_scanned.pdf", "test_encrypted.pdf"} and not p.name.endswith("_word.pdf")
)
WORD = ["test_exam_word.pdf", "test_mixed_styles_word.pdf"]


def _path(request, filename: str) -> Path:
    if filename in WORD:
        return request.getfixturevalue("word_pdfs")[filename.removesuffix("_word.pdf")]
    return FIXTURES / filename


def _source(path: Path):

    lines, images = [], []
    with pymupdf.open(path) as doc:
        for page in doc:
            for block in page.get_text("dict")["blocks"]:
                if block.get("type") == 1:
                    images.append(page.number + 1)
                    continue
                for line in block["lines"]:
                    lines.append((page.number + 1, "".join(s["text"] for s in line["spans"])))
    return lines, images


def _compact(text: str) -> str:
    return "".join(text.split())


_NEGATED = dict(zip("≠≮≯≰≱∉∌⊄⊅⊈⊉≢≉≁≄≇∤∦⊀⊁⊬", "=<>≤≥∈∋⊂⊃⊆⊇≡≈∼≃≅|∥≺≻⊢"))


_T1_RESTORED = {
    0x10: "“", 0x11: "”", 0x15: "–", 0x16: "—",
    0x1B: "ff", 0x1C: "fi", 0x1D: "fl", 0x1E: "ffi", 0x1F: "ffl",
}
RESTORED_FIXTURES = {"test_font_codes.pdf"}


def _canonical(text: str) -> str:
    out = []
    for char in text.replace("\u0338", ""):
        name = unicodedata.name(char, "")
        if name.startswith(("DOUBLE-STRUCK CAPITAL ", "MATHEMATICAL DOUBLE-STRUCK CAPITAL ")):
            char = name[-1]
        out.append(_NEGATED.get(char, char))
    return "".join(out)


_XML_FORBIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _unmapped(document) -> list[str]:

    return [
        run.text[offset]
        for paragraph in document.paragraphs
        for run in paragraph.runs
        if not isinstance(run, ImageRun)
        for offset in run.unmapped_offsets
    ]


def test_there_are_pdf_fixtures_to_check():
    assert "test_repeated_elements.pdf" in READABLE and len(READABLE) >= 5


@pytest.mark.parametrize("filename", READABLE + WORD)
def test_lost_text_is_exactly_what_was_discarded(request, filename):
    path = _path(request, filename)
    lines, _ = _source(path)
    document = PdfExtractor(path).extract()

    texts = [e for e in document.discarded if e.normalized is not None]
    recorded = Counter((page, e.normalized) for e in texts for page in e.pages)
    assert not recorded - Counter((page, normalize(text)) for page, text in lines)
    for element in texts:
        assert normalize(element.example) == element.normalized
        assert (element.pages[0], element.example) in lines

    remaining = recorded.copy()
    kept = []
    for page, text in lines:
        key = (page, normalize(text))
        if remaining[key]:
            remaining[key] -= 1
        else:
            kept.append(text)

    original = replace(
        document,
        paragraphs=[replace(p, runs=[r for r in p.runs if not getattr(r, "generated", False)]) for p in document.paragraphs],
    )
    flat = document_text(original).replace(INLINE_OBJECT_PLACEHOLDER, "")
    kept_text = "".join(kept)
    if filename in RESTORED_FIXTURES:
        kept_text = kept_text.translate(_T1_RESTORED)
    source = _canonical(_compact(_XML_FORBIDDEN.sub("\ufffd", kept_text)))
    in_flow = _in_flow_regions(document)
    if not in_flow:
        assert source == _canonical(_compact(flat))
        assert _unmapped(document) == ["\ufffd"] * (len(_XML_FORBIDDEN.findall(kept_text)) + kept_text.count("\ufffd"))
        return
    regions_text = "".join(document.regions[r].text for r in in_flow)
    assert Counter(source) == Counter(_canonical(_compact(flat) + _compact(regions_text)))
    assert set(_unmapped(document)) <= {"\ufffd"}


def _in_flow_regions(document) -> list[str]:

    return [
        run.region
        for paragraph in document.paragraphs
        for run in paragraph.runs
        if isinstance(run, ImageRun) and run.region is not None
    ]


@pytest.mark.parametrize("filename", READABLE + WORD)
def test_lost_images_are_exactly_the_discarded_ones(request, filename):
    path = _path(request, filename)
    _, images = _source(path)
    document = PdfExtractor(path).extract()

    discarded = sum(len(e.pages) for e in document.discarded if e.image is not None)
    in_text = sum(isinstance(run, ImageRun) and run.region is None for p in document.paragraphs for run in p.runs)

    assert in_text == len(images) - discarded
    assert document_text(document).count(INLINE_OBJECT_PLACEHOLDER) == in_text + len(_in_flow_regions(document))
    for element in document.discarded:
        if element.image is not None:
            assert element.image in document.images


@pytest.mark.parametrize("filename", READABLE + WORD)
def test_the_kept_text_is_covered_by_preamble_exercises_and_sections(request, filename):

    document = PdfExtractor(_path(request, filename)).extract()
    exercises, preamble, sections = parse_docx_document_full(document)
    text = document_text(document)

    pieces = [(e.position.start_offset, e.position.end_offset) for e in exercises]
    pieces += [(s.position.start_offset, s.position.end_offset) for s in sections]
    first = min((start for start, _ in pieces), default=len(text))
    if preamble is None:
        assert not text[:first].strip()
    else:
        assert (preamble.position.start_offset, preamble.position.end_offset) == (0, first)
    cursor = first
    for start, end in sorted(pieces):
        assert start == cursor, (start, cursor)
        cursor = end
    assert cursor == len(text) or not pieces
    for exercise in exercises:
        assert exercise.raw_text == text[exercise.position.start_offset:exercise.position.end_offset]
