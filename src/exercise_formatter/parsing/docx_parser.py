from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, replace

from exercise_formatter.domain.document import (
    NOTE_AUTO_NUMBER,
    NOTE_DELETED,
    NOTE_TABLE,
    NOTE_TEXTBOX,
    ImageRun,
    MathRun,
    RichRawDocument,
)
from exercise_formatter.domain.models import (
    Alternative,
    Block,
    Confidence,
    EquationBlock,
    Exercise,
    ImageBlock,
    Preamble,
    ExerciseKind,
    FrameKind,
    Region,
    RegionKind,
    RegionMode,
    Section,
    Statement,
    TextBlock,
    VerticalAlign,
    make_position,
)
from exercise_formatter.parsing.exercise_parser import check_numbering, flag, parse_exercises, unmapped_characters_issue
from exercise_formatter.parsing.inline_alternatives import ISSUE as INLINE_ALTERNATIVES_ISSUE
from exercise_formatter.parsing.inline_alternatives import MULTIPLE_ISSUE as INLINE_MULTIPLE_ISSUE
from exercise_formatter.parsing.inline_alternatives import continuation_plan, inline_alternative_plan, label_at, leading_label
from exercise_formatter.parsing.exercise_segmenter import RawExerciseBlock, extract_preamble, segment_exercises
from exercise_formatter.patterns import ALTERNATIVE_OR_LONE_PATTERN, ALTERNATIVE_PATTERN, EXERCISE_PATTERNS


INLINE_OBJECT_PLACEHOLDER = "\ufffc"


@dataclass(frozen=True)
class _PlacedRun:
    """Um run de texto não vazio, ou um objeto inline (equação ou imagem), localizado no texto do documento."""

    start: int
    end: int
    is_bold: bool
    is_italic: bool
    is_strikethrough: bool
    vertical_align: VerticalAlign = VerticalAlign.BASELINE
    vertical_align_inferred: bool = False
    is_math_font: bool = False
    vertical_from_geometry: bool = False
    restored: tuple[str, ...] = ()
    inline: MathRun | ImageRun | None = None
    unmapped_offsets: tuple[int, ...] = ()
    region: str | None = None
    formula_fragment: bool = False
    figure_text: bool = False
    orphan_line: bool = False


@dataclass(frozen=True)
class _FlatParagraph:
    """Onde cada parágrafo está no texto do documento, com a página e o título de seção de ``RawParagraph``
    (só PDF)."""

    start: int
    end: int
    page: int | None
    is_title: bool
    large: bool = False
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class _FlatDocument:
    """O documento inteiro como texto corrido, com a posição de cada trecho e de cada parágrafo."""
    text: str
    runs: tuple[_PlacedRun, ...]
    run_ends: tuple[int, ...]
    paragraphs: tuple[_FlatParagraph, ...] = ()
    paragraph_ends: tuple[int, ...] = ()
    inline_breaks: tuple[int, ...] = ()
    inline_multiple: tuple[int, ...] = ()
    soft_titles: frozenset[int] = frozenset()
    solution_labels: frozenset[int] = frozenset()


def _paragraph_text_and_bold(paragraph) -> tuple[str, list[bool]]:
    text: list[str] = []
    bold: list[bool] = []
    for run in paragraph.runs:
        if isinstance(run, (MathRun, ImageRun)):
            text.append(INLINE_OBJECT_PLACEHOLDER)
            bold.append(False)
        elif run.text:
            text.append(run.text)
            bold.extend([bool(run.is_bold)] * len(run.text))
    return "".join(text), bold


_LABEL_AFTER_OBJECTS = re.compile(
    r"^(?P<objects>￼+)(?=\(?[A-Ea-e]\)(?:[ \t\xa0]|$)|Quest[aã]o[ \t\xa0]+\d|Exerc[ií]cio[ \t\xa0]+\d)", re.IGNORECASE
)


def _objects_before_label(text: str) -> int:
    match = _LABEL_AFTER_OBJECTS.match(text)
    return len(match.group("objects")) if match else 0


OPEN_LABEL_PARAGRAPHS = 8


def _flatten(document: RichRawDocument) -> _FlatDocument:
    parts: list[str] = []
    runs: list[_PlacedRun] = []
    placed: list[_FlatParagraph] = []
    breaks: list[int] = []
    multiple: list[int] = []
    offset = 0
    open_label, open_age = None, 0
    texts = [_paragraph_text_and_bold(paragraph) for paragraph in document.paragraphs]

    for index, paragraph in enumerate(document.paragraphs):
        if index > 0:
            parts.append("\n")
            offset += 1
        paragraph_start = offset
        next_text = texts[index + 1][0] if index + 1 < len(texts) else None
        later_text = texts[index + 2][0] if index + 2 < len(texts) else None
        planned, several = inline_alternative_plan(texts[index][0], texts[index][1], next_text, later_text)
        cuts = set(planned)
        paragraph_text = texts[index][0]
        if any(pattern.match(paragraph_text) for pattern in EXERCISE_PATTERNS):
            open_label, open_age = None, 0
        else:
            refreshed = False
            if cuts:
                refreshed, open_label = True, label_at(paragraph_text, max(cuts) + 1) or open_label
            elif open_label is not None:
                extra, last = continuation_plan(paragraph_text, open_label)
                if extra:
                    cuts, open_label, refreshed = set(extra), last, True
            if not refreshed and leading_label(paragraph_text) is not None:
                open_label, refreshed = leading_label(paragraph_text), True
            open_age = 0 if refreshed else open_age + 1
            if open_age > OPEN_LABEL_PARAGRAPHS:
                open_label, open_age = None, 0
        breaks.extend(paragraph_start + cut for cut in sorted(cuts))
        if several:
            multiple.append(paragraph_start)
        consumed = 0
        objects_before_label = _objects_before_label(texts[index][0])
        for run in paragraph.runs:
            if isinstance(run, (MathRun, ImageRun)):
                runs.append(_PlacedRun(offset, offset + 1, False, False, False, inline=run))
                parts.append(INLINE_OBJECT_PLACEHOLDER)
                offset += 1
                consumed += 1
                if objects_before_label and consumed == objects_before_label:
                    parts.append("\n")
                    offset += 1
                continue
            if not run.text:
                continue
            runs.append(
                _PlacedRun(
                    offset,
                    offset + len(run.text),
                    run.is_bold,
                    run.is_italic,
                    run.is_strikethrough,
                    run.vertical_align,
                    run.vertical_align_inferred,
                    run.is_math_font,
                    vertical_from_geometry=run.vertical_from_geometry,
                    restored=run.restored,
                    unmapped_offsets=run.unmapped_offsets,
                    region=run.region,
                    formula_fragment=run.formula_fragment,
                    figure_text=run.figure_text,
                    orphan_line=run.orphan_line,
                )
            )
            text = run.text
            if cuts:
                text = "".join("\n" if consumed + i in cuts else char for i, char in enumerate(text))
            parts.append(text)
            offset += len(run.text)
            consumed += len(run.text)
        placed.append(
            _FlatParagraph(
                paragraph_start, offset, paragraph.page, paragraph.is_title, paragraph.title_large, paragraph.notes
            )
        )

    return _FlatDocument(
        text="".join(parts),
        runs=tuple(runs),
        run_ends=tuple(run.end for run in runs),
        paragraphs=tuple(placed),
        paragraph_ends=tuple(p.end for p in placed),
        inline_breaks=tuple(breaks),
        inline_multiple=tuple(multiple),
    )


def document_text(document: RichRawDocument) -> str:
    return _flatten(document).text


def _stripped_span(text: str, start: int, end: int) -> tuple[int, int]:
    raw = text[start:end]
    leading = len(raw) - len(raw.lstrip())
    return start + leading, start + leading + len(raw.strip())


def _inline_block(inline: MathRun | ImageRun) -> Block:
    if isinstance(inline, MathRun):
        return EquationBlock(xml=inline.xml, is_display=inline.is_display)
    return ImageBlock(
        image=inline.image,
        content_type=inline.content_type,
        width_emu=inline.width_emu,
        height_emu=inline.height_emu,
        region=inline.region,
    )


def _blocks_for_span(flat: _FlatDocument, start: int, end: int) -> list[Block]:
    if start >= end:
        return []

    blocks: list[Block] = []
    cursor = start
    first = bisect_right(flat.run_ends, start)

    for run in flat.runs[first:]:
        if run.start >= end:
            break
        piece_start = max(run.start, start)
        piece_end = min(run.end, end)
        if piece_start > cursor:
            blocks.append(TextBlock(text=flat.text[cursor:piece_start]))
        if run.inline is not None:
            blocks.append(_inline_block(run.inline))
        else:
            blocks.append(
                TextBlock(
                    text=flat.text[piece_start:piece_end],
                    is_bold=run.is_bold,
                    is_italic=run.is_italic,
                    is_strikethrough=run.is_strikethrough,
                    vertical_align=run.vertical_align,
                    region=run.region,
                )
            )
        cursor = piece_end

    if cursor < end:
        blocks.append(TextBlock(text=flat.text[cursor:end]))
    return blocks


def _formatted_blocks(
    flat: _FlatDocument, start: int, end: int, expected_text: str, description: str
) -> list[Block]:

    if flat.text[start:end] != expected_text:
        raise RuntimeError(
            f"inconsistência interna ao aplicar a formatação em {description}: "
            f"esperado {expected_text!r}, encontrado {flat.text[start:end]!r}"
        )
    return _blocks_for_span(flat, start, end)


def _format_exercise(flat: _FlatDocument, exercise: Exercise, regions: dict[str, Region]) -> Exercise:
    statement_position = exercise.statement.position
    start, end = _stripped_span(
        flat.text, statement_position.start_offset, statement_position.end_offset
    )
    spans = [(start, end)]
    statement = Statement(
        blocks=_formatted_blocks(
            flat,
            start,
            end,
            exercise.statement.blocks[0].text,
            f"enunciado do exercício {exercise.identifier}",
        ),
        position=statement_position,
    )

    alternatives = []
    for alternative in exercise.alternatives:
        position = alternative.position
        raw = flat.text[position.start_offset:position.end_offset]
        marker = ALTERNATIVE_OR_LONE_PATTERN.match(raw)
        marker_end = position.start_offset + (marker.end() if marker else 0)
        start, end = _stripped_span(flat.text, marker_end, position.end_offset)
        spans.append((start, end))
        alternatives.append(
            Alternative(
                label=alternative.label,
                blocks=_formatted_blocks(
                    flat,
                    start,
                    end,
                    alternative.blocks[0].text,
                    f"alternativa {alternative.label} do exercício {exercise.identifier}",
                ),
                position=position,
            )
        )

    formatted = replace(exercise, statement=statement, alternatives=alternatives)
    _flag_images(formatted)
    _note_inferred_marks(flat, formatted, spans)
    _note_math_font_spans(flat, formatted, spans)
    _note_unconverted_images(flat, formatted, spans)
    _note_displaced_regions(flat, formatted, spans)
    _note_unmapped_characters(flat, formatted, spans)
    _note_regions(formatted, regions)
    _note_formula_fragments(flat, formatted, spans)
    _note_figure_text(flat, formatted, spans)
    _note_orphan_lines(flat, formatted, spans)
    _note_paragraph_origins(flat, formatted, spans)
    _note_geometry_scripts(flat, formatted, spans)
    _note_restored_characters(flat, formatted, spans)
    return formatted


def restored_characters_issue(restored: list[str]) -> str:
    counts: dict[str, int] = {}
    for text in restored:
        counts[text] = counts.get(text, 0) + 1
    detail = ", ".join(f"{text} x{count}" for text, count in counts.items())
    return f"{len(restored)} caractere(s) restaurado(s) por tabela de fonte (T1): {detail}"


def _restored_in(flat: _FlatDocument, spans) -> list[str]:
    restored: list[str] = []
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            restored.extend(run.restored)
    return restored


def _note_restored_characters(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    restored = _restored_in(flat, spans)
    if restored:
        flag(exercise, restored_characters_issue(restored), Confidence.MEDIUM)


def geometry_scripts_issue(count: int, example: str) -> str:
    return (
        f"posição de subscrito/sobrescrito inferida pela geometria (PDF) em {count} trecho(s), "
        f"ex.: {example}: revisar"
    )


def _script_groups(flat: _FlatDocument, spans) -> list[tuple[int, int]]:
    groups: list[tuple[int, int]] = []
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            if not run.vertical_from_geometry:
                continue
            if groups and groups[-1][1] == run.start and groups[-1][0] >= start:
                groups[-1] = (groups[-1][0], run.end)
            else:
                groups.append((run.start, run.end))
    return groups


def _script_example(text: str, group: tuple[int, int]) -> str:
    start, end = group
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    before = text[max(line_start, start - 8):start].lstrip()
    after = text[end:min(line_end, end + 6)].rstrip()
    return f'"{before}[{text[start:end]}]{after}"'


def _note_geometry_scripts(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    groups = _script_groups(flat, spans)
    if groups:
        flag(exercise, geometry_scripts_issue(len(groups), _script_example(flat.text, groups[0])), Confidence.MEDIUM)


def formula_fragments_issue(count: int) -> str:
    return (
        f"{count} linha(s) só de número que parecia(m) o marcador de um exercício é(são) parte de "
        "uma fração (fórmula): não abriu(ram) exercício"
    )


def _count_fragments(flat: _FlatDocument, spans) -> int:
    count = 0
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            count += run.formula_fragment
    return count


TABLE_ISSUE = "texto de tabela linearizado: confira a ordem"
TEXTBOX_ISSUE = "texto de caixa de texto: entrou logo depois do parágrafo âncora, confira a posição"
DELETED_ISSUE = "texto excluído por alteração rastreada ignorado"
AUTO_NUMBER_ISSUE = "numeração automática do Word reconstruída (o número não está no texto do arquivo): confira os números"
_ORIGIN_ISSUES = (
    (NOTE_TABLE, TABLE_ISSUE, Confidence.MEDIUM),
    (NOTE_TEXTBOX, TEXTBOX_ISSUE, None),
    (NOTE_DELETED, DELETED_ISSUE, None),
    (NOTE_AUTO_NUMBER, AUTO_NUMBER_ISSUE, None),
)


def _origins(flat: _FlatDocument, spans) -> set[str]:
    found: set[str] = set()
    for start, end in spans:
        for paragraph in flat.paragraphs[bisect_left(flat.paragraph_ends, start):]:
            if paragraph.start > end:
                break
            found.update(paragraph.notes)
    return found


def _note_paragraph_origins(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    found = _origins(flat, spans)
    for note, issue, confidence in _ORIGIN_ISSUES:
        if note in found:
            if confidence is None:
                exercise.issues.append(issue)
            else:
                flag(exercise, issue, confidence)


def figure_text_issue(count: int) -> str:
    return (
        f"texto possivelmente pertence a figura vetorial não reconhecida ({count} trecho(s)): "
        "ficou como texto, confira a figura no original"
    )


def _count_figure_text(flat: _FlatDocument, spans) -> int:
    count = 0
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            count += run.figure_text
    return count


def _note_figure_text(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    count = _count_figure_text(flat, spans)
    if count:
        flag(exercise, figure_text_issue(count), Confidence.MEDIUM)


def orphan_line_issue(count: int) -> str:
    return (
        "linha curta abaixo da linha anterior pode ser parte de uma fração ou expoente: confira "
        f"({count} linha(s)); ela ficou como texto, no lugar em que o PDF a tem"
    )


def _count_orphan_lines(flat: _FlatDocument, spans) -> int:
    count = 0
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            count += run.orphan_line
    return count


def _note_orphan_lines(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    count = _count_orphan_lines(flat, spans)
    if count:
        flag(exercise, orphan_line_issue(count), Confidence.MEDIUM)


def _note_formula_fragments(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    count = _count_fragments(flat, spans)
    if count:
        flag(exercise, formula_fragments_issue(count), Confidence.MEDIUM)

def _unresolved_inline(blocks: list[Block], regions: dict[str, Region]) -> list[Region]:
    ids = {b.region for b in blocks if isinstance(b, TextBlock) and b.region in regions and regions[b.region].unresolved}
    return [regions[region_id] for region_id in sorted(ids)]


FRAME_INCLUDED_PREFIX = "fórmula(s) com moldura"
FRAME_NOT_SIMPLE_PREFIX = "fórmula(s) dentro de uma moldura"


def _frame_issues(blocks: list[Block], regions: dict[str, Region]) -> list[str]:
    ids = {b.region for b in blocks if isinstance(b, (TextBlock, ImageBlock)) and b.region in regions}
    framed = [regions[region_id].frame for region_id in sorted(ids) if regions[region_id].frame]
    included = sum(frame == FrameKind.INCLUDED for frame in framed)
    not_simple = len(framed) - included
    issues = []
    if included:
        issues.append(
            f"{included} {FRAME_INCLUDED_PREFIX} em volta incluída no recorte da imagem: "
            "no texto a moldura se perde"
        )
    if not_simple:
        issues.append(
            f"{not_simple} {FRAME_NOT_SIMPLE_PREFIX} que cerca mais que a fórmula: a moldura não "
            "vai no recorte"
        )
    return issues


def unresolved_inline_issue(found: list[Region]) -> str:
    reasons: dict[str, int] = {}
    for region in found:
        for reason in region.unresolved:
            reasons[reason] = reasons.get(reason, 0) + 1
    detail = ", ".join(f"{reason} ({count})" for reason, count in reasons.items())
    return (
        f"{len(found)} fórmula(s) inline com texto não resolvido [{detail}]: a linha inteira sai como "
        "imagem no modo automático; o texto extraído fica no JSON e no texto alternativo"
    )


def displayed_formulas_issue(count: int) -> str:
    return (
        f"{count} fórmula(s) exibida(s) como recorte de imagem do PDF: o texto extraído "
        "da região fica no JSON e no texto alternativo da imagem"
    )


def fractions_issue(fractions: list[Region]) -> str:
    example = ", ".join(f"{r.fraction[0]}/{r.fraction[1]}" for r in fractions[:3])
    return (
        f"{len(fractions)} fração(ões) empilhada(s) em fonte comum reconstruída(s) a partir de linhas separadas "
        f"do PDF (numerador e denominador; ex.: {example}): confira a fração; o texto original fica no JSON"
    )


def _fraction_regions(blocks: list[Block], regions: dict[str, Region]) -> list[Region]:
    ids = {b.region for b in blocks if isinstance(b, TextBlock) and b.region in regions and regions[b.region].fraction}
    return [regions[region_id] for region_id in sorted(ids)]


def _note_regions(exercise: Exercise, regions: dict[str, Region]) -> None:
    blocks = [*exercise.statement.blocks, *(b for a in exercise.alternatives for b in a.blocks)]
    found = [regions[b.region] for b in blocks if isinstance(b, ImageBlock) and b.region in regions]
    formulas = sum(r.kind == RegionKind.FORMULA and r.mode == RegionMode.DISPLAY for r in found)
    if formulas:
        flag(exercise, displayed_formulas_issue(formulas), Confidence.MEDIUM)
    unresolved = _unresolved_inline(blocks, regions)
    if unresolved:
        flag(exercise, unresolved_inline_issue(unresolved), Confidence.MEDIUM)
    fractions = _fraction_regions(blocks, regions)
    if fractions:
        flag(exercise, fractions_issue(fractions), Confidence.MEDIUM)
    for issue in _frame_issues(blocks, regions):
        flag(exercise, issue, Confidence.MEDIUM)
    lost = sum(r.text.count("\ufffd") for r in found)
    if lost:
        flag(exercise, region_unmapped_issue(lost), Confidence.MEDIUM)
    restored = _restored_in_regions(found)
    if restored:
        flag(exercise, region_restored_issue(restored), Confidence.MEDIUM)
    figures = [r for r in found if r.kind == RegionKind.FIGURE]
    if figures:
        flag(exercise, vector_figures_issue(len(figures)), Confidence.MEDIUM)
    if any(r.possible_table for r in figures):
        flag(exercise, POSSIBLE_TABLE_ISSUE, Confidence.MEDIUM)
    if any(r.beside_text for r in figures):
        flag(exercise, BESIDE_TEXT_ISSUE, Confidence.MEDIUM)


BESIDE_TEXT_ISSUE = "figura ao lado do texto: posição aproximada, confira"


def region_restored_issue(restored: list[str]) -> str:
    return restored_characters_issue(restored) + ", no texto de recortes de região (texto alternativo e JSON)"


def _restored_in_regions(found: list[Region]) -> list[str]:
    return [char for region in found if region.mode == RegionMode.DISPLAY for char in region.restored]


def vector_figures_issue(count: int) -> str:
    return (
        f"{count} figura(s) vetorial(is) recortada(s) do PDF como imagem: os rótulos de "
        "texto dela(s) ficam no JSON e no texto alternativo da imagem"
    )


POSSIBLE_TABLE_ISSUE = (
    "região vetorial possivelmente tabela: recortada como figura, com o texto das "
    "células no JSON — conferir se a tabela deveria ser texto"
)


def region_unmapped_issue(count: int) -> str:
    return (
        f"{count} caractere(s) não mapeado(s) pela fonte no texto de recortes de região, "
        "substituído(s) por \ufffd"
    )


def preamble_math_issue(count: int) -> str:
    return (
        f"{count} trecho(s) em fonte matemática no preâmbulo — extração de PDF não garante "
        "ordem nem correção de fórmulas, revisar manualmente"
    )


def _preamble_issues(
    flat: _FlatDocument, start: int, end: int, blocks: list[Block], regions: dict[str, Region]
) -> list[str]:

    issues = []
    math = unmapped = 0
    fragments = _count_fragments(flat, [(start, end)])
    figure_text = _count_figure_text(flat, [(start, end)])
    orphans = _count_orphan_lines(flat, [(start, end)])
    scripts = _script_groups(flat, [(start, end)])
    restored = _restored_in(flat, [(start, end)])
    first = bisect_right(flat.run_ends, start)
    for run in flat.runs[first:]:
        if run.start >= end:
            break
        math += run.is_math_font
        unmapped += sum(start <= run.start + offset < end for offset in run.unmapped_offsets)
    if math:
        issues.append(preamble_math_issue(math))
    if unmapped:
        issues.append(unmapped_characters_issue(unmapped))
    if fragments:
        issues.append(formula_fragments_issue(fragments))
    if figure_text:
        issues.append(figure_text_issue(figure_text))
    if orphans:
        issues.append(orphan_line_issue(orphans))
    origins = _origins(flat, [(start, end)])
    issues.extend(issue for note, issue, _ in _ORIGIN_ISSUES if note in origins)
    if _has_displaced_regions(flat, [(start, end)]):
        issues.append(DISPLACED_REGION_ISSUE)
    if scripts:
        issues.append(geometry_scripts_issue(len(scripts), _script_example(flat.text, scripts[0])))
    if restored:
        issues.append(restored_characters_issue(restored))
    found = [regions[b.region] for b in blocks if isinstance(b, ImageBlock) and b.region in regions]
    formulas = sum(r.kind == RegionKind.FORMULA and r.mode == RegionMode.DISPLAY for r in found)
    unresolved = _unresolved_inline(blocks, regions)
    figures = [r for r in found if r.kind == RegionKind.FIGURE]
    lost = sum(r.text.count("\ufffd") for r in found)
    if lost:
        issues.append(region_unmapped_issue(lost))
    restored_in_regions = _restored_in_regions(found)
    if restored_in_regions:
        issues.append(region_restored_issue(restored_in_regions))
    if formulas:
        issues.append(displayed_formulas_issue(formulas))
    if unresolved:
        issues.append(unresolved_inline_issue(unresolved))
    fractions = _fraction_regions(blocks, regions)
    if fractions:
        issues.append(fractions_issue(fractions))
    issues.extend(_frame_issues(blocks, regions))
    if figures:
        issues.append(vector_figures_issue(len(figures)))
    if any(r.possible_table for r in figures):
        issues.append(POSSIBLE_TABLE_ISSUE)
    if any(r.beside_text for r in figures):
        issues.append(BESIDE_TEXT_ISSUE)
    return issues


def _note_unmapped_characters(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    count = 0
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            count += sum(start <= run.start + offset < end for offset in run.unmapped_offsets)
    if count:
        flag(exercise, unmapped_characters_issue(count), Confidence.MEDIUM)


def _note_inferred_marks(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            if run.vertical_align_inferred:
                exercise.issues.append(_inferred_issue(flat.text, run))


def _inferred_issue(text: str, run: _PlacedRun) -> str:
    kind = "sobrescrito" if run.vertical_align == VerticalAlign.SUPERSCRIPT else "subscrito"
    line_start = text.rfind("\n", 0, run.start) + 1
    line_end = text.find("\n", run.end)
    if line_end == -1:
        line_end = len(text)
    before = text[max(line_start, run.start - 12):run.start].lstrip()
    after = text[run.end:min(line_end, run.end + 6)].rstrip()
    return (
        f"marcação de {kind} inferida por heurística, não explícita no documento: "
        f'"{text[run.start:run.end]}" em "{before}[{text[run.start:run.end]}]{after}"'
    )


def _note_math_font_spans(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    found: list[_PlacedRun] = []
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            if run.is_math_font:
                found.append(run)
    if found:
        flag(exercise, _math_font_issue(flat.text, found[0], len(found)), Confidence.MEDIUM)


UNCONVERTED_IMAGE_ISSUE = (
    "imagem do PDF em formato que não pôde ser convertido para um que o Word "
    "aceita: ficou só a posição, sem a figura"
)


def _note_unconverted_images(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            if isinstance(run.inline, ImageRun) and run.inline.conversion_failed:
                flag(exercise, UNCONVERTED_IMAGE_ISSUE, Confidence.MEDIUM)


DISPLACED_REGION_ISSUE = (
    "fórmula ou figura recortada do PDF saiu no fim da página, fora do lugar em que estava: confira a posição no original"
)


def _has_displaced_regions(flat: _FlatDocument, spans) -> bool:
    for start, end in spans:
        first = bisect_right(flat.run_ends, start)
        for run in flat.runs[first:]:
            if run.start >= end:
                break
            if isinstance(run.inline, ImageRun) and run.inline.out_of_place:
                return True
    return False


def _note_displaced_regions(flat: _FlatDocument, exercise: Exercise, spans) -> None:
    if _has_displaced_regions(flat, spans):
        flag(exercise, DISPLACED_REGION_ISSUE, Confidence.MEDIUM)


def _math_font_issue(text: str, run: _PlacedRun, count: int = 1) -> str:
    line_start = text.rfind("\n", 0, run.start) + 1
    line_end = text.find("\n", run.end)
    if line_end == -1:
        line_end = len(text)
    before = text[max(line_start, run.start - 12):run.start].lstrip()
    after = text[run.end:min(line_end, run.end + 12)].rstrip()
    return (
        f"{count} trecho(s) em fonte matemática — extração de PDF não garante ordem nem "
        f'correção de fórmulas, revisar manualmente (ex.: "{before}[{text[run.start:run.end]}]{after}")'
    )


def _flag_images(exercise: Exercise) -> None:
    blocks = list(exercise.statement.blocks)
    for alternative in exercise.alternatives:
        blocks.extend(alternative.blocks)
    count = sum(1 for block in blocks if isinstance(block, ImageBlock) and block.region is None)
    if count:
        flag(exercise, _image_issue(count), Confidence.MEDIUM)


def _image_issue(count: int) -> str:
    if count == 1:
        return "contém imagem: o conteúdo da figura não é lido como texto"
    return f"contém {count} imagens: o conteúdo das figuras não é lido como texto"


_SOLUTION_WORDS = frozenset(
    {"solucao", "solucoes", "gabarito", "gabaritos", "resolucao", "resolucoes", "resposta", "respostas",
     "comentado", "comentada", "comentados", "comentadas"}
)
_STATEMENT_WORDS = frozenset(
    {"enunciado", "enunciados", "exercicio", "exercicios", "questao", "questoes", "problema", "problemas",
     "lista", "listas"}
)

UNMATCHED_SOLUTION_ISSUE = "solução sem exercício de mesmo número no documento: confira a numeração"

UNDEFINED_KIND_ISSUE = (
    "a numeração recomeça numa página nova sem um título de seção que diga se a lista é de "
    "enunciados ou de soluções: tipo indefinido (as soluções vêm desmarcadas na seleção; esta não)"
)


def _marker_led(text: str) -> bool:
    return any(pattern.match(text) for pattern in EXERCISE_PATTERNS) or bool(ALTERNATIVE_PATTERN.match(text))


def _title_mode(text: str) -> ExerciseKind | None:
    if _marker_led(text):
        return None
    folded = "".join(
        char for char in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(char)
    )
    words = re.findall(r"[a-z]+|\d+", folded)
    if not words:
        return None
    if ":" not in text and _SOLUTION_WORDS.intersection(words) or words[-1] in _SOLUTION_WORDS:
        return ExerciseKind.SOLUTION
    if words[-1] in _STATEMENT_WORDS:
        return ExerciseKind.STATEMENT
    return None


_RESOLUTION = re.compile(r"^[ 	]*(?:Resolu[cç][aã]o|Solu[cç][aã]o)[ 	]*:", re.MULTILINE | re.IGNORECASE)


_LABELLED = tuple(EXERCISE_PATTERNS[3:5])
_ANSWER_LETTER = re.compile(r"[\[(]?[A-Ea-e][\])]?\.?")
_ANSWER_SOURCE = re.compile(r"\(.{1,40}\)")
_ANSWER_WORD = re.compile(r"(?:Respostas?|Gabarito)[ \t]*:?[ \t]*(?:[\[(]?[A-Ea-e][\])]?\.?)?", re.IGNORECASE)
_SOLUTION_LABEL = re.compile(
    r"^[ \t]*Respostas?[ \t]+d[ao][ \t]+(?:quest[aã]o|exerc[ií]cio)[ \t]+(?P<id>\d{1,3})[ \t]*:[ \t]*",
    re.MULTILINE | re.IGNORECASE,
)
_NUMBERED_KEY_LABEL = re.compile(r"^[ \t]*Gabarito[ \t]+(?P<id>\d{1,3})\b[ \t]*[:.\-]?[ \t]*", re.MULTILINE | re.IGNORECASE)
_ANSWER_TITLE_WORDS = frozenset({"gabarito", "gabaritos", "respostas"})
_RESOLUTION_HEADING = re.compile(r"(?:Resolu[cç][aã]o|Solu[cç][aã]o|Coment[aá]rios?|Justificativa)\b", re.IGNORECASE)
ANSWER_TITLE_MAX_CHARS = 80


def _is_answer_key_line(text: str) -> bool:
    stripped = text.strip()
    if not 0 < len(stripped) <= ANSWER_TITLE_MAX_CHARS or stripped[-1] in ".;?!" or _marker_led(stripped):
        return False
    folded = "".join(c for c in unicodedata.normalize("NFKD", stripped.lower()) if not unicodedata.combining(c))
    words = re.findall(r"[a-z]+", folded)
    return bool(words) and words[0] in _ANSWER_TITLE_WORDS and _is_answer_key_title(stripped)


def _solution_labels(flat: _FlatDocument, blocked) -> list[tuple[int, int, str]]:
    def free(pattern):
        return [m for m in pattern.finditer(flat.text) if not any(a <= m.start() < b for a, b in blocked)]

    labels = [(match.start(), match.end(), match.group("id")) for match in free(_SOLUTION_LABEL)]
    chain: list[tuple[int, int, str]] = []
    for match in free(_NUMBERED_KEY_LABEL):
        if chain and int(match.group("id")) != int(chain[-1][2]) + 1:
            labels += chain if len(chain) >= ANSWER_MIN_CHAIN else []
            chain = []
        chain.append((match.start(), match.end(), match.group("id")))
    labels += chain if len(chain) >= ANSWER_MIN_CHAIN else []
    return sorted(labels)


def _is_answer_block(flat: _FlatDocument, block: RawExerciseBlock) -> bool:
    if block.position.start_offset in flat.solution_labels:
        return True
    if not any(pattern.match(block.text) for pattern in _LABELLED):
        return False
    body = flat.text[block.marker_end_offset:block.position.end_offset]
    lines = [line.strip() for line in body.split("\n") if line.strip()]
    if lines and _ANSWER_SOURCE.fullmatch(lines[0]) and not _ANSWER_LETTER.fullmatch(lines[0]):
        lines = lines[1:]
    if lines and _ANSWER_WORD.fullmatch(lines[0]):
        return True
    if not lines or not _ANSWER_LETTER.fullmatch(lines[0]):
        return False
    return len(lines) == 1 or bool(_RESOLUTION_HEADING.match(lines[1])) or (len(lines) == 2 and _is_answer_key_line(lines[1]))


def _is_labelled(block: RawExerciseBlock) -> bool:
    return any(pattern.match(block.text) for pattern in (*_LABELLED, _SOLUTION_LABEL, _NUMBERED_KEY_LABEL))


def _promote_answer_titles(flat: _FlatDocument, blocks: list[RawExerciseBlock]) -> _FlatDocument:
    answers = [block for block in blocks if _is_answer_block(flat, block)]
    if not answers:
        return flat
    starts = {block.position.start_offset for block in answers}
    filled = [p for p in flat.paragraphs if flat.text[p.start:p.end].strip()]
    promoted: set[int] = set()

    def first_char(paragraph: _FlatParagraph) -> int:
        text = flat.text[paragraph.start:paragraph.end]
        return paragraph.start + len(text) - len(text.lstrip())

    for index, paragraph in enumerate(filled):
        text = flat.text[paragraph.start:paragraph.end]
        if paragraph.is_title or not _is_answer_key_line(text) or first_char(paragraph) in starts:
            continue
        following = filled[index + 1] if index + 1 < len(filled) else None
        if following is not None and first_char(following) in starts:
            promoted.add(paragraph.start)
            continue
        inside = next((b for b in answers if b.marker_end_offset <= paragraph.start < b.position.end_offset), None)
        if (
            inside is not None
            and not flat.text[paragraph.end:inside.position.end_offset].strip()
            and _ANSWER_LETTER.fullmatch(flat.text[inside.marker_end_offset:paragraph.start].strip())
        ):
            promoted.add(paragraph.start)
    if not promoted:
        return flat
    paragraphs = tuple(replace(p, is_title=True) if p.start in promoted else p for p in flat.paragraphs)
    return replace(flat, paragraphs=paragraphs, soft_titles=frozenset(promoted))


LABELLED_MIN_CHAIN = 3


def _steps_inside_solutions(flat: _FlatDocument, blocks: list[RawExerciseBlock]) -> list[tuple[int, int]]:
    explicit = [index for index, block in enumerate(blocks) if _is_answer_block(flat, block)]
    if not explicit:
        return []
    first = explicit[0]
    only_labels = first >= LABELLED_MIN_CHAIN and all(_is_labelled(block) for block in blocks[:first])
    spans: list[tuple[int, int]] = []
    for position, index in enumerate(explicit):
        stop = explicit[position + 1] if position + 1 < len(explicit) else len(blocks)
        consecutive = (
            stop < len(blocks)
            and blocks[index].identifier.isdigit()
            and blocks[stop].identifier.isdigit()
            and int(blocks[stop].identifier) == int(blocks[index].identifier) + 1
        )
        if not (consecutive or only_labels):
            continue
        for block in blocks[index + 1:stop]:
            if not _is_labelled(block):
                spans.append((block.position.start_offset, block.marker_end_offset))
    return spans


NESTED_MIN_MAIN = 3
NESTED_MIN_RUN = 2
NESTED_MAX_RUN = 20
NESTED_RESTART_MAX = 2


def _title_between(flat: _FlatDocument, start: int, stop: int) -> bool:
    return any(
        paragraph.is_title and start < paragraph.start < stop and flat.text[paragraph.start:paragraph.end].strip()
        for paragraph in flat.paragraphs
    )


def _nested_numbering(flat: _FlatDocument, blocks: list[RawExerciseBlock]) -> list[tuple[int, int]]:
    numbers = [int(b.identifier) if b.identifier.isdigit() else None for b in blocks]
    spans: list[tuple[int, int]] = []
    previous, chain, index = None, 0, 0
    while index < len(blocks):
        number = numbers[index]
        if number is None:
            previous, chain, index = None, 0, index + 1
            continue
        if previous is None or number == previous + 1:
            chain = chain + 1 if previous is not None else 1
            previous, index = number, index + 1
            continue
        if number <= NESTED_RESTART_MAX and number <= previous and chain >= NESTED_MIN_MAIN:
            stop = next(
                (j for j in range(index + 1, min(len(blocks), index + NESTED_MAX_RUN + 1)) if numbers[j] == previous + 1), None
            )
            run = numbers[index:stop] if stop is not None else []
            if (
                stop is not None
                and len(run) >= NESTED_MIN_RUN
                and None not in run
                and all(a < b for a, b in zip(run, run[1:]))
                and not _title_between(flat, blocks[index - 1].position.start_offset, blocks[stop].position.start_offset)
            ):
                spans.extend((b.position.start_offset, b.marker_end_offset) for b in blocks[index:stop])
                index = stop
                continue
        previous, chain, index = number, 1, index + 1
    return spans


_SUM_ITEM = re.compile(r"^[ \t]*(?P<id>\d{2})\)[ \t]+(?=\S)", re.MULTILINE)
SUM_MIN_CHAIN = 3
SUM_PROPOSITIONS_ISSUE = (
    "proposições de somatória (01, 02, 04, 08...) mantidas no enunciado: não são exercícios nem alternativas"
)


def _sum_propositions(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    chain: list[tuple[int, int]] = []
    expected = 1
    for match in _SUM_ITEM.finditer(text):
        number = int(match.group("id"))
        if number != expected:
            if len(chain) >= SUM_MIN_CHAIN:
                spans.extend(chain)
            chain, expected = [], 1
        if number == expected:
            chain.append((match.start(), match.end()))
            expected *= 2
    if len(chain) >= SUM_MIN_CHAIN:
        spans.extend(chain)
    return spans


def _split_resolutions(
    flat: _FlatDocument, blocks: list[RawExerciseBlock], kinds, answers=frozenset()
) -> tuple[list[RawExerciseBlock], set[int]]:
    result: list[RawExerciseBlock] = []
    starts: set[int] = set()
    for block, kind in zip(blocks, kinds):
        match = None
        if kind != ExerciseKind.SOLUTION and block.position.start_offset not in answers:
            match = next((m for m in _RESOLUTION.finditer(block.text) if m.start() > 0), None)
        if match is None:
            result.append(block)
            continue
        cut = block.position.start_offset + match.start()
        end = block.position.end_offset
        result.append(
            RawExerciseBlock(
                identifier=block.identifier,
                text=flat.text[block.position.start_offset:cut],
                marker_end_offset=block.marker_end_offset,
                position=make_position(flat.text, block.position.start_offset, cut),
            )
        )
        result.append(
            RawExerciseBlock(
                identifier=block.identifier,
                text=flat.text[cut:end],
                marker_end_offset=block.position.start_offset + match.end(),
                position=make_position(flat.text, cut, end),
            )
        )
        starts.add(cut)
    return result, starts


_ANSWER_FORMATS = [
    re.compile(r"^[ 	]*(?P<id>\d{1,3})[ 	]*[-–][ 	]*[A-Ea-e][ 	]*[:•|.)]", re.MULTILINE),
    re.compile(r"^[ 	]*Se[cç][aã]o[ 	]+\d+[ 	]*[-–][ 	]*Quest[aã]o[ 	]+(?P<id>\d{1,3})[ 	]*:", re.MULTILINE | re.IGNORECASE),
    re.compile(r"^[ 	]*(?P<id>\d{1,3})[ 	]+[A-Ea-e](?:\)|[ \t])", re.MULTILINE),
]
ANSWER_MIN_CHAIN = 3


def _answer_key_markers(flat: _FlatDocument, blocked) -> list[tuple[int, int, str]]:
    start = next(
        (p.start for p in flat.paragraphs if p.is_title and _is_answer_key_title(flat.text[p.start:p.end])), None
    )
    if start is None:
        return []
    best: list[tuple[int, int, str]] = []
    for pattern in _ANSWER_FORMATS:
        chain, last = [], 0
        for match in pattern.finditer(flat.text, start):
            if any(a <= match.start() < b for a, b in blocked):
                continue
            number = int(match.group("id"))
            if number == last + 1 or (number == 1 and last > 1):
                chain.append((match.start(), match.end(), match.group("id")))
                last = number
        if len(chain) > len(best):
            best = chain
    return best if len(best) >= ANSWER_MIN_CHAIN else []


def _is_answer_key_title(text: str) -> bool:
    folded = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    words = re.findall(r"[a-z]+", folded)
    if not words:
        return False
    if ":" in text:
        return words[-1] in {"gabarito", "gabaritos", "resposta", "respostas"}
    return bool({"gabarito", "gabaritos", "resposta", "respostas"}.intersection(words))


def _starts_a_page(flat: _FlatDocument, offset: int) -> bool:
    starts = [paragraph.start for paragraph in flat.paragraphs]
    index = bisect_right(starts, offset) - 1
    if index < 0 or flat.paragraphs[index].page is None:
        return False
    page = flat.paragraphs[index].page
    for earlier in reversed(flat.paragraphs[:index]):
        if earlier.is_title:
            continue
        return earlier.page != page
    return True


REPEATED_ANSWER_TITLES = 3


def _classify_kinds(
    flat: _FlatDocument, exercises: list[Exercise], breaks=(), answers=frozenset()
) -> list[tuple[ExerciseKind, str | None]]:

    titles = [
        (paragraph.start, mode, _is_answer_key_title(flat.text[paragraph.start:paragraph.end]), paragraph.start in flat.soft_titles)
        for paragraph in flat.paragraphs
        if paragraph.is_title
        for mode in [_title_mode(flat.text[paragraph.start:paragraph.end])]
        if mode is not None
    ]
    ends = {paragraph.start: paragraph.end for paragraph in flat.paragraphs}
    name = {s: " ".join(flat.text[s:ends[s]].split()).lower() for s, _mode, key, _soft in titles if key}
    counts = Counter(name.values())
    repeated = any(count >= REPEATED_ANSWER_TITLES for count in counts.values())
    kind, cursor, previous, locked = ExerciseKind.STATEMENT, 0, None, False
    inline_answer = False
    previous_start = None
    soft = False
    stated: set[int] = set()
    answered: set[int] = set()
    result: list[tuple[ExerciseKind, str | None]] = []
    for exercise in exercises:
        start = exercise.position.start_offset
        changed = False
        while cursor < len(titles) and titles[cursor][0] < start:
            if not locked:
                kind, changed = titles[cursor][1], True
                locked = titles[cursor][2]
                soft = locked and titles[cursor][3]
                inline_answer = locked and not soft and repeated
                answered = set()
            cursor += 1
        number = int(exercise.identifier) if exercise.identifier.isdigit() else None
        if inline_answer and locked and start not in answers and number is not None and stated and number == max(stated) + 1:
            kind, locked, inline_answer = ExerciseKind.STATEMENT, False, False
        if soft and start not in answers and number is not None and (number in answered or number > max(stated, default=0)):
            kind, locked, soft, changed = ExerciseKind.STATEMENT, False, False, True
        if soft and number is not None:
            answered.add(number)
        if kind == ExerciseKind.STATEMENT and start not in answers and number is not None:
            stated.add(number)
        explained = previous_start is not None and any(previous_start < point <= start for point in breaks)
        if (
            not changed and not explained and number == 1 and previous is not None and previous >= 3
            and _starts_a_page(flat, start)
        ):
            kind = ExerciseKind.UNDEFINED
        result.append((kind, UNDEFINED_KIND_ISSUE if kind == ExerciseKind.UNDEFINED else None))
        if number is not None:
            previous = number
        previous_start = start
    return result


def _is_section_title(flat: _FlatDocument, paragraph: _FlatParagraph, keyword_only: bool = False) -> bool:
    if not paragraph.is_title:
        return False
    text = flat.text[paragraph.start:paragraph.end]
    if not text.strip():
        return False
    if _marker_led(text):
        return not keyword_only and _is_numbered_title(flat, paragraph, text)
    if text.count(")") > text.count("("):
        return False
    return (
        _title_mode(text) is not None
        or (paragraph.large and not keyword_only)
        or (not keyword_only and _is_chapter_heading(text))
    )


CHAPTER_HEADING = re.compile(r"^\s*\d{1,2}[ \t]+[A-ZÀ-Ý][^\n]{3,70}$")


def _is_chapter_heading(text: str) -> bool:
    stripped = text.strip()
    return bool(CHAPTER_HEADING.match(stripped)) and stripped[-1] not in ".:;?!"


NUMBERED_TITLE = re.compile(r"^\s*\d+[.)]\s+\S")
NUMBERED_TITLE_MAX_CHARS = 80


def _is_numbered_title(flat: _FlatDocument, paragraph: _FlatParagraph, text: str) -> bool:
    stripped = text.strip()
    if not paragraph.large or len(stripped) > NUMBERED_TITLE_MAX_CHARS or not NUMBERED_TITLE.match(stripped):
        return False
    if stripped[-1] in ".:;?!":
        return False
    following = next((line for line in flat.text[paragraph.end:].split("\n") if line.strip()), "")
    return not ALTERNATIVE_PATTERN.match(following)


def _alternatives_after(flat: _FlatDocument, start: int, end: int) -> bool:
    return any(ALTERNATIVE_PATTERN.match(line) for line in flat.text[start:end].split("\n"))


def _cut_point(flat: _FlatDocument, start: int, end: int, keyword_only: bool) -> int | None:
    for paragraph in flat.paragraphs:
        if start < paragraph.start < end and _is_section_title(flat, paragraph, keyword_only):
            if keyword_only or not _alternatives_after(flat, paragraph.end, end):
                return paragraph.start
    return None


def _title_before_first_exercise(flat: _FlatDocument, first: int) -> int | None:
    before = [p for p in flat.paragraphs if p.start < first and flat.text[p.start:p.end].strip()]
    if len(before) < 2:
        return None
    last = before[-1]
    if _is_section_title(flat, last) and last.large:
        return last.start
    return None


def _first_chapter_heading(flat: _FlatDocument, first: int) -> int | None:
    for paragraph in flat.paragraphs:
        if paragraph.start >= first:
            break
        text = flat.text[paragraph.start:paragraph.end]
        if paragraph.is_title and _is_chapter_heading(text) and text.strip().split()[0] == "1":
            return paragraph.start if any(flat.text[p.start:p.end].strip() for p in flat.paragraphs if p.start < paragraph.start) else None
    return None


def _sections(flat: _FlatDocument, start: int, end: int, regions: dict[str, Region]) -> list[Section]:
    titles = [p for p in flat.paragraphs if start <= p.start < end and _is_section_title(flat, p)]
    sections = []
    for index, title in enumerate(titles):
        stop = titles[index + 1].start if index + 1 < len(titles) else end
        lead_start, lead_end = _stripped_span(flat.text, title.end, stop)
        text = flat.text[title.start:title.end].strip()
        blocks = _blocks_for_span(flat, lead_start, lead_end)
        sections.append(
            Section(
                title=text,
                page=title.page,
                kind=_title_mode(text),
                blocks=blocks,
                position=make_position(flat.text, title.start, stop),
                issues=_preamble_issues(flat, lead_start, lead_end, blocks, regions),
            )
        )
    return sections


def _cut_sections(
    flat: _FlatDocument, blocks: list[RawExerciseBlock], regions: dict[str, Region]
) -> tuple[list[RawExerciseBlock], list[Section], int]:

    if not blocks:
        return blocks, [], len(flat.text)
    first = blocks[0].position.start_offset
    sections: list[Section] = []
    preamble_end = first
    cut = _cut_point(flat, -1, first, keyword_only=True)
    if cut is None:
        cut = _title_before_first_exercise(flat, first) or _first_chapter_heading(flat, first)
    if cut is not None:
        found = _sections(flat, cut, first, regions)
        if found:
            preamble_end = found[0].position.start_offset
            sections.extend(found)
    result = []
    for block in blocks:
        start, end = block.position.start_offset, block.position.end_offset
        opening = next((p for p in flat.paragraphs if p.start == start), None)
        if opening is not None and _is_section_title(flat, opening) and _marker_led(flat.text[opening.start:opening.end]):
            sections.extend(_sections(flat, start, end, regions))
            continue
        cut = _cut_point(flat, start, end, keyword_only=False)
        if cut is None:
            result.append(block)
            continue
        result.append(
            RawExerciseBlock(
                identifier=block.identifier,
                text=flat.text[start:cut],
                marker_end_offset=block.marker_end_offset,
                position=make_position(flat.text, start, cut),
            )
        )
        sections.extend(_sections(flat, cut, end, regions))
    return result, sections, preamble_end


def assign_region_kinds(
    exercises: list[Exercise], regions: dict[str, Region]
) -> dict[str, Region]:

    kinds: dict[str, ExerciseKind] = {}
    for exercise in exercises:
        for part in (exercise.statement, *exercise.alternatives):
            for block in part.blocks:
                region = getattr(block, "region", None)
                if region in regions:
                    kinds[region] = exercise.kind
    return {key: replace(region, exercise_kind=kinds.get(key)) for key, region in regions.items()}


def parse_docx_document(document: RichRawDocument) -> tuple[list[Exercise], Preamble | None]:
    exercises, preamble, _ = parse_docx_document_full(document)
    return exercises, preamble


def paragraph_spans(document: RichRawDocument) -> list[tuple[int, int]]:
    return [(paragraph.start, paragraph.end) for paragraph in _flatten(document).paragraphs]


def parse_docx_document_full(document: RichRawDocument) -> tuple[list[Exercise], Preamble | None, list[Section]]:

    flat = _flatten(document)
    blocked = [(run.start, run.end) for run in flat.runs if run.formula_fragment]
    sums = _sum_propositions(flat.text)
    blocked += sums
    labels = _solution_labels(flat, blocked)
    flat = replace(flat, solution_labels=frozenset(start for start, _, _ in labels))
    found =segment_exercises(flat.text, blocked, [*_answer_key_markers(flat, blocked), *labels])
    promoted = _promote_answer_titles(flat, found)
    if promoted is not flat:
        flat = promoted
        found = segment_exercises(flat.text, blocked, [*_answer_key_markers(flat, blocked), *labels])
    steps = _steps_inside_solutions(flat, found)
    if steps:
        blocked += steps
        found = segment_exercises(flat.text, blocked, [*_answer_key_markers(flat, blocked), *labels])
    nested = _nested_numbering(flat, found)
    if nested:
        blocked += nested
        found = segment_exercises(flat.text, blocked, [*_answer_key_markers(flat, blocked), *labels])
    raw_blocks, sections, preamble_end = _cut_sections(flat, found, document.regions)
    breaks = sorted(
        {section.position.start_offset for section in sections}
        | {p.start for p in flat.paragraphs if p.is_title and _title_mode(flat.text[p.start:p.end]) is not None}
    )
    answers = {block.position.start_offset for block in raw_blocks if _is_answer_block(flat, block)}
    raw_blocks, resolutions = _split_resolutions(
        flat, raw_blocks, [k for k, _ in _classify_kinds(flat, raw_blocks, breaks, answers)], answers
    )
    exercises = [_format_exercise(flat, e, document.regions) for e in parse_exercises(flat.text, raw_blocks, check=False)]
    for exercise, (kind, issue) in zip(exercises, _classify_kinds(flat, exercises, breaks, answers | resolutions)):
        if exercise.position.start_offset in resolutions or exercise.position.start_offset in answers:
            kind, issue = ExerciseKind.SOLUTION, None
        exercise.kind = kind
        if issue:
            flag(exercise, issue, Confidence.MEDIUM)
    check_numbering(exercises, [e.kind for e in exercises], breaks)
    statement_ids = {e.identifier for e in exercises if e.kind == ExerciseKind.STATEMENT}
    if statement_ids:
        for exercise in exercises:
            if exercise.kind == ExerciseKind.SOLUTION and exercise.identifier not in statement_ids:
                flag(exercise, UNMATCHED_SOLUTION_ISSUE, Confidence.MEDIUM)
    for exercise in exercises:
        if any(exercise.position.start_offset <= start < exercise.position.end_offset for start, _ in sums):
            exercise.issues.append(SUM_PROPOSITIONS_ISSUE)
        if any(exercise.position.start_offset <= cut < exercise.position.end_offset for cut in flat.inline_breaks):
            flag(exercise, INLINE_ALTERNATIVES_ISSUE, Confidence.HIGH)
        if any(exercise.position.start_offset <= at < exercise.position.end_offset for at in flat.inline_multiple):
            flag(exercise, INLINE_MULTIPLE_ISSUE, Confidence.MEDIUM)

    preamble = extract_preamble(flat.text[:preamble_end], [])
    if preamble is not None:
        start, end = _stripped_span(flat.text, preamble.position.start_offset, preamble.position.end_offset)
        blocks = _formatted_blocks(flat, start, end, preamble.blocks[0].text, "preâmbulo")
        preamble = Preamble(
            blocks=blocks,
            position=preamble.position,
            issues=_preamble_issues(flat, start, end, blocks, document.regions),
        )

    return exercises, preamble, sections
