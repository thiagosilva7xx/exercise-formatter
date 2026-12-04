from __future__ import annotations

from pathlib import Path

from exercise_formatter.domain.models import ExerciseDocument
from exercise_formatter.extraction.docx import DocxExtractor
from exercise_formatter.extraction.pdf import PdfExtractor
from exercise_formatter.extraction.txt_extractor import extract_txt
from exercise_formatter.parsing.docx_parser import assign_region_kinds, parse_docx_document, parse_docx_document_full
from exercise_formatter.parsing.exercise_parser import invalid_xml_characters, parse_exercises, unmapped_characters_issue
from exercise_formatter.parsing.exercise_segmenter import (
    extract_preamble,
    segment_exercises,
)


def _note_invalid_in_preamble(preamble) -> None:
    if preamble is not None:
        count = invalid_xml_characters(preamble.blocks)
        if count:
            preamble.issues.append(unmapped_characters_issue(count))


def run(path: str | Path) -> ExerciseDocument:
    raw_document = extract_txt(path)
    blocks = segment_exercises(raw_document.text)
    exercises = parse_exercises(raw_document.text, blocks)
    preamble = extract_preamble(raw_document.text, blocks)
    _note_invalid_in_preamble(preamble)
    return ExerciseDocument(
        source_path=raw_document.source_path,
        source_format="txt",
        exercises=exercises,
        preamble=preamble,
    )


def run_docx(path: str | Path) -> ExerciseDocument:
    rich_document = DocxExtractor(path).extract()
    exercises, preamble, sections = parse_docx_document_full(rich_document)
    _note_invalid_in_preamble(preamble)
    return ExerciseDocument(
        source_path=rich_document.source_path,
        source_format="docx",
        exercises=exercises,
        preamble=preamble,
        images=rich_document.images,
        sections=sections,
    )


def run_pdf(path: str | Path) -> ExerciseDocument:
    return document_from_rich(PdfExtractor(path).extract())


def document_from_rich(rich_document) -> ExerciseDocument:

    exercises, preamble, sections = parse_docx_document_full(rich_document)
    return ExerciseDocument(
        source_path=rich_document.source_path,
        source_format="pdf",
        exercises=exercises,
        preamble=preamble,
        images=rich_document.images,
        discarded=rich_document.discarded,
        regions=assign_region_kinds(exercises, rich_document.regions),
        sections=sections,
    )


SUPPORTED_EXTENSIONS = (".docx", ".pdf", ".txt")


class UnsupportedFormatError(ValueError):
    """A extensão do arquivo não corresponde a nenhum pipeline."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.suffix = self.path.suffix.lower()
        found = self.suffix or "arquivo sem extensão"
        accepted = ", ".join(SUPPORTED_EXTENSIONS)
        super().__init__(f"formato não suportado: {found} (formatos aceitos: {accepted})")


def run_file(path: str | Path) -> ExerciseDocument:

    suffix = Path(path).suffix.lower()
    if suffix == ".txt":
        return run(path)
    if suffix == ".docx":
        return run_docx(path)
    if suffix == ".pdf":
        return run_pdf(path)
    raise UnsupportedFormatError(path)
