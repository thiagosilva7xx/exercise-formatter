"""O sv-ttk às vezes falha ao ler o ``sv.tcl`` (um ``TclError`` "couldn't read file ... No error", visto no Windows em ~7% de
janelas criadas em sequência) e a janela caía no tema ``clam``. Agora o carregamento tem uma segunda tentativa, depois de
uma pausa curta; só se ela também falhar o tema simples fica, e o aviso discreto diz qual tema ficou."""

import pytest

tk = pytest.importorskip("tkinter")

from exercise_formatter import gui_theme  # noqa: E402


class FakeSv:
    """Um ``sv_ttk`` que falha as primeiras ``failures`` vezes."""

    def __init__(self, failures):
        self.failures = failures
        self.calls = 0
        self.applied = []

    def set_theme(self, mode, root):
        self.calls += 1
        if self.calls <= self.failures:
            raise tk.TclError('couldn\'t read file "sv.tcl": No error')
        self.applied.append(mode)
        gui_theme.ttk.Style(root).theme_use("alt")


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")
    window.withdraw()
    yield window
    window.destroy()


@pytest.fixture
def pauses(monkeypatch):
    seen = []
    monkeypatch.setattr(gui_theme.time, "sleep", seen.append)
    return seen


def test_a_failure_on_the_first_try_is_retried_once_after_a_short_pause(root, monkeypatch, pauses):
    fake = FakeSv(failures=1)
    monkeypatch.setattr(gui_theme, "sv_ttk", fake)

    assert gui_theme.apply_theme(root, "claro") == "light"

    assert fake.calls == 2 and fake.applied == ["light"]
    assert pauses == [gui_theme.RETRY_PAUSE_SECONDS] and 0 < gui_theme.RETRY_PAUSE_SECONDS <= 0.2
    assert gui_theme.ttk.Style(root).theme_use() == "alt"
    assert gui_theme.theme_note() == ""


def test_two_failures_fall_back_to_clam_and_say_so(root, monkeypatch, pauses):
    fake = FakeSv(failures=2)
    monkeypatch.setattr(gui_theme, "sv_ttk", fake)

    assert gui_theme.apply_theme(root, "escuro") == "dark"

    assert fake.calls == 2 and fake.applied == []
    assert gui_theme.ttk.Style(root).theme_use() == "clam"
    assert "clam" in gui_theme.theme_note() and "Sun Valley" in gui_theme.theme_note()


def test_a_theme_that_loads_at_once_never_pauses(root, monkeypatch, pauses):
    fake = FakeSv(failures=0)
    monkeypatch.setattr(gui_theme, "sv_ttk", fake)
    gui_theme.apply_theme(root, "claro")
    assert fake.calls == 1 and pauses == [] and gui_theme.theme_note() == ""


def test_an_error_that_is_not_a_tcl_error_is_not_retried(root, monkeypatch, pauses):
    class Broken:
        calls = 0

        def set_theme(self, mode, root):
            Broken.calls += 1
            raise RuntimeError("outra coisa")

    monkeypatch.setattr(gui_theme, "sv_ttk", Broken())
    gui_theme.apply_theme(root, "claro")
    assert Broken.calls == 1 and pauses == [] and gui_theme.ttk.Style(root).theme_use() == "clam"


def test_the_window_shows_the_discreet_note_in_the_warnings_panel(monkeypatch, tmp_path, pauses):
    from exercise_formatter.gui import App, ImmediateRunner
    from exercise_formatter.gui_config import ConfigStore, ModelLibrary
    from exercise_formatter.gui_controller import Controller
    from exercise_formatter.gui_dialogs import ScriptedDialogs

    monkeypatch.setattr(gui_theme, "sv_ttk", FakeSv(failures=2))
    window = tk.Tk()
    window.withdraw()
    try:
        app = App(window, Controller(ConfigStore(tmp_path / "c"), ModelLibrary(tmp_path / "c" / "m")), ScriptedDialogs(), ImmediateRunner(), theme="claro")
        assert any("clam" in warning for warning in app.warnings_list())
    finally:
        window.destroy()
