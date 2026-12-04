from __future__ import annotations

import copy
import re
from dataclasses import replace
from pathlib import Path
from zipfile import BadZipFile

from exercise_formatter.domain.document import (
    NOTE_AUTO_NUMBER,
    NOTE_DELETED,
    NOTE_TABLE,
    NOTE_TEXTBOX,
    ImageRun,
    MathRun,
    RawParagraph,
    RawRun,
    RichRawDocument,
)
from exercise_formatter.domain.models import SECTION_TITLE_STYLES, DiscardedElement, DiscardedKind, DocumentImage, VerticalAlign
from exercise_formatter.extraction.docx_numbering import AutoNumbering
from exercise_formatter.extraction.zip_limits import UnsafeZipError, check_zip

try:
    import docx
    from docx.opc.exceptions import PackageNotFoundError
    from docx.text.paragraph import Paragraph
    from docx.text.run import Run
    from lxml import etree
except ImportError as _error:
    docx = None
    Paragraph = None
    Run = None
    etree = None
    _READ_ERRORS: tuple[type[BaseException], ...] = ()
    _IMPORT_ERROR: ImportError | None = _error
else:
    _READ_ERRORS = (
        PackageNotFoundError,
        BadZipFile,
        KeyError,
        etree.XMLSyntaxError,
        AttributeError,
    )
    _IMPORT_ERROR = None


_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_MC_NS = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_W_P = _W_NS + "p"
_W_RUN = _W_NS + "r"
_W_DRAWING = _W_NS + "drawing"
_W_DEL_TEXT = _W_NS + "delText"
_W_TEXTBOX = _W_NS + "txbxContent"
_W_OUTLINE_LVL = _W_NS + "pPr/" + _W_NS + "outlineLvl"
_HEADING_STYLE_NAME = re.compile(r"^(heading|t[ií]tulo|title)\b", re.IGNORECASE)
_NUMERIC_LABEL = re.compile(r"^\d+[.)]$")
_MAX_STYLE_DEPTH = 20


def _is_heading(paragraph) -> bool:
    direct = paragraph._p.find(_W_OUTLINE_LVL)
    if direct is not None and direct.get(_W_NS + "val") not in (None, "9"):
        return True
    style = paragraph.style
    for _ in range(_MAX_STYLE_DEPTH):
        if style is None:
            return False
        if _HEADING_STYLE_NAME.match(style.name or ""):
            return True
        level = style.element.find(_W_OUTLINE_LVL)
        if level is not None and level.get(_W_NS + "val") not in (None, "9"):
            return True
        style = style.base_style
    return False


_MC_ALTERNATE = _MC_NS + "AlternateContent"
_MC_CHOICE = _MC_NS + "Choice"
_MC_FALLBACK = _MC_NS + "Fallback"
_BLOCK_CONTAINERS = frozenset(_W_NS + name for name in ("tbl", "tr", "tc", "sdt", "sdtContent", "customXml"))
_TABLE_PARTS = frozenset(_W_NS + name for name in ("tbl", "tr", "tc"))
_INLINE_CONTAINERS = frozenset(
    _W_NS + name
    for name in ("hyperlink", "ins", "moveTo", "sdt", "sdtContent", "smartTag", "fldSimple", "customXml", "dir", "bdo")
)
_DELETED_CONTAINERS = frozenset(_W_NS + name for name in ("del", "moveFrom"))
_UNREAD_PARTS = frozenset(("header", "footer", "footnotes", "endnotes"))
_EXAMPLE_LIMIT = 80
_M_INLINE_MATH = _M_NS + "oMath"
_M_DISPLAY_MATH = _M_NS + "oMathPara"

_A_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
_WP_EXTENT = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent"
_R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"

_RUN_TEXT_TAGS = frozenset(
    _W_NS + name for name in ("br", "cr", "noBreakHyphen", "ptab", "t", "tab")
)


class DocxReadError(Exception):
    """O arquivo não pôde ser lido como um DOCX válido."""


def _require_docx() -> None:
    if docx is None:
        raise ImportError(
            "o suporte a DOCX requer a biblioteca python-docx, que não está "
            'instalada. Instale com: pip install "exercise-formatter[docx]" '
            "(ou pip install python-docx).",
            name="docx",
        ) from _IMPORT_ERROR


class DocxExtractor:
    """Lê um arquivo DOCX e devolve sua estrutura física."""

    def __init__(self, path: str | Path, *, top_level_only: bool = False) -> None:
        _require_docx()
        self.path = Path(path)
        self.top_level_only = top_level_only

    def extract(self) -> RichRawDocument:
        try:
            check_zip(self.path)
        except UnsafeZipError as error:
            raise DocxReadError(f"não foi possível ler {self.path}: {error}") from error
        try:
            document = docx.Document(str(self.path))
            body = document.element.body
        except _READ_ERRORS as error:
            raise DocxReadError(
                f"não foi possível ler {self.path} como DOCX: o arquivo é "
                "inexistente, está corrompido ou não é um documento .docx válido"
            ) from error

        self._images: dict[str, DocumentImage] = {}
        self._parent = document._body
        self._numbering = None if self.top_level_only else AutoNumbering(document)
        paragraphs = list(self._walk_blocks(body, in_table=False))
        return RichRawDocument(
            source_path=str(self.path),
            paragraphs=paragraphs,
            images=self._images,
            discarded=_unread_parts(document),
        )

    def _walk_blocks(self, container, in_table: bool):
        for child in container:
            tag = child.tag
            if tag == _W_P:
                yield from self._extract_paragraph(child, in_table)
            elif tag in _BLOCK_CONTAINERS and not self.top_level_only:
                yield from self._walk_blocks(child, in_table or tag in _TABLE_PARTS)

    def _extract_paragraph(self, element, in_table: bool):
        paragraph = Paragraph(element, self._parent)
        notes: set[str] = set()
        if in_table:
            notes.add(NOTE_TABLE)
        items = list(self._iter_content(element, paragraph, notes))
        anchor = RawParagraph(runs=_infer_vertical_align(items), notes=_noted(notes))
        if paragraph.style is not None and paragraph.style.name in SECTION_TITLE_STYLES:
            anchor.is_title = anchor.title_large = True
        self._write_auto_number(element, anchor, paragraph)
        yield anchor
        if self.top_level_only:
            return
        for box in _text_boxes(element):
            for box_paragraph in self._walk_blocks(box, in_table=False):
                box_paragraph.notes = _noted(set(box_paragraph.notes) | {NOTE_TEXTBOX})
                yield box_paragraph

    def _write_auto_number(self, element, anchor: RawParagraph, paragraph) -> None:
        label = self._numbering.label(element) if self._numbering is not None else None
        if label is None or (_NUMERIC_LABEL.match(label) and _is_heading(paragraph)):
            return
        text = "".join(run.text for run in anchor.runs if isinstance(run, RawRun))
        if not text.strip() and not any(not isinstance(run, RawRun) for run in anchor.runs):
            return
        if text.lstrip().startswith(label):
            return
        anchor.runs = [RawRun(text=label + " "), *anchor.runs]
        anchor.notes = _noted(set(anchor.notes) | {NOTE_AUTO_NUMBER})

    def _iter_content(self, element, paragraph, notes):
        for child in element:
            tag = child.tag
            if tag == _W_RUN:
                yield from self._iter_run(child, paragraph, notes)
            elif tag in _INLINE_CONTAINERS:
                yield from self._iter_content(child, paragraph, notes)
            elif tag in _DELETED_CONTAINERS:
                notes.add(NOTE_DELETED)
            elif tag == _MC_ALTERNATE:
                yield from self._iter_content(_branch(child), paragraph, notes)
            elif tag == _M_INLINE_MATH or tag == _M_DISPLAY_MATH:
                yield self._extract_math(child), None

    def _extract_math(self, node) -> MathRun:
        detached = copy.deepcopy(node)
        return MathRun(
            xml=etree.tostring(detached, encoding="unicode", with_tail=False),
            is_display=node.tag == _M_DISPLAY_MATH,
        )

    def _iter_run(self, run_element, paragraph, notes):
        if run_element.find(_W_DEL_TEXT) is not None:
            notes.add(NOTE_DELETED)
        run = Run(run_element, paragraph)
        if run_element.find(f".//{_W_DRAWING}") is None and run_element.find(f".//{_MC_ALTERNATE}") is None:
            yield self._extract_run(run), run_element
            return

        is_bold, is_italic = bool(run.bold), bool(run.italic)
        is_strikethrough = bool(run.font.strike)
        vertical_align = _vertical_align(run)
        pending: list[str] = []

        def flush():
            text = "".join(pending)
            pending.clear()
            if not text:
                return []
            return [
                (
                    RawRun(
                        text=text,
                        is_bold=is_bold,
                        is_italic=is_italic,
                        is_strikethrough=is_strikethrough,
                        vertical_align=vertical_align,
                    ),
                    run_element,
                )
            ]

        def walk(parent):
            for child in parent:
                if child.tag in _RUN_TEXT_TAGS:
                    pending.append(str(child))
                elif child.tag == _W_DRAWING:
                    yield from flush()
                    yield self._extract_image(child, paragraph), None
                elif child.tag == _MC_ALTERNATE:
                    yield from walk(_branch(child))

        yield from walk(run_element)
        yield from flush()

    def _extract_image(self, drawing, paragraph) -> ImageRun:
        width, height = self._display_size(drawing)
        blip = drawing.find(f".//{_A_BLIP}")
        relationship_id = blip.get(_R_EMBED) if blip is not None else None
        if not relationship_id:
            return ImageRun(width_emu=width, height_emu=height)

        try:
            image_part = paragraph.part.related_parts[relationship_id]
            data = image_part.blob
            content_type = image_part.content_type
            part_name = str(image_part.partname).lstrip("/")
        except (KeyError, ValueError, AttributeError):
            return ImageRun(width_emu=width, height_emu=height)

        self._images.setdefault(
            part_name,
            DocumentImage(part_name=part_name, content_type=content_type, data=data),
        )
        return ImageRun(
            image=part_name,
            content_type=content_type,
            width_emu=width,
            height_emu=height,
        )

    @staticmethod
    def _display_size(drawing) -> tuple[int | None, int | None]:
        extent = drawing.find(f".//{_WP_EXTENT}")
        if extent is None:
            return None, None

        def emu(name: str) -> int | None:
            value = extent.get(name)
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        return emu("cx"), emu("cy")

    def _extract_run(self, run) -> RawRun:
        return RawRun(
            text=run.text,
            is_bold=bool(run.bold),
            is_italic=bool(run.italic),
            is_strikethrough=bool(run.font.strike),
            vertical_align=_vertical_align(run),
        )


def _branch(alternate) -> tuple:
    for tag in (_MC_CHOICE, _MC_FALLBACK):
        found = alternate.find(tag)
        if found is not None:
            return found
    return ()


def _text_boxes(element):
    for child in element:
        tag = child.tag
        if tag == _W_TEXTBOX:
            yield child
        elif tag == _MC_ALTERNATE:
            yield from _text_boxes(_branch(child))
        elif isinstance(tag, str):
            yield from _text_boxes(child)


_NOTE_ORDER = (NOTE_TABLE, NOTE_TEXTBOX, NOTE_DELETED, NOTE_AUTO_NUMBER)


def _noted(notes: set[str]) -> tuple[str, ...]:
    return tuple(note for note in _NOTE_ORDER if note in notes)


def _unread_parts(document) -> list[DiscardedElement]:
    found = []
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    for relationship in document.part.rels.values():
        if relationship.is_external or relationship.reltype.rsplit("/", 1)[-1] not in _UNREAD_PARTS:
            continue
        part = relationship.target_part
        try:
            root = etree.fromstring(part.blob, parser)
        except etree.XMLSyntaxError:
            continue
        lines = ["".join(t.text or "" for t in p.iter(_W_NS + "t")).strip() for p in root.iter(_W_P)]
        text = " ".join(line for line in lines if line)
        if not text:
            continue
        example = text if len(text) <= _EXAMPLE_LIMIT else text[:_EXAMPLE_LIMIT].rstrip() + "…"
        found.append(
            DiscardedElement(DiscardedKind.DOCX_PART, (), normalized=str(part.partname).lstrip("/"), example=example)
        )
    return sorted(found, key=lambda element: element.normalized)


def _vertical_align(run) -> VerticalAlign:
    if run.font.superscript:
        return VerticalAlign.SUPERSCRIPT
    if run.font.subscript:
        return VerticalAlign.SUBSCRIPT
    return VerticalAlign.BASELINE


_INFERRED_MAX_CHARS = 3
_LARGE_SHIFT = 6
_REDUCED_SIZE = 0.8


def _half_points(run_element, name: str) -> int | None:
    if run_element is None:
        return None
    node = run_element.find(f"{_W_NS}rPr/{_W_NS}{name}")
    if node is None:
        return None
    try:
        return int(node.get(_W_NS + "val"))
    except (TypeError, ValueError):
        return None


def _infer_vertical_align(items: list) -> list:
    shifts = [
        (_half_points(element, "position") or 0) if isinstance(run, RawRun) else 0
        for run, element in items
    ]
    runs = []
    for index, (run, element) in enumerate(items):
        shift = shifts[index]
        if (
            isinstance(run, RawRun)
            and run.vertical_align == VerticalAlign.BASELINE
            and shift != 0
            and 1 <= len(run.text.strip()) <= _INFERRED_MAX_CHARS
            and (
                abs(shift) >= _LARGE_SHIFT
                or _is_reduced(_half_points(element, "sz"), _surrounding_size(items, shifts, index))
            )
        ):
            run = replace(
                run,
                vertical_align=VerticalAlign.SUPERSCRIPT if shift > 0 else VerticalAlign.SUBSCRIPT,
                vertical_align_inferred=True,
            )
        runs.append(run)
    return runs


def _surrounding_size(items: list, shifts: list[int], index: int) -> int | None:
    for distance in range(1, len(items)):
        for neighbour in (index - distance, index + distance):
            if not 0 <= neighbour < len(items):
                continue
            run, element = items[neighbour]
            if isinstance(run, RawRun) and run.text.strip() and shifts[neighbour] == 0:
                size = _half_points(element, "sz")
                if size is not None:
                    return size
    return None


def _is_reduced(size: int | None, surrounding: int | None) -> bool:
    return size is not None and surrounding is not None and size <= surrounding * _REDUCED_SIZE
