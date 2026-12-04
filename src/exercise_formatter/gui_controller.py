from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from exercise_formatter.gui_config import ConfigStore, ModelLibrary, file_hash
from exercise_formatter.gui_model import (
    COLUMN_CHOICES,
    FORMATTING_FIELDS,
    confidence_icon,
    MATH_CHOICES,
    ExamAssembly,
    ExerciseRef,
    build_view,
    columns_from_choice,
    default_combined_pdf_name,
    default_combined_word_name,
    default_export_name,
    math_from_choice,
    preview,
    render_image,
)
from exercise_formatter.output.docx_writer import ExamItem, ExamLayout, write_exam
from exercise_formatter.output.pdf_writer import find_soffice, unavailable_message, write_exam_pdf
from exercise_formatter.pipeline.json_export import document_to_dict, to_json
from exercise_formatter.pipeline.messages import (
    WORD_NUMBERING_HINT,
    discarded_message,
    friendly_message,
    write_failure_message,
)
from exercise_formatter.pipeline.model import (
    MESSAGE_NEEDS_EXPLICIT_MARKER,
    MESSAGE_NEEDS_USER_MARK,
    STATUS_AUTO_DETECTED,
    STATUS_EXPLICIT_MARKER,
    STATUS_NEEDS_USER_MARK,
    BlockInfo,
    ManualMark,
    ModelError,
    ModelInspection,
    ModelNeedsInput,
    ModelPlan,
    ModelSource,
    inspect_model,
    list_model_blocks,
    plan_model,
)
from exercise_formatter.pipeline.output_paths import same_file
from exercise_formatter.pipeline.pipeline import run_file

NO_MODEL_LABEL = "Sem modelo (padrão do programa)"
CHOOSE_FILE_LABEL = "Escolher arquivo…"
MODEL_COLUMNS_LABEL = "As do modelo"
MATH_VALUES = ("auto", "text", "images")
MODE_LABELS = {"before": "inserir antes do bloco", "after": "inserir depois do bloco", "replace": "substituir o bloco"}

FIELD_LABELS = (
    ("docente", "Docente"),
    ("disciplina", "Disciplina"),
    ("serie", "Série"),
    ("turma", "Turma"),
    ("estudante", "Estudante"),
    ("cidade", "Cidade"),
    ("data", "Data"),
)

CARD_BUSY = "busy"
CARD_OK = "ok"
CARD_INFO = "info"
CARD_WARNING = "warning"
CARD_ERROR = "error"
CARD_NONE = "none"


class UserError(Exception):
    """Falha esperada de uso, com título e mensagem prontos para a caixa de diálogo."""

    def __init__(self, title: str, message: str) -> None:
        super().__init__(message)
        self.title, self.message = title, message


@dataclass(frozen=True)
class PartRow:
    """Uma parte de um exercício na lista do painel de detalhe: o enunciado (``position`` 0) ou uma
    alternativa (1, 2…)."""

    position: int
    label: str
    preview: str
    available: frozenset[str]
    kept: frozenset[str]


@dataclass(frozen=True)
class TableRow:
    """Uma linha da tabela de exercícios da janela."""
    ref: ExerciseRef
    file_name: str
    checked: bool
    mark: str
    identifier: str
    type_label: str
    first_line: str
    warning: str
    confidence: str
    confidence_label: str
    issues: str
    confidence_icon: str = ""


@dataclass(frozen=True)
class ModelCard:
    """O cartão de estado do modelo."""

    status: str | None
    level: str
    title: str
    text: str
    can_view_removed: bool = False
    can_mark: bool = False
    can_clear_mark: bool = False
    needs_mark: bool = False
    needs_marker: bool = False


@dataclass
class InspectionOutcome:
    """O que a inspeção em segundo plano devolve para a janela."""

    inspection: ModelInspection
    marked_plan: ModelPlan | None = None
    mark_problem: str | None = None


def run_inspection(path: str | Path, mark: ManualMark | None = None) -> InspectionOutcome:
    inspection = inspect_model(path)
    outcome = InspectionOutcome(inspection)
    if mark is not None and inspection.plan is not None and not inspection.errors:
        try:
            outcome.marked_plan = plan_model(path, mark)
        except ModelError as error:
            outcome.mark_problem = f"a marcação guardada para este modelo não vale mais: {error}"
    return outcome


@dataclass
class ModelSession:
    """O modelo de prova aberto na sessão: caminho, resultado da inspeção e marcação do professor."""
    path: Path | None = None
    key: str | None = None
    outcome: InspectionOutcome | None = None
    mark: ManualMark | None = None
    fields: dict[str, str] = field(default_factory=dict)
    use_today: bool = False


@dataclass
class ExportOptions:
    """As escolhas da aba Exportar: formatos, colunas e demais opções da geração."""
    word: bool = True
    pdf: bool = False
    json: bool = False
    columns: int | None = 1
    math: str = "auto"
    figures: bool = True
    include_preamble: bool = False
    output_dir: str | None = None


@dataclass
class GeneratedFile:
    """Um arquivo que a geração escreveu: tipo, caminho e, no JSON, o número do documento."""
    kind: str
    path: str
    number: int | None = None


@dataclass
class GenerationResult:
    """O que a geração devolve para a janela: os arquivos, os avisos e o estilo das questões."""
    files: list[GeneratedFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    question_style: dict[str, str] | None = None


@dataclass
class LoadResult:
    """O que a leitura de um arquivo devolve para a janela: número, nome, resumo e avisos."""
    number: int
    name: str
    summary: str
    warnings: list[str]


class Controller:
    """Tudo o que a janela decide."""

    def __init__(self, config: ConfigStore | None = None, library: ModelLibrary | None = None, today: date | None = None):
        self.config = config or ConfigStore()
        self.library = library or ModelLibrary()
        self.today = today
        self.assembly = ExamAssembly()
        self.documents: dict[int, object] = {}
        self.file_warnings: dict[int, list[str]] = {}
        self.model = ModelSession()
        self.options = ExportOptions()
        self.generation_warnings: list[str] = []
        self._rendered: dict[tuple[int, str], object] = {}
        self.skills: dict[ExerciseRef, str] = {}
        self.config.load()
        self._load_preferences()


    def _load_preferences(self) -> None:
        options = self.options
        options.word = bool(self.config.pref("word", True))
        options.pdf = bool(self.config.pref("pdf", False))
        options.json = bool(self.config.pref("json", False))
        columns = self.config.pref("columns", 1)
        options.columns = columns if columns in (1, 2, None) else 1
        options.math = self.config.pref("math", "auto") if self.config.pref("math", "auto") in MATH_VALUES else "auto"
        options.figures = bool(self.config.pref("figures", True))
        options.include_preamble = bool(self.config.pref("include_preamble", False))
        directory = self.config.pref("output_dir")
        options.output_dir = directory if isinstance(directory, str) and directory else None

    def save_preferences(self) -> bool:
        options = self.options
        for name in ("word", "pdf", "json", "columns", "math", "figures", "include_preamble"):
            self.config.set_pref(name, getattr(options, name))
        self.config.set_pref("output_dir", options.output_dir)
        return self.config.save()


    def load_file(self, path: str | Path) -> LoadResult:
        path = str(path)
        try:
            document = run_file(path)
            view = build_view(document_to_dict(document))
        except Exception as error:
            raise UserError("Não foi possível processar o arquivo", friendly_message(error, path)) from error
        number = self.assembly.add(view)
        self.documents[number] = document
        self._forget_images(number)
        self._forget_skills(number)
        warnings = []
        if view.show_numbering_hint:
            warnings.append(WORD_NUMBERING_HINT)
        discarded = discarded_message(document.discarded)
        if discarded:
            warnings.append(discarded)
        self.file_warnings[number] = warnings
        self.config.add_recent(path)
        self.config.save()
        return LoadResult(number, os.path.basename(view.source_path), view.summary, warnings)

    def _forget_skills(self, number: int) -> None:
        for ref in [ref for ref in self.skills if ref[0] == number]:
            del self.skills[ref]

    def remove_file(self, number: int) -> None:
        self.assembly.remove(number)
        self._forget_images(number)
        self._forget_skills(number)
        self.documents.pop(number, None)
        self.file_warnings.pop(number, None)

    def source_paths(self) -> list[str]:
        return [self.assembly.view(number).source_path for number in self.assembly.documents()]


    def rows(self) -> list[TableRow]:
        result = []
        for number in self.assembly.documents():
            view = self.assembly.view(number)
            name = os.path.basename(view.source_path)
            for index, row in enumerate(view.rows):
                ref = (number, index)
                result.append(TableRow(
                    ref, name, self.assembly.is_included(ref), self.assembly.include_mark(ref), row.identifier,
                    row.type_label,
                    preview(row.statement.full_text, 90), "⚠" if row.issues else "", row.confidence,
                    row.confidence_label, row.issues_text, confidence_icon(row.confidence),
                ))
        return result

    def set_included(self, ref: ExerciseRef, included: bool) -> None:
        if self.assembly.is_included(ref) != included:
            self.assembly.toggle_included(ref)

    def toggle_included(self, ref: ExerciseRef) -> None:
        self.assembly.toggle_included(ref)

    def select_all(self) -> None:
        for row in self.rows():
            self.set_included(row.ref, True)

    def select_none(self) -> None:
        for row in self.rows():
            self.set_included(row.ref, False)

    def select_statements_only(self) -> None:
        for number in self.assembly.documents():
            for index, row in enumerate(self.assembly.view(number).rows):
                self.set_included((number, index), row.kind == "statement")

    def included_count(self) -> int:
        return len(self.assembly.export_order())

    def export_rows(self) -> list[tuple[int, ExerciseRef, str]]:
        return [(i, ref, self.assembly.order_label(i, ref)) for i, ref in enumerate(self.assembly.export_order())]

    def move(self, ref: ExerciseRef, step: int) -> bool:
        return self.assembly.move_up(ref) if step < 0 else self.assembly.move_down(ref)

    def toggle_preamble(self, number: int) -> bool:
        return self.assembly.toggle_preamble(number)

    def detail(self, ref: ExerciseRef) -> str:
        return self.assembly.view(ref[0]).rows[ref[1]].detail

    def detail_segments(self, ref: ExerciseRef):
        return self.assembly.view(ref[0]).rows[ref[1]].detail_segments

    def file_detail_segments(self, number: int):
        return self.assembly.view(number).file_detail_segments

    def file_has_detail(self, number: int) -> bool:
        view = self.assembly.view(number)
        return view.preamble_text is not None or bool(view.file_detail_segments)

    def rendered_image(self, number: int, key: str):
        if number not in self.assembly.documents():
            return None
        if (number, key) not in self._rendered:
            data = self.assembly.view(number).images.get(key)
            self._rendered[(number, key)] = render_image(data) if data else None
        return self._rendered[(number, key)]

    def _forget_images(self, number: int) -> None:
        for key in [k for k in self._rendered if k[0] == number]:
            del self._rendered[key]


    def skill(self, ref: ExerciseRef) -> str:
        return self.skills.get(ref, "")

    def set_skill(self, ref: ExerciseRef, text: str) -> None:
        if text.strip():
            self.skills[ref] = text.strip()
        else:
            self.skills.pop(ref, None)

    def has_skill_slot(self) -> bool:
        outcome = self.model.outcome
        return bool(outcome and outcome.inspection.question_style and "header" in outcome.inspection.question_style)

    def parts(self, ref: ExerciseRef) -> list[PartRow]:
        view = self.assembly.view(ref[0])
        row, choices = view.rows[ref[1]], self.assembly.choices(ref[0])
        children = (row.statement, *row.alternatives)
        found = []
        for position, key in enumerate(choices.parts_of(ref[1])):
            part = children[position]
            available = frozenset(name for name in FORMATTING_FIELDS if choices.is_available(key, name))
            kept = frozenset(name for name in available if choices.keeps(key, name))
            found.append(PartRow(position, part.label, part.preview, available, kept))
        return found

    def toggle_part_formatting(self, ref: ExerciseRef, position: int, name: str) -> bool:
        choices = self.assembly.choices(ref[0])
        return choices.toggle(choices.part_key(ref[1], position), name)

    def apply_part_formatting(self, refs: list[ExerciseRef], positions: str, states: dict[str, bool]) -> int:
        if positions not in ("statement", "alternatives", "all"):
            raise ValueError(f"partes desconhecidas: {positions!r}")
        changed = 0
        for document, index in refs:
            choices = self.assembly.choices(document)
            for position, key in enumerate(choices.parts_of(index)):
                if (positions == "statement" and position != 0) or (positions == "alternatives" and position == 0):
                    continue
                for name, keep in states.items():
                    changed += choices.set_part(key, name, keep)
        return changed

    def formatting_available(self, ref: ExerciseRef) -> frozenset[str]:
        return self.assembly.choices(ref[0]).exercise_available(ref[1])

    def formatting_kept(self, ref: ExerciseRef, name: str) -> bool:
        return self.assembly.choices(ref[0]).exercise_keeps(ref[1], name)

    def toggle_formatting(self, ref: ExerciseRef, name: str) -> bool:
        return self.assembly.choices(ref[0]).toggle_exercise(ref[1], name)


    @property
    def model_path(self) -> Path | None:
        return self.model.path

    def library_names(self) -> list[str]:
        return [model.name for model in self.library.list()]

    def choice_labels(self) -> list[str]:
        return [NO_MODEL_LABEL, *self.library_names(), CHOOSE_FILE_LABEL]

    def set_model(self, path: str | Path | None) -> None:
        previous = self.model
        self.model = ModelSession()
        if path is None:
            return
        model_path = Path(path)
        self.model.path = model_path
        try:
            key = file_hash(model_path)
        except OSError:
            return
        self.model.key = key
        entry = self.config.model_entry(key)
        mark = entry.get("mark")
        if isinstance(mark, dict) and isinstance(mark.get("path"), str):
            self.model.mark = ManualMark(mark["path"], str(mark.get("mode", "before")), mark.get("through"))
        fields = entry.get("fields")
        if isinstance(fields, dict):
            self.model.fields = {str(k): str(v) for k, v in fields.items() if isinstance(v, str)}
        self.model.use_today = bool(entry.get("use_today", False))
        if previous.path != model_path and not self.options.word and not self.options.pdf:
            self.options.word = True

    def accept_inspection(self, outcome: InspectionOutcome) -> None:
        self.model.outcome = outcome
        if outcome.mark_problem is not None:
            self.model.mark = None
            self._remember_model()

    def has_model(self) -> bool:
        return self.model.path is not None

    def inspecting(self) -> bool:
        return self.has_model() and self.model.outcome is None

    def plan(self) -> ModelPlan | None:
        outcome = self.model.outcome
        if outcome is None:
            return None
        return outcome.marked_plan or outcome.inspection.plan

    def card(self) -> ModelCard:
        if not self.has_model():
            return ModelCard(None, CARD_NONE, NO_MODEL_LABEL, "As questões saem num documento novo, com o padrão do programa.")
        outcome = self.model.outcome
        if outcome is None:
            return ModelCard(None, CARD_BUSY, "Lendo o modelo…", "Aguarde: o modelo está sendo inspecionado.")
        inspection = outcome.inspection
        if inspection.errors or inspection.plan is None:
            return ModelCard(None, CARD_ERROR, "Não foi possível usar este modelo", "; ".join(inspection.errors) or "modelo ilegível")
        status = inspection.plan.status
        if self.model.mark is not None and outcome.marked_plan is not None and status != STATUS_EXPLICIT_MARKER:
            mark = self.model.mark
            through = f" até o bloco {mark.through}" if mark.through else ""
            return ModelCard(
                status, CARD_OK, "Posição marcada por você",
                f"As questões entrarão assim: {MODE_LABELS.get(mark.mode, mark.mode)} {mark.path}{through}.",
                can_view_removed=bool(outcome.marked_plan.removed), can_mark=True, can_clear_mark=True,
            )
        if status == STATUS_EXPLICIT_MARKER:
            return ModelCard(status, CARD_OK, "Marcador encontrado", "Marcador encontrado. As questões entrarão onde está {{QUESTOES}}.")
        if status == STATUS_AUTO_DETECTED:
            plan = inspection.plan
            if plan.mode == "append":
                return ModelCard(status, CARD_INFO, "Modelo vazio", "O modelo não tem questões nem marcador: as questões entrarão no fim do corpo.", can_mark=True)
            count = len(plan.removed)
            return ModelCard(
                status, CARD_INFO, "Posição detectada",
                f"Detectei onde ficam as questões ({count} blocos de exemplo serão substituídos).",
                can_view_removed=True, can_mark=True,
            )
        if status == STATUS_NEEDS_USER_MARK:
            return ModelCard(status, CARD_WARNING, "Falta marcar o lugar", MESSAGE_NEEDS_USER_MARK, can_mark=True, needs_mark=True)
        return ModelCard(status, CARD_ERROR, "Falta o marcador", MESSAGE_NEEDS_EXPLICIT_MARKER, needs_marker=True)

    def removed_summaries(self) -> list[BlockInfo]:
        plan = self.plan()
        if plan is None:
            return []
        if self.model.mark is not None and self.model.outcome and self.model.outcome.marked_plan is not None:
            return list(self.model.outcome.marked_plan.removed)
        return list(plan.removed)

    def candidates(self) -> list[BlockInfo]:
        outcome = self.model.outcome
        return list(outcome.inspection.plan.candidates) if outcome and outcome.inspection.plan else []

    def list_blocks(self) -> list[BlockInfo]:
        if self.model.path is None:
            return []
        try:
            return list_model_blocks(self.model.path)
        except (ModelError, ImportError) as error:
            raise UserError("Não foi possível listar o modelo", str(error)) from error

    def set_mark(self, path: str, mode: str = "before", through: str | None = None) -> ModelPlan:
        if self.model.path is None:
            raise UserError("Marcar onde inserir", "escolha um modelo antes de marcar o lugar")
        mark = ManualMark(str(path), mode, through)
        try:
            plan = plan_model(self.model.path, mark)
        except (ModelError, ImportError) as error:
            raise UserError("Não foi possível marcar este lugar", str(error)) from error
        if not plan.ready:
            raise UserError("Não foi possível marcar este lugar", plan.message or MESSAGE_NEEDS_EXPLICIT_MARKER)
        self.model.mark = mark
        if self.model.outcome is not None:
            self.model.outcome.marked_plan = plan
            self.model.outcome.mark_problem = None
        self._remember_model()
        return plan

    def clear_mark(self) -> None:
        self.model.mark = None
        if self.model.outcome is not None:
            self.model.outcome.marked_plan = None
        self._remember_model()


    def enabled_fields(self) -> frozenset[str]:
        outcome = self.model.outcome
        if outcome is None:
            return frozenset()
        names = set()
        for tokens in outcome.inspection.tokens.values():
            names.update(token.strip("{}") for token in tokens)
        return frozenset(names)

    def set_field(self, name: str, value: str) -> None:
        self.model.fields[name] = value

    def set_use_today(self, value: bool) -> None:
        self.model.use_today = bool(value)

    def field_values(self) -> dict[str, str]:
        enabled = self.enabled_fields()
        values = {name: text for name, text in self.model.fields.items() if name in enabled and name != "data" and text}
        if "data" in enabled:
            if self.model.use_today:
                values["data"] = "auto"
            elif self.model.fields.get("data"):
                values["data"] = self.model.fields["data"]
        return values

    def _remember_model(self) -> bool:
        if self.model.key is None:
            return False
        mark = self.model.mark
        self.config.set_model_entry(
            self.model.key,
            mark=None if mark is None else {"path": mark.path, "mode": mark.mode, "through": mark.through},
            fields={k: v for k, v in self.model.fields.items() if v} or None,
            use_today=True if self.model.use_today else None,
        )
        return self.config.save()

    def remember_model(self) -> bool:
        return self._remember_model()


    def warnings(self) -> list[str]:
        found: list[str] = []
        if self.config.problem:
            found.append(self.config.problem[0].upper() + self.config.problem[1:] + ".")
        for number in self.assembly.documents():
            name = os.path.basename(self.assembly.view(number).source_path)
            found.extend(f"{name}: {text}" for text in self.file_warnings.get(number, []))
        outcome = self.model.outcome
        if outcome is not None and not outcome.inspection.errors and outcome.inspection.plan is not None:
            if self.model.mark is None:
                found.extend(w for w in outcome.inspection.plan.warnings if "serão substituídos" not in w)
            found.extend(outcome.inspection.font_warnings)
            if outcome.inspection.macros:
                found.append("O modelo tem macros, que não são preservadas na saída.")
            if outcome.mark_problem:
                found.append(outcome.mark_problem[0].upper() + outcome.mark_problem[1:] + ".")
        found.extend(self.generation_warnings)
        return found


    def pdf_available(self) -> bool:
        return find_soffice() is not None

    def pdf_unavailable_text(self) -> str:
        return unavailable_message()

    def columns_choices(self) -> list[str]:
        base = list(COLUMN_CHOICES)
        return [MODEL_COLUMNS_LABEL, *base] if self.has_model() else base

    def set_columns_choice(self, choice: str) -> None:
        self.options.columns = None if choice == MODEL_COLUMNS_LABEL else columns_from_choice(choice)

    def columns_choice(self) -> str:
        if self.options.columns is None and self.has_model():
            return MODEL_COLUMNS_LABEL
        return COLUMN_CHOICES[1] if self.options.columns == 2 else COLUMN_CHOICES[0]

    def set_math_choice(self, choice: str) -> None:
        self.options.math = math_from_choice(choice)

    def math_choice(self) -> str:
        return MATH_CHOICES[MATH_VALUES.index(self.options.math)]

    def output_directory(self) -> str:
        if self.options.output_dir:
            return self.options.output_dir
        paths = self.source_paths()
        return os.path.dirname(os.path.abspath(paths[0])) if paths else os.getcwd()

    def planned_files(self) -> list[GeneratedFile]:
        paths = self.source_paths()
        if not paths:
            return []
        folder, files = self.output_directory(), []
        if self.options.word:
            files.append(GeneratedFile("word", os.path.join(folder, default_combined_word_name(paths))))
        if self.options.pdf:
            files.append(GeneratedFile("pdf", os.path.join(folder, default_combined_pdf_name(paths))))
        if self.options.json:
            names = self._json_names()
            files.extend(GeneratedFile("json", os.path.join(folder, name), number) for number, name in names.items())
        return files

    def _json_names(self) -> dict[int, str]:
        taken: set[str] = set()
        names: dict[int, str] = {}
        for number in self.assembly.documents():
            base = default_export_name(self.assembly.view(number).source_path)
            stem, suffix = os.path.splitext(base)
            name, count = base, 1
            while os.path.normcase(name) in taken:
                count += 1
                name = f"{stem}_{count}{suffix}"
            taken.add(os.path.normcase(name))
            names[number] = name
        return names

    def can_generate(self) -> tuple[bool, str]:
        if not self.assembly.documents():
            return False, "Escolha um arquivo na área 1 para começar."
        options = self.options
        if not (options.word or options.pdf or options.json):
            return False, "Marque ao menos um formato de saída (Word, PDF ou JSON)."
        wants_exam = options.word or options.pdf
        if wants_exam and not self.assembly.has_content():
            return False, "Nenhum exercício está marcado para sair: marque ao menos um na área 2."
        if options.pdf and not self.pdf_available():
            return False, self.pdf_unavailable_text()
        if wants_exam and self.has_model():
            card = self.card()
            if card.level == CARD_BUSY:
                return False, "Aguarde: o modelo ainda está sendo lido."
            if card.level == CARD_ERROR and not card.needs_marker:
                return False, card.text
            if card.needs_marker:
                return False, MESSAGE_NEEDS_EXPLICIT_MARKER
            if card.needs_mark:
                return False, MESSAGE_NEEDS_USER_MARK
        return True, ""

    def _overwrites_a_source(self, path: str) -> bool:
        return any(same_file(source, path) for source in self.source_paths())

    def _overwrites_the_model(self, path: str) -> bool:
        return self.has_model() and same_file(self.model.path, path)

    def _model_source(self) -> ModelSource | None:
        if not self.has_model():
            return None
        return ModelSource(
            self.model.path, self.field_values(), self.model.mark, self.options.columns,
            self.today, include_preamble=self.options.include_preamble,
        )

    def generate(self) -> GenerationResult:
        ok, reason = self.can_generate()
        if not ok:
            raise UserError("Ainda não dá para gerar", reason)
        options, result = self.options, GenerationResult()
        files = self.planned_files()
        for target in files:
            if self._overwrites_a_source(target.path):
                raise UserError(
                    "Não foi possível gerar",
                    f"o arquivo de saída é o mesmo da prova ({target.path}); escolha outra pasta para não "
                    "sobrescrever o original",
                )
            if self._overwrites_the_model(target.path):
                raise UserError(
                    "Não foi possível gerar",
                    f"o arquivo de saída é o mesmo do modelo ({target.path}); escolha outra pasta para não "
                    "sobrescrever o modelo",
                )
        try:
            Path(self.output_directory()).mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise UserError("Não foi possível gerar", write_failure_message(error, self.output_directory())) from error
        items = [
            ExamItem(
                source=self.documents[number], exercise=self.documents[number].exercises[index],
                skill=self.skills.get((number, index), ""),
            )
            for number, index in self.assembly.export_order()
        ]
        preambles = [self.documents[number] for number in self.assembly.included_preambles()]
        layout = ExamLayout(columns=options.columns or 1, math=options.math, figures=options.figures)
        strip = self.assembly.strip_formatting()
        for target in files:
            try:
                if target.kind == "json":
                    Path(target.path).write_text(to_json(self.documents[target.number]) + "\n", encoding="utf-8", newline="\n")
                    result.files.append(target)
                    continue
                source = self._model_source()
                extra = {} if source is None else {"model": source}
                writer = write_exam if target.kind == "word" else write_exam_pdf
                writer(items, target.path, layout, preambles=preambles, strip_formatting=strip, **extra)
                result.files.append(target)
                if source is not None and source.last_result is not None:
                    result.question_style = source.last_result.question_style
                    for warning in source.last_result.warnings:
                        if warning not in result.warnings:
                            result.warnings.append(warning)
            except ModelNeedsInput as needs:
                raise UserError("Falta marcar o lugar das questões", needs.plan.message or MESSAGE_NEEDS_USER_MARK) from needs
            except ModelError as error:
                raise UserError("Não foi possível usar o modelo", str(error)) from error
            except (OSError, ImportError) as error:
                raise UserError("Não foi possível gerar", write_failure_message(error, target.path)) from error
        self.generation_warnings = list(result.warnings)
        self._remember_model()
        self.save_preferences()
        return result
