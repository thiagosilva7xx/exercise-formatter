from __future__ import annotations

import tempfile
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from exercise_formatter.extraction.docx import DocxExtractor, DocxReadError
from exercise_formatter.output.model_docx import (
    MESSAGE_NEEDS_EXPLICIT_MARKER,
    MESSAGE_NEEDS_USER_MARK,
    STATUS_AUTO_DETECTED,
    STATUS_EXPLICIT_MARKER,
    STATUS_NEEDS_EXPLICIT_MARKER,
    STATUS_NEEDS_USER_MARK,
    BlockInfo,
    ExampleExercise,
    ExampleScan,
    ManualMark,
    ModelError,
    ModelPlan,
    ModelResult,
    PreparedModel,
    body_blocks,
    build_question_style,
    fill_fields,
    find_tokens,
    font_equivalent,
    font_warnings,
    has_even_odd_headers,
    find_markers,
    has_macros,
    list_blocks,
    make_plan,
    model_fonts,
    normalize_field_values,
    open_model,
    path_of,
    read_model_bytes,
    section_features,
)
from exercise_formatter.parsing.docx_parser import paragraph_spans, parse_docx_document_full

__all__ = [
    "MESSAGE_NEEDS_EXPLICIT_MARKER", "MESSAGE_NEEDS_USER_MARK", "STATUS_AUTO_DETECTED",
    "STATUS_EXPLICIT_MARKER", "STATUS_NEEDS_EXPLICIT_MARKER", "STATUS_NEEDS_USER_MARK",
    "BlockInfo", "ExampleScan", "ManualMark", "ModelError", "ModelInspection", "ModelNeedsInput",
    "ModelPlan", "ModelResult", "ModelSource", "inspect_model", "list_model_blocks", "plan_model",
    "scan_examples",
]


class ModelNeedsInput(Exception):
    """O modelo precisa de uma ação do professor (``needs_user_mark`` ou ``needs_explicit_marker``, sem
    marcação válida)."""

    def __init__(self, plan: ModelPlan) -> None:
        super().__init__(plan.message or "o modelo precisa que o lugar das questões seja marcado")
        self.plan = plan


def scan_examples(path: str | Path, document) -> ExampleScan:
    blocks = body_blocks(document)
    paragraph_blocks = [index for index, block in enumerate(blocks) if block.tag.endswith("}p")]
    with tempfile.TemporaryDirectory(prefix="exercise_formatter_model_") as folder:
        copy = Path(folder) / "modelo.docx"
        copy.write_bytes(read_model_bytes(path))
        try:
            rich = DocxExtractor(copy, top_level_only=True).extract()
        except DocxReadError as error:
            raise ModelError(f"não foi possível ler o modelo {Path(path).name}: {error}") from error
    if len(rich.paragraphs) != len(paragraph_blocks):
        return ExampleScan()
    exercises, _preamble, _sections = parse_docx_document_full(rich)
    starts = [start for start, _end in paragraph_spans(rich)]

    def block_at(offset: int) -> int:
        return paragraph_blocks[bisect_right(starts, offset) - 1]

    return ExampleScan(tuple(
        ExampleExercise(
            block_at(exercise.position.start_offset),
            tuple(block_at(alternative.position.start_offset) for alternative in exercise.alternatives),
        )
        for exercise in exercises
    ))


def plan_model(path: str | Path, mark: ManualMark | None = None) -> ModelPlan:
    document = open_model(path)
    return make_plan(document, scan_examples(path, document), mark)


@dataclass
class ModelSource:
    """Um modelo de prova pronto para o gerador (``write_docx(..., model=source)``)."""

    path: Path
    fields: Mapping[str, str] = field(default_factory=dict)
    mark: ManualMark | None = None
    columns: int | None = None
    today: date | None = None
    include_preamble: bool = False
    last_result: ModelResult | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if self.columns not in (None, 1, 2):
            raise ModelError(f"colunas deve ser 1 ou 2, recebido {self.columns!r}")
        normalize_field_values(self.fields, self.today)

    def prepare(self) -> PreparedModel:
        document = open_model(self.path)
        scan = scan_examples(self.path, document)
        plan = make_plan(document, scan, self.mark)
        if not plan.ready:
            raise ModelNeedsInput(plan)
        report = fill_fields(document, self.fields, self.today)
        warnings = font_warnings(model_fonts(document))
        if report.without_value:
            names = ", ".join("{" + name + "}" for name in report.without_value)
            warnings.append(f"campos sem valor (ficaram vazios): {names}")
        if has_macros(self.path):
            warnings.append("o modelo tem macros, que não são preservadas na saída")
        style = build_question_style(document, scan)
        warnings.extend(style.notes)
        return PreparedModel(document, plan, style, report, self.columns, warnings)

    def record(self, result: ModelResult) -> None:
        self.last_result = result


@dataclass
class ModelInspection:
    """O que a inspeção de um modelo de prova descobre, só lendo: o estado, o modo de inserção e os blocos
    afetados."""

    plan: ModelPlan | None = None
    tokens: dict[str, list[str]] = field(default_factory=dict)
    question_style: dict[str, str] = field(default_factory=dict)
    fonts: list[tuple[str, str | None]] = field(default_factory=list)
    font_warnings: list[str] = field(default_factory=list)
    sections: list[dict] = field(default_factory=list)
    even_odd_headers: bool = False
    macros: bool = False
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "plan": self.plan.to_dict() if self.plan else None,
            "tokens": {part: list(tokens) for part, tokens in self.tokens.items()},
            "question_style": dict(self.question_style),
            "fonts": [{"name": name, "equivalent": equivalent} for name, equivalent in self.fonts],
            "font_warnings": list(self.font_warnings),
            "sections": list(self.sections),
            "even_odd_headers": self.even_odd_headers,
            "macros": self.macros,
            "errors": list(self.errors),
        }


def inspect_model(path: str | Path) -> ModelInspection:
    inspection = ModelInspection()
    try:
        document = open_model(path)
        scan = scan_examples(path, document)
        inspection.plan = make_plan(document, scan)
    except ModelError as error:
        inspection.errors.append(str(error))
        return inspection
    inspection.tokens = find_tokens(document)
    inspection.question_style = build_question_style(document, scan).describe()
    names = model_fonts(document)
    inspection.fonts = [(name, font_equivalent(name)) for name in names]
    inspection.font_warnings = font_warnings(names)
    inspection.sections = [
        {
            "number": f.number, "columns": f.columns, "page_borders": f.page_borders,
            "different_first_page": f.different_first_page,
        }
        for f in section_features(document)
    ]
    inspection.even_odd_headers = has_even_odd_headers(document)
    inspection.macros = has_macros(path)
    return inspection


def list_model_blocks(path: str | Path) -> list[BlockInfo]:
    document = open_model(path)
    plan = make_plan(document, scan_examples(path, document))
    suggested = [block.path for block in plan.candidates] + [block.path for block in plan.removed]
    suggested += [path for path in (path_of(document, m) for m in find_markers(document)) if path]
    return list_blocks(document, suggested)
