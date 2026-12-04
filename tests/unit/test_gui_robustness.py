"""A janela com tarefas em segundo plano: nunca duas ao mesmo tempo, fechar no meio não levanta nada, um resultado
atrasado de outro modelo é ignorado, e o estado compartilhado (configuração, habilidades) não se corrompe."""

import json
import threading
import time
from datetime import date
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
docx = pytest.importorskip("docx")

from exercise_formatter import gui  # noqa: E402
from exercise_formatter.gui import App, BackgroundRunner, DeferredRunner  # noqa: E402
from exercise_formatter.gui_config import ConfigStore, ModelLibrary  # noqa: E402
from exercise_formatter.gui_controller import Controller  # noqa: E402
from exercise_formatter.gui_dialogs import ScriptedDialogs  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
TXT = FIXTURES / "txt" / "prova_completa_dot.txt"
OTHER = FIXTURES / "txt" / "prova_discursiva.txt"
import sys  # noqa: E402

sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402


def _controller(tmp_path) -> Controller:
    return Controller(ConfigStore(tmp_path / "cfg"), ModelLibrary(tmp_path / "cfg" / "modelos"), today=date(2026, 3, 9))


@pytest.fixture
def deferred(tmp_path):

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")
    root.withdraw()
    runner = DeferredRunner()
    app = App(root, _controller(tmp_path), ScriptedDialogs({"open_file": [str(TXT), str(OTHER)]}), runner, theme="claro")
    app.test_runner = runner
    yield app
    root.destroy()




def test_choosing_a_file_twice_in_a_row_reads_only_one(deferred):
    deferred.choose_file()
    deferred.choose_file()
    assert len(deferred.test_runner.queue) == 1 and len(deferred.dialogs.calls) == 1
    deferred.test_runner.flush()
    assert len(deferred.controller.rows()) > 0 and deferred._busy == 0


def test_open_path_the_recents_and_reinspect_are_ignored_while_busy(deferred):
    deferred.open_path(str(TXT))
    deferred.test_runner.flush()
    deferred.controller.config.add_recent(str(OTHER))
    deferred.refresh_files()
    deferred.recents_list.selection_set(0)

    deferred.open_path(str(OTHER))
    deferred.open_path(str(TXT))
    deferred.open_selected_recent()
    deferred.reinspect()
    assert len(deferred.test_runner.queue) == 1
    deferred.test_runner.flush()
    assert deferred._busy == 0 and len(deferred.controller.assembly.documents()) == 2


def test_the_handlers_that_change_the_shared_state_ignore_events_while_busy(deferred):
    deferred.open_path(str(TXT))
    deferred.test_runner.flush()
    deferred.open_path(str(OTHER))
    assert deferred._busy == 1
    before = (deferred.controller.included_count(), list(deferred.controller.assembly.documents()))

    deferred.select_none()
    deferred.select_all()
    deferred.select_statements()
    deferred.files_tree.selection_set(deferred.files_tree.get_children()[0])
    deferred.remove_selected_file()
    deferred.on_options_changed()
    deferred.on_columns_chosen()
    deferred.on_math_chosen()
    deferred.choose_folder()
    deferred.reset_folder()
    deferred.generate()

    assert (deferred.controller.included_count(), list(deferred.controller.assembly.documents())) == before
    assert len(deferred.test_runner.queue) == 1
    deferred.test_runner.flush()
    assert deferred._busy == 0


def test_the_buttons_and_boxes_that_read_the_state_are_disabled_while_busy(deferred):
    deferred.open_path(str(TXT))
    assert str(deferred.choose_button.cget("state")) == "disabled"
    assert str(deferred.remove_button.cget("state")) == "disabled"
    assert str(deferred.generate_button.cget("state")) == "disabled"
    assert str(deferred.model_box.cget("state")) == "disabled"
    deferred.test_runner.flush()
    assert str(deferred.choose_button.cget("state")) == "normal"




def test_the_result_of_an_inspection_of_another_model_is_ignored(deferred, tmp_path):
    first, second = mb.build_model_b(tmp_path / "a.docx"), mb.build_model_b(tmp_path / "b.docx")
    accepted = []
    original = deferred.controller.accept_inspection
    deferred.controller.accept_inspection = lambda outcome: (accepted.append(outcome), original(outcome))

    deferred.use_model(str(first), None)
    deferred.controller.set_model(second)
    deferred.test_runner.flush()

    assert accepted == [] and deferred._busy == 0
    deferred.reinspect()
    deferred.test_runner.flush()
    assert len(accepted) == 1




def test_closing_with_a_task_running_raises_nothing_and_never_calls_the_widgets_back(tmp_path):
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda *info: errors.append(info)
    controller = _controller(tmp_path)
    started, release = threading.Event(), threading.Event()

    def slow(path):
        started.set()
        release.wait(5)
        raise RuntimeError("falha depois de fechar")

    controller.load_file = slow
    app = App(root, controller, ScriptedDialogs(), BackgroundRunner(root), theme="claro")
    app.open_path(str(TXT))
    assert started.wait(5)

    app.on_close()
    release.set()
    time.sleep(0.3)

    assert errors == [] and app.runner.closed
    assert not any(t.name != "MainThread" and t.is_alive() and not t.daemon for t in threading.enumerate())


def test_the_runner_runs_the_work_off_the_main_thread_and_delivers_on_it(tmp_path):
    root = tk.Tk()
    root.withdraw()
    runner = BackgroundRunner(root)
    seen = {}
    runner.run(lambda: threading.current_thread() is not threading.main_thread(),
               lambda result, error: seen.update(work_off_main=result, done_on_main=threading.current_thread() is threading.main_thread(), error=error))
    deadline = time.time() + 5
    while not seen and time.time() < deadline:
        root.update()
        time.sleep(0.01)
    root.destroy()
    assert seen == {"work_off_main": True, "done_on_main": True, "error": None}


def test_an_exception_in_the_background_becomes_a_friendly_dialog(tmp_path):
    root = tk.Tk()
    root.withdraw()
    controller = _controller(tmp_path)
    controller.load_file = lambda path: (_ for _ in ()).throw(RuntimeError("explodiu no fundo"))
    dialogs = ScriptedDialogs()
    app = App(root, controller, dialogs, BackgroundRunner(root), theme="claro")
    app.open_path(str(TXT))
    deadline = time.time() + 5
    while not dialogs.errors and time.time() < deadline:
        root.update()
        time.sleep(0.01)
    root.destroy()
    assert dialogs.errors and "Traceback" not in str(dialogs.errors[0])




def test_four_threads_saving_fifty_times_never_fail_or_corrupt_the_file(tmp_path):
    store = ConfigStore(tmp_path / "cfg")
    results, errors = [], []

    def worker(number):
        try:
            for step in range(50):
                store.set_pref("contador", f"{number}-{step}")
                results.append(store.save())
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == [] and results.count(True) == 200
    assert json.loads((tmp_path / "cfg" / "config.json").read_text(encoding="utf-8"))["prefs"]["contador"]
    assert [p.name for p in (tmp_path / "cfg").iterdir()] == ["config.json"]




def test_removing_or_reloading_a_file_forgets_the_skills_of_that_number(tmp_path):
    controller = _controller(tmp_path)
    number = controller.load_file(TXT).number
    other = controller.load_file(OTHER).number
    controller.set_skill((number, 0), "EF06MA01")
    controller.set_skill((other, 0), "EF06MA02")

    controller.load_file(TXT)
    assert controller.skill((number, 0)) == "" and controller.skill((other, 0)) == "EF06MA02"

    controller.set_skill((number, 1), "EF06MA03")
    controller.remove_file(number)
    assert controller.skills == {(other, 0): "EF06MA02"}
