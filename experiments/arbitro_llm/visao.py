"""O documento como o árbitro de blocos precisa vê-lo (saiu de ``parsing/docx_parser.py`` na retirada do árbitro do produto)."""

from __future__ import annotations

from bisect import bisect_left, bisect_right

from arbitro_llm.structure_axis import axes_of

from exercise_formatter.domain.document import RichRawDocument
from exercise_formatter.domain.models import Exercise
from exercise_formatter.parsing.docx_parser import (
    _flatten,
    _FlatParagraph,
    _is_chapter_heading,
    _marker_led,
    _starts_a_page,
    _title_mode,
)

SECTION_BASES = ("palavra", "numerado", "capitulo", "fonte")


class DocumentView:
    """O documento como o árbitro precisa vê-lo: texto corrido, linhas em volta de um trecho e
    características de layout."""

    def __init__(self, document: RichRawDocument) -> None:
        self._flat = _flatten(document)
        self.text = self._flat.text
        self._starts = [paragraph.start for paragraph in self._flat.paragraphs]

    @property
    def paragraphs(self) -> tuple[_FlatParagraph, ...]:
        return self._flat.paragraphs

    def paragraph_at(self, offset: int) -> _FlatParagraph | None:
        index = bisect_right(self._starts, offset) - 1
        return self._flat.paragraphs[index] if index >= 0 else None

    def context(self, start: int, end: int, lines: int) -> tuple[tuple[str, ...], tuple[str, ...]]:
        before = [line for line in self.text[:start].split("\n") if line.strip()][-lines:] if lines else []
        after = [line for line in self.text[end:].split("\n") if line.strip()][:lines] if lines else []
        return tuple(before), tuple(after)

    def neighbors(self, offset: int, n: int = 2) -> tuple[list[str | None], list[str | None]]:
        if not hasattr(self, "_filled"):
            self._filled = [i for i, p in enumerate(self._flat.paragraphs) if self.text[p.start:p.end].strip()]
        filled = self._filled
        here = bisect_right(self._starts, offset) - 1
        low, high = bisect_left(filled, here), bisect_right(filled, here)
        text_of = lambda i: self.text[self._flat.paragraphs[i].start:self._flat.paragraphs[i].end]
        before = [text_of(i) for i in filled[max(0, low - n):low]]
        after = [text_of(i) for i in filled[high:high + n]]
        return [None] * (n - len(before)) + before, after + [None] * (n - len(after))

    def paragraph_text(self, offset: int) -> str:
        paragraph = self.paragraph_at(offset)
        return self.text[paragraph.start:paragraph.end] if paragraph is not None else ""

    def section_basis(self, paragraph: _FlatParagraph) -> str:
        text = self.text[paragraph.start:paragraph.end]
        if _marker_led(text):
            return "numerado"
        if _title_mode(text) is not None:
            return "palavra"
        if _is_chapter_heading(text) and not paragraph.large:
            return "capitulo"
        return "fonte"

    def layout(self, paragraph: _FlatParagraph | None, start: int) -> dict:
        if paragraph is None:
            return {"pagina": None, "titulo": False, "fonte_maior": False, "negrito": False, "primeiro_da_pagina": False,
                    "posicao_no_documento": round(start / max(len(self.text), 1), 4)}
        runs = [run for run in self._flat.runs if paragraph.start <= run.start < paragraph.end and self.text[run.start:run.end].strip()]
        return {
            "pagina": paragraph.page,
            "titulo": paragraph.is_title,
            "fonte_maior": paragraph.large,
            "negrito": bool(runs) and all(run.is_bold for run in runs),
            "primeiro_da_pagina": _starts_a_page(self._flat, paragraph.start),
            "posicao_no_documento": round(start / max(len(self.text), 1), 4),
        }

    def axes(self, exercises: list[Exercise]) -> dict:
        return axes_of(exercises)

    def large_titles(self) -> list[_FlatParagraph]:
        return [p for p in self._flat.paragraphs if p.is_title and p.large and self.text[p.start:p.end].strip()]
