"""O controlador da interface (``gui_controller``), sem Tk: a tabela e a seleção, o cartão de estado
dos quatro estados, a marcação, os campos, o "Gerar" habilitado ou não, a geração e a persistência."""

import sys
from datetime import date
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter import gui_controller as gc  # noqa: E402
from exercise_formatter.gui_config import ConfigStore, ModelLibrary, file_hash  # noqa: E402
from exercise_formatter.gui_controller import (  # noqa: E402
    Controller,
    ExportOptions,
    UserError,
    run_inspection,
)
from exercise_formatter.output import model_docx as md  # noqa: E402
from exercise_formatter.pipeline.model import ManualMark  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

TXT = FIXTURES / "txt" / "prova_completa_dot.txt"
SOLUTIONS = FIXTURES / "pdf" / "test_solutions.pdf"
TODAY = date(2026, 3, 9)


def _controller(tmp_path, **kwargs) -> Controller:
    return Controller(ConfigStore(tmp_path / "cfg"), ModelLibrary(tmp_path / "cfg" / "modelos"), today=TODAY, **kwargs)


def _model(tmp_path, name: str) -> Path:
    return getattr(mb, f"build_model_{name}")(tmp_path / f"modelo_{name}.docx")


def _use(controller, path: Path, mark=None):

    controller.set_model(path)
    controller.accept_inspection(run_inspection(path, controller.model.mark))
    return controller.card()


@pytest.fixture
def loaded(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(TXT)
    return controller




def test_loading_a_file_adds_it_to_the_session_and_to_the_recents(tmp_path):
    controller = _controller(tmp_path)
    result = controller.load_file(TXT)

    assert result.name == TXT.name and result.number == 1 and "exercício(s)" in result.summary
    assert controller.source_paths() == [str(TXT)] and controller.config.recents == [str(TXT)]
    assert (tmp_path / "cfg" / "config.json").exists()


def test_loading_the_same_file_again_replaces_it(loaded):
    loaded.toggle_included((1, 0))
    loaded.load_file(TXT)
    assert loaded.assembly.documents() == [1] and loaded.assembly.is_included((1, 0))


def test_a_failure_is_a_friendly_user_error_and_the_session_is_kept(loaded, tmp_path):
    with pytest.raises(UserError) as error:
        loaded.load_file(tmp_path / "nao_existe.docx")
    assert error.value.title == "Não foi possível processar o arquivo" and "não_existe" not in error.value.message
    assert "Traceback" not in error.value.message and error.value.message
    assert loaded.assembly.documents() == [1]
    (tmp_path / "x.odt").write_text("x", encoding="utf-8")
    with pytest.raises(UserError):
        loaded.load_file(tmp_path / "x.odt")


def test_a_scanned_pdf_or_garbage_is_also_a_user_error(loaded, tmp_path):
    garbage = tmp_path / "lixo.pdf"
    garbage.write_bytes(b"isto nao e pdf")
    with pytest.raises(UserError):
        loaded.load_file(garbage)


def test_removing_a_file_forgets_everything_about_it(loaded):
    loaded.remove_file(1)
    assert loaded.assembly.documents() == [] and loaded.documents == {} and loaded.rows() == []


def test_numbering_hint_and_discarded_elements_become_warnings(tmp_path):
    controller = _controller(tmp_path)
    document = docx.Document()
    document.add_paragraph("Sem exercícios aqui, só texto.")
    path = tmp_path / "vazio.docx"
    document.save(str(path))
    result = controller.load_file(path)
    assert any("numeração automática" in w for w in result.warnings)
    assert any(w.startswith("vazio.docx: ") and "numeração automática" in w for w in controller.warnings())




def test_the_table_rows_have_checkbox_number_type_first_line_and_confidence(loaded):
    rows = loaded.rows()
    first = rows[0]
    assert [r.identifier for r in rows] == ["1", "2", "3"] and first.ref == (1, 0) and first.file_name == TXT.name
    assert first.mark == "☑" and first.checked and first.type_label == "múltipla escolha"
    assert first.first_line.startswith("Qual é o maior bioma") and len(first.first_line) <= 90
    assert first.confidence in ("high", "medium", "low") and first.confidence_label
    assert (first.warning == "⚠") == bool(first.issues)


def test_solutions_start_unchecked_and_the_type_shows_the_kind(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(SOLUTIONS)
    rows = controller.rows()
    assert [r.checked for r in rows] == [True, True, True, False, False, False]
    assert all("(solução)" in r.type_label for r in rows[3:]) and not any("solução" in r.type_label for r in rows[:3])
    assert controller.included_count() == 3


def test_select_all_none_and_only_statements(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(SOLUTIONS)

    controller.select_all()
    assert controller.included_count() == 6 and all(r.mark == "☑" for r in controller.rows())
    controller.select_none()
    assert controller.included_count() == 0 and all(r.mark == "☐" for r in controller.rows())
    controller.select_statements_only()
    assert [r.checked for r in controller.rows()] == [True, True, True, False, False, False]
    controller.select_all()
    controller.select_statements_only()
    assert controller.included_count() == 3


def test_only_statements_leaves_the_undefined_out(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(FIXTURES / "pdf" / "test_undefined_lists.pdf")
    kinds = [r.type_label for r in controller.rows()]
    controller.select_statements_only()
    included = [r.type_label for r in controller.rows() if r.checked]
    assert any("indefinido" in k for k in kinds) and not any("indefinido" in k or "solução" in k for k in included)


def test_set_and_toggle_included_and_the_output_order(loaded):
    loaded.set_included((1, 1), False)
    loaded.set_included((1, 1), False)
    assert not loaded.rows()[1].checked
    loaded.toggle_included((1, 1))
    assert loaded.rows()[1].checked

    assert [label.split("  ")[0] for _, _, label in loaded.export_rows()] == ["1.", "2.", "3."]
    assert loaded.move((1, 0), +1) and [ref for _, ref, _ in loaded.export_rows()][:2] == [(1, 1), (1, 0)]
    assert loaded.move((1, 0), -1) and not loaded.move((1, 0), -1)
    assert not loaded.move((1, 2), +1)


def test_the_formatting_of_an_exercise_can_be_kept_or_not(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(FIXTURES / "docx" / "test_mixed_styles.docx")
    ref = (1, 0)
    available = controller.formatting_available(ref)
    assert available
    name = sorted(available)[0]
    assert controller.formatting_kept(ref, name)
    controller.toggle_formatting(ref, name)
    assert not controller.formatting_kept(ref, name)
    assert controller.assembly.strip_formatting()


def test_the_preamble_of_a_file_can_be_toggled(loaded):
    assert loaded.assembly.has_preamble(1) and loaded.assembly.preamble_included(1)
    assert loaded.toggle_preamble(1) and not loaded.assembly.preamble_included(1)


def test_the_detail_of_an_exercise(loaded):
    assert "Qual é o maior bioma" in loaded.detail((1, 0))




def test_without_a_model_the_card_says_so(loaded):
    card = loaded.card()
    assert card.level == gc.CARD_NONE and card.title == gc.NO_MODEL_LABEL and card.status is None
    assert not loaded.has_model() and loaded.model_path is None and loaded.plan() is None
    assert loaded.enabled_fields() == frozenset() and loaded.candidates() == []


def test_while_inspecting_the_card_is_busy_and_blocks_generation(loaded, tmp_path):
    path = _model(tmp_path, "a")
    loaded.set_model(path)
    assert loaded.inspecting() and loaded.card().level == gc.CARD_BUSY
    assert loaded.can_generate() == (False, "Aguarde: o modelo ainda está sendo lido.")


def test_explicit_marker_card(loaded, tmp_path):
    card = _use(loaded, _model(tmp_path, "a"))
    assert card.status == md.STATUS_EXPLICIT_MARKER and card.level == gc.CARD_OK
    assert card.text == "Marcador encontrado. As questões entrarão onde está {{QUESTOES}}."
    assert not card.can_mark and not card.can_view_removed and not card.needs_mark and not card.needs_marker


def test_auto_detected_card_with_the_blocks_that_will_be_replaced(loaded, tmp_path):
    card = _use(loaded, _model(tmp_path, "b"))
    assert card.status == md.STATUS_AUTO_DETECTED and card.level == gc.CARD_INFO
    assert card.text == "Detectei onde ficam as questões (9 blocos de exemplo serão substituídos)."
    assert card.can_view_removed and card.can_mark and not card.can_clear_mark
    removed = loaded.removed_summaries()
    assert len(removed) == 9 and removed[0].text == "1. Quanto vale 1 + 1?" and all(len(b.text) <= 60 for b in removed)


def test_an_empty_model_card(loaded, tmp_path):
    card = _use(loaded, _model(tmp_path, "empty"))
    assert card.status == md.STATUS_AUTO_DETECTED and "no fim do corpo" in card.text and card.can_mark
    assert loaded.can_generate()[0]


def test_needs_user_mark_card_and_the_candidates(loaded, tmp_path):
    card = _use(loaded, _model(tmp_path, "c"))
    assert card.status == md.STATUS_NEEDS_USER_MARK and card.level == gc.CARD_WARNING and card.needs_mark and card.can_mark
    assert card.text == md.MESSAGE_NEEDS_USER_MARK
    assert "1/0/0/0" in [b.path for b in loaded.candidates()]
    blocks = loaded.list_blocks()
    assert {b.path for b in blocks} >= {"0", "1", "1/0/0/0", "2"} and any(b.kind == "cell" for b in blocks)


def test_needs_explicit_marker_card(loaded, tmp_path):
    card = _use(loaded, _model(tmp_path, "g"))
    assert card.status == md.STATUS_NEEDS_EXPLICIT_MARKER and card.level == gc.CARD_ERROR and card.needs_marker
    assert card.text == md.MESSAGE_NEEDS_EXPLICIT_MARKER and not card.can_mark


def test_a_broken_model_is_an_error_card(loaded, tmp_path):
    broken = tmp_path / "estragado.docx"
    broken.write_bytes(b"nao e um zip")
    card = _use(loaded, broken)
    assert card.level == gc.CARD_ERROR and "corrompido" in card.text and card.title == "Não foi possível usar este modelo"
    ok, reason = loaded.can_generate()
    assert not ok and "corrompido" in reason


def test_a_missing_model_file_is_an_error_card(loaded, tmp_path):
    card = _use(loaded, tmp_path / "sumiu.docx")
    assert card.level == gc.CARD_ERROR and "modelo não encontrado" in card.text




def test_marking_resolves_needs_user_mark_and_enables_generation(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "c"))
    assert loaded.can_generate() == (False, md.MESSAGE_NEEDS_USER_MARK)

    plan = loaded.set_mark("1/0/0/0", "replace")
    card = loaded.card()
    assert plan.ready and card.level == gc.CARD_OK and card.can_clear_mark and not card.needs_mark
    assert card.text == "As questões entrarão assim: substituir o bloco 1/0/0/0."
    assert loaded.can_generate() == (True, "")
    loaded.clear_mark()
    assert loaded.card().needs_mark and not loaded.can_generate()[0]


def test_a_range_mark_is_described_with_the_end_block(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "f"))
    loaded.set_mark("1", "replace", "6")
    assert loaded.card().text == "As questões entrarão assim: substituir o bloco 1 até o bloco 6."
    assert len(loaded.removed_summaries()) == 6 and loaded.card().can_view_removed


def test_prefer_to_mark_myself_overrides_the_auto_detection(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "b"))
    loaded.set_mark("2", "after")
    card = loaded.card()
    assert card.status == md.STATUS_AUTO_DETECTED and card.title == "Posição marcada por você"
    assert card.text == "As questões entrarão assim: inserir depois do bloco 2." and card.can_clear_mark
    assert loaded.removed_summaries() == []
    loaded.clear_mark()
    assert loaded.card().title == "Posição detectada"


def test_an_invalid_mark_is_a_friendly_error_and_changes_nothing(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "c"))
    for path, mode, through, fragment in (
        ("99", "before", None, "o bloco 99 não existe"), ("x", "before", None, "caminho de bloco inválido"),
        ("0", "troca", None, "modo de inserção desconhecido"), ("2", "replace", "0", "vem antes do inicial"),
    ):
        with pytest.raises(UserError) as error:
            loaded.set_mark(path, mode, through)
        assert fragment in error.value.message and error.value.title == "Não foi possível marcar este lugar"
    assert loaded.model.mark is None and loaded.card().needs_mark


def test_marking_without_a_model_is_an_error(loaded):
    with pytest.raises(UserError, match="escolha um modelo"):
        loaded.set_mark("0")


def test_the_mark_is_kept_in_the_config_by_the_hash_of_the_file(tmp_path):
    first = _controller(tmp_path)
    first.load_file(TXT)
    model = _model(tmp_path, "c")
    _use(first, model)
    first.set_mark("1/0/0/0", "replace")

    entry = first.config.model_entry(file_hash(model))
    assert entry["mark"] == {"path": "1/0/0/0", "mode": "replace", "through": None}
    second = _controller(tmp_path)
    second.load_file(TXT)
    second.set_model(model)
    assert second.model.mark == ManualMark("1/0/0/0", "replace", None)
    second.accept_inspection(run_inspection(model, second.model.mark))
    assert second.card().level == gc.CARD_OK and second.can_generate()[0]


def test_a_changed_model_invalidates_the_saved_mark(tmp_path):
    first = _controller(tmp_path)
    model = _model(tmp_path, "c")
    _use(first, model)
    first.set_mark("1/0/0/0", "replace")

    document = docx.Document(str(model))
    document.add_paragraph("um parágrafo a mais muda o hash")
    document.save(str(model))
    second = _controller(tmp_path)
    second.set_model(model)
    assert second.model.mark is None


def test_a_saved_mark_that_no_longer_fits_is_dropped_with_a_warning(tmp_path):
    controller = _controller(tmp_path)
    model = _model(tmp_path, "c")
    controller.set_model(model)
    controller.model.mark = ManualMark("99", "before")
    controller.accept_inspection(run_inspection(model, controller.model.mark))

    assert controller.model.mark is None and controller.card().needs_mark
    assert any("A marcação guardada para este modelo não vale mais" in w for w in controller.warnings())
    assert controller.config.model_entry(file_hash(model)).get("mark") is None


def test_a_stale_mark_is_ignored_when_the_model_has_the_marker(loaded, tmp_path):
    model = _model(tmp_path, "a")
    loaded.set_model(model)
    loaded.model.mark = ManualMark("0", "after")
    loaded.accept_inspection(run_inspection(model, loaded.model.mark))
    assert loaded.card().title == "Marcador encontrado"




def test_only_the_fields_the_model_contains_are_enabled(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "a"))
    assert loaded.enabled_fields() == {"docente", "disciplina", "serie", "turma", "cidade", "data"}
    _use(loaded, _model(tmp_path, "empty"))
    assert loaded.enabled_fields() == {"docente"}
    _use(loaded, _model(tmp_path, "b"))
    assert loaded.enabled_fields() == frozenset()


def test_field_values_include_only_enabled_fields_and_the_date_rule(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "a"))
    for name, value in (("docente", "Ana"), ("estudante", "Beto"), ("data", "01/02/2026"), ("turma", "")):
        loaded.set_field(name, value)
    assert loaded.field_values() == {"docente": "Ana", "data": "01/02/2026"}
    loaded.set_use_today(True)
    assert loaded.field_values()["data"] == "auto"
    loaded.set_use_today(False)
    loaded.set_field("data", "")
    assert "data" not in loaded.field_values()


def test_the_last_values_are_remembered_per_model(tmp_path):
    first = _controller(tmp_path)
    model_a, model_d = _model(tmp_path, "a"), _model(tmp_path, "d")
    _use(first, model_a)
    first.set_field("docente", "Ana")
    first.set_use_today(True)
    assert first.remember_model()
    _use(first, model_d)
    assert first.model.fields == {} and first.model.use_today is False

    second = _controller(tmp_path)
    second.set_model(model_a)
    assert second.model.fields == {"docente": "Ana"} and second.model.use_today is True


def test_the_field_labels_cover_every_core_field():
    from exercise_formatter.output.model_docx import FIELD_NAMES

    assert tuple(name for name, _ in gc.FIELD_LABELS) == FIELD_NAMES




def test_generation_needs_a_file_a_format_and_something_included(tmp_path):
    controller = _controller(tmp_path)
    assert controller.can_generate() == (False, "Escolha um arquivo na área 1 para começar.")
    controller.load_file(TXT)
    assert controller.can_generate() == (True, "")
    controller.options.word = controller.options.pdf = controller.options.json = False
    assert controller.can_generate() == (False, "Marque ao menos um formato de saída (Word, PDF ou JSON).")
    controller.options.word = True
    controller.select_none()
    assert controller.can_generate() == (True, "")
    controller.toggle_preamble(1)
    ok, reason = controller.can_generate()
    assert not ok and "Nenhum exercício está marcado" in reason
    controller.options.word, controller.options.json = False, True
    assert controller.can_generate() == (True, "")


def test_pdf_needs_a_converter(loaded, monkeypatch):
    monkeypatch.setattr(gc, "find_soffice", lambda: None)
    loaded.options.pdf = True
    ok, reason = loaded.can_generate()
    assert not ok and "PDF" in reason and reason == loaded.pdf_unavailable_text()
    monkeypatch.setattr(gc, "find_soffice", lambda: Path("soffice.exe"))
    assert loaded.can_generate() == (True, "") and loaded.pdf_available()


def test_a_model_that_needs_the_user_blocks_word_and_pdf_but_not_json(loaded, tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "find_soffice", lambda: Path("soffice.exe"))
    _use(loaded, _model(tmp_path, "f"))
    assert loaded.can_generate() == (False, md.MESSAGE_NEEDS_USER_MARK)
    loaded.options.word, loaded.options.pdf = False, True
    assert loaded.can_generate() == (False, md.MESSAGE_NEEDS_USER_MARK)
    loaded.options.pdf, loaded.options.json = False, True
    assert loaded.can_generate() == (True, "")
    _use(loaded, _model(tmp_path, "g"))
    loaded.options.word, loaded.options.json = True, False
    assert loaded.can_generate() == (False, md.MESSAGE_NEEDS_EXPLICIT_MARKER)


def test_generating_when_blocked_is_a_user_error_and_writes_nothing(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "c"))
    with pytest.raises(UserError) as error:
        loaded.generate()
    assert error.value.title == "Ainda não dá para gerar" and error.value.message == md.MESSAGE_NEEDS_USER_MARK
    assert not any(p.suffix == ".docx" and p.name.endswith("_formatado.docx") for p in TXT.parent.iterdir())




def _use_output(controller, tmp_path) -> Path:
    out = tmp_path / "saida"
    controller.options.output_dir = str(out)
    return out


def test_generating_word_without_a_model(loaded, tmp_path):
    out = _use_output(loaded, tmp_path)
    result = loaded.generate()

    assert [(f.kind, Path(f.path).name) for f in result.files] == [("word", "prova_completa_dot_formatado.docx")]
    assert (out / "prova_completa_dot_formatado.docx").exists() and result.question_style is None
    document = docx.Document(str(out / "prova_completa_dot_formatado.docx"))
    assert any("Qual é o maior bioma" in p.text for p in document.paragraphs)
    assert any("COLÉGIO ESTADUAL" in p.text for p in document.paragraphs)


def test_the_default_output_folder_is_beside_the_first_file(tmp_path):
    controller = _controller(tmp_path)
    source = tmp_path / "provas" / "prova.txt"
    source.parent.mkdir()
    source.write_text(TXT.read_text(encoding="utf-8"), encoding="utf-8")
    controller.load_file(source)
    assert controller.output_directory() == str(source.parent)
    result = controller.generate()
    assert Path(result.files[0].path).parent == source.parent and Path(result.files[0].path).exists()
    assert _controller(tmp_path).output_directory() == __import__("os").getcwd()


def test_generating_with_a_model_uses_the_core_with_fields_and_reports_the_style(loaded, tmp_path):
    out = _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "a"))
    loaded.set_field("docente", "Ana Paula")
    loaded.set_use_today(True)
    result = loaded.generate()

    document = docx.Document(result.files[0].path)
    assert document.sections[0].header.paragraphs[0].text == "Colégio Modelo — Prova de  — Prof. Ana Paula"
    assert document.sections[0].first_page_footer.paragraphs[0].text.endswith(", 09/03/2026")
    assert result.question_style["statement"] == "estilo do modelo 'Questão'"
    assert any(w.startswith("campos sem valor") and "{disciplina}" in w for w in result.warnings)
    assert loaded.generation_warnings == result.warnings and set(result.warnings) <= set(loaded.warnings())
    assert not any("COLÉGIO ESTADUAL" in p.text for p in document.paragraphs)
    assert out.exists()


def test_the_preamble_option_is_passed_to_the_core(loaded, tmp_path):
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "a"))
    loaded.options.include_preamble = True
    document = docx.Document(loaded.generate().files[0].path)
    assert any("COLÉGIO ESTADUAL" in p.text for p in document.paragraphs)


def test_columns_of_the_model_or_requested_ones(loaded, tmp_path):
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "a"))
    assert loaded.columns_choices() == ["As do modelo", "1 coluna", "2 colunas"]
    loaded.set_columns_choice("As do modelo")
    assert loaded.options.columns is None and loaded.columns_choice() == "As do modelo"
    assert len(list(docx.Document(loaded.generate().files[0].path).element.body.iter(md.qn("w:sectPr")))) == 1
    loaded.set_columns_choice("2 colunas")
    assert len(list(docx.Document(loaded.generate().files[0].path).element.body.iter(md.qn("w:sectPr")))) == 3
    loaded.set_model(None)
    assert loaded.columns_choices() == ["1 coluna", "2 colunas"]
    loaded.options.columns = None
    assert loaded.columns_choice() == "1 coluna"


def test_the_math_choice_round_trips_through_the_labels(loaded):
    assert loaded.math_choice() == "automático"
    for label, value in (("só texto", "text"), ("imagens", "images"), ("automático", "auto")):
        loaded.set_math_choice(label)
        assert loaded.options.math == value and loaded.math_choice() == label


def test_generation_with_a_manual_mark(loaded, tmp_path):
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "c"))
    loaded.set_mark("1/0/0/0", "replace")
    document = docx.Document(loaded.generate().files[0].path)
    assert "Qual é o maior bioma" in document.tables[0].cell(0, 0).text


def test_json_is_written_per_file_and_equals_the_cli_json(tmp_path):
    from exercise_formatter.pipeline.json_export import to_json
    from exercise_formatter.pipeline.pipeline import run_file

    controller = _controller(tmp_path)
    controller.load_file(TXT)
    controller.load_file(FIXTURES / "txt" / "prova_discursiva.txt")
    controller.options.word, controller.options.json = False, True
    out = _use_output(controller, tmp_path)
    result = controller.generate()
    assert sorted(Path(f.path).name for f in result.files) == ["prova_completa_dot.json", "prova_discursiva.json"]
    assert (out / "prova_completa_dot.json").read_text(encoding="utf-8") == to_json(run_file(TXT)) + "\n"


def test_two_files_make_a_combined_exam(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(TXT)
    controller.load_file(FIXTURES / "txt" / "prova_discursiva.txt")
    out = _use_output(controller, tmp_path)
    assert [Path(f.path).name for f in controller.generate().files] == ["prova_montada.docx"]
    assert (out / "prova_montada.docx").exists()


def test_it_refuses_to_overwrite_a_source_file(tmp_path):

    controller = _controller(tmp_path)
    source = tmp_path / "prova_montada.docx"
    docx.Document(str(FIXTURES / "docx" / "test_exam.docx")).save(str(source))
    before = source.read_bytes()
    controller.load_file(source)
    controller.load_file(TXT)
    controller.options.output_dir = str(tmp_path)
    assert controller._overwrites_a_source(str(source)) and not controller._overwrites_a_source(str(tmp_path / "outra.docx"))
    with pytest.raises(UserError) as error:
        controller.generate()
    assert error.value.title == "Não foi possível gerar" and "o mesmo da prova" in error.value.message
    assert source.read_bytes() == before


def test_an_unwritable_output_folder_is_a_friendly_error(loaded, tmp_path):
    blocker = tmp_path / "ocupado"
    blocker.write_text("arquivo", encoding="utf-8")
    loaded.options.output_dir = str(blocker / "saida")
    with pytest.raises(UserError) as error:
        loaded.generate()
    assert error.value.title == "Não foi possível gerar" and error.value.message


def test_a_model_error_during_generation_is_a_user_error(loaded, tmp_path, monkeypatch):
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "a"))
    from exercise_formatter.pipeline.model import ModelNeedsInput, plan_model

    def refuse(*args, **kwargs):
        raise ModelNeedsInput(plan_model(_model(tmp_path, "f")))

    monkeypatch.setattr(gc, "write_exam", refuse)
    with pytest.raises(UserError) as error:
        loaded.generate()
    assert error.value.title == "Falta marcar o lugar das questões" and error.value.message == md.MESSAGE_NEEDS_USER_MARK

    def broken(*args, **kwargs):
        raise md.ModelError("modelo quebrado")

    monkeypatch.setattr(gc, "write_exam", broken)
    with pytest.raises(UserError, match="modelo quebrado"):
        loaded.generate()

    def disk_full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(gc, "write_exam", disk_full)
    with pytest.raises(UserError) as error:
        loaded.generate()
    assert error.value.title == "Não foi possível gerar"


def test_the_pdf_is_generated_from_the_model_when_a_converter_exists(loaded, tmp_path):
    if not loaded.pdf_available():
        pytest.skip("o LibreOffice não está disponível")
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "a"))
    loaded.options.word, loaded.options.pdf = False, True
    result = loaded.generate()
    assert Path(result.files[0].path).read_bytes().startswith(b"%PDF-")




def test_the_options_are_remembered_between_sessions(tmp_path):
    first = _controller(tmp_path)
    first.options.word, first.options.pdf, first.options.json = False, True, True
    first.set_columns_choice("2 colunas")
    first.set_math_choice("imagens")
    first.options.figures = False
    first.options.include_preamble = True
    first.options.output_dir = str(tmp_path / "saida")
    assert first.save_preferences()

    second = _controller(tmp_path)
    o = second.options
    assert (o.word, o.pdf, o.json, o.columns, o.math, o.figures, o.include_preamble) == (False, True, True, 2, "images", False, True)
    assert o.output_dir == str(tmp_path / "saida")


def test_invalid_stored_preferences_fall_back_to_the_defaults(tmp_path):
    store = ConfigStore(tmp_path / "cfg")
    store.set_pref("columns", 7)
    store.set_pref("math", "xyz")
    store.set_pref("output_dir", 5)
    store.save()
    options = _controller(tmp_path).options
    assert options.columns == 1 and options.math == "auto" and options.output_dir is None
    assert ExportOptions().word and not ExportOptions().pdf


def test_a_controller_works_when_the_config_folder_cannot_be_written(tmp_path):
    blocker = tmp_path / "ocupado"
    blocker.write_text("arquivo", encoding="utf-8")
    controller = Controller(ConfigStore(blocker / "cfg"), ModelLibrary(blocker / "modelos"), today=TODAY)
    controller.load_file(TXT)
    controller.options.output_dir = str(tmp_path / "saida")
    assert controller.generate().files and controller.config.writable is False
    assert controller.library_names() == []


def test_a_corrupted_config_is_reset_and_shown_in_the_warnings(tmp_path):
    folder = tmp_path / "cfg"
    folder.mkdir()
    (folder / "config.json").write_text("{quebrado", encoding="utf-8")
    controller = _controller(tmp_path)
    assert controller.config.recents == []
    assert any("corrompida" in w for w in controller.warnings())


def test_the_model_choices_include_the_library(tmp_path):
    controller = _controller(tmp_path)
    assert controller.choice_labels() == [gc.NO_MODEL_LABEL, gc.CHOOSE_FILE_LABEL]
    controller.library.add(_model(tmp_path, "a"), "Meu modelo")
    assert controller.choice_labels() == [gc.NO_MODEL_LABEL, "Meu modelo", gc.CHOOSE_FILE_LABEL]


def test_warnings_collect_fonts_and_macros_of_the_model(loaded, tmp_path):
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}").add_run("x").font.name = "Comic Sans MS"
    path = tmp_path / "fonte.docx"
    document.save(str(path))
    import zipfile

    with zipfile.ZipFile(path, "a") as package:
        package.writestr("word/vbaProject.bin", b"x")
    _use(loaded, path)
    warnings = loaded.warnings()
    assert any("'Comic Sans MS'" in w for w in warnings) and "O modelo tem macros, que não são preservadas na saída." in warnings
    _use(loaded, _model(tmp_path, "b"))
    assert not any("serão substituídos" in w for w in loaded.warnings())


def test_a_mark_without_a_plan_does_not_change_the_card(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "c"))
    loaded.model.mark = ManualMark("1/0/0/0", "replace")
    assert loaded.card().needs_mark and loaded.card().title == "Falta marcar o lugar"


def test_the_date_of_today_is_ignored_when_the_model_has_no_date_field(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "b"))
    loaded.set_use_today(True)
    loaded.set_field("data", "01/01/2026")
    assert loaded.field_values() == {}


def test_a_mark_the_core_cannot_use_is_refused(loaded, tmp_path):
    _use(loaded, _model(tmp_path, "g"))
    with pytest.raises(UserError) as error:
        loaded.set_mark("0", "after")
    assert error.value.message == md.MESSAGE_NEEDS_EXPLICIT_MARKER and loaded.model.mark is None


def test_generating_remembers_the_model_fields_and_the_options(tmp_path):
    first = _controller(tmp_path)
    first.load_file(TXT)
    model = _model(tmp_path, "a")
    _use(first, model)
    first.set_field("docente", "Ana")
    first.options.output_dir = str(tmp_path / "saida")
    first.options.figures = False
    first.generate()

    second = _controller(tmp_path)
    second.set_model(model)
    assert second.model.fields == {"docente": "Ana"} and second.options.figures is False
    assert second.options.output_dir == str(tmp_path / "saida")


def test_the_image_of_a_file_that_is_not_in_the_session_is_none(loaded):
    assert loaded.rendered_image(99, "word/media/image1.png") is None



MIXED = Path(__file__).parent.parent / "fixtures" / "docx" / "test_mixed_styles.docx"


@pytest.fixture
def mixed(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(MIXED)
    controller.options.output_dir = str(tmp_path / "saida")
    controller.assembly.toggle_preamble(1) if controller.assembly.preamble_included(1) else None
    return controller


def test_the_parts_of_an_exercise_list_the_statement_and_every_alternative_with_their_formatting(mixed):
    parts = mixed.parts((1, 0))
    assert [(p.position, p.label) for p in parts] == [(0, "Enunciado"), (1, "A)"), (2, "B)")]
    assert [sorted(p.available) for p in parts] == [["is_bold"], [], ["is_italic"]]
    assert [sorted(p.kept) for p in parts] == [["is_bold"], [], ["is_italic"]]
    assert all(p.preview or p.position == 0 for p in parts)


def test_toggling_a_part_changes_only_that_part_and_only_what_it_has(mixed):
    assert mixed.toggle_part_formatting((1, 0), 0, "is_bold") is True
    assert [sorted(p.kept) for p in mixed.parts((1, 0))] == [[], [], ["is_italic"]]
    assert mixed.toggle_part_formatting((1, 0), 1, "is_bold") is False
    assert mixed.toggle_part_formatting((1, 0), 2, "is_bold") is False
    assert mixed.toggle_part_formatting((1, 0), 0, "is_bold") is True
    assert sorted(mixed.parts((1, 0))[0].kept) == ["is_bold"]


def test_the_exercise_control_is_still_a_batch_over_its_parts(mixed):
    mixed.toggle_formatting((1, 0), "is_bold")
    assert sorted(mixed.parts((1, 0))[0].kept) == []
    mixed.toggle_part_formatting((1, 0), 0, "is_bold")
    assert sorted(mixed.parts((1, 0))[0].kept) == ["is_bold"]


def test_the_batch_over_the_alternatives_sets_a_state_and_skips_what_is_not_there(mixed):
    changed = mixed.apply_part_formatting([(1, 1)], "alternatives", {"is_strikethrough": False, "is_bold": False})
    assert changed == 1
    assert [sorted(p.kept) for p in mixed.parts((1, 1))] == [[], [], [], []]
    assert mixed.apply_part_formatting([(1, 1)], "alternatives", {"is_strikethrough": False}) == 0
    assert mixed.apply_part_formatting([(1, 1)], "alternatives", {"is_strikethrough": True}) == 1
    assert sorted(mixed.parts((1, 1))[2].kept) == ["is_strikethrough"]


def test_the_batch_over_the_selected_exercises_reaches_the_same_part_of_each(mixed):
    refs = [(1, 0), (1, 1)]
    assert mixed.apply_part_formatting(refs, "statement", {"is_bold": False, "is_italic": False}) == 1
    assert sorted(mixed.parts((1, 0))[0].kept) == [] and sorted(mixed.parts((1, 0))[2].kept) == ["is_italic"]
    assert mixed.apply_part_formatting(refs, "alternatives", {"is_italic": False, "is_strikethrough": False}) == 2
    assert sorted(mixed.parts((1, 0))[2].kept) == [] and sorted(mixed.parts((1, 1))[2].kept) == []
    assert mixed.apply_part_formatting(refs, "all", {"is_bold": True, "is_italic": True, "is_strikethrough": True}) == 3


def test_the_batch_refuses_unknown_parts(mixed):
    with pytest.raises(ValueError, match="partes desconhecidas"):
        mixed.apply_part_formatting([(1, 0)], "tudo", {"is_bold": False})


def _runs(path, index):

    document = docx.Document(str(path))
    runs = []
    for run in document.paragraphs[index].runs[1:]:
        properties = run._r.rPr
        def flag(tag):
            node = None if properties is None else properties.find(md.qn(tag))
            return None if node is None else node.get(md.qn("w:val"), "true")
        runs.append((run.text, flag("w:b"), flag("w:i"), flag("w:strike")))
    return runs


def test_a_part_formatting_choice_reaches_the_word_without_a_model(mixed):
    first = Path(mixed.generate().files[0].path)
    assert any(bold == "true" for _t, bold, _i, _s in _runs(first, 0))
    mixed.toggle_part_formatting((1, 0), 0, "is_bold")
    second = Path(mixed.generate().files[0].path)
    assert [bold for _t, bold, _i, _s in _runs(second, 0) if bold is not None] == ["0"]
    assert not any(bold == "true" for _t, bold, _i, _s in _runs(second, 0))


def _bold_style_model(tmp_path) -> Path:
    document = docx.Document()
    mb._add_style(document, "Questão", bold=True)
    mb._add_style(document, "Alternativa", bold=True)
    document.add_paragraph("PROVA")
    document.add_paragraph("{{QUESTOES}}")
    path = tmp_path / "modelo_negrito.docx"
    document.save(str(path))
    return path


def test_a_part_formatting_choice_beats_the_style_of_the_model(mixed, tmp_path):

    _use(mixed, _bold_style_model(tmp_path))
    kept = Path(mixed.generate().files[0].path)
    kept_xml = docx.Document(str(kept)).element.body.xml
    assert 'w:pStyle w:val="Questão"' in kept_xml or "Quest" in kept_xml

    mixed.toggle_part_formatting((1, 0), 0, "is_bold")
    stripped = Path(mixed.generate().files[0].path)
    paragraph = next(p for p in docx.Document(str(stripped)).paragraphs if p.text.startswith("1.") or "Quest" in p.style.name)
    assert [_flag(r, "w:b") for r in paragraph.runs[1:] if _flag(r, "w:b")] == ["0"]
    assert paragraph.style.font.bold


def _flag(run, tag):

    properties = run._r.rPr
    node = None if properties is None else properties.find(md.qn(tag))
    return None if node is None else node.get(md.qn("w:val"), "true")


def test_the_formatting_of_a_part_that_was_kept_is_not_touched_by_the_model(mixed, tmp_path):
    _use(mixed, _bold_style_model(tmp_path))
    mixed.toggle_part_formatting((1, 0), 2, "is_italic")
    path = Path(mixed.generate().files[0].path)
    document = docx.Document(str(path))
    statement = next(p for p in document.paragraphs if "Quest" in p.style.name)
    assert [_flag(r, "w:b") for r in statement.runs[1:] if _flag(r, "w:b")] == ["true"]
    alternative_b = [p for p in document.paragraphs if p.text.startswith("b)")][0]
    assert [_flag(r, "w:i") for r in alternative_b.runs[1:] if _flag(r, "w:i")] == ["0"]


def test_the_table_rows_carry_a_confidence_icon_that_does_not_depend_on_the_row_color(loaded):
    icons = {row.confidence: row.confidence_icon for row in loaded.rows()}
    assert icons and all(icon for icon in icons.values())
    from exercise_formatter.gui_model import CONFIDENCE_ICONS, confidence_icon

    assert confidence_icon("high") == "▰▰▰" and confidence_icon("medium") == "▰▰▱" and confidence_icon("low") == "▰▱▱"
    assert confidence_icon("estranho") == "▱▱▱" and set(CONFIDENCE_ICONS) == {"high", "medium", "low"}




def _header_model(tmp_path):
    sys.path.insert(0, str(Path(__file__).parent))
    from test_model_header import _model as header_model

    return header_model(tmp_path)


def test_the_skill_is_stored_per_exercise_and_empty_by_default(loaded):
    assert loaded.skill((1, 0)) == ""
    loaded.set_skill((1, 0), "  EF06MA02 ")
    assert loaded.skill((1, 0)) == "EF06MA02" and loaded.skill((1, 1)) == ""
    loaded.set_skill((1, 0), "   ")
    assert loaded.skill((1, 0)) == "" and (1, 0) not in loaded.skills


def test_the_skill_slot_exists_only_when_the_model_has_a_question_header(loaded, tmp_path):
    assert not loaded.has_skill_slot()
    _use(loaded, _model(tmp_path, "b"))
    assert not loaded.has_skill_slot()
    _use(loaded, _header_model(tmp_path))
    assert loaded.has_skill_slot()


def test_the_skill_reaches_the_header_of_the_generated_word(loaded, tmp_path):
    _use_output(loaded, tmp_path)
    _use(loaded, _header_model(tmp_path))
    loaded.set_skill((1, 0), "EF06MA02")
    out = docx.Document(loaded.generate().files[0].path)
    headers = [p.text.rstrip() for p in out.paragraphs if p.text.startswith("Questão")]
    assert headers[0].endswith("H: EF06MA02") and all(h.endswith("H:") for h in headers[1:])


def test_a_skill_is_ignored_when_the_model_has_no_header(loaded, tmp_path):
    _use_output(loaded, tmp_path)
    _use(loaded, _model(tmp_path, "b"))
    loaded.set_skill((1, 0), "EF06MA02")
    out = docx.Document(loaded.generate().files[0].path)
    assert "EF06MA02" not in "\n".join(p.text for p in out.paragraphs)
