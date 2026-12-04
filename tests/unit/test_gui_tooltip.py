"""A ajuda ao passar o mouse (``gui_tooltip``): aparece, some e nunca derruba a janela."""

import pytest

tk = pytest.importorskip("tkinter")

from exercise_formatter import gui_tooltip  # noqa: E402


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para criar uma janela Tk")
    window.withdraw()
    yield window
    window.destroy()


def _button(root):
    from tkinter import ttk

    button = ttk.Button(root, text="x")
    button.pack()
    root.update()
    return button


def test_the_tooltip_shows_the_text_and_hides(root):
    tip = gui_tooltip.attach(_button(root), "uma ajuda")
    assert tip.text == "uma ajuda" and not tip.visible
    tip.show()
    assert tip.visible
    labels = [w for w in tip._window.winfo_children() if isinstance(w, tk.Label)]
    assert labels and labels[0].cget("text") == "uma ajuda"
    tip.hide()
    assert not tip.visible


def test_the_tooltip_is_scheduled_on_enter_and_cancelled_on_leave(root):
    button = _button(root)
    tip = gui_tooltip.Tooltip(button, "ajuda", delay=10)
    button.event_generate("<Enter>")
    assert tip._after is not None
    button.event_generate("<Leave>")
    assert tip._after is None and not tip.visible


def test_the_tooltip_appears_after_the_delay_and_goes_away_on_click(root):
    button = _button(root)
    tip = gui_tooltip.Tooltip(button, "ajuda", delay=10)
    button.event_generate("<Enter>")
    root.after(60, root.quit)
    root.mainloop()
    assert tip.visible
    button.event_generate("<ButtonPress-1>")
    assert not tip.visible


def test_an_empty_text_never_shows_and_showing_twice_keeps_one_window(root):
    button = _button(root)
    empty = gui_tooltip.Tooltip(button, "")
    empty.show()
    assert not empty.visible
    tip = gui_tooltip.Tooltip(button, "x")
    tip.show()
    first = tip._window
    tip.show()
    assert tip._window is first
    tip.hide()


def test_a_destroyed_widget_does_not_break_the_tooltip(root):
    button = _button(root)
    tip = gui_tooltip.attach(button, "ajuda")
    tip.show()
    button.destroy()
    assert not tip.visible
    tip.hide()
    tip._schedule()


def test_the_tooltip_works_on_a_disabled_widget(root):
    button = _button(root)
    button.state(["disabled"])
    tip = gui_tooltip.attach(button, "por que está desabilitado")
    tip.show()
    assert tip.visible
    tip.hide()
