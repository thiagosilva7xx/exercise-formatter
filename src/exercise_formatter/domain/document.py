from __future__ import annotations

from dataclasses import dataclass, field

from exercise_formatter.domain.models import DiscardedElement, DocumentImage, Region, VerticalAlign


@dataclass
class RawRun:
    """Trecho contíguo de texto com uma mesma formatação."""

    text: str
    is_bold: bool = False
    is_italic: bool = False
    is_strikethrough: bool = False
    vertical_align: VerticalAlign = VerticalAlign.BASELINE
    is_math_font: bool = False
    vertical_align_inferred: bool = False
    vertical_from_geometry: bool = False
    restored: tuple[str, ...] = ()
    unmapped_offsets: tuple[int, ...] = ()
    region: str | None = None
    formula_fragment: bool = False
    figure_text: bool = False
    generated: bool = False
    orphan_line: bool = False


@dataclass
class MathRun:
    """Uma equação (Office MathML) no fluxo de um parágrafo."""

    xml: str
    is_display: bool = False


@dataclass
class ImageRun:
    """Uma imagem (``w:drawing``) no fluxo de um parágrafo."""

    image: str | None = None
    content_type: str | None = None
    width_emu: int | None = None
    height_emu: int | None = None
    conversion_failed: bool = False
    region: str | None = None
    out_of_place: bool = False


NOTE_TABLE = "table"
NOTE_TEXTBOX = "textbox"
NOTE_DELETED = "deleted"
NOTE_AUTO_NUMBER = "auto_number"


@dataclass
class RawParagraph:
    """Um parágrafo do documento de origem, como lista de runs."""

    runs: list[RawRun | MathRun | ImageRun] = field(default_factory=list)
    notes: tuple[str, ...] = ()
    page: int | None = None
    is_title: bool = False
    title_large: bool = False


@dataclass
class RichRawDocument:
    """Saída da extração de um formato que carrega formatação (DOCX)."""

    source_path: str
    paragraphs: list[RawParagraph] = field(default_factory=list)
    images: dict[str, DocumentImage] = field(default_factory=dict)
    discarded: list[DiscardedElement] = field(default_factory=list)
    regions: dict[str, Region] = field(default_factory=dict)
