from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import (
    DiscardedElement,
    DiscardedKind,
    DocumentImage,
    FrameKind,
    Region,
    RegionKind,
    RegionMode,
    VerticalAlign,
    fraction_text,
    needs_parentheses,
)
from exercise_formatter.domain.xml_text import replace_xml_invalid
from exercise_formatter.extraction.pdf_page_elements import (
    PageImage,
    PageText,
    is_page_number,
    normalize,
    repeated_images,
    repeated_texts,
)
from exercise_formatter.extraction import (
    pdf_decor,
    pdf_duplicates,
    pdf_fraction_bars,
    pdf_fractions,
    pdf_order,
    pdf_orphans,
    pdf_regions,
    pdf_scripts,
    pdf_units,
    pdf_verse,
)
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS, SECTION_TITLE_WORDS
from exercise_formatter.extraction.pdf_reflow import PdfLine, PdfSpan, reflow_lines

try:
    import pymupdf
except ImportError as _error:
    pymupdf = None
    _IMPORT_ERROR: ImportError | None = _error
else:
    _IMPORT_ERROR = None

_OPEN_ERRORS: tuple[type[BaseException], ...] = (RuntimeError,) if pymupdf is not None else ()

_DECODE_ERRORS: tuple[type[BaseException], ...] = (
    (pymupdf.mupdf.FzErrorBase, RuntimeError, ValueError) if pymupdf is not None else ()
)

_MIN_AVG_CHARS_PER_PAGE = 20


class PdfReadError(Exception):
    """O arquivo não pôde ser lido como um PDF válido."""


class ScannedPdfError(Exception):
    """O PDF não tem texto extraível (provavelmente escaneado/só imagem)."""


class EncryptedPdfError(Exception):
    """O PDF está protegido por senha (``doc.needs_pass``)."""


def _require_pymupdf() -> None:
    if pymupdf is None:
        raise ImportError(
            "o suporte a leitura de PDF requer a biblioteca PyMuPDF, que não "
            'está instalada. Instale com: pip install "exercise-formatter[pdfin]" '
            "(ou pip install PyMuPDF).",
            name="pymupdf",
        ) from _IMPORT_ERROR


def _check_not_scanned(doc, path: Path) -> None:
    if doc.page_count == 0:
        return
    total_chars = sum(len(page.get_text()) for page in doc)
    average = total_chars / doc.page_count
    if average < _MIN_AVG_CHARS_PER_PAGE:
        raise ScannedPdfError(
            f"{path} não tem texto extraível (média de {average:.1f} "
            f"caractere(s) por página): parece ser um PDF escaneado ou só de "
            "imagem. Esta versão não faz reconhecimento óptico de caracteres "
            "(OCR); converta o documento para texto antes de processá-lo."
        )


_BOLD_HINT = "bold"
_ITALIC_HINT = "italic"

_MATH_FONTS = (
    "cambriamath", "stix", "lmmath", "cmmi", "cmsy", "cmex", "cmmib", "cmbsy",
    "msam", "msbm", "eufm", "eusm", "eurm", "wasy", "stmary", "lasy", "rsfs", "txsy", "pxsy", "txmi", "pxmi",
)
_TEX_TEXT_FAMILY = "cm"
_TEX_TYPEWRITER = "cmtt"

_SYMBOL_FAMILY = "symbol"

_NOT_SYMBOL_CATEGORIES = ("Cc", "Co")


def _has_symbol_content(text: str) -> bool:
    return any(
        not char.isspace() and unicodedata.category(char) not in _NOT_SYMBOL_CATEGORIES
        for char in text
    )


_MATH_ALPHABET = range(0x1D400, 0x1D800)


def _has_math_alphabet(text: str) -> bool:
    return any(ord(char) in _MATH_ALPHABET for char in text)


def _is_math_font(lowered: str, text: str, tex_roman_is_math: bool = False) -> bool:
    if any(hint in lowered for hint in _MATH_FONTS) or _has_math_alphabet(text):
        return True
    family = lowered.split("+")[-1]
    if tex_roman_is_math and family.startswith(_TEX_TEXT_FAMILY) and not family.startswith(_TEX_TYPEWRITER):
        return True
    return _SYMBOL_FAMILY in lowered and _has_symbol_content(text)


def _span_formatting(font_name: str, text: str, tex_roman_is_math: bool = False) -> tuple[bool, bool, bool]:
    lowered = font_name.lower()
    if _is_math_font(lowered, text, tex_roman_is_math):
        return False, False, True
    return _BOLD_HINT in lowered, _ITALIC_HINT in lowered, False


_NEGATION_BAR = "\u0338"
_NEGATIONS = {
    "=": "≠", "<": "≮", ">": "≯", "≤": "≰", "≥": "≱", "⩽": "≰", "⩾": "≱", "∈": "∉", "∋": "∌",
    "⊂": "⊄", "⊃": "⊅", "⊆": "⊈", "⊇": "⊉", "≡": "≢", "≈": "≉", "∼": "≁", "≃": "≄", "≅": "≇",
    "∣": "∤", "|": "∤", "∥": "∦", "≺": "⊀", "≻": "⊁", "⊢": "⊬", "∃": "∄",
}
_BLACKBOARD_FONT = "msbm"
def _blackboard(letter: str) -> str:
    for name in (f"DOUBLE-STRUCK CAPITAL {letter}", f"MATHEMATICAL DOUBLE-STRUCK CAPITAL {letter}"):
        try:
            return unicodedata.lookup(name)
        except KeyError:
            continue
    raise KeyError(letter)


_BLACKBOARD = {chr(c): _blackboard(chr(c)) for c in range(ord("A"), ord("Z") + 1)}


def _next_char(texts: list[str], span: int, start: int) -> tuple[int, int] | None:
    for index in range(span, len(texts)):
        for offset in range(start if index == span else 0, len(texts[index])):
            if not texts[index][offset].isspace():
                return index, offset
    return None


def _previous_char(texts: list[str], span: int, end: int) -> tuple[int, int] | None:
    index, offset = span, end
    while offset == 0:
        index -= 1
        if index < 0:
            return None
        offset = len(texts[index])
    return None if texts[index][offset - 1].isspace() else (index, offset - 1)


def _recomposed_texts(spans, tex_roman_is_math: bool = False) -> list[str]:
    texts = [span["text"] for span in spans]
    for index, span in enumerate(spans):
        if span["font"].lower().split("+")[-1].startswith(_BLACKBOARD_FONT):
            texts[index] = "".join(_BLACKBOARD.get(char, char) for char in texts[index])
    bars = [(i, k) for i, text in enumerate(texts) for k, char in enumerate(text) if char == _NEGATION_BAR]
    for i, k in reversed(bars):
        if not _span_formatting(spans[i]["font"], texts[i], tex_roman_is_math)[2]:
            continue
        target = _next_char(texts, i, k + 1)
        if target is None:
            target = _previous_char(texts, i, k)
        if target is None or texts[target[0]][target[1]] not in _NEGATIONS:
            continue
        j, offset = target
        texts[j] = texts[j][:offset] + _NEGATIONS[texts[j][offset]] + texts[j][offset + 1:]
        texts[i] = texts[i][:k] + texts[i][k + 1:]
    return texts


def _pdf_span(span, tex_roman_is_math: bool = False) -> PdfSpan:
    is_bold, is_italic, is_math = _span_formatting(span["font"], span["text"], tex_roman_is_math)
    text, _ = replace_xml_invalid(span["text"])
    unmapped = tuple(index for index, char in enumerate(text) if char == "\ufffd")
    return PdfSpan(
        text=text, is_bold=is_bold, is_italic=is_italic, is_math_font=is_math, unmapped_offsets=unmapped,
        restored=tuple(span.get("restored", ())),
    )


def _text_block_lines(block, tex_roman_is_math: bool = False) -> list[PdfLine]:
    lines = []
    for raw_line in block["lines"]:
        spans = raw_line["spans"]
        texts = _recomposed_texts(spans, tex_roman_is_math)
        built = [_pdf_span({**span, "text": text}, tex_roman_is_math) for span, text in zip(spans, texts)]
        aligns = _script_positions(raw_line, texts)
        lines.append(PdfLine(spans=tuple(replace(span, vertical_align=align) for span, align in zip(built, aligns))))
    return lines


def _script_positions(raw_line, texts: list[str]) -> list[VerticalAlign]:
    spans = raw_line["spans"]
    dx, dy = raw_line.get("dir", (1.0, 0.0))
    if abs(dy) > 1e-3 or dx <= 0 or any(key not in span for span in spans for key in ("origin", "bbox", "size")):
        return [VerticalAlign.BASELINE] * len(spans)
    line_text = "".join(texts)
    match = next((m for m in (p.match(line_text) for p in EXERCISE_PATTERNS) if m), None) or ALTERNATIVE_PATTERN.match(
        line_text
    )
    geometry = [
        pdf_scripts.ScriptSpan(text, span["size"], span["origin"][1], span["bbox"][0], span["bbox"][2])
        for span, text in zip(spans, texts)
    ]
    return pdf_scripts.positions(geometry, match.end() if match else 0)


def _raw_line_text(block, line_index: int) -> str:
    return "".join(span.get("raw_text", span["text"]) for span in block["lines"][line_index]["spans"])


CROP_DPI = 200
CROP_MAX_SIDE = 4000
CROP_MARGIN = 2.0


def _crop_clip(bbox) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = bbox
    return (x0 - CROP_MARGIN, y0 - CROP_MARGIN, x1 + CROP_MARGIN, y1 + CROP_MARGIN)


def _erase(pixmap, clip, boxes) -> None:
    sx, sy = pixmap.width / max(clip.width, 0.01), pixmap.height / max(clip.height, 0.01)
    white = (255,) * pixmap.n
    ox, oy = pixmap.x, pixmap.y
    for x0, y0, x1, y1 in boxes:
        pixel = pymupdf.IRect(
            ox + int((x0 - clip.x0) * sx),
            oy + int((y0 - clip.y0) * sy),
            ox + int((x1 - clip.x0) * sx + 1),
            oy + int((y1 - clip.y0) * sy + 1),
        ) & pixmap.irect
        if not pixel.is_empty:
            pixmap.set_rect(pixel, white)


def _intersection(a, b):
    box = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return box if box[0] < box[2] and box[1] < box[3] else None


def _to_erase(bbox, lines, members: set, keep) -> list:
    clip = _crop_clip(bbox)
    boxes = []
    for line in lines:
        if line.key in members:
            continue
        piece = _intersection(line.bbox, clip)
        if piece and not any(_intersection(piece, other) for other in keep):
            boxes.append(piece)
    return boxes


TITLE_MAX_CHARS = 160
TITLE_PLAIN_MAX_CHARS = 80
TITLE_SIZE_RATIO = 1.15


def _body_size(pages) -> float:
    sizes: dict[float, int] = {}
    for _, blocks, *_ in pages:
        for block in blocks:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    size = round(span.get("size", 0.0), 1)
                    sizes[size] = sizes.get(size, 0) + len(span["text"].strip())
    return max(sizes, key=sizes.get, default=0.0)


_FLAG_BOLD = 16


def _span_is_bold(span) -> bool:
    return _span_formatting(span["font"], span["text"])[0] or bool(span.get("flags", 0) & _FLAG_BOLD)


def _is_title_block(block, body_size: float) -> bool:
    spans = [span for line in block["lines"] for span in line["spans"] if span["text"].strip()]
    if not spans or not body_size:
        return False
    text = "".join(span["text"] for span in spans).strip()
    if len(text) > TITLE_MAX_CHARS:
        return False
    large = min(span.get("size", 0.0) for span in spans) >= TITLE_SIZE_RATIO * body_size
    if not all(_span_is_bold(span) for span in spans):
        return (
            large and len(block["lines"]) == 1 and len(text) <= TITLE_PLAIN_MAX_CHARS and text[-1] not in ".:;?!"
            and not any(_span_is_bold(span) for span in spans)
        )
    if large:
        return True
    return not text.endswith(":")


def _has_lead_title(block) -> bool:
    lines = block.get("lines", [])
    if len(lines) < 2:
        return False
    first = [span for span in lines[0]["spans"] if span["text"].strip()]
    text = "".join(span["text"] for span in first).strip()
    if not first or len(text) > 40 or text[-1] in ".:;?!" or not all(_span_is_bold(span) for span in first):
        return False
    folded = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    words = re.findall(r"[a-z]+", folded)
    return bool(words) and len(words) <= 4 and bool(SECTION_TITLE_WORDS.intersection(words))


def _is_large_title_block(block, body_size: float) -> bool:
    spans = [span for line in block["lines"] for span in line["spans"] if span["text"].strip()]
    return (
        _is_title_block(block, body_size)
        and min(span.get("size", 0.0) for span in spans) >= TITLE_SIZE_RATIO * body_size
    )


def _gray_if_colorless(pixmap):
    samples = pixmap.samples
    if pixmap.n == 3 and samples[0::3] == samples[1::3] == samples[2::3]:
        return pymupdf.Pixmap(pymupdf.csGRAY, pixmap)
    return pixmap


T1_CODES = {
    0x10: "\u201c", 0x11: "\u201d", 0x12: "\u201e", 0x13: "\u00ab", 0x14: "\u00bb",
    0x15: "\u2013", 0x16: "\u2014",
    0x1B: "ff", 0x1C: "fi", 0x1D: "fl", 0x1E: "ffi", 0x1F: "ffl",
}
T1_ACCENT_START = 0xC0
_DVIPS_GLYPH = re.compile(r"^a[0-9]+$")
_DIFFERENCES = re.compile(r"/Differences\s*\[(.*?)\]", re.S)


def _type3_codes(doc, xref: int) -> set[int] | None:
    if doc.xref_get_key(xref, "ToUnicode")[0] != "null":
        return None
    kind, value = doc.xref_get_key(xref, "Encoding")
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]))
    match = _DIFFERENCES.search(value)
    if not match:
        return None
    codes, code = set(), 0
    for token in match.group(1).split():
        if token.isdigit():
            code = int(token)
        elif token == "/.notdef":
            code += 1
        elif token.startswith("/") and _DVIPS_GLYPH.match(token[1:]):
            codes.add(code)
            code += 1
        else:
            return None
    return codes


def _t1_type3_fonts(doc) -> frozenset[str]:
    candidates: dict[str, set[int]] = {}
    for page in doc:
        for xref, _ext, kind, basefont, name, *_ in page.get_fonts():
            if kind == "Type3" and (codes := _type3_codes(doc, xref)) is not None:
                candidates.setdefault(name or basefont, set()).update(codes)
    if not any(code >= T1_ACCENT_START for codes in candidates.values() for code in codes):
        return frozenset()
    return frozenset(candidates)


def _expand_t1(text: str) -> tuple[str, tuple[str, ...]]:
    out, done = [], []
    for char in text:
        expansion = T1_CODES.get(ord(char))
        if expansion is None:
            out.append(char)
        else:
            out.append(expansion)
            done.append(expansion)
    return "".join(out), tuple(done)


def _restore_font_codes(pages, fonts: frozenset[str]):
    if not fonts:
        return pages
    result = []
    for height, blocks, *rest in pages:
        new_blocks = []
        for block in blocks:
            if block.get("type") == 1:
                new_blocks.append(block)
                continue
            lines = []
            for line in block["lines"]:
                spans = []
                for span in line["spans"]:
                    if span["font"] in fonts:
                        text, done = _expand_t1(span["text"])
                        if done:
                            span = {**span, "raw_text": span["text"], "text": text, "restored": done}
                    spans.append(span)
                lines.append({**line, "spans": spans})
            new_blocks.append({**block, "lines": lines})
        result.append((height, new_blocks, *rest))
    return result


def _tex_roman_is_math(pages) -> bool:
    counts: dict[str, int] = {}
    for _, blocks, *_ in pages:
        for block in blocks:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    counts[span["font"]] = counts.get(span["font"], 0) + len(span["text"])
    body = max(counts, key=counts.get, default="")
    return not body.lower().startswith("cmr")


def _counts_as_math(span, tex_roman_is_math: bool) -> bool:
    return _span_formatting(span["font"], span["text"], tex_roman_is_math)[2]


_BIG_SYMBOL_FONT = "cmex"


def _is_big_symbol(span) -> bool:
    return _BIG_SYMBOL_FONT in span.get("font", "").lower()


UNRESOLVED_REPLACEMENT = "U+FFFD"
UNRESOLVED_STACKED = "estrutura empilhada"
UNRESOLVED_BIG_SYMBOL = "peça de fonte matemática"
UNRESOLVED_UNMAPPED = "símbolo sem mapeamento"
UNRESOLVED_FRAME = "moldura em volta"


def unresolved_reasons(spans, stacked: bool, framed: bool = False) -> tuple[str, ...]:
    reasons = []
    if any("\ufffd" in span.text for span in spans):
        reasons.append(UNRESOLVED_REPLACEMENT)
    if stacked:
        reasons.append(UNRESOLVED_STACKED)
    if any(span.big_symbol for span in spans):
        reasons.append(UNRESOLVED_BIG_SYMBOL)
    if any(
        span.is_math and any(unicodedata.category(char) == "Co" for char in span.text) for span in spans
    ):
        reasons.append(UNRESOLVED_UNMAPPED)
    if framed:
        reasons.append(UNRESOLVED_FRAME)
    return tuple(reasons)


def _region_lines(page_number: int, blocks, dropped_lines, tex_roman_is_math: bool) -> list[pdf_regions.Line]:
    lines = []
    for block_index, block in enumerate(blocks):
        if block.get("type") == 1:
            continue
        for line_index, line in enumerate(block["lines"]):
            if (page_number, block_index, line_index) in dropped_lines:
                continue
            texts = _recomposed_texts(line["spans"], tex_roman_is_math)
            spans = tuple(
                pdf_regions.Span(
                    text, tuple(span["bbox"]), _counts_as_math(span, tex_roman_is_math), _is_big_symbol(span),
                    tuple(span.get("restored", ())), span["origin"][1] if "origin" in span else None,
                )
                for span, text in zip(line["spans"], texts)
            )
            lines.append(pdf_regions.Line((block_index, line_index), tuple(line["bbox"]), spans))
    return lines


@dataclass
class _PagePlan:
    """O plano de uma página: o que fazer com cada linha (levar para uma região, recortar ou deixar como
    texto)."""

    display: dict[tuple[int, int], tuple[str, RawParagraph]] = field(default_factory=dict)
    inline: dict[tuple[int, int], str] = field(default_factory=dict)
    fragments: set[tuple[int, int]] = field(default_factory=set)
    before: dict[tuple[int, int], list[tuple[str, RawParagraph]]] = field(default_factory=dict)
    page_end: list[tuple[str, RawParagraph]] = field(default_factory=list)
    after: dict[tuple[int, int], list[tuple[str, RawParagraph]]] = field(default_factory=dict)
    suspect_figure: set[tuple[int, int]] = field(default_factory=set)
    fractions: dict[tuple[int, int], list[tuple]] = field(default_factory=dict)
    absorbed: set[tuple[int, int]] = field(default_factory=set)
    orphans: set[tuple[int, int]] = field(default_factory=set)
    units: list = field(default_factory=list)
    unit_of: dict = field(default_factory=dict)
    pending_anchors: list = field(default_factory=list)
    anchored: set = field(default_factory=set)
    emitted: set[str] = field(default_factory=set)

    def planned_regions(self) -> dict[str, RawParagraph]:
        found: dict[str, RawParagraph] = {}
        for region_id, paragraph in (
            *self.display.values(),
            *(item for items in self.before.values() for item in items),
            *(item for items in self.after.values() for item in items),
            *self.page_end,
        ):
            found.setdefault(region_id, paragraph)
        return found


def _drawing(raw) -> pdf_regions.Drawing:
    straight, horizontal, vertical = True, 0, 0
    for item in raw["items"]:
        if item[0] == "re":
            horizontal, vertical = horizontal + 2, vertical + 2
        elif item[0] == "l":
            (x0, y0), (x1, y1) = item[1], item[2]
            if abs(y1 - y0) < 0.5:
                horizontal += 1
            elif abs(x1 - x0) < 0.5:
                vertical += 1
            else:
                straight = False
        else:
            straight = False
    filled = raw.get("fill") is not None
    closed = filled or bool(raw.get("closePath"))
    return pdf_regions.Drawing(tuple(raw["rect"]), closed, straight, horizontal, vertical, filled)


def _marker_runs(blocks, marker: pdf_regions.Marker) -> list[RawRun]:
    block_index, line_index = marker.line
    raw_spans = blocks[block_index]["lines"][line_index]["spans"]
    runs = []
    for index, span in enumerate(map(_pdf_span, raw_spans[: marker.span + 1])):
        if index == marker.span:
            if not marker.chars:
                break
            span = replace(
                span,
                text=span.text[: marker.chars],
                unmapped_offsets=tuple(o for o in span.unmapped_offsets if o < marker.chars),
            )
        runs.append(
            RawRun(
                text=span.text,
                is_bold=span.is_bold,
                is_italic=span.is_italic,
                is_math_font=span.is_math_font,
                unmapped_offsets=span.unmapped_offsets,
            )
        )
    if not runs or not runs[-1].text[-1:].isspace():
        runs.append(RawRun(text=" "))
    return runs


class _RegionBuilder:
    """Recorta as regiões de cada página e monta o parágrafo de cada uma."""

    def __init__(self, images: _ImageCollector, render) -> None:
        self.regions: dict[str, Region] = {}
        self._images = images
        self._render = render

    def _add(
        self, kind, mode, page_number: int, bbox, text: str, possible_table: bool = False, erase=(), unresolved=(),
        frame=None, alt_text: str | None = None, fraction=None, restored=(), inside: str | None = None,
        beside_text: bool = False,
    ) -> tuple[str, ImageRun]:
        clip, data, ext = self._render(page_number, bbox, erase)
        key, content_type = self._images.crop(data, ext, page_number)
        region_id = f"region{len(self.regions) + 1}"
        self.regions[region_id] = Region(
            kind=kind,
            mode=mode,
            page=page_number + 1,
            bbox=tuple(round(value, 2) for value in clip),
            text=text,
            alt_text=alt_text or " ".join(text.split()) or f"figura vetorial recortada da página {page_number + 1}",
            image=key,
            possible_table=possible_table,
            unresolved=unresolved,
            frame=frame,
            fraction=fraction,
            inside=inside,
            beside_text=beside_text,
            restored=tuple(restored) if mode == RegionMode.DISPLAY else (),
        )
        x0, y0, x1, y1 = clip
        run = ImageRun(
            image=key,
            content_type=content_type,
            width_emu=round((x1 - x0) * _EMU_PER_POINT),
            height_emu=round((y1 - y0) * _EMU_PER_POINT),
            region=region_id,
        )
        return region_id, run

    def plan(
        self, page_number: int, height: float, width, blocks, drawings, dropped_lines, tex_roman_is_math: bool
    ) -> _PagePlan:
        plan = _PagePlan()
        if self._render is None:
            return plan
        lines = _region_lines(page_number, blocks, dropped_lines, tex_roman_is_math)
        plan.units = pdf_units.paragraph_units(
            lines,
            pdf_units.continuation_joins(page_number, blocks, dropped_lines),
            pdf_units.soft_colon_lines(page_number, blocks, dropped_lines),
        )
        plan.unit_of = {line.key: index for index, unit in enumerate(plan.units) for line in unit}
        shapes = [_drawing(raw) for raw in drawings]
        formulas = pdf_regions.formula_regions(
            lines, [shape.rect for shape in shapes], [(i, shape.rect) for i, shape in enumerate(shapes) if shape.boxed]
        )
        rejected: list[pdf_regions.RejectedFigure] = []
        figures = pdf_regions.figure_regions(
            lines,
            shapes,
            height,
            width,
            used={index for formula in formulas for index in formula.drawings},
            images=[tuple(block["bbox"]) for block in blocks if block.get("type") == 1],
            formulas=[formula.bbox for formula in formulas],
            rejected=rejected,
        )
        plan.suspect_figure = {line.key for item in rejected for line in item.lines}
        columns = pdf_regions.page_columns(lines, width)
        plan.fragments = pdf_regions.formula_fragment_lines(lines, formulas, [shape.rect for shape in shapes])
        labels = {line.key for figure in figures for line in figure.members}
        for formula in formulas:
            formula.members = [line for line in formula.members if line.key not in labels]
        for formula in formulas:
            if formula.members:
                keep = [line.bbox for line in formula.members] + [shapes[i].rect for i in formula.drawings]
                erase = _to_erase(formula.bbox, lines, {line.key for line in formula.members}, keep)
                self._plan_formula(plan, page_number, blocks, formula, erase)
        for figure in figures:
            keep = [line.bbox for line in figure.members] + [shapes[i].rect for i in figure.drawings]
            erase = _to_erase(figure.bbox, lines, {line.key for line in figure.members}, keep)
            self._plan_figure(plan, page_number, lines, figure, columns, erase)
        blocked = {line.key for formula in formulas if formula.mode == "display" for line in formula.members} | {
            line.key for figure in figures for line in figure.members
        }
        rules = [shape.rect for shape in shapes]
        unresolved = {key for key, region_id in plan.inline.items() if self.regions[region_id].unresolved}
        self._plan_bar_fractions(plan, page_number, lines, rules, blocked)
        self._plan_fractions(plan, page_number, lines, rules, blocked | unresolved | set(plan.absorbed) | set(plan.fractions))
        self._anchor_figures(plan, lines)
        return plan

    def _anchor_figures(self, plan: _PagePlan, lines) -> None:
        if not plan.pending_anchors:
            return
        row_of = {line.key: number for number, row in enumerate(pdf_regions.rows(lines)) for line in row}
        orphans = {orphan.key for orphan, _above in pdf_orphans.orphan_lines(lines)}

        def glued(upper: list, lower: list) -> bool:
            last, first = upper[-1], lower[0]
            if row_of.get(last.key) is not None and row_of.get(last.key) == row_of.get(first.key):
                return True
            if first.key in plan.absorbed or first.key in orphans:
                return True
            region = plan.inline.get(first.key)
            return region is not None and any(plan.inline.get(line.key) == region for line in upper)

        for region_id, paragraph, side, key in plan.pending_anchors:
            anchor = pdf_units.extend_anchor(plan.units, plan.unit_of, side, key, glued)
            (plan.before if side == "before" else plan.after).setdefault(anchor, []).append((region_id, paragraph))

    def _plan_fractions(self, plan: _PagePlan, page_number: int, lines, rules, taken) -> set[tuple[int, int]]:
        used: set[tuple[int, int]] = set()
        for fraction in pdf_fractions.stacked_fractions(lines, rules, taken):
            container = plan.inline.get(fraction.numerator_line)
            if container != plan.inline.get(fraction.denominator_line):
                continue
            region_id, _run = self._add(
                RegionKind.FORMULA,
                RegionMode.INLINE,
                page_number,
                fraction.bbox,
                f"{fraction.numerator}\n{fraction.denominator}",
                alt_text=f"{fraction.numerator}/{fraction.denominator}",
                fraction=(fraction.numerator, fraction.denominator),
                inside=container,
            )
            plan.fractions.setdefault(fraction.numerator_line, []).append(
                (
                    fraction.span, fraction.start, fraction.end, region_id, fraction.denominator_line,
                    fraction.end_span, fraction.denominator_spans, None,
                    needs_parentheses(fraction.numerator), needs_parentheses(fraction.denominator),
                )
            )
            plan.absorbed.add(fraction.denominator_line)
            used.update({fraction.numerator_line, fraction.denominator_line})
        return used

    def _plan_bar_fractions(self, plan: _PagePlan, page_number: int, lines, rules, blocked) -> None:
        folded: set[str] = set()
        for fraction in pdf_fraction_bars.bar_fractions(lines, rules, blocked | plan.absorbed):
            container = plan.inline.get(fraction.numerator_line)
            if container != plan.inline.get(fraction.denominator_line):
                continue
            reasons = unresolved_reasons(fraction.pieces, stacked=False)
            if reasons:
                if container is None:
                    box = _union_boxes(
                        line.bbox for line in lines if line.key in (fraction.numerator_line, fraction.denominator_line)
                    )
                    text = "\n".join(
                        line.text for line in lines if line.key in (fraction.numerator_line, fraction.denominator_line)
                    )
                    region_id, _run = self._add(
                        RegionKind.FORMULA, RegionMode.INLINE, page_number, box, text,
                        unresolved=(*reasons, UNRESOLVED_STACKED),
                    )
                    plan.inline[fraction.numerator_line] = region_id
                else:
                    region_id = container
            else:
                region_id, _run = self._add(
                    RegionKind.FORMULA, RegionMode.INLINE, page_number, fraction.bbox,
                    f"{fraction.numerator}\n{fraction.denominator}",
                    alt_text=fraction_text(fraction.numerator, fraction.denominator),
                    fraction=(fraction.numerator, fraction.denominator), inside=container,
                )
            plan.fractions.setdefault(fraction.numerator_line, []).append(
                (
                    fraction.span, fraction.start, fraction.end, region_id, fraction.denominator_line,
                    fraction.end_span, fraction.denominator_spans, fraction.last_end,
                    needs_parentheses(fraction.numerator), needs_parentheses(fraction.denominator),
                )
            )
            plan.absorbed.add(fraction.denominator_line)
            if container:
                folded.add(container)
        for region_id in folded:
            region = self.regions[region_id]
            if UNRESOLVED_STACKED not in region.unresolved:
                continue
            rest = [line for line in lines if plan.inline.get(line.key) == region_id and line.key not in plan.absorbed]
            if rest and not any(pdf_regions.is_stacked(row) for row in pdf_regions.rows(rest)):
                self.regions[region_id] = replace(
                    region, unresolved=tuple(reason for reason in region.unresolved if reason != UNRESOLVED_STACKED)
                )

    def _plan_formula(self, plan: _PagePlan, page_number: int, blocks, formula, erase=()) -> None:
        members = sorted(formula.members, key=lambda line: line.key)
        marker = formula.marker if formula.marker and formula.marker.line in {m.key for m in members} else None
        texts = []
        pieces = []
        for line in members:
            spans = marker.split(line)[1] if marker and line.key == marker.line else line.spans
            text = replace_xml_invalid("".join(span.text for span in spans))[0]
            if text.strip():
                texts.append(text)
            pieces.extend(replace(span, text=replace_xml_invalid(span.text)[0]) for span in spans)
        display = formula.mode == "display"
        region_id, run = self._add(
            RegionKind.FORMULA,
            RegionMode.DISPLAY if display else RegionMode.INLINE,
            page_number,
            formula.bbox,
            "\n".join(texts),
            erase=erase,
            unresolved=()
            if display
            else unresolved_reasons(pieces, formula.stacked, formula.frame == FrameKind.INCLUDED),
            frame=formula.frame,
            restored=[char for piece in pieces for char in piece.restored],
        )
        if not display:
            for line in members:
                plan.inline[line.key] = region_id
            return
        runs = _marker_runs(blocks, marker) if marker else []
        paragraph = RawParagraph(runs=[*runs, run])
        for line in members:
            plan.display[line.key] = (region_id, paragraph)

    def _plan_figure(self, plan: _PagePlan, page_number: int, lines, figure, columns=(), erase=()) -> None:
        members = sorted(figure.members, key=lambda line: line.key)
        texts = [replace_xml_invalid(line.text)[0] for line in members if line.text.strip()]
        member_keys = {line.key for line in members}
        column = pdf_regions.column_of(figure.bbox, list(columns))

        def same_column(line) -> bool:
            line_column = pdf_regions.column_of(line.bbox, list(columns))
            return column is None or line_column == column

        others = [line for line in lines if line.key not in member_keys and line.key not in plan.display]
        pool = [
            line for line in lines
            if line.key not in member_keys
            and (line.key not in plan.display or self.regions[plan.display[line.key][0]].kind == RegionKind.FORMULA)
        ]
        beside = [
            line for line in pdf_units.lateral_lines(figure.bbox, [o for o in pool if same_column(o)])
            if line.key in plan.unit_of
        ]
        region_id, run = self._add(
            RegionKind.FIGURE,
            RegionMode.DISPLAY,
            page_number,
            figure.bbox,
            "\n".join(texts),
            possible_table=figure.possible_table,
            erase=erase,
            restored=[char for line in members for span in line.spans for char in span.restored],
            beside_text=bool(beside),
        )
        paragraph = RawParagraph(runs=[run])
        for line in members:
            plan.display[line.key] = (region_id, paragraph)
        if beside:
            plan.anchored.add(region_id)
            last = max(plan.unit_of[line.key] for line in beside)
            plan.pending_anchors.append((region_id, paragraph, "after", plan.units[last][-1].key))
            return
        below = [line for line in others if line.bbox[1] >= figure.bbox[3] - 2 and same_column(line)]
        if not below and columns and column is not None:
            above = [line for line in others if line.bbox[3] <= figure.bbox[1] + 2 and same_column(line)]
            if above and not members:
                anchor = pdf_units.snap_after(plan.units, plan.unit_of, max(above, key=lambda line: line.key).key)
                plan.pending_anchors.append((region_id, paragraph, "after", anchor))
                return
            if members:
                return
            below = [line for line in others if line.bbox[1] >= figure.bbox[3] - 2]
        if below:
            side, anchor = pdf_units.snap_before(
                plan.units, plan.unit_of, min(below, key=lambda line: line.key).key, figure.bbox
            )
            plan.pending_anchors.append((region_id, paragraph, side, anchor))
        elif not members:
            plan.page_end.append((region_id, paragraph))


_EMU_PER_POINT = 12700


def _image_content_type(ext: str) -> str:
    return {"jpeg": "image/jpeg", "jpg": "image/jpeg", "png": "image/png"}.get(
        ext, f"image/{ext}"
    )


_WORD_IMAGE_SIGNATURES = (
    (0, b"\x89PNG\r\n\x1a\n"),
    (6, b"JFIF"),
    (6, b"Exif"),
    (0, b"GIF87a"),
    (0, b"GIF89a"),
    (0, b"MM\x00*"),
    (0, b"II*\x00"),
    (0, b"BM"),
)


def _word_accepts(data: bytes) -> bool:
    return any(data[offset:offset + len(signature)] == signature for offset, signature in _WORD_IMAGE_SIGNATURES)


def _needs_png(block) -> bool:
    if block.get("mask"):
        return True
    if not _word_accepts(block.get("image", b"")):
        return True
    return block.get("ext") in ("jpeg", "jpg") and block.get("colorspace") == 4


def _as_rgb_or_gray(base):
    if base.alpha:
        base = pymupdf.Pixmap(base, 0)
    if base.colorspace is None or base.colorspace.name not in ("DeviceGray", "DeviceRGB"):
        base = pymupdf.Pixmap(pymupdf.csRGB, base)
    return base


_PNG_SIZE_LIMIT = 2 * 1024 * 1024
_JPEG_QUALITY = 95


def _encode(base) -> tuple[bytes, str]:
    image = _as_rgb_or_gray(base)
    png = image.tobytes("png")
    if len(png) > _PNG_SIZE_LIMIT:
        return image.tobytes("jpg", jpg_quality=_JPEG_QUALITY), "jpeg"
    return png, "png"


def _compose_with_mask(base, mask: bytes) -> bytes:
    base = _as_rgb_or_gray(base)
    alpha = pymupdf.Pixmap(mask)
    if (alpha.width, alpha.height) != (base.width, base.height):
        alpha = pymupdf.Pixmap(alpha, base.width, base.height, None)
    return pymupdf.Pixmap(base, alpha).tobytes("png")


class _ImageCollector:
    """Monta uma imagem por bloco de imagem da página, sem repetir a mesma figura."""

    def __init__(self, decode_object: Callable[[int], object] | None = None) -> None:
        self.images: dict[str, DocumentImage] = {}
        self._keys_by_source: dict[tuple[bytes, bytes | None], str] = {}
        self._failed: set[tuple[bytes, bytes | None]] = set()
        self._next_index = 0
        self._decode_object = decode_object

    def _decode(self, xref: int, data: bytes):
        if xref and self._decode_object is not None:
            return self._decode_object(xref)
        return pymupdf.Pixmap(data)

    def collect(self, block, page_number: int, xref: int = 0) -> ImageRun:
        x0, y0, x1, y1 = block["bbox"]
        width_emu = round(max(x1 - x0, 0) * _EMU_PER_POINT)
        height_emu = round(max(y1 - y0, 0) * _EMU_PER_POINT)

        source = (block.get("image", b""), block.get("mask") or None)
        key = self._keys_by_source.get(source)
        if key is None and source[0] and source not in self._failed:
            data, mask = source
            ext = block.get("ext", "png")
            if _needs_png(block):
                try:
                    base = self._decode(xref, data)
                    data, ext = (_compose_with_mask(base, mask), "png") if mask else _encode(base)
                except _DECODE_ERRORS:
                    self._failed.add(source)
            if source not in self._failed:
                key = f"page{page_number + 1}_image{self._next_index}.{ext}"
                self._next_index += 1
                self._keys_by_source[source] = key
                self.images[key] = DocumentImage(
                    part_name=key, content_type=_image_content_type(ext), data=data
                )

        if source in self._failed:
            return ImageRun(width_emu=width_emu, height_emu=height_emu, conversion_failed=True)
        content_type = self.images[key].content_type if key else None
        return ImageRun(image=key, content_type=content_type, width_emu=width_emu, height_emu=height_emu)

    def crop(self, data: bytes, ext: str, page_number: int) -> tuple[str, str]:
        source = (data, None)
        key = self._keys_by_source.get(source)
        if key is None:
            key = f"page{page_number + 1}_crop{self._next_index}.{ext}"
            self._next_index += 1
            self._keys_by_source[source] = key
            self.images[key] = DocumentImage(part_name=key, content_type=_image_content_type(ext), data=data)
        return key, self.images[key].content_type


class PdfExtractor:
    """Lê um arquivo PDF e devolve sua estrutura física, já remontada em parágrafos."""

    def __init__(self, path: str | Path) -> None:
        _require_pymupdf()
        self.path = Path(path)

    def extract(self) -> RichRawDocument:
        try:
            doc = pymupdf.open(str(self.path))
        except _OPEN_ERRORS as error:
            raise PdfReadError(
                f"não foi possível ler {self.path} como PDF: o arquivo é "
                "inexistente, está corrompido ou não é um PDF válido"
            ) from error

        try:
            if doc.needs_pass:
                raise EncryptedPdfError(
                    f"{self.path} está protegido por senha; esta versão não lê "
                    "PDFs criptografados. Remova a senha do documento (ou gere "
                    "uma cópia sem proteção) e tente novamente."
                )
            _check_not_scanned(doc, self.path)
            images = _ImageCollector(lambda xref: pymupdf.Pixmap(doc, xref))
            pages = [
                (
                    page.rect.height,
                    page.get_text("dict")["blocks"],
                    {info["number"]: info["xref"] for info in page.get_image_info(xrefs=True)},
                    page.get_drawings(),
                    page.rect.width,
                )
                for page in doc
            ]
            pages = _restore_font_codes(pages, _t1_type3_fonts(doc))
            pages = [(h, pdf_order.reading_order(blocks), *rest) for h, blocks, *rest in pages]

            def render(page_number: int, bbox, erase=()):
                page = doc[page_number]
                clip = pymupdf.Rect(_crop_clip(bbox)) & page.rect
                dpi = min(CROP_DPI, int(CROP_MAX_SIDE * 72 / max(clip.width, clip.height, 1)))
                pixmap = page.get_pixmap(clip=clip, dpi=dpi)
                _erase(pixmap, clip, erase)
                data, ext = _encode(_gray_if_colorless(pixmap))
                return tuple(clip), data, ext

            def probe(page_number: int, bbox, masks):
                page = doc[page_number]
                clip = pymupdf.Rect(bbox) & page.rect
                if clip.is_empty:
                    return None
                pixmap = page.get_pixmap(clip=clip, dpi=pdf_decor.PROBE_DPI, colorspace=pymupdf.csGRAY, alpha=False)
                return pdf_decor.white_fraction(pixmap.samples, pixmap.width, pixmap.height, tuple(clip), masks)

            paragraphs, discarded, regions = _extract_paragraphs(
                pages,
                images,
                render=render,
                probe=probe,
                tex_roman_is_math=_tex_roman_is_math(pages),
                body_size=_body_size(pages),
            )
        finally:
            doc.close()

        return RichRawDocument(
            source_path=str(self.path),
            paragraphs=paragraphs,
            images=images.images,
            discarded=discarded,
            regions=regions,
        )


def _duplicate_lines(pages) -> set[tuple[int, int, int]]:
    return {
        (page_number, block_index, line_index)
        for page_number, (_height, blocks, *_rest) in enumerate(pages)
        for block_index, line_index in pdf_duplicates.duplicate_lines(blocks)
    }


def _repeated_elements(pages) -> tuple[set, set]:
    copies = _duplicate_lines(pages)
    texts, text_refs, imgs, img_refs = [], [], [], []
    for page_number, (height, blocks, *_) in enumerate(pages):
        for block_index, block in enumerate(blocks):
            if block.get("type") == 1:
                _, y0, _, y1 = block["bbox"]
                source = (block.get("image", b""), block.get("mask") or None)
                imgs.append(PageImage(page_number, source, y0 / height, y1 / height))
                img_refs.append((page_number, block_index))
                continue
            for line_index, line in enumerate(block["lines"]):
                if (page_number, block_index, line_index) in copies:
                    continue
                _, y0, _, y1 = line["bbox"]
                text = "".join(span.get("raw_text", span["text"]) for span in line["spans"])
                texts.append(PageText(page_number, text, y0 / height, y1 / height))
                text_refs.append((page_number, block_index, line_index))

    lines = {text_refs[i] for i in repeated_texts(texts, len(pages))} | copies
    images = {img_refs[i] for i in repeated_images(imgs)}
    return lines, images


def _decorative_images(pages, probe=None) -> dict[tuple[int, int], DiscardedKind]:
    found: dict[tuple[int, int], DiscardedKind] = {}
    for page_number, (height, blocks, _xrefs, *rest) in enumerate(pages):
        width = rest[1] if len(rest) > 1 else None
        if width is None:
            continue
        backgrounds = pdf_decor.background_images(blocks, width, height)
        for index in backgrounds:
            found[page_number, index] = DiscardedKind.PAGE_BACKGROUND
        if probe is not None:
            frames = pdf_decor.card_frames(
                blocks, rest[0], lambda box, masks, n=page_number: probe(n, box, masks), skip=backgrounds
            )
            for index in frames:
                found[page_number, index] = DiscardedKind.CARD_FRAME
    return found


class _DiscardRecorder:
    """Agrupa os elementos repetidos retirados da página, com as páginas em que apareceram e um exemplo."""

    def __init__(self) -> None:
        self._pages: dict[tuple, list[int]] = {}
        self._examples: dict[tuple, str] = {}

    def text(self, text: str, page_number: int) -> None:
        kind = DiscardedKind.PAGE_NUMBER if is_page_number(text) else DiscardedKind.HEADER_FOOTER
        key = (kind, normalize(text), None)
        self._pages.setdefault(key, []).append(page_number + 1)
        self._examples.setdefault(key, text)

    def image(self, key: str | None, page_number: int) -> None:
        self._pages.setdefault((DiscardedKind.DECORATIVE_IMAGE, None, key), []).append(page_number + 1)

    def decor(self, kind: DiscardedKind, page_number: int, example: str | None = None) -> None:
        self._pages.setdefault((kind, None, None), []).append(page_number + 1)
        if example is not None:
            self._examples.setdefault((kind, None, None), example)

    def elements(self) -> list[DiscardedElement]:
        return [
            DiscardedElement(
                kind=kind,
                pages=tuple(pages),
                normalized=normalized,
                example=self._examples.get((kind, normalized, image)),
                image=image,
            )
            for (kind, normalized, image), pages in self._pages.items()
        ]


def _line_at(blocks, key: tuple[int, int], tex_roman_is_math: bool) -> PdfLine:
    block_index, line_index = key
    return _text_block_lines(blocks[block_index], tex_roman_is_math)[line_index]


def _slice_span(span: PdfSpan, start: int, end: int) -> PdfSpan:
    return replace(
        span,
        text=span.text[start:end],
        unmapped_offsets=tuple(o - start for o in span.unmapped_offsets if start <= o < end),
        restored=span.restored if start == 0 else (),
    )


def _union_boxes(boxes) -> tuple[float, float, float, float]:
    boxes = list(boxes)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _merge_fractions(line: PdfLine, specs, line_for, container_of=lambda key: None) -> PdfLine:
    by_span: dict[int, list] = {}
    for span_index, start, end, region_id, denominator_key, *more in specs:
        end_span, denominator_spans, last_end, paren_num, paren_den = (
            (*more, None, None, None, False, False)[:5] if more else (span_index, None, None, False, False)
        )
        by_span.setdefault(span_index, []).append(
            (start, end, region_id, denominator_key, end_span, denominator_spans, last_end, paren_num, paren_den)
        )
    spans: list[PdfSpan] = []
    consumed: set[int] = set()
    for index, span in enumerate(line.spans):
        if index in consumed:
            continue
        if index not in by_span:
            spans.append(span)
            continue
        cursor = 0
        for start, end, region_id, denominator_key, end_span, denominator_spans, last_end, paren_num, paren_den in sorted(
            by_span[index]
        ):
            if start > cursor:
                spans.append(_slice_span(span, cursor, start))
            before = next((s.text for s in reversed(spans) if s.text), "")
            if before[-1:].isalnum() and span.text[start:start + 1].isalnum():
                spans.append(PdfSpan(text=" ", generated=True))
            if paren_num:
                spans.append(PdfSpan(text="(", region=region_id, generated=True))
            spans.append(replace(_slice_span(span, start, end), region=region_id))
            after = []
            for extra in range(index + 1, end_span + 1):
                piece = line.spans[extra]
                if extra == end_span and last_end is not None and last_end < len(piece.text):
                    after.append(_slice_span(piece, last_end, len(piece.text)))
                    piece = _slice_span(piece, 0, last_end)
                spans.append(replace(piece, region=region_id))
                consumed.add(extra)
            if paren_num:
                spans.append(PdfSpan(text=")", region=region_id, generated=True))
            spans.append(PdfSpan(text="/", region=region_id, generated=True))
            denominator = line_for(denominator_key).spans
            head = len(denominator) if denominator_spans is None else denominator_spans
            if paren_den:
                spans.append(PdfSpan(text="(", region=region_id, generated=True))
            spans.extend(replace(piece, region=region_id) for piece in denominator[:head])
            if paren_den:
                spans.append(PdfSpan(text=")", region=region_id, generated=True))
            tail = list(denominator[head:])
            while tail and not tail[0].text.strip():
                tail.pop(0)
            container = container_of(denominator_key)
            spans.extend(replace(piece, region=container) if container else piece for piece in tail)
            spans.extend(after)
            cursor = end
        if cursor < len(span.text):
            spans.append(_slice_span(span, cursor, len(span.text)))
    return PdfLine(spans=tuple(spans))


_BARE_NUMBER = re.compile(r"^\s*\d{1,3}\s*[.)]\s*$")
_UNFINISHED_END = re.compile(r"[a-zà-ÿ,]$")


def _paragraph_text(paragraph: RawParagraph) -> str | None:
    if any(not isinstance(run, RawRun) for run in paragraph.runs):
        return None
    return "".join(run.text for run in paragraph.runs)


def _join_page_continuations(paragraphs: list[RawParagraph], page_starts: list[int]) -> None:
    for start in reversed(page_starts[1:]):
        if not 0 < start < len(paragraphs):
            continue
        current, previous = paragraphs[start], paragraphs[start - 1]
        text, before = _paragraph_text(current), _paragraph_text(previous)
        if text is None or before is None or previous.is_title or not _BARE_NUMBER.match(text):
            continue
        before = before.rstrip()
        if not _UNFINISHED_END.search(before) or ALTERNATIVE_PATTERN.match(before.lstrip()):
            continue
        previous.runs.append(RawRun(text=" "))
        previous.runs.extend(current.runs)
        del paragraphs[start]


def _extract_paragraphs(
    pages, images: _ImageCollector, render=None, tex_roman_is_math: bool = False, body_size: float = 0.0, probe=None
) -> tuple[list[RawParagraph], list[DiscardedElement], dict[str, Region]]:

    dropped_lines, dropped_images = _repeated_elements(pages)
    copies = _duplicate_lines(pages)
    decor = _decorative_images(pages, probe)
    recorder = _DiscardRecorder()
    builder = _RegionBuilder(images, render)
    paragraphs: list[RawParagraph] = []
    page_starts: list[int] = []
    for page_number, (height, blocks, xrefs, *rest) in enumerate(pages):
        drawings = rest[0] if rest else []
        width = rest[1] if len(rest) > 1 else None
        plan = builder.plan(page_number, height, width, blocks, drawings, dropped_lines, tex_roman_is_math)
        destined = set(plan.display) | plan.absorbed | set(plan.fractions) | plan.fragments
        if render is not None:
            plan.orphans = {
                orphan.key
                for orphan, _above in pdf_orphans.orphan_lines(
                    _region_lines(page_number, blocks, dropped_lines, tex_roman_is_math), destined
                )
            }

        first_of_page = len(paragraphs)
        title_block = [False, False, False]
        joins = pdf_units.continuation_joins(page_number, blocks, dropped_lines)
        soft_colons = pdf_units.soft_colon_lines(page_number, blocks, dropped_lines)
        verses = pdf_verse.verse_blocks(blocks, dropped_lines)
        continued = set(joins.values())
        pending: list = []

        def flow(lines: list) -> None:
            for paragraph in reflow_lines(lines):
                paragraph.is_title, paragraph.title_large = title_block[0], title_block[1]
                if title_block[2]:
                    paragraph.is_title, title_block[2] = True, False
                paragraphs.append(paragraph)

        def emit(region_id: str, paragraph: RawParagraph, kept: list) -> list:
            if region_id in plan.emitted:
                return kept
            if kept:
                flow(kept)
            paragraphs.append(paragraph)
            plan.emitted.add(region_id)
            return []

        for block_index, block in enumerate(blocks):
            if block.get("type") == 1:
                if (page_number, block_index) in decor:
                    recorder.decor(decor[page_number, block_index], page_number)
                    continue
                run = images.collect(block, page_number, xrefs.get(block.get("number"), 0))
                if (page_number, block_index) in dropped_images:
                    recorder.image(run.image, page_number)
                else:
                    paragraphs.append(RawParagraph(runs=[run]))
                continue
            kept, pending = (pending, []) if block_index in joins else ([], pending)
            title_block[0] = _is_title_block(block, body_size)
            title_block[1] = _is_large_title_block(block, body_size)
            lead_title = not title_block[0] and block_index not in joins.values() and _has_lead_title(block)
            title_block[2] = lead_title
            for line_index, line in enumerate(_text_block_lines(block, tex_roman_is_math)):
                key = (block_index, line_index)
                if (page_number, block_index, line_index) in dropped_lines:
                    text = _raw_line_text(block, line_index)
                    if (page_number, block_index, line_index) in copies:
                        recorder.decor(DiscardedKind.DUPLICATE_TEXT, page_number, text.strip())
                    else:
                        recorder.text(text, page_number)
                    continue
                for region_id, paragraph in plan.before.get(key, ()):
                    kept = emit(region_id, paragraph, kept)
                if key in plan.display:
                    if plan.display[key][0] not in plan.anchored:
                        kept = emit(*plan.display[key], kept)
                    for region_id, paragraph in plan.after.get(key, ()):
                        kept = emit(region_id, paragraph, kept)
                    continue
                if key in plan.absorbed:
                    for region_id, paragraph in plan.after.get(key, ()):
                        kept = emit(region_id, paragraph, kept)
                    continue
                if key in plan.inline:
                    line = PdfLine(spans=tuple(replace(span, region=plan.inline[key]) for span in line.spans))
                if key in plan.fragments:
                    line = PdfLine(spans=tuple(replace(span, formula_fragment=True) for span in line.spans))
                if key in plan.suspect_figure:
                    line = PdfLine(spans=tuple(replace(span, figure_text=True) for span in line.spans))
                if key in plan.orphans:
                    first = next((i for i, span in enumerate(line.spans) if span.text.strip()), 0)
                    line = PdfLine(spans=tuple(replace(span, orphan_line=i == first) for i, span in enumerate(line.spans)))
                if key in plan.fractions:
                    line = _merge_fractions(
                        line, plan.fractions[key], lambda k: _line_at(blocks, k, tex_roman_is_math), plan.inline.get
                    )
                if key in soft_colons:
                    line = replace(line, colon_open=True)
                if block_index in verses:
                    line = replace(line, hard_break=True)
                if lead_title and line_index == 0:
                    line = replace(line, ends_paragraph=True)
                kept.append(line)
                for region_id, paragraph in plan.after.get(key, ()):
                    kept = emit(region_id, paragraph, kept)
            if kept and block_index in continued:
                pending = kept
            elif kept:
                flow(kept)
            title_block[:] = [False, False, False]
        if pending:
            flow(pending)
        for region_id, paragraph in plan.page_end:
            emit(region_id, paragraph, [])
        for region_id, paragraph in sorted(plan.planned_regions().items()):
            if region_id not in plan.emitted:
                for run in paragraph.runs:
                    if isinstance(run, ImageRun):
                        run.out_of_place = True
                emit(region_id, paragraph, [])
        for paragraph in paragraphs[first_of_page:]:
            paragraph.page = page_number + 1
        page_starts.append(first_of_page)
    _join_page_continuations(paragraphs, page_starts)
    return paragraphs, recorder.elements(), builder.regions
