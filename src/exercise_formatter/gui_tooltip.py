from __future__ import annotations

import tkinter as tk

DELAY = 600
WRAP = 340


class Tooltip:
    """A dica que aparece ao deixar o mouse sobre um controle da janela."""
    def __init__(self, widget: tk.Misc, text: str, delay: int = DELAY) -> None:
        self.widget = widget
        self.text = text
        self.delay = delay
        self._window: tk.Toplevel | None = None
        self._after: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<FocusOut>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    @property
    def visible(self) -> bool:
        return self._window is not None

    def _schedule(self, _event=None) -> None:
        self._cancel()
        if self.text:
            try:
                self._after = self.widget.after(self.delay, self.show)
            except tk.TclError:
                self._after = None

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def show(self) -> None:
        self._after = None
        if self._window is not None or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
            window = tk.Toplevel(self.widget)
            window.wm_overrideredirect(True)
            window.wm_geometry(f"+{x}+{y}")
            tk.Label(
                window, text=self.text, justify="left", wraplength=WRAP, background="#ffffe1", foreground="#202020",
                relief="solid", borderwidth=1, padx=6, pady=4,
            ).pack()
        except tk.TclError:
            self._window = None
            return
        self._window = window

    def hide(self, _event=None) -> None:
        self._cancel()
        window, self._window = self._window, None
        if window is not None:
            try:
                window.destroy()
            except tk.TclError:
                pass


def attach(widget: tk.Misc, text: str) -> Tooltip:
    tip = Tooltip(widget, text)
    widget.tooltip = tip  # type: ignore[attr-defined]
    return tip
