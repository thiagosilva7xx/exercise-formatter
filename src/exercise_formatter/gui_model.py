from __future__ import annotations

import base64
import io
import os
import re
import warnings
from dataclasses import dataclass, field
from pathlib import PurePath

EQUATION_PLACEHOLDER = "[equação]"
DISPLAY_EQUATION_PLACEHOLDER = "[equação em destaque]"
IMAGE_PLACEHOLDER = "[imagem]"

try:
    from PIL import Image
except ImportError:
    Image = None

MAX_IMAGE_SIDE = 320

PREVIEW_LIMIT = 100


@dataclass(frozen=True)
class ConfidenceStyle:
    """Cores de uma linha, escolhidas pela confiança do exercício."""

    background: str
    foreground: str


CONFIDENCE_STYLES = {
    "high": ConfidenceStyle(background="#c8e6c9", foreground="#1b5e20"),
    "medium": ConfidenceStyle(background="#fff59d", foreground="#5f4b00"),
    "low": ConfidenceStyle(background="#ffcdd2", foreground="#b71c1c"),
}
CONFIDENCE_LABELS = {"high": "alta", "medium": "média", "low": "baixa"}
CONFIDENCE_ICONS = {"high": "▰▰▰", "medium": "▰▰▱", "low": "▰▱▱"}
EXERCISE_TYPE_LABELS = {
    "multiple_choice": "múltipla escolha",
    "open": "discursiva",
    "unknown": "desconhecido",
}


def confidence_label(confidence: str) -> str:
    return CONFIDENCE_LABELS.get(confidence, confidence)


def confidence_icon(confidence: str) -> str:
    return CONFIDENCE_ICONS.get(confidence, "▱▱▱")


def exercise_type_label(exercise_type: str) -> str:
    return EXERCISE_TYPE_LABELS.get(exercise_type, exercise_type)


EXERCISE_KIND_LABELS = {"solution": "solução", "undefined": "indefinido"}
DEFAULT_EXERCISE_KIND = "statement"


def exercise_type_cell(exercise_type: str, kind: str = DEFAULT_EXERCISE_KIND) -> str:
    label = exercise_type_label(exercise_type)
    return f"{label} ({EXERCISE_KIND_LABELS[kind]})" if kind in EXERCISE_KIND_LABELS else label


def block_text(block: dict) -> str:
    kind = block.get("type")
    if kind == "text":
        return block["text"]
    if kind == "equation":
        return DISPLAY_EQUATION_PLACEHOLDER if block.get("is_display") else EQUATION_PLACEHOLDER
    if kind == "image":
        return IMAGE_PLACEHOLDER
    return f"[bloco desconhecido: {kind}]"


def blocks_text(blocks: list[dict]) -> str:
    return "".join(block_text(block) for block in blocks)


def preview(text: str, limit: int = PREVIEW_LIMIT) -> str:
    single_line = re.sub(r"\s+", " ", text).strip()
    if len(single_line) <= limit:
        return single_line
    return single_line[: limit - 1].rstrip() + "…"


@dataclass(frozen=True)
class TextSegment:
    """Um trecho de texto corrido."""

    text: str


@dataclass(frozen=True)
class ImageSegment:
    """O lugar de uma imagem dentro do texto."""

    key: str | None
    placeholder: str = IMAGE_PLACEHOLDER


Segment = TextSegment | ImageSegment


def blocks_segments(blocks: list[dict]) -> tuple[Segment, ...]:
    segments: list[Segment] = []
    pendente: list[str] = []

    def despejar() -> None:
        if pendente:
            segments.append(TextSegment("".join(pendente)))
            pendente.clear()

    for block in blocks:
        if block.get("type") == "image":
            despejar()
            segments.append(ImageSegment(key=block.get("image")))
        else:
            pendente.append(block_text(block))
    despejar()
    return tuple(segments)


def segments_text(segments: tuple[Segment, ...]) -> str:
    return "".join(
        s.text if isinstance(s, TextSegment) else s.placeholder for s in segments
    )


@dataclass(frozen=True)
class RenderedImage:
    """Uma imagem pronta para a tela: PNG já no tamanho de exibição."""

    png: bytes
    width: int
    height: int
    original_width: int
    original_height: int


def display_size(width: int, height: int, max_side: int = MAX_IMAGE_SIDE) -> tuple[int, int]:
    if width <= 0 or height <= 0:
        return width, height
    maior = max(width, height)
    if maior <= max_side:
        return width, height
    escala = max_side / maior
    return max(1, round(width * escala)), max(1, round(height * escala))


def render_image(data: bytes, max_side: int = MAX_IMAGE_SIDE) -> RenderedImage | None:
    if Image is None or not data:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            return _render(data, max_side)
    except Exception:
        return None


def _render(data: bytes, max_side: int) -> RenderedImage | None:
    try:
        with Image.open(io.BytesIO(data)) as original:
            original.load()
            width, height = original.size
            target = display_size(width, height, max_side)
            image = original if target == (width, height) else original.resize(
                target, Image.LANCZOS
            )
            if image.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                image = image.convert("RGBA")
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
    except Exception:
        return None
    return RenderedImage(
        png=buffer.getvalue(),
        width=target[0],
        height=target[1],
        original_width=width,
        original_height=height,
    )


@dataclass(frozen=True)
class ChildRow:
    """Uma parte de um exercício (enunciado ou alternativa)."""

    label: str
    preview: str
    full_text: str
    segments: tuple[Segment, ...] = ()
    formatting: frozenset[str] = frozenset()


_INFERRED_MARK_ISSUE = re.compile(
    r"^marcação de (?:sobrescrito|subscrito) inferida por heurística"
)
_INFERRED_MARKS_SUMMARY = "{count} marcas de sobrescrito/subscrito inferidas"

_MATH_FONT_ISSUE = re.compile(r"^(?:\d+ )?trecho(?:\(s\))? em fonte matemática — ")
_MATH_FONT_SUMMARY = "{count} trechos em fonte matemática (revisar as fórmulas)"

_REPEATED_ISSUES = (
    (_INFERRED_MARK_ISSUE, _INFERRED_MARKS_SUMMARY),
    (_MATH_FONT_ISSUE, _MATH_FONT_SUMMARY),
)

MIN_REPEATS_TO_SUMMARIZE = 3


def summarize_issues(issues: tuple[str, ...]) -> list[str]:
    result = list(issues)
    for pattern, template in _REPEATED_ISSUES:
        repeated = [issue for issue in result if pattern.match(issue)]
        if len(repeated) < MIN_REPEATS_TO_SUMMARIZE:
            continue
        summary = template.format(count=len(repeated))
        collapsed: list[str] = []
        for issue in result:
            if not pattern.match(issue):
                collapsed.append(issue)
            elif summary not in collapsed:
                collapsed.append(summary)
        result = collapsed
    return result


_DISCARDED_LABELS = {
    "header_footer": "cabeçalho/rodapé",
    "page_number": "número de página",
    "decorative_image": "imagem decorativa",
    "page_background": "imagem de fundo de página",
    "card_frame": "moldura de cartão",
    "duplicate_text": "texto duplicado",
    "docx_part": "parte do DOCX não lida",
}
DISCARDED_HEADER = "Retirado do texto como elemento repetido de página (registrado no JSON):"


def page_ranges(pages: list[int]) -> str:
    ranges: list[str] = []
    start = previous = None
    for page in sorted(set(pages)):
        if previous is not None and page == previous + 1:
            previous = page
            continue
        if start is not None:
            ranges.append(str(start) if start == previous else f"{start}–{previous}")
        start = previous = page
    if start is not None:
        ranges.append(str(start) if start == previous else f"{start}–{previous}")
    return ", ".join(ranges)


def discarded_lines(entries: list[dict]) -> tuple[str, ...]:
    lines = []
    for entry in entries:
        label = _DISCARDED_LABELS[entry["kind"]]
        if "image" in entry:
            what = f"imagem {entry['image']}"
        else:
            example = entry["example"].strip()
            what = f'"{example}"'
            if entry["normalized"] != example:
                what += f' (forma "{entry["normalized"]}")'
        where = f" — página(s) {page_ranges(entry['pages'])}" if entry["pages"] else ""
        lines.append(f"{label} ×{entry['count']}: {what}{where}")
    return tuple(lines)


@dataclass(frozen=True)
class ExerciseRow:
    """Uma linha de exercício pronta para a lista da janela."""
    identifier: str
    type_label: str
    confidence: str
    confidence_label: str
    issues: tuple[str, ...]
    statement: ChildRow
    alternatives: tuple[ChildRow, ...]
    detail: str
    detail_segments: tuple[Segment, ...] = ()
    kind: str = DEFAULT_EXERCISE_KIND

    @property
    def issues_text(self) -> str:
        return "; ".join(summarize_issues(self.issues))


@dataclass(frozen=True)
class DocumentView:
    """O documento processado como a janela o mostra: linhas, preâmbulo e formato de origem."""
    source_path: str
    source_format: str
    rows: tuple[ExerciseRow, ...]
    preamble_text: str | None
    show_numbering_hint: bool
    summary: str
    preamble_segments: tuple[Segment, ...] = ()
    images: dict[str, bytes] = field(default_factory=dict)
    discarded: tuple[str, ...] = ()
    file_detail_segments: tuple[Segment, ...] = ()


def _child(label: str, blocks: list[dict]) -> ChildRow:
    segments = blocks_segments(blocks)
    text = segments_text(segments)
    return ChildRow(
        label=label,
        preview=preview(text),
        full_text=text,
        segments=segments,
        formatting=formatting_in(blocks),
    )


def _exercise_detail_segments(
    identifier: str,
    type_label: str,
    label: str,
    issues: tuple[str, ...],
    statement: ChildRow,
    alternatives: tuple[ChildRow, ...],
) -> tuple[Segment, ...]:

    segments: list[Segment] = [
        TextSegment(f"Exercício {identifier} — {type_label} — confiança {label}")
    ]
    if issues:
        segments.append(TextSegment("\n\nProblemas identificados:"))
        for issue in issues:
            segments.append(TextSegment(f"\n  • {issue}"))
    segments.append(TextSegment("\n\nEnunciado:\n"))
    segments.extend(statement.segments or (TextSegment("(vazio)"),))
    for alternative in alternatives:
        segments.append(TextSegment(f"\n\n{alternative.label} "))
        segments.extend(alternative.segments)
    return tuple(segments)


def _exercise_row(exercise: dict) -> ExerciseRow:
    identifier = exercise["identifier"]
    kind = exercise.get("kind", DEFAULT_EXERCISE_KIND)
    type_label = exercise_type_cell(exercise["exercise_type"], kind)
    label = confidence_label(exercise["confidence"])
    issues = tuple(exercise["issues"])

    statement = _child("Enunciado", exercise["statement"]["blocks"])
    alternatives = tuple(
        _child(f"{alternative['label']})", alternative["blocks"])
        for alternative in exercise["alternatives"]
    )
    detail_segments = _exercise_detail_segments(
        identifier, type_label, label, issues, statement, alternatives
    )
    return ExerciseRow(
        identifier=identifier,
        type_label=type_label,
        confidence=exercise["confidence"],
        confidence_label=label,
        issues=issues,
        statement=statement,
        alternatives=alternatives,
        detail=segments_text(detail_segments),
        detail_segments=detail_segments,
        kind=kind,
    )


def summary_text(rows: tuple[ExerciseRow, ...]) -> str:
    if not rows:
        return "Nenhum exercício identificado."
    counts = {level: sum(1 for r in rows if r.confidence == level) for level in CONFIDENCE_LABELS}
    parts = [f"{counts[level]} {CONFIDENCE_LABELS[level]}" for level in CONFIDENCE_LABELS]
    return f"{len(rows)} exercício(s): {', '.join(parts)} (confiança)"


def build_view(payload: dict) -> DocumentView:
    rows = tuple(_exercise_row(exercise) for exercise in payload["exercises"])
    preamble = payload["preamble"]
    preamble_segments = blocks_segments(preamble["blocks"]) if preamble else ()
    discarded = discarded_lines(payload.get("discarded_page_elements") or [])
    return DocumentView(
        source_path=payload["source_path"],
        source_format=payload["source_format"],
        rows=rows,
        preamble_text=segments_text(preamble_segments) if preamble else None,
        show_numbering_hint=payload["source_format"] == "docx" and not rows,
        summary=summary_text(rows),
        preamble_segments=preamble_segments,
        images=_decode_images(payload.get("images") or {}),
        discarded=discarded,
        file_detail_segments=_file_detail_segments(preamble_segments, discarded),
    )


def _file_detail_segments(preamble: tuple[Segment, ...], discarded: tuple[str, ...]) -> tuple[Segment, ...]:
    if not discarded:
        return preamble
    separator = "\n\n" if preamble else ""
    listing = "".join(f"\n  • {line}" for line in discarded)
    return (*preamble, TextSegment(f"{separator}{DISCARDED_HEADER}{listing}"))


def _decode_images(images: dict) -> dict[str, bytes]:
    saida: dict[str, bytes] = {}
    for key, entry in images.items():
        try:
            saida[key] = base64.b64decode(entry["data_base64"])
        except Exception:
            continue
    return saida


def count_blocks(payload: dict, kind: str) -> int:
    lists = [payload["preamble"]["blocks"]] if payload["preamble"] else []
    for exercise in payload["exercises"]:
        lists.append(exercise["statement"]["blocks"])
        lists.extend(alternative["blocks"] for alternative in exercise["alternatives"])
    return sum(1 for blocks in lists for block in blocks if block.get("type") == kind)


def count_equations(payload: dict) -> int:
    return count_blocks(payload, "equation")


def count_images(payload: dict) -> int:
    return count_blocks(payload, "image")


def default_export_name(source_path: str) -> str:
    return PurePath(source_path).stem + ".json"


WORD_NAME_SUFFIX = "_formatado"


def default_word_name(source_path: str) -> str:
    return PurePath(source_path).stem + WORD_NAME_SUFFIX + ".docx"


def default_pdf_name(source_path: str) -> str:
    return PurePath(source_path).stem + WORD_NAME_SUFFIX + ".pdf"


COLUMN_CHOICES = ("1 coluna", "2 colunas")


def columns_from_choice(choice: str) -> int:
    try:
        return COLUMN_CHOICES.index(choice) + 1
    except ValueError:
        raise ValueError(
            f"opção de colunas desconhecida: {choice!r} "
            f"(esperado um de {', '.join(map(repr, COLUMN_CHOICES))})"
        ) from None


MATH_CHOICES = ("automático", "só texto", "imagens")
_MATH_VALUES = ("auto", "text", "images")
MATH_HELP = (
    "Fórmulas recortadas de um PDF: automático — fórmula em destaque como imagem e "
    "fórmula no meio do texto como texto (como imagem só se o texto dela não resolveu "
    "bem: U+FFFD, peças empilhadas, soma ou radical em pedaços); só texto — como antes dos recortes; "
    "imagens — toda fórmula como imagem, a do meio do texto pela linha inteira."
)
FIGURES_HELP = (
    "Figuras vetoriais recortadas de um PDF: marcado, vão como imagem; desmarcado, "
    "vai o texto dos rótulos delas no lugar."
)


def math_from_choice(choice: str) -> str:
    try:
        return _MATH_VALUES[MATH_CHOICES.index(choice)]
    except ValueError:
        raise ValueError(
            f"opção de fórmulas desconhecida: {choice!r} "
            f"(esperado um de {', '.join(map(repr, MATH_CHOICES))})"
        ) from None


FORMATTING_FIELDS = ("is_bold", "is_italic", "is_strikethrough", "is_superscript", "is_subscript")
FORMATTING_LABELS = {
    "is_bold": "Negrito",
    "is_italic": "Itálico",
    "is_strikethrough": "Tachado",
    "is_superscript": "Sobrescrito",
    "is_subscript": "Subscrito",
}
FORMATTING_SHORT = {
    "is_bold": "N",
    "is_italic": "I",
    "is_strikethrough": "T",
    "is_superscript": "x²",
    "is_subscript": "x₂",
}
_VERTICAL_ALIGN = {"is_superscript": "superscript", "is_subscript": "subscript"}

CHECKED_MARK = "☑"
UNCHECKED_MARK = "☐"
UNAVAILABLE_MARK = "⬚"

ItemKey = tuple[int, int | None]


def formatting_in(blocks: list[dict]) -> frozenset[str]:
    return frozenset(
        name
        for name in FORMATTING_FIELDS
        if any(block.get("type") == "text" and _has(block, name) for block in blocks)
    )


def _has(block: dict, name: str) -> bool:
    if name in _VERTICAL_ALIGN:
        return block.get("vertical_align") == _VERTICAL_ALIGN[name]
    return bool(block.get(name))


class FormattingChoices:
    """O estado dos controles de formatação de um documento, e a cascata do exercício para as suas partes."""

    def __init__(self, rows: tuple[ExerciseRow, ...]) -> None:
        self._available: dict[ItemKey, frozenset[str]] = {}
        self._kept: dict[ItemKey, set[str]] = {}
        self._children: dict[int, tuple[ItemKey, ...]] = {}
        self._exercise_kept: dict[int, set[str]] = {}
        for exercise, row in enumerate(rows):
            parts = (row.statement, *row.alternatives)
            keys = tuple(self.part_key(exercise, position) for position in range(len(parts)))
            for key, part in zip(keys, parts):
                self._available[key] = part.formatting
                self._kept[key] = set(part.formatting)
            self._children[exercise] = keys
            self._exercise_kept[exercise] = set(self.exercise_available(exercise))

    @staticmethod
    def part_key(exercise: int, position: int) -> ItemKey:
        return (exercise, None) if position == 0 else (exercise, position - 1)


    def is_available(self, key: ItemKey, name: str) -> bool:
        return name in self._available[key]

    def keeps(self, key: ItemKey, name: str) -> bool:
        return name in self._kept[key]

    def toggle(self, key: ItemKey, name: str) -> bool:
        if not self.is_available(key, name):
            return False
        kept = self._kept[key]
        if name in kept:
            kept.remove(name)
        else:
            kept.add(name)
        return True

    def mark(self, key: ItemKey, name: str) -> str:
        if not self.is_available(key, name):
            return UNAVAILABLE_MARK
        return CHECKED_MARK if self.keeps(key, name) else UNCHECKED_MARK

    def set_part(self, key: ItemKey, name: str, keep: bool) -> bool:
        if not self.is_available(key, name):
            return False
        kept = self._kept[key]
        if keep == (name in kept):
            return False
        kept.add(name) if keep else kept.remove(name)
        return True

    def parts_of(self, exercise: int) -> tuple[ItemKey, ...]:
        return self._children[exercise]


    def exercise_available(self, exercise: int) -> frozenset[str]:
        return frozenset().union(*(self._available[key] for key in self._children[exercise]))

    def exercise_keeps(self, exercise: int, name: str) -> bool:
        return name in self._exercise_kept[exercise]

    def toggle_exercise(self, exercise: int, name: str) -> bool:
        if name not in self.exercise_available(exercise):
            return False
        keep = name not in self._exercise_kept[exercise]
        if keep:
            self._exercise_kept[exercise].add(name)
        else:
            self._exercise_kept[exercise].remove(name)
        for key in self._children[exercise]:
            if self.is_available(key, name):
                if keep:
                    self._kept[key].add(name)
                else:
                    self._kept[key].discard(name)
        return True

    def exercise_mark(self, exercise: int, name: str) -> str:
        if name not in self.exercise_available(exercise):
            return UNAVAILABLE_MARK
        return CHECKED_MARK if self.exercise_keeps(exercise, name) else UNCHECKED_MARK


    def strip_formatting(self) -> dict[ItemKey, frozenset[str]]:
        removed = {
            key: frozenset(self._available[key] - self._kept[key]) for key in self._available
        }
        return {key: names for key, names in removed.items() if names}


ExerciseRef = tuple[int, int]


def _same_file(first: str, second: str) -> bool:
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


class ExamAssembly:
    """Os arquivos processados na sessão, o que entra na prova e em que ordem."""

    def __init__(self) -> None:
        self._views: dict[int, DocumentView] = {}
        self._choices: dict[int, FormattingChoices] = {}
        self._preamble_kept: dict[int, bool] = {}
        self._included: dict[ExerciseRef, bool] = {}
        self._order: list[ExerciseRef] = []
        self._next_id = 1


    def add(self, view: DocumentView) -> int:
        existing = self.find(view.source_path)
        if existing is None:
            document = self._next_id
            self._next_id += 1
        else:
            document = existing
            self._forget_exercises(document)
        self._views[document] = view
        self._choices[document] = FormattingChoices(view.rows)
        self._preamble_kept[document] = True
        for index, row in enumerate(view.rows):
            ref = (document, index)
            self._included[ref] = row.kind != "solution"
            self._order.append(ref)
        return document

    def remove(self, document: int) -> None:
        self._forget_exercises(document)
        del self._views[document]
        del self._choices[document]
        del self._preamble_kept[document]

    def _forget_exercises(self, document: int) -> None:
        self._order = [ref for ref in self._order if ref[0] != document]
        for ref in [ref for ref in self._included if ref[0] == document]:
            del self._included[ref]

    def find(self, source_path: str) -> int | None:
        for document, view in self._views.items():
            if _same_file(view.source_path, source_path):
                return document
        return None

    def documents(self) -> list[int]:
        return list(self._views)

    def view(self, document: int) -> DocumentView:
        return self._views[document]

    def choices(self, document: int) -> FormattingChoices:
        return self._choices[document]


    def is_included(self, ref: ExerciseRef) -> bool:
        return self._included[ref]

    def toggle_included(self, ref: ExerciseRef) -> None:
        self._included[ref] = not self._included[ref]

    def include_mark(self, ref: ExerciseRef) -> str:
        return CHECKED_MARK if self._included[ref] else UNCHECKED_MARK

    def has_preamble(self, document: int) -> bool:
        return self._views[document].preamble_text is not None

    def preamble_included(self, document: int) -> bool:
        return self.has_preamble(document) and self._preamble_kept[document]

    def toggle_preamble(self, document: int) -> bool:
        if not self.has_preamble(document):
            return False
        self._preamble_kept[document] = not self._preamble_kept[document]
        return True

    def preamble_mark(self, document: int) -> str:
        if not self.has_preamble(document):
            return UNAVAILABLE_MARK
        return CHECKED_MARK if self._preamble_kept[document] else UNCHECKED_MARK


    def export_order(self) -> list[ExerciseRef]:
        return [ref for ref in self._order if self._included[ref]]

    def move_up(self, ref: ExerciseRef) -> bool:
        return self._move(ref, -1)

    def move_down(self, ref: ExerciseRef) -> bool:
        return self._move(ref, +1)

    def _move(self, ref: ExerciseRef, step: int) -> bool:
        visible = self.export_order()
        if ref not in visible:
            return False
        target = visible.index(ref) + step
        if not 0 <= target < len(visible):
            return False
        neighbour = visible[target]
        a, b = self._order.index(ref), self._order.index(neighbour)
        self._order[a], self._order[b] = self._order[b], self._order[a]
        return True

    def included_preambles(self) -> list[int]:
        return [document for document in self._views if self.preamble_included(document)]

    def has_content(self) -> bool:
        return bool(self.export_order()) or bool(self.included_preambles())

    def order_label(self, position: int, ref: ExerciseRef) -> str:
        document, index = ref
        view = self._views[document]
        name = PurePath(view.source_path).name
        return f"{position + 1}.  Exercício {view.rows[index].identifier} — {name}"

    def strip_formatting(self) -> dict[ItemKey, frozenset[str]]:
        per_document = {
            document: choices.strip_formatting() for document, choices in self._choices.items()
        }
        result: dict[ItemKey, frozenset[str]] = {}
        for position, (document, index) in enumerate(self.export_order()):
            for (exercise, part), names in per_document[document].items():
                if exercise == index:
                    result[(position, part)] = names
        return result


def default_combined_word_name(source_paths: list[str]) -> str:
    if len(source_paths) == 1:
        return default_word_name(source_paths[0])
    return "prova_montada.docx"


def default_combined_pdf_name(source_paths: list[str]) -> str:
    if len(source_paths) == 1:
        return default_pdf_name(source_paths[0])
    return "prova_montada.pdf"
