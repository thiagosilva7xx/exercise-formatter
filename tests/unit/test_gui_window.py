"""A janela (``gui.App``): as quatro áreas, os estados do modelo, as tarefas em segundo plano, os erros
amigáveis, o teclado e o tema. Cada teste cria uma janela Tk real (oculta, fixture ``gui_app``), com o
controlador na pasta temporária, os diálogos respondidos por ``ScriptedDialogs`` e as tarefas no mesmo
fio; nenhum diálogo modal abre. A lógica que decide está em ``test_gui_controller.py``. Sem display, os
testes são pulados."""

import sys
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
docx = pytest.importorskip("docx")

import exercise_formatter.gui as gui  # noqa: E402
import exercise_formatter.gui_controller as gui_controller  # noqa: E402
import exercise_formatter.gui_theme as gui_theme  # noqa: E402
from exercise_formatter.gui import App, BackgroundRunner  # noqa: E402
from exercise_formatter.gui_controller import CHOOSE_FILE_LABEL, NO_MODEL_LABEL  # noqa: E402
from exercise_formatter.gui_dialogs import MarkChoice, ScriptedDialogs  # noqa: E402
from exercise_formatter.gui_model import FORMATTING_SHORT  # noqa: E402
from exercise_formatter.pipeline.model import MESSAGE_NEEDS_EXPLICIT_MARKER, MESSAGE_NEEDS_USER_MARK  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

TXT = FIXTURES / "txt" / "prova_completa_dot.txt"
MIXED = FIXTURES / "docx" / "test_mixed_styles.docx"


def _open(app, path=TXT):
    app.open_path(str(path))
    app.root.update()


def _model(tmp_path, name):
    return getattr(mb, f"build_model_{name}")(tmp_path / f"modelo_{name}.docx")


def _choose_model(app, path, **answers):
    app.dialogs.answers["open_file"] = [str(path)]
    app.dialogs.answers.update(answers)
    app.model_var.set(CHOOSE_FILE_LABEL)
    app.on_model_chosen()
    app.root.update()


def _disabled(widget) -> bool:
    return widget.instate(["disabled"])


class ManualRunner:
    """Guarda a tarefa até o teste mandar rodar: dá para olhar a janela no meio da operação demorada."""

    def __init__(self):
        self.jobs = []

    def run(self, work, done):
        self.jobs.append((work, done))

    def finish(self):
        work, done = self.jobs.pop(0)
        try:
            result = work()
        except BaseException as error:
            done(None, error)
        else:
            done(result, None)




def test_the_window_has_the_four_numbered_areas(gui_app):
    titles = [gui_app.notebook.tab(i, "text") for i in range(gui_app.notebook.index("end"))]
    assert titles == list(gui.TAB_TITLES) and titles[0].startswith("1") and titles[3].startswith("4")


def test_the_window_starts_empty_with_generation_blocked_and_the_reason_shown(gui_app):
    assert gui_app.status_var.get() == gui.READY_TEXT
    assert _disabled(gui_app.generate_button) and "Escolha um arquivo" in gui_app.reason_var.get()
    assert _disabled(gui_app.remove_button) and _disabled(gui_app.open_word_button)
    assert _disabled(gui_app.open_file_button) and _disabled(gui_app.open_folder_button)
    assert gui_app.model_var.get() == NO_MODEL_LABEL and gui_app.warnings_button.cget("text") == "▸ Avisos (0)"


def test_the_window_can_be_resized_and_has_a_minimum_size(gui_app):
    assert gui_app.root.minsize() == (940, 620)
    assert set(gui_app.pages.grid_info()["sticky"]) == set("nsew")
    assert all(set(tab.grid_info()["sticky"]) == set("nsew") for tab in gui_app.tabs if tab.winfo_manager())


def test_the_keyboard_shortcuts_are_bound(gui_app):
    for sequence in ("<Control-o>", "<Control-g>", "<Control-Key-1>", "<Control-Key-4>"):
        assert gui_app.root.bind_all(sequence), sequence


def test_a_shortcut_switches_the_area(gui_app):
    gui_app.root.bind_all("<Control-Key-3>")
    gui_app.notebook.select(2)
    assert gui_app.notebook.index("current") == 2


def _count(widget) -> int:
    return 1 + sum(_count(child) for child in widget.winfo_children())


def _shown(app) -> list[int]:
    return [i for i, tab in enumerate(app.tabs) if tab.winfo_manager()]


def test_only_the_current_page_is_shown_and_the_others_are_taken_off_the_screen(gui_app):
    assert _shown(gui_app) == [0]
    for index in (2, 1, 3, 0):
        gui_app.notebook.select(index)
        gui_app.root.update()
        assert _shown(gui_app) == [index]


def test_switching_tabs_creates_nothing_and_does_not_repopulate(gui_app):
    gui_app.dialogs.answers["open_file"] = [str(TXT)]
    gui_app.choose_file()
    gui_app.root.update()
    before, rows = _count(gui_app.root), gui_app.table.get_children()
    populated = []
    gui_app.controller.rows = lambda *a, **k: populated.append(1) or []
    for index in (0, 2, 3, 1, 0, 3, 2, 1):
        gui_app.notebook.select(index)
        gui_app.root.update()
    assert _count(gui_app.root) == before and gui_app.table.get_children() == rows and populated == []


def test_select_tab_shows_the_page_of_that_tab(gui_app):
    gui_app.select_tab(gui_app.tab_export)
    assert gui_app.notebook.index("current") == 3 and _shown(gui_app) == [3]
    gui_app.select_tab(1)
    assert gui_app.notebook.index("current") == 1 and _shown(gui_app) == [1]


def test_the_text_fields_use_the_cheap_to_draw_style(gui_app):
    assert gui_app.skill_entry.cget("style") == "Plain.TEntry"
    assert all(entry.cget("style") == "Plain.TEntry" for entry in gui_app.field_widgets.values())
    if gui_app.root.tk.call("ttk::style", "theme", "use") != "clam":
        assert "Plain.field" in str(gui_app.root.tk.call("ttk::style", "layout", "Plain.TEntry"))




def test_choosing_a_file_loads_it_and_goes_to_the_exercises(gui_app):
    gui_app.dialogs.answers["open_file"] = [str(TXT)]
    gui_app.choose_file()
    gui_app.root.update()

    assert gui_app.status_var.get().startswith(TXT.name + ": ")
    assert gui_app.notebook.index("current") == 1
    assert len(gui_app.table.get_children()) == len(gui_app.controller.rows()) > 0
    assert [gui_app.files_tree.set(i, "arquivo") for i in gui_app.files_tree.get_children()] == [TXT.name]
    assert list(gui_app.recents_list.get(0, "end")) == [str(TXT)]


def test_cancelling_the_file_dialog_changes_nothing(gui_app):
    gui_app.dialogs.answers["open_file"] = [None]
    gui_app.choose_file()
    assert not gui_app.controller.assembly.documents() and gui_app.status_var.get() == gui.READY_TEXT


def test_a_recent_file_that_disappeared_is_forgotten_with_a_message(gui_app, tmp_path):
    ghost = tmp_path / "sumiu.txt"
    gui_app.controller.config.add_recent(ghost)
    gui_app.refresh_files()
    gui_app.recents_list.selection_set(0)

    gui_app.open_selected_recent()

    assert gui_app.dialogs.errors and "não está mais" in gui_app.dialogs.errors[0][1]
    assert gui_app.controller.config.recents == []


def test_a_recent_file_opens_again(gui_app):
    _open(gui_app)
    gui_app.files_tree.selection_set("1")
    gui_app.remove_selected_file()
    assert not gui_app.controller.assembly.documents()
    gui_app.recents_list.selection_set(0)
    gui_app.open_selected_recent()
    assert len(gui_app.controller.assembly.documents()) == 1


def test_the_preamble_column_toggles_with_a_click_on_the_row(gui_app):
    _open(gui_app)
    before = gui_app.files_tree.set("1", "intro")
    gui_app._on_files_click_row(1)
    assert gui_app.files_tree.set("1", "intro") != before


def test_selecting_the_file_shows_its_introductory_text(gui_app):
    _open(gui_app)
    gui_app.files_tree.selection_set("1")
    gui_app.root.update()
    assert "COLÉGIO ESTADUAL" in gui_app.file_detail_text.get("1.0", "end-1c")


def test_removing_a_file_empties_the_session(gui_app):
    _open(gui_app)
    gui_app.files_tree.selection_set("1")
    gui_app.remove_selected_file()
    assert gui_app.table.get_children() == () and _disabled(gui_app.remove_button)
    assert gui_app.status_var.get() == "Arquivo removido da sessão."




def test_the_table_has_one_row_per_exercise_with_the_controller_values(gui_app):
    _open(gui_app)
    first = gui_app.table.get_children()[0]
    row = gui_app.controller.rows()[0]
    assert gui_app.table.set(first, "incluir") == row.mark and gui_app.table.set(first, "numero") == row.identifier
    assert gui_app.table.set(first, "tipo") == row.type_label and gui_app.table.set(first, "confianca") == row.confidence_label
    assert gui_app.table.item(first, "tags") == (row.confidence,)


def test_select_all_none_and_statements_redraw_the_table_and_the_order(gui_app):
    _open(gui_app)
    total = len(gui_app.table.get_children())
    gui_app.select_none()
    assert gui_app.order_list.size() == 0 and gui_app.count_var.get().startswith("0 ")
    gui_app.select_all()
    assert gui_app.order_list.size() == total and gui_app.count_var.get().startswith(f"{total} ")
    gui_app.select_statements()
    assert gui_app.order_list.size() == gui_app.controller.included_count()


def test_space_toggles_the_selected_rows_and_nothing_included_blocks_generation(gui_app):
    _open(gui_app)
    gui_app._on_files_click_row(1)
    gui_app.select_none()
    assert _disabled(gui_app.generate_button) and "ao menos um" in gui_app.reason_var.get()
    gui_app.table.selection_set("1:0")
    gui_app._on_table_space(None)
    assert gui_app.controller.included_count() == 1 and not _disabled(gui_app.generate_button)


def test_moving_in_the_order_list_reorders_and_keeps_the_selection(gui_app):
    _open(gui_app)
    gui_app.select_all()
    labels = list(gui_app.order_list.get(0, "end"))
    gui_app.order_list.selection_set(1)
    gui_app.move_selected(-1)
    assert gui_app.order_refs[:2] == [(1, 1), (1, 0)]
    assert list(gui_app.order_list.get(0, "end"))[:2] != labels[:2]
    assert gui_app.order_list.curselection() == (0,)
    gui_app.order_list.selection_clear(0, "end")
    gui_app.move_selected(+1)
    assert gui_app.order_refs[0] == (1, 1)


def test_selecting_a_row_shows_its_text_and_enables_only_the_formatting_it_has(gui_app):
    _open(gui_app, MIXED)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    assert "Exercício" in gui_app.detail_text.get("1.0", "end-1c")
    available = gui_app.controller.formatting_available((1, 0))
    for name, check in gui_app.format_checks.items():
        assert _disabled(check) == (name not in available)
    gui_app.table.selection_set(gui_app.table.get_children())
    gui_app.root.update()
    assert gui_app.detail_text.get("1.0", "end-1c") == gui.DETAIL_PLACEHOLDER
    assert all(_disabled(check) for check in gui_app.format_checks.values())


def test_toggling_a_formatting_check_goes_to_the_controller(gui_app):
    _open(gui_app, MIXED)
    available = sorted(gui_app.controller.formatting_available((1, 0)))
    assert available
    name = available[0]
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.format_vars[name].set(False)
    gui_app.toggle_formatting(name)
    assert gui_app.controller.formatting_kept((1, 0), name) is False




def test_a_file_that_cannot_be_read_is_a_friendly_dialog_and_the_session_stays(gui_app, tmp_path):
    _open(gui_app)
    bad = tmp_path / "x.odt"
    bad.write_text("x", encoding="utf-8")
    _open(gui_app, bad)

    assert gui_app.dialogs.errors and gui_app.dialogs.errors[0][0] == "Não foi possível processar o arquivo"
    assert "Traceback" not in gui_app.dialogs.errors[0][1]
    assert gui_app.controller.assembly.documents() == [1] and gui_app.status_var.get() == "Não foi possível processar o arquivo."
    assert gui_app._busy == 0 and str(gui_app.root.cget("cursor")) == ""


def test_an_unexpected_error_in_a_task_is_a_dialog_with_the_log_and_no_traceback(gui_app, monkeypatch, tmp_path):
    monkeypatch.setattr(gui.tempfile, "gettempdir", lambda: str(tmp_path))

    def explode(path):
        raise RuntimeError("falha de teste")

    monkeypatch.setattr(gui_app.controller, "load_file", explode)
    _open(gui_app)

    title, message = gui_app.dialogs.errors[0]
    assert title == "Não foi possível processar o arquivo" and "Traceback" not in message
    log = (tmp_path / gui.LOG_NAME).read_text(encoding="utf-8")
    assert "RuntimeError: falha de teste" in log and str(tmp_path / gui.LOG_NAME) in message
    assert gui_app._busy == 0


def test_an_exception_inside_a_tk_event_becomes_a_dialog_and_a_log(gui_app, monkeypatch, tmp_path):
    monkeypatch.setattr(gui.tempfile, "gettempdir", lambda: str(tmp_path))
    gui_app.root.after(0, lambda: 1 / 0)
    gui_app.root.update()
    gui_app.root.update()

    assert gui_app.dialogs.errors and gui_app.dialogs.errors[0][0] == "Erro inesperado"
    assert "ZeroDivisionError" in (tmp_path / gui.LOG_NAME).read_text(encoding="utf-8")


def test_the_event_error_dialog_works_even_if_the_log_cannot_be_written(gui_app, monkeypatch):
    monkeypatch.setattr(gui.tempfile, "gettempdir", lambda: str(Path("Z:/nao/existe/nunca")))
    gui_app.root.after(0, lambda: 1 / 0)
    gui_app.root.update()
    gui_app.root.update()

    assert gui_app.dialogs.errors and "Detalhes gravados" not in gui_app.dialogs.errors[0][1]




def test_a_long_task_shows_progress_and_disables_the_buttons_until_it_ends(gui_app):
    runner = ManualRunner()
    gui_app.runner = runner

    gui_app.open_path(str(TXT))

    assert gui_app._busy == 1 and gui_app.status_var.get().startswith("Lendo ")
    assert gui_app.progress.winfo_manager() == "grid" and str(gui_app.root.cget("cursor")) == "watch"
    assert _disabled(gui_app.choose_button) and _disabled(gui_app.generate_button) and _disabled(gui_app.model_box)
    runner.finish()
    assert gui_app._busy == 0 and gui_app.progress.winfo_manager() == ""
    assert not _disabled(gui_app.choose_button) and str(gui_app.root.cget("cursor")) == ""
    assert gui_app.controller.assembly.documents() == [1]


def test_generation_runs_in_the_background_and_blocks_a_second_click(gui_app, tmp_path):
    _open(gui_app)
    gui_app.controller.options.output_dir = str(tmp_path)
    runner = ManualRunner()
    gui_app.runner = runner

    gui_app.generate()
    gui_app.generate()

    assert len(runner.jobs) == 1 and _disabled(gui_app.generate_button) and gui_app.status_var.get() == "Gerando…"
    runner.finish()
    assert gui_app.status_var.get().startswith("Pronto: ") and not _disabled(gui_app.open_file_button)
    assert Path(gui_app.last_result.files[0].path).is_file()


def test_the_background_runner_delivers_the_result_in_the_window_thread(gui_app):
    runner = BackgroundRunner(gui_app.root)
    got = []
    runner.run(lambda: 42, lambda result, error: got.append((result, error)))
    runner.run(lambda: 1 / 0, lambda result, error: got.append((result, type(error))))
    deadline = time.time() + 5
    while len(got) < 2 and time.time() < deadline:
        gui_app.root.update()
        time.sleep(0.01)

    assert sorted(got, key=str) == sorted([(42, None), (None, ZeroDivisionError)], key=str)




def test_without_a_model_the_card_says_so_and_the_fields_are_disabled(gui_app):
    _open(gui_app)
    assert gui_app.card_title.cget("text") == NO_MODEL_LABEL
    assert all(_disabled(entry) for entry in gui_app.field_widgets.values()) and _disabled(gui_app.today_check)
    assert "Escolha um modelo" in gui_app.fields_hint.cget("text")


def test_the_model_selector_lists_the_library(gui_app, tmp_path):
    gui_app.controller.library.add(_model(tmp_path, "a"), "Meu modelo")
    gui_app.refresh_model_choices()
    assert list(gui_app.model_box["values"]) == [NO_MODEL_LABEL, "Meu modelo", CHOOSE_FILE_LABEL]


def test_a_model_with_the_marker_enables_only_its_fields(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))

    assert gui_app.card_title.cget("text") == "Marcador encontrado" and gui_app.model_var.get() == "modelo_a.docx"
    enabled = gui_app.controller.enabled_fields()
    assert enabled and all(_disabled(e) == (n not in enabled) for n, e in gui_app.field_widgets.items())
    assert _disabled(gui_app.mark_button) or not gui_app.mark_button.winfo_ismapped()
    assert not _disabled(gui_app.open_word_button)


def test_typing_a_field_reaches_the_controller_and_the_date_of_today_disables_the_date(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))
    gui_app.field_vars["docente"].set("Profa. Teste")
    assert gui_app.controller.model.fields["docente"] == "Profa. Teste"
    gui_app.use_today_var.set(True)
    gui_app.on_use_today()
    assert gui_app.controller.model.use_today and _disabled(gui_app.field_widgets["data"])
    gui_app.root.update()
    assert "docente" in gui_app.controller.config.model_entry(gui_app.controller.model.key).get("fields", {})


def test_the_auto_detected_state_offers_to_view_and_to_mark(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "b"))
    assert gui_app.card_title.cget("text") == "Posição detectada"
    assert gui_app.view_removed_button.winfo_manager() == "grid" and gui_app.mark_button.winfo_manager() == "grid"
    assert gui_app.mark_button.cget("text") == "Prefiro marcar eu mesmo…"
    gui_app.view_removed()
    assert gui_app.dialogs.calls[-1][0] == "show_blocks" and len(gui_app.dialogs.calls[-1][1][1]) == 9


def test_the_state_that_needs_a_mark_opens_the_dialog_and_blocks_generation_until_marked(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "c"), mark_dialog=[None, MarkChoice("1/0/0/0", "replace")])

    assert gui_app.card_title.cget("text") == "Falta marcar o lugar" and gui_app.controller.card().text == MESSAGE_NEEDS_USER_MARK
    assert _disabled(gui_app.generate_button) and gui_app.reason_var.get() == MESSAGE_NEEDS_USER_MARK
    gui_app.mark_dialog()
    assert gui_app.card_title.cget("text") == "Posição marcada por você" and not _disabled(gui_app.generate_button)
    assert gui_app.mark_button.cget("text") == "Alterar a marcação…"
    gui_app.clear_mark()
    assert gui_app.card_title.cget("text") == "Falta marcar o lugar" and _disabled(gui_app.generate_button)


def test_an_invalid_mark_is_a_friendly_dialog_and_changes_nothing(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "c"), mark_dialog=[None, MarkChoice("99", "before")])
    gui_app.mark_dialog()
    assert gui_app.dialogs.errors and gui_app.dialogs.errors[0][0] == "Não foi possível marcar este lugar"
    assert gui_app.controller.model.mark is None and _disabled(gui_app.generate_button)


def test_the_state_that_needs_the_explicit_marker_offers_open_retry_and_cancel(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "g"), explicit_marker_dialog=["cancel"])

    assert gui_app.card_title.cget("text") == "Falta o marcador"
    assert gui_app.dialogs.calls[-1] == ("explicit_marker_dialog", (MESSAGE_NEEDS_EXPLICIT_MARKER,))
    assert gui_app.marker_open_button.winfo_manager() == "grid" and gui_app.marker_retry_button.winfo_manager() == "grid"
    assert _disabled(gui_app.generate_button) and gui_app.reason_var.get() == MESSAGE_NEEDS_EXPLICIT_MARKER

    gui_app.dialogs.answers["explicit_marker_dialog"] = ["open"]
    gui_app.explicit_marker_flow()
    assert gui_app.opened == [str(tmp_path / "modelo_g.docx")]

    gui_app.dialogs.answers["explicit_marker_dialog"] = ["retry", "cancel"]
    gui_app.explicit_marker_flow()
    assert [c[0] for c in gui_app.dialogs.calls].count("explicit_marker_dialog") == 4


def test_once_the_model_gets_the_marker_retrying_clears_the_block(gui_app, tmp_path):
    _open(gui_app)
    path = _model(tmp_path, "g")
    _choose_model(gui_app, path, explicit_marker_dialog=["cancel"])
    assert _disabled(gui_app.generate_button)
    _model(tmp_path, "a").replace(path)
    gui_app.reinspect()
    assert gui_app.controller.card().status == "explicit_marker" and not _disabled(gui_app.generate_button)


def test_a_broken_model_is_an_error_card_and_blocks_generation(gui_app, tmp_path):
    _open(gui_app)
    broken = tmp_path / "estragado.docx"
    broken.write_bytes(b"nao e um zip")
    _choose_model(gui_app, broken)
    assert gui_app.card_title.cget("text") == "Não foi possível usar este modelo" and _disabled(gui_app.generate_button)


def test_cancelling_the_model_file_dialog_keeps_the_previous_choice(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))
    gui_app.dialogs.answers["open_file"] = [None]
    gui_app.model_var.set(CHOOSE_FILE_LABEL)
    gui_app.on_model_chosen()
    assert gui_app.model_var.get() == "modelo_a.docx" and gui_app.controller.has_model()


def test_choosing_without_a_model_goes_back_to_the_default(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))
    gui_app.model_var.set(NO_MODEL_LABEL)
    gui_app.on_model_chosen()
    assert not gui_app.controller.has_model() and gui_app.card_title.cget("text") == NO_MODEL_LABEL
    assert all(_disabled(e) for e in gui_app.field_widgets.values())


def test_add_to_the_library_use_it_and_remove_it_without_touching_the_original(gui_app, tmp_path):
    _open(gui_app)
    original = _model(tmp_path, "a")
    _choose_model(gui_app, original, ask_text=["Prova A"], confirm=[False, True])
    assert not _disabled(gui_app.add_library_button) and _disabled(gui_app.remove_library_button)

    gui_app.add_to_library()
    assert [m.name for m in gui_app.controller.library.list()] == ["Prova A"] and gui_app.model_var.get() == "Prova A"
    assert _disabled(gui_app.add_library_button) and not _disabled(gui_app.remove_library_button)

    gui_app.remove_from_library()
    assert gui_app.controller.library.list()
    gui_app.remove_from_library()
    assert gui_app.controller.library.list() == [] and original.is_file()
    assert gui_app.model_var.get() == NO_MODEL_LABEL and not gui_app.controller.has_model()


def test_a_duplicate_library_name_is_a_friendly_dialog(gui_app, tmp_path):
    _open(gui_app)
    gui_app.controller.library.add(_model(tmp_path, "a"), "Prova A")
    _choose_model(gui_app, _model(tmp_path, "b"), ask_text=["Prova A"])
    gui_app.add_to_library()
    assert gui_app.dialogs.errors and "já existe" in gui_app.dialogs.errors[0][1]


def test_open_in_word_uses_the_system_and_a_failure_is_a_dialog(gui_app, tmp_path):
    _open(gui_app)
    path = _model(tmp_path, "a")
    _choose_model(gui_app, path)
    gui_app.open_model_in_word()
    assert gui_app.opened == [str(path)]

    def refuse(target):
        raise OSError("sem programa associado")

    gui_app.opener = refuse
    gui_app.open_model_in_word()
    assert gui_app.dialogs.errors and "Não foi possível abrir o modelo" == gui_app.dialogs.errors[0][0]


def test_the_warnings_panel_collects_and_expands(gui_app, tmp_path):
    _open(gui_app)
    path = tmp_path / "modelo_macro.docx"
    _model(tmp_path, "a").replace(path)
    gui_app.controller.set_model(path)
    gui_app.controller.accept_inspection(gui_controller.run_inspection(path))
    gui_app.controller.generation_warnings.append("Aviso de teste.")
    gui_app.refresh_warnings()
    assert gui_app.warnings_button.cget("text") == "▸ Avisos (1)"
    gui_app.toggle_warnings()
    assert gui_app.warnings_body.winfo_manager() == "grid" and gui_app.warnings_button.cget("text").startswith("▾")
    assert "Aviso de teste." in gui_app.warnings_text.get("1.0", "end-1c")
    gui_app.toggle_warnings()
    assert gui_app.warnings_body.winfo_manager() == ""




def test_the_export_options_are_kept_in_the_config(gui_app):
    gui_app.word_var.set(False)
    gui_app.json_var.set(True)
    gui_app.on_options_changed()
    saved = gui_app.controller.config.data["prefs"]
    assert saved["word"] is False and saved["json"] is True


def test_the_pdf_check_is_disabled_with_the_reason_when_there_is_no_converter(gui_app, monkeypatch):
    monkeypatch.setattr(gui_controller, "find_soffice", lambda **kwargs: None)
    gui_app.refresh_export()
    hint = gui_app.controller.pdf_unavailable_text()
    assert _disabled(gui_app.pdf_check) and gui_app.pdf_hint.cget("text") == hint[:1].upper() + hint[1:]
    monkeypatch.setattr(gui_controller, "find_soffice", lambda **kwargs: Path("soffice"))
    gui_app.refresh_export()
    assert not _disabled(gui_app.pdf_check) and gui_app.pdf_hint.cget("text") == ""


def test_the_model_columns_choice_only_exists_with_a_model_and_the_preamble_option_too(gui_app, tmp_path):
    _open(gui_app)
    assert list(gui_app.columns_box["values"]) == ["1 coluna", "2 colunas"] and not gui_app.preamble_check.winfo_ismapped()
    _choose_model(gui_app, _model(tmp_path, "a"))
    assert list(gui_app.columns_box["values"])[0] == gui_controller.MODEL_COLUMNS_LABEL
    assert gui_app.preamble_check.grid_info()


def test_generating_writes_the_word_and_enables_open_file_and_open_folder(gui_app, tmp_path):
    _open(gui_app)
    gui_app.controller.options.output_dir = str(tmp_path / "saida")
    gui_app.generate()

    target = gui_app.last_result.files[0].path
    assert Path(target).is_file() and not gui_app.dialogs.errors
    assert gui_app.result_var.get().startswith("Gerado em ") and not _disabled(gui_app.open_file_button)
    gui_app.open_result_file()
    gui_app.open_result_folder()
    assert gui_app.opened == [target, str(Path(target).parent)]


def test_generating_with_a_model_and_a_field_writes_the_field(gui_app, tmp_path):
    _open(gui_app)
    gui_app.controller.options.output_dir = str(tmp_path)
    _choose_model(gui_app, _model(tmp_path, "a"))
    gui_app.field_vars["docente"].set("Profa. Janela")
    gui_app.generate()
    import zipfile

    with zipfile.ZipFile(gui_app.last_result.files[0].path) as archive:
        text = " ".join(archive.read(n).decode("utf-8", "ignore") for n in archive.namelist() if n.endswith(".xml"))
    assert "Profa. Janela" in text


def test_a_failure_while_generating_is_a_friendly_dialog_and_the_window_recovers(gui_app, tmp_path):
    _open(gui_app)
    blocker = tmp_path / "arquivo"
    blocker.write_text("x", encoding="utf-8")
    gui_app.controller.options.output_dir = str(blocker / "dentro")

    gui_app.generate()

    assert gui_app.dialogs.errors and gui_app.dialogs.errors[0][0] == "Não foi possível gerar"
    assert gui_app.status_var.get() == "Não foi possível gerar." and gui_app._busy == 0
    assert not _disabled(gui_app.generate_button) and _disabled(gui_app.open_file_button)


def test_generate_while_blocked_explains_in_a_dialog(gui_app):
    gui_app.generate()
    assert gui_app.dialogs.errors and gui_app.dialogs.errors[0][0] == "Ainda não dá para gerar"


def test_choosing_the_output_folder_is_remembered_and_can_go_back_beside_the_file(gui_app, tmp_path):
    _open(gui_app)
    gui_app.dialogs.answers["choose_directory"] = [str(tmp_path / "x")]
    gui_app.choose_folder()
    assert gui_app.controller.options.output_dir == str(tmp_path / "x") and str(tmp_path / "x") in gui_app.folder_var.get()
    gui_app.reset_folder()
    assert gui_app.controller.options.output_dir is None and "(ao lado do arquivo)" in gui_app.folder_var.get()




def test_changing_the_theme_is_remembered(gui_app):
    gui_app.theme_var.set("escuro")
    gui_app.change_theme()
    assert gui_app.mode == "dark" and gui_app.controller.config.pref("theme") == "escuro"
    gui_app.theme_var.set("claro")
    gui_app.change_theme()
    assert gui_app.mode == "light"


def test_the_card_colors_follow_the_mode_and_the_level():
    light = gui_theme.card_colors("light", "warning")
    dark = gui_theme.card_colors("dark", "warning")
    assert light != dark and gui_theme.card_colors("light", "inexistente") == gui_theme.card_colors("light", "none")
    assert gui_theme.card_colors("outro", "ok") == gui_theme.card_colors("light", "ok")


@pytest.mark.parametrize("choice, mode", [("claro", "light"), ("escuro", "dark")])
def test_the_theme_choice_decides_the_mode(choice, mode):
    assert gui_theme.resolve_mode(choice) == mode


def test_the_automatic_theme_follows_windows(monkeypatch):
    monkeypatch.setattr(gui_theme, "windows_prefers_dark", lambda: True)
    assert gui_theme.resolve_mode("automático") == "dark"
    monkeypatch.setattr(gui_theme, "windows_prefers_dark", lambda: False)
    assert gui_theme.resolve_mode("automático") == "light"


@pytest.mark.parametrize("choice, mode", [("claro", "light"), ("escuro", "dark")])
def test_the_cheap_entry_style_follows_the_theme_mode_and_survives_a_theme_change(gui_app, choice, mode):
    if gui_theme.sv_ttk is None:
        pytest.skip("sem sv-ttk não há o que trocar")
    assert gui_theme.apply_theme(gui_app.root, choice) == mode
    style = gui_theme.ttk.Style(gui_app.root)
    if style.theme_use() == "clam":
        pytest.skip("o sv-ttk não carregou nesta execução")
    field, border, focus, disabled = gui_theme._ENTRY_COLORS[mode]
    configured, mapped = style.configure(gui_theme.PLAIN_ENTRY), style.map(gui_theme.PLAIN_ENTRY)
    assert (str(configured["fieldbackground"]), str(configured["bordercolor"])) == (field, border)
    assert [(str(s), str(c)) for s, c in mapped["bordercolor"]] == [("focus", focus)]
    assert [(str(s), str(c)) for s, c in mapped["fieldbackground"]] == [("disabled", disabled), ("readonly", disabled)]
    gui_theme.apply_theme(gui_app.root, "escuro" if mode == "light" else "claro")
    other = gui_theme._ENTRY_COLORS["dark" if mode == "light" else "light"]
    assert str(style.configure(gui_theme.PLAIN_ENTRY)["fieldbackground"]) == other[0]


def test_without_sv_ttk_the_window_falls_back_to_clam_and_still_works(gui_app, monkeypatch):
    monkeypatch.setattr(gui_theme, "sv_ttk", None)
    assert gui_theme.apply_theme(gui_app.root, "claro") == "light"
    assert gui_theme.ttk.Style(gui_app.root).theme_use() == "clam"
    gui_app.refresh_all()


def test_a_theme_that_fails_to_load_does_not_break_the_window(gui_app, monkeypatch):
    class Broken:
        @staticmethod
        def set_theme(*args, **kwargs):
            raise tk.TclError("tema quebrado")

    monkeypatch.setattr(gui_theme, "sv_ttk", Broken)
    assert gui_theme.apply_theme(gui_app.root, "escuro") == "dark"


def test_an_unknown_stored_theme_falls_back_to_the_default(tmp_path):
    from exercise_formatter.gui_config import ConfigStore, ModelLibrary
    from exercise_formatter.gui_controller import Controller

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")
    root.withdraw()
    try:
        controller = Controller(ConfigStore(tmp_path), ModelLibrary(tmp_path / "m"))
        controller.config.set_pref("theme", "roxo")
        application = App(root, controller, ScriptedDialogs(), gui.ImmediateRunner())
        assert application.theme_var.get() == gui_theme.DEFAULT_THEME
    finally:
        root.destroy()


def test_dpi_awareness_never_raises_and_does_nothing_outside_windows(monkeypatch):
    assert gui_theme.enable_dpi_awareness() in (True, False)
    monkeypatch.setattr(gui_theme.sys, "platform", "linux")
    assert gui_theme.enable_dpi_awareness() is False




def test_the_scripted_dialogs_refuse_an_unplanned_dialog_instead_of_hanging():
    dialogs = ScriptedDialogs()
    with pytest.raises(AssertionError, match="sem resposta combinada"):
        dialogs.confirm("t", "m")
    dialogs = ScriptedDialogs({"confirm": [True]})
    assert dialogs.confirm("t", "m") is True
    with pytest.raises(AssertionError, match="acabaram"):
        dialogs.confirm("t", "m")


def test_the_blocks_tree_marks_the_suggested_ones(gui_app, tmp_path):
    from exercise_formatter.gui_dialogs import _blocks_tree

    gui_app.controller.set_model(_model(tmp_path, "c"))
    gui_app.controller.accept_inspection(gui_controller.run_inspection(_model(tmp_path, "c")))
    blocks = gui_app.controller.list_blocks()
    tree = _blocks_tree(gui_app.root, blocks, with_suggestion=True)
    assert len(tree.get_children()) == len(blocks)
    suggested = [i for i in tree.get_children() if tree.set(i, "sugerido") == "★"]
    assert suggested == [b.path for b in blocks if b.suggested] and suggested
    assert "sugerido" not in _blocks_tree(gui_app.root, blocks, with_suggestion=False)["columns"]




def test_refreshing_in_the_middle_of_a_task_keeps_generation_blocked(gui_app):
    _open(gui_app)
    assert not _disabled(gui_app.generate_button)
    gui_app.runner = ManualRunner()
    gui_app.open_path(str(TXT))

    gui_app.refresh_export()

    assert _disabled(gui_app.generate_button)


def test_a_second_task_while_busy_is_ignored_and_the_window_frees_when_the_first_ends(gui_app):
    runner = ManualRunner()
    gui_app.runner = runner
    gui_app.open_path(str(TXT))
    gui_app.open_path(str(MIXED))
    assert gui_app._busy == 1 and len(runner.jobs) == 1

    assert gui_app.progress.winfo_manager() == "grid" and _disabled(gui_app.choose_button)
    runner.finish()
    assert gui_app._busy == 0 and gui_app.progress.winfo_manager() == ""


def test_a_user_error_keeps_its_own_title_and_message(gui_app, monkeypatch):
    def refuse(path):
        raise gui_controller.UserError("Título próprio", "Mensagem própria.")

    monkeypatch.setattr(gui_app.controller, "load_file", refuse)
    _open(gui_app)
    assert gui_app.dialogs.errors == [("Título próprio", "Mensagem própria.")]


def test_a_pdf_choice_without_a_converter_is_unchecked(gui_app, monkeypatch):
    monkeypatch.setattr(gui_controller, "find_soffice", lambda **kwargs: None)
    gui_app.controller.options.pdf = True
    gui_app.refresh_export()
    assert gui_app.controller.options.pdf is False and gui_app.pdf_var.get() is False


def test_the_preamble_option_is_hidden_without_a_model(gui_app, tmp_path):
    assert gui_app.preamble_check.grid_info() == {}
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))
    assert gui_app.preamble_check.grid_info() != {}
    gui_app.model_var.set(NO_MODEL_LABEL)
    gui_app.on_model_chosen()
    assert gui_app.preamble_check.grid_info() == {}


class _Click:
    x = y = 0


def test_a_click_on_the_preamble_column_of_the_files_table_toggles_it(gui_app, monkeypatch):
    _open(gui_app)
    before = gui_app.files_tree.set("1", "intro")
    monkeypatch.setattr(gui_app.files_tree, "identify_row", lambda y: "1")
    monkeypatch.setattr(gui_app.files_tree, "identify_column", lambda x: "#3")
    gui_app._on_files_click(_Click())
    assert gui_app.files_tree.set("1", "intro") == before
    monkeypatch.setattr(gui_app.files_tree, "identify_column", lambda x: "#4")
    gui_app._on_files_click(_Click())
    assert gui_app.files_tree.set("1", "intro") != before


def test_a_click_on_the_include_column_of_the_table_toggles_the_exercise(gui_app, monkeypatch):
    _open(gui_app)
    monkeypatch.setattr(gui_app.table, "identify_row", lambda y: "1:0")
    monkeypatch.setattr(gui_app.table, "identify_column", lambda x: "#2")
    assert gui_app._on_table_click(_Click()) is None and gui_app.controller.assembly.is_included((1, 0))
    monkeypatch.setattr(gui_app.table, "identify_column", lambda x: "#1")
    assert gui_app._on_table_click(_Click()) == "break"
    assert not gui_app.controller.assembly.is_included((1, 0)) and gui_app.table.set("1:0", "incluir") == "☐"


def test_the_status_line_says_what_the_model_inspection_found(gui_app, tmp_path):
    _open(gui_app)
    _choose_model(gui_app, _model(tmp_path, "a"))
    assert gui_app.status_var.get() == "Marcador encontrado."




def _open_mixed(app):
    _open(app, MIXED)
    if app.controller.assembly.preamble_included(1):
        app.controller.assembly.toggle_preamble(1)
    app.controller.options.output_dir = str(Path(app.controller.config.directory) / "saida")


def test_selecting_an_exercise_lists_its_parts_and_selects_the_first(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()

    tree = gui_app.parts_tree
    assert [tree.set(i, "parte") for i in tree.get_children()] == ["Enunciado", "A)", "B)"]
    assert [tree.set(i, "formatacao") for i in tree.get_children()] == ["N", "—", "I"]
    assert tree.selection() == ("0",)
    assert not gui_app.part_checks["is_bold"].instate(["disabled"]) and gui_app.part_checks["is_italic"].instate(["disabled"])
    assert gui_app.part_vars["is_bold"].get() is True


def test_each_part_shows_only_the_controls_it_has(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.parts_tree.selection_set("2")
    gui_app.root.update()
    enabled = [name for name, check in gui_app.part_checks.items() if not check.instate(["disabled"])]
    assert enabled == ["is_italic"]
    gui_app.parts_tree.selection_set("1")
    gui_app.root.update()
    assert all(check.instate(["disabled"]) for check in gui_app.part_checks.values())


def test_clicking_a_part_control_changes_only_that_part_and_redraws_the_list(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.part_vars["is_bold"].set(False)
    gui_app.toggle_part_formatting("is_bold")

    assert gui_app.controller.parts((1, 0))[0].kept == frozenset()
    assert [gui_app.parts_tree.set(i, "formatacao") for i in gui_app.parts_tree.get_children()] == ["—", "—", "I"]
    assert gui_app.parts_tree.selection() == ("0",)
    assert gui_app.format_vars["is_bold"].get() is True


def test_the_batch_buttons_apply_the_state_of_the_controls(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:1")
    gui_app.root.update()
    gui_app.parts_tree.selection_set("2")
    gui_app.root.update()
    gui_app.part_vars["is_strikethrough"].set(False)
    gui_app.apply_to_alternatives()
    assert gui_app.controller.parts((1, 1))[2].kept == frozenset()
    assert "Formatação aplicada às alternativas" in gui_app.status_var.get()

    gui_app.part_vars["is_strikethrough"].set(True)
    gui_app.table.selection_set(["1:0", "1:1"])
    gui_app.root.update()
    assert str(gui_app.apply_selected_button.cget("state")) in ("normal", "") or not gui_app.apply_selected_button.instate(["disabled"])
    gui_app.parts_tree.selection_set("2")
    gui_app.root.update()
    gui_app.apply_to_selected()
    assert "2 exercício(s) selecionado(s)" in gui_app.status_var.get()


def test_the_batch_buttons_are_disabled_without_a_part_and_the_alternatives_one_without_alternatives(gui_app):
    assert gui_app.apply_selected_button.instate(["disabled"]) and gui_app.apply_alternatives_button.instate(["disabled"])
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    assert not gui_app.apply_selected_button.instate(["disabled"]) and not gui_app.apply_alternatives_button.instate(["disabled"])
    gui_app.table.selection_set(())
    gui_app.root.update()
    assert gui_app.parts_tree.get_children() == () and gui_app.apply_selected_button.instate(["disabled"])


def test_the_exercise_batch_row_still_cascades_to_the_parts_and_redraws_them(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.format_vars["is_bold"].set(False)
    gui_app.toggle_formatting("is_bold")
    assert [gui_app.parts_tree.set(i, "formatacao") for i in gui_app.parts_tree.get_children()][0] == "—"


def test_the_word_of_the_window_carries_the_part_choices(gui_app):
    docx_module = pytest.importorskip("docx")
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.part_vars["is_bold"].set(False)
    gui_app.toggle_part_formatting("is_bold")
    gui_app.generate()

    document = docx_module.Document(gui_app.last_result.files[0].path)
    flags = [r._r.rPr.find(docx_module.oxml.ns.qn("w:b")).get(docx_module.oxml.ns.qn("w:val")) for r in document.paragraphs[0].runs[1:]
             if r._r.rPr is not None and r._r.rPr.find(docx_module.oxml.ns.qn("w:b")) is not None]
    assert flags == ["0"] and not gui_app.dialogs.errors


def test_a_selected_row_keeps_a_confidence_indicator_that_does_not_depend_on_its_color(gui_app):
    _open(gui_app)
    first = gui_app.table.get_children()[0]
    expected = gui_app.controller.rows()[0].confidence_icon
    gui_app.table.selection_set(first)
    gui_app.root.update()
    assert expected and gui_app.table.set(first, "icone") == expected
    assert gui_app.table.set(first, "confianca") == gui_app.controller.rows()[0].confidence_label


def test_the_controls_have_a_tooltip_with_the_help_text(gui_app):
    from exercise_formatter.gui_model import FIGURES_HELP, MATH_HELP

    assert gui_app.math_box.tooltip.text == MATH_HELP and gui_app.figures_check.tooltip.text == FIGURES_HELP
    for widget in (gui_app.columns_box, gui_app.pdf_check, gui_app.word_check, gui_app.json_check, gui_app.preamble_check,
                   gui_app.model_box, gui_app.add_library_button, gui_app.generate_button, gui_app.today_check,
                   gui_app.apply_alternatives_button, gui_app.apply_selected_button, *gui_app.format_checks.values(),
                   *gui_app.part_checks.values()):
        assert widget.tooltip.text
    assert MATH_HELP in gui_app.math_help.cget("text")


def test_the_documented_help_covers_every_formatting_control():
    assert set(FORMATTING_SHORT) == set(gui_model_fields())


def gui_model_fields():
    from exercise_formatter.gui_model import FORMATTING_FIELDS

    return FORMATTING_FIELDS


def _shared_formatting_exam(tmp_path):

    docx_module = pytest.importorskip("docx")
    document = docx_module.Document()
    for number in (1, 2):
        paragraph = document.add_paragraph()
        paragraph.add_run(f"{number}. ")
        paragraph.add_run("Enunciado em negrito?").bold = True
        alternative = document.add_paragraph()
        alternative.add_run("a) ")
        alternative.add_run("alternativa em negrito").bold = True
        document.add_paragraph("b) comum")
    path = tmp_path / "negritos.docx"
    document.save(str(path))
    return path


def test_the_selected_exercises_batch_follows_the_kind_of_part_that_is_selected(gui_app, tmp_path):
    _open(gui_app, _shared_formatting_exam(tmp_path))
    gui_app.table.selection_set(["1:0", "1:1"])
    gui_app.table.focus("1:0")
    gui_app.root.update()
    gui_app.parts_tree.selection_set("0")
    gui_app.root.update()
    gui_app.part_vars["is_bold"].set(False)
    gui_app.apply_to_selected()

    for ref in ((1, 0), (1, 1)):
        parts = gui_app.controller.parts(ref)
        assert parts[0].kept == frozenset() and parts[1].kept == frozenset({"is_bold"})

    gui_app.parts_tree.selection_set("1")
    gui_app.root.update()
    gui_app.part_vars["is_bold"].set(False)
    gui_app.apply_to_selected()
    for ref in ((1, 0), (1, 1)):
        assert gui_app.controller.parts(ref)[1].kept == frozenset()


def test_the_batch_only_carries_the_controls_the_selected_part_has(gui_app):
    _open_mixed(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    gui_app.parts_tree.selection_set("0")
    gui_app.root.update()
    gui_app.apply_to_alternatives()
    assert gui_app.controller.parts((1, 0))[2].kept == frozenset({"is_italic"})




def test_the_skill_field_is_enabled_only_with_a_model_that_has_the_header_slot(gui_app, tmp_path):
    sys.path.insert(0, str(Path(__file__).parent))
    from test_model_header import _model as header_model

    _open(gui_app)
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    assert gui_app.skill_entry.instate(["disabled"])

    _choose_model(gui_app, header_model(tmp_path))
    assert not gui_app.skill_entry.instate(["disabled"])
    gui_app.skill_var.set("EF06MA02")
    assert gui_app.controller.skill((1, 0)) == "EF06MA02"

    gui_app.table.selection_set("1:1")
    gui_app.root.update()
    assert gui_app.skill_var.get() == "" and gui_app.controller.skill((1, 0)) == "EF06MA02"
    gui_app.table.selection_set("1:0")
    gui_app.root.update()
    assert gui_app.skill_var.get() == "EF06MA02"
    gui_app.table.selection_set(())
    gui_app.root.update()
    assert gui_app.skill_entry.instate(["disabled"]) and gui_app.skill_var.get() == ""
    assert gui_app.skill_entry.tooltip.text
