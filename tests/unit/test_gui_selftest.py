"""``--gui-selftest``: percorre o fluxo inteiro da janela, sem mostrá-la e sem diálogo modal."""

import subprocess
import sys

import pytest

tk = pytest.importorskip("tkinter")
pytest.importorskip("docx")

import exercise_formatter.gui as gui  # noqa: E402
import exercise_formatter.gui_selftest as selftest  # noqa: E402


def _needs_display():
    try:
        tk.Tk().destroy()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")


def test_the_gui_selftest_passes_and_reports_one_ascii_line(capsys):
    _needs_display()

    assert selftest.run_gui_selftest() == 0

    out = capsys.readouterr().out
    assert out.startswith("gui-selftest OK: 12 etapas") and out.endswith("0 erros\n") and out.isascii()
    for step in ("sem modelo", "falta marcar o lugar", "falta o marcador", "biblioteca", "formatacao por parte", "configuracao lembrada"):
        assert step in out


def test_main_dispatches_the_flag_and_returns_its_code(capsys):
    _needs_display()

    assert gui.main(["--gui-selftest"]) == 0
    assert "gui-selftest OK" in capsys.readouterr().out


def test_a_failed_step_exits_with_1_and_says_which(capsys, monkeypatch):
    _needs_display()
    original = selftest.Controller.can_generate

    def never(self):
        return False, "bloqueado de propósito"

    monkeypatch.setattr(selftest.Controller, "can_generate", never)

    assert selftest.run_gui_selftest() == 1
    out = capsys.readouterr().out
    assert out.startswith("gui-selftest FALHOU: ") and out.isascii()
    assert selftest.Controller.can_generate is not original


def test_an_unexpected_error_exits_with_1_and_a_traceback(capsys, monkeypatch):
    _needs_display()

    def explode(*args, **kwargs):
        raise RuntimeError("falha de teste")

    monkeypatch.setattr(selftest, "_build_models", explode)

    assert selftest.run_gui_selftest() == 1
    out = capsys.readouterr().out
    assert "FALHOU (erro inesperado)" in out and "RuntimeError: falha de teste" in out


def test_the_selftest_leaves_nothing_in_the_user_folders(tmp_path, monkeypatch):

    _needs_display()
    appdata = tmp_path / "appdata"
    monkeypatch.setenv("APPDATA", str(appdata))

    assert selftest.run_gui_selftest() == 0
    assert not appdata.exists()


def test_the_selftest_models_cover_the_four_states():

    import tempfile
    from pathlib import Path

    from exercise_formatter.gui_controller import run_inspection

    with tempfile.TemporaryDirectory() as folder:
        models = selftest._build_models(Path(folder))
        statuses = {name: run_inspection(path).inspection.plan.status for name, path in models.items()}

    assert statuses == {
        "marcador": "explicit_marker",
        "detectado": "auto_detected",
        "tabela": "needs_user_mark",
        "caixa": "needs_explicit_marker",
    }


def test_the_gui_selftest_as_a_real_process():
    _needs_display()

    done = subprocess.run(
        [sys.executable, "-m", "exercise_formatter.gui", "--gui-selftest"],
        capture_output=True, text=True, timeout=120,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.startswith("gui-selftest OK")
    assert done.stderr == ""
