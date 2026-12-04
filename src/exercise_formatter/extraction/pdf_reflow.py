from __future__ import annotations

from dataclasses import dataclass, field

from exercise_formatter.domain.document import RawParagraph, RawRun
from exercise_formatter.domain.models import VerticalAlign
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

_TERMINAL_PUNCTUATION = ".!?:;"


@dataclass(frozen=True)
class PdfSpan:
    """Um trecho contíguo de texto de uma linha do PDF, com a mesma formatação."""

    text: str
    is_bold: bool = False
    is_italic: bool = False
    is_math_font: bool = False
    unmapped_offsets: tuple[int, ...] = ()
    region: str | None = None
    formula_fragment: bool = False
    figure_text: bool = False
    generated: bool = False
    orphan_line: bool = False
    vertical_align: VerticalAlign = VerticalAlign.BASELINE
    restored: tuple[str, ...] = ()


@dataclass(frozen=True)
class PdfLine:
    """Uma linha física, como o PyMuPDF a devolve: uma sequência de spans."""

    spans: tuple[PdfSpan, ...] = field(default_factory=tuple)
    colon_open: bool = False
    hard_break: bool = False
    ends_paragraph: bool = False

    @property
    def text(self) -> str:
        return "".join(span.text for span in self.spans)


def _starts_marker(text: str) -> bool:
    return any(pattern.match(text) for pattern in EXERCISE_PATTERNS) or bool(
        ALTERNATIVE_PATTERN.match(text)
    )


def _ends_paragraph(
    line_text: str, next_line_text: str | None, colon_open: bool = False, hard_break: bool = False
) -> bool:
    if next_line_text is None:
        return True
    if hard_break:
        return _starts_marker(next_line_text)
    stripped = line_text.rstrip()
    if stripped and stripped[-1] in _TERMINAL_PUNCTUATION and not (colon_open and stripped[-1] == ":"):
        return True
    return _starts_marker(next_line_text)


def _join(lines: list[PdfLine]) -> RawParagraph:
    runs: list[RawRun] = []
    for index, line in enumerate(lines):
        if index > 0:
            above = lines[index - 1]
            if not above.hard_break:
                runs.append(RawRun(text=" "))
            elif not above.text.endswith("\n"):
                if runs and not runs[-1].region and not runs[-1].formula_fragment:
                    runs[-1].text += "\n"
                else:
                    runs.append(RawRun(text="\n"))
        for span in line.spans:
            if span.text:
                runs.append(
                    RawRun(
                        text=span.text,
                        is_bold=span.is_bold,
                        is_italic=span.is_italic,
                        is_math_font=span.is_math_font,
                        unmapped_offsets=span.unmapped_offsets,
                        region=span.region,
                        formula_fragment=span.formula_fragment,
                        figure_text=span.figure_text,
                        generated=span.generated,
                        orphan_line=span.orphan_line,
                        vertical_align=span.vertical_align,
                        restored=span.restored,
                        vertical_from_geometry=span.vertical_align != VerticalAlign.BASELINE,
                    )
                )
    return RawParagraph(runs=runs)


def reflow_lines(lines: list[PdfLine]) -> list[RawParagraph]:
    paragraphs: list[RawParagraph] = []
    current: list[PdfLine] = []

    for index, line in enumerate(lines):
        current.append(line)
        next_text = lines[index + 1].text if index + 1 < len(lines) else None
        if line.ends_paragraph or _ends_paragraph(line.text, next_text, line.colon_open, line.hard_break):
            paragraphs.append(_join(current))
            current = []

    return paragraphs
