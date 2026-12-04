from __future__ import annotations

import re
import string
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from io import BytesIO
from pathlib import Path

from exercise_formatter.domain.models import (
    SECTION_TITLE_STYLE,
    Block,
    EquationBlock,
    Exercise,
    ExerciseDocument,
    ImageBlock,
    Region,
    RegionKind,
    TextBlock,
    VerticalAlign,
    fraction_text,
    split_scripts,
)
from exercise_formatter.domain.xml_text import replace_xml_invalid

try:
    import docx
    from docx.image.image import Image
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Cm, Emu, Mm, Twips
except ImportError as _error:  # pragma: no cover - exercitado sem o extra
    docx = None
    _IMPORT_ERROR: ImportError | None = _error
else:
    _IMPORT_ERROR = None


COLUMN_SPACE_TWIPS = 708
A4_WIDTH_MM, A4_HEIGHT_MM, PAGE_MARGIN_CM = 210, 297, 2

_AFTER_COLS = (
    "w:formProt",
    "w:vAlign",
    "w:noEndnote",
    "w:titlePg",
    "w:textDirection",
    "w:bidi",
    "w:rtlGutter",
    "w:docGrid",
    "w:printerSettings",
    "w:sectPrChange",
)

MISSING_IMAGE_PLACEHOLDER = "[imagem não disponível]"

FORMATTING_FIELDS = ("is_bold", "is_italic", "is_strikethrough", "is_superscript", "is_subscript")

ItemKey = tuple[int, int | None]


class MathDisplay(str, Enum):
    """Como as regiões de fórmula recortadas de um PDF vão para o Word."""

    AUTO = "auto"
    TEXT = "text"
    IMAGES = "images"


@dataclass(frozen=True)
class ExamLayout:
    """Configuração de **formato de saída** do documento gerado."""

    columns: int = 1
    math: MathDisplay = MathDisplay.AUTO
    figures: bool = True

    def __post_init__(self) -> None:
        if self.columns not in (1, 2):
            raise ValueError(
                f"columns deve ser 1 ou 2, recebido {self.columns!r}"
            )
        object.__setattr__(self, "math", MathDisplay(self.math))


def _require_docx() -> None:
    if docx is None:
        raise ImportError(
            "a geração de DOCX requer a biblioteca python-docx, que não está "
            'instalada. Instale com: pip install "exercise-formatter[docx]" '
            "(ou pip install python-docx).",
            name="docx",
        ) from _IMPORT_ERROR


def alternative_label(index: int) -> str:
    if index < 0:
        raise ValueError(f"sem rótulo definido para a alternativa na posição {index}")
    letters = ""
    number = index + 1
    while number:
        number, remainder = divmod(number - 1, len(string.ascii_lowercase))
        letters = string.ascii_lowercase[remainder] + letters
    return f"{letters})"


def output_label(alternative, index: int) -> str:
    label = (getattr(alternative, "label", "") or "").strip()
    if label.isascii() and label.isalpha():
        return f"{label.lower()})"
    return alternative_label(index)


def write_docx(
    document: ExerciseDocument,
    path: str | Path,
    layout: ExamLayout | None = None,
    strip_formatting: Mapping[ItemKey, Iterable[str]] | None = None,
    model=None,
) -> None:

    write_exam(
        [ExamItem(source=document, exercise=exercise) for exercise in document.exercises],
        path,
        layout,
        preambles=[document],
        strip_formatting=strip_formatting,
        model=model,
    )


@dataclass(frozen=True)
class ExamItem:
    """Um exercício escolhido para a prova montada, com o documento de onde ele veio."""

    source: ExerciseDocument
    exercise: Exercise
    skill: str = ""


def write_exam(
    items: Sequence[ExamItem],
    path: str | Path,
    layout: ExamLayout | None = None,
    preambles: Sequence[ExerciseDocument] = (),
    strip_formatting: Mapping[ItemKey, Iterable[str]] | None = None,
    model=None,
) -> None:

    _require_docx()
    layout = layout or ExamLayout()
    strip = _validated_strip(items, strip_formatting)

    prepared = model.prepare() if model is not None else None
    if prepared is None:
        out = docx.Document()
        _apply_page(out)
        _apply_columns(out, layout)
        max_width = _layout_width(out, layout)
        question_style = None
    else:
        out = prepared.document
        prepared.begin()
        max_width = prepared.max_width()
        question_style = prepared.style
    first_child = len(out.element.body)

    def started() -> bool:
        return len(out.element.body) > first_child

    if model is not None and not getattr(model, "include_preamble", False):
        preambles = ()
    for source in preambles:
        if source.preamble is None:
            continue
        if started():
            out.add_paragraph()
        _write_blocks(out, out.add_paragraph(), source.preamble.blocks, source, max_width, layout=layout)

    with_titles = model is None or getattr(model, "include_preamble", False)
    for position, item in enumerate(items):
        if started():
            out.add_paragraph()
        if with_titles:
            for section in _sections_before(item):
                title = out.add_paragraph(style=_section_style(out))
                title.add_run(replace_xml_invalid(section.title)[0]).bold = True
                if any(getattr(b, "text", "").strip() or not hasattr(b, "text") for b in section.blocks):
                    _write_blocks(out, out.add_paragraph(), section.blocks, item.source, max_width, layout=layout)
        _write_exercise(out, item.exercise, position, item.source, max_width, strip, layout, question_style, item.skill)

    if prepared is not None:
        prepared.finish()
        model.record(prepared.result())
    out.save(str(path))


def _section_style(out):
    from docx.enum.style import WD_STYLE_TYPE

    try:
        return out.styles[SECTION_TITLE_STYLE]
    except KeyError:
        style = out.styles.add_style(SECTION_TITLE_STYLE, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = out.styles["Normal"]
        return style


def _sections_before(item: ExamItem) -> list:
    titles = []
    for section in item.source.sections:
        following = next(
            (e for e in item.source.exercises if e.position.start_offset >= section.position.start_offset), None
        )
        if following is item.exercise:
            titles.append(section)
    return titles


def _validated_strip(
    items: Sequence[ExamItem], strip_formatting: Mapping[ItemKey, Iterable[str]] | None
) -> dict[ItemKey, frozenset[str]]:

    validated: dict[ItemKey, frozenset[str]] = {}
    for key, fields in (strip_formatting or {}).items():
        exercise_position, alternative_position = key
        if not 0 <= exercise_position < len(items):
            raise ValueError(
                f"strip_formatting aponta para o exercício na posição "
                f"{exercise_position}, e a prova tem {len(items)}"
            )
        alternatives = items[exercise_position].exercise.alternatives
        if alternative_position is not None and not 0 <= alternative_position < len(alternatives):
            raise ValueError(
                f"strip_formatting aponta para a alternativa na posição "
                f"{alternative_position} do exercício na posição {exercise_position}, "
                f"que tem {len(alternatives)}"
            )
        fields = frozenset(fields)
        unknown = fields - set(FORMATTING_FIELDS)
        if unknown:
            raise ValueError(
                f"formatação desconhecida em strip_formatting: {', '.join(sorted(unknown))} "
                f"(conhecidas: {', '.join(FORMATTING_FIELDS)})"
            )
        validated[key] = fields
    return validated


def _apply_page(out) -> None:
    for section in out.sections:
        section.page_width, section.page_height = Mm(A4_WIDTH_MM), Mm(A4_HEIGHT_MM)
        section.left_margin = section.right_margin = Cm(PAGE_MARGIN_CM)
        section.top_margin = section.bottom_margin = Cm(PAGE_MARGIN_CM)


def _apply_columns(out, layout: ExamLayout) -> None:
    for section in out.sections:
        section_properties = section._sectPr
        columns = section_properties.find(qn("w:cols"))
        if columns is None:
            columns = parse_xml(f'<w:cols {nsdecls("w")}/>')
            section_properties.insert_element_before(columns, *_AFTER_COLS)
        columns.set(qn("w:num"), str(layout.columns))
        if layout.columns > 1:
            columns.set(qn("w:space"), str(COLUMN_SPACE_TWIPS))


def usable_width_emu(page_width, left_margin, right_margin, columns: int) -> int | None:
    if page_width is None or left_margin is None or right_margin is None:
        return None
    usable = int(page_width) - int(left_margin) - int(right_margin)
    if columns > 1:
        usable = (usable - _column_space_emu() * (columns - 1)) // columns
    return max(usable, 1)


def _column_space_emu() -> int:
    return int(Twips(COLUMN_SPACE_TWIPS))


def _layout_width(out, layout: ExamLayout) -> int | None:
    section = out.sections[0]
    return usable_width_emu(
        section.page_width, section.left_margin, section.right_margin, layout.columns
    )


def fit_to_width(
    width: int | None, height: int | None, max_width: int | None
) -> tuple[int | None, int | None]:

    if not width or not max_width or width <= max_width:
        return width, height
    if not height:
        return max_width, height
    return max_width, max(1, round(height * max_width / width))


def _write_exercise(
    out,
    exercise: Exercise,
    position: int,
    document: ExerciseDocument,
    max_width: int | None,
    strip: dict[ItemKey, frozenset[str]],
    layout: ExamLayout,
    question_style=None,
    skill: str = "",
) -> None:
    header = getattr(question_style, "header", None)
    if header is not None:
        question_style.write_header(out, position + 1, skill)
    paragraph = out.add_paragraph()
    if question_style is not None:
        question_style.prepare(paragraph, "statement")
    if header is None:
        _write_marker(paragraph, f"{position + 1}. ", bold=True if question_style is None else question_style.marker_bold)
    _write_blocks(
        out,
        paragraph,
        exercise.statement.blocks,
        document,
        max_width,
        strip.get((position, None), frozenset()),
        layout,
    )
    if question_style is not None:
        question_style.finish(paragraph, "statement")

    for index, alternative in enumerate(exercise.alternatives):
        paragraph = out.add_paragraph()
        if question_style is not None:
            question_style.prepare(paragraph, "alternative")
        _write_marker(
            paragraph, f"{output_label(alternative, index)} ",
            bold=True if question_style is None else question_style.alternative_marker_bold,
        )
        _write_blocks(
            out,
            paragraph,
            alternative.blocks,
            document,
            max_width,
            strip.get((position, index), frozenset()),
            layout,
        )
        if question_style is not None:
            question_style.finish(paragraph, "alternative")


def _write_marker(paragraph, text: str, bold: bool = True):
    run = paragraph.add_run(text)
    if bold:
        run.bold = True
    return run


def _write_blocks(
    out,
    paragraph,
    blocks: list[Block],
    document: ExerciseDocument,
    max_width: int | None,
    strip: frozenset[str] = frozenset(),
    layout: ExamLayout | None = None,
):

    layout = layout or ExamLayout()
    as_image: set[str] = set()
    written: set[str] = set()
    for block in blocks:
        region = document.regions.get(block.region) if getattr(block, "region", None) else None
        container = document.regions.get(region.inside) if region is not None and region.inside else None
        if isinstance(block, TextBlock) and container is not None and _inline_as_image(container, layout):
            if region.inside not in as_image:
                as_image.add(region.inside)
                _write_image(paragraph, _region_image(container), document, max_width, container.alt_text)
            continue
        if (
            isinstance(block, TextBlock)
            and region is not None
            and region.fraction is not None
            and layout.math != MathDisplay.IMAGES
        ):
            if block.region not in written:
                written.add(block.region)
                if layout.math == MathDisplay.TEXT:
                    paragraph = _write_text(out, paragraph, TextBlock(text=fraction_text(*region.fraction)), strip)
                else:
                    paragraph._p.append(parse_xml(fraction_xml(*region.fraction)))
            continue
        if isinstance(block, TextBlock) and region is not None and _inline_as_image(region, layout):
            if block.region not in as_image:
                as_image.add(block.region)
                _write_image(paragraph, _region_image(region), document, max_width, region.alt_text)
            continue
        if isinstance(block, ImageBlock) and region is not None and not _region_as_image(region, layout):
            paragraph = _write_text(out, paragraph, TextBlock(text=region.text), strip)
            continue
        if isinstance(block, TextBlock):
            paragraph = _write_text(out, paragraph, block, strip)
        elif isinstance(block, EquationBlock):
            paragraph._p.append(parse_xml(block.xml))
        elif isinstance(block, ImageBlock):
            _write_image(paragraph, block, document, max_width, region.alt_text if region else None)
        else:
            raise TypeError(
                f"tipo de bloco sem escrita definida: {type(block).__name__}"
            )
    return paragraph


_OMML = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def fraction_xml(numerator: str, denominator: str) -> str:
    from xml.sax.saxutils import escape

    def run(text: str) -> str:
        keep = ' xml:space="preserve"' if text != text.strip() else ""
        return f"<m:r><m:t{keep}>{escape(text)}</m:t></m:r>"

    def part(text: str) -> str:
        tokens = split_scripts(text)
        if all(kind == "" for kind, _ in tokens):
            return run(text)
        out, pending = [], ""
        for kind, body in tokens:
            if kind == "":
                pending += body
                continue
            word = re.search(r"[0-9A-Za-zÀ-ÿ]+$", pending)
            head, base = (pending[:word.start()], word.group()) if word else (pending, "")
            if head:
                out.append(run(head))
            tag, slot = ("sSup", "sup") if kind == "sup" else ("sSub", "sub")
            out.append(f"<m:{tag}><m:e>{run(base)}</m:e><m:{slot}>{run(body)}</m:{slot}></m:{tag}>")
            pending = ""
        if pending:
            out.append(run(pending))
        return "".join(out)

    return (
        f'<m:oMath xmlns:m="{_OMML}"><m:f><m:num>{part(numerator)}</m:num><m:den>{part(denominator)}</m:den></m:f></m:oMath>'
    )


def _inline_as_image(region: Region, layout: ExamLayout) -> bool:
    if layout.math == MathDisplay.IMAGES:
        return True
    return layout.math == MathDisplay.AUTO and bool(region.unresolved)


def _region_as_image(region: Region, layout: ExamLayout) -> bool:
    if region.kind == RegionKind.FIGURE:
        return layout.figures
    return layout.math != MathDisplay.TEXT


def _region_image(region: Region) -> ImageBlock:
    x0, y0, x1, y1 = region.bbox
    return ImageBlock(
        image=region.image,
        width_emu=round((x1 - x0) * 12700),
        height_emu=round((y1 - y0) * 12700),
        region=None,
    )


def _is_paragraph_break(block: TextBlock) -> bool:
    return (
        bool(block.text)
        and not block.text.strip("\n")
        and not block.is_bold
        and not block.is_italic
        and not block.is_strikethrough
        and block.vertical_align == VerticalAlign.BASELINE
    )


_BULLET_DEGREE = "◦"


def _degree_sign(text: str, previous: str = "") -> str:
    if _BULLET_DEGREE not in text:
        return text
    chars = list(text)
    for index, char in enumerate(chars):
        before = chars[index - 1] if index else previous
        if char == _BULLET_DEGREE and before.isdigit():
            chars[index] = "°"
    return "".join(chars)


def _write_text(out, paragraph, block: TextBlock, strip: frozenset[str] = frozenset()):
    if _is_paragraph_break(block):
        for _ in block.text:
            paragraph = out.add_paragraph()
        return paragraph

    run = paragraph.add_run(_degree_sign(replace_xml_invalid(block.text)[0], paragraph.text[-1:]))
    if block.is_bold:
        run.bold = "is_bold" not in strip
    if block.is_italic:
        run.italic = "is_italic" not in strip
    if block.is_strikethrough:
        run.font.strike = "is_strikethrough" not in strip
    if block.vertical_align == VerticalAlign.SUPERSCRIPT:
        _vertical(run, "is_superscript" not in strip, "superscript")
    if block.vertical_align == VerticalAlign.SUBSCRIPT:
        _vertical(run, "is_subscript" not in strip, "subscript")
    return paragraph


def _vertical(run, keep: bool, value: str) -> None:
    properties = run._r.get_or_add_rPr()
    for old in properties.findall(qn("w:vertAlign")):
        properties.remove(old)
    properties.append(parse_xml(f'<w:vertAlign {nsdecls("w")} w:val="{value if keep else "baseline"}"/>'))


def _write_image(
    paragraph,
    block: ImageBlock,
    document: ExerciseDocument,
    max_width: int | None,
    alt_text: str | None = None,
) -> None:

    if block.image is None:
        paragraph.add_run(MISSING_IMAGE_PLACEHOLDER)
        return

    image = document.images.get(block.image)
    if image is None:
        raise ValueError(
            f"o bloco de imagem aponta para {block.image!r}, que não está em "
            "ExerciseDocument.images: o documento está inconsistente e a "
            "figura seria perdida"
        )

    width, height = block.width_emu, block.height_emu
    if not width:
        native = Image.from_blob(image.data)
        width, height = int(native.width), int(native.height)
    width, height = fit_to_width(width, height, max_width)

    shape = paragraph.add_run().add_picture(
        BytesIO(image.data),
        width=Emu(width) if width else None,
        height=Emu(height) if height else None,
    )
    if alt_text:
        shape._inline.docPr.set("descr", replace_xml_invalid(alt_text)[0])
