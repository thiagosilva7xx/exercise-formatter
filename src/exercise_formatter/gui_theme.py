from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

try:
    import sv_ttk
except ImportError:  # pragma: no cover - exercitado sem o extra
    sv_ttk = None

THEME_CHOICES = ("automático", "claro", "escuro")
DEFAULT_THEME = THEME_CHOICES[0]
RETRY_PAUSE_SECONDS = 0.15
UI_FONT = "Segoe UI"
UI_SIZE = 10
PLAIN_ENTRY = "Plain.TEntry"
_ENTRY_COLORS = {
    "light": ("#fdfdfd", "#bdbdbd", "#0067c0", "#efefef"),
    "dark": ("#2b2b2b", "#5c5c5c", "#57c8ff", "#242424"),
}


def enable_dpi_awareness() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()
        return True
    except Exception:
        return False


def windows_prefers_dark() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        ) as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except (OSError, ImportError):
        return False


def resolve_mode(choice: str) -> str:
    if choice == "claro":
        return "light"
    if choice == "escuro":
        return "dark"
    return "dark" if windows_prefers_dark() else "light"


_note = ""


def theme_note() -> str:
    return _note


def _set_sv_theme(mode: str, root: tk.Misc) -> None:
    try:
        sv_ttk.set_theme(mode, root)
    except tk.TclError:
        time.sleep(RETRY_PAUSE_SECONDS)
        sv_ttk.set_theme(mode, root)


def apply_theme(root: tk.Misc, choice: str = DEFAULT_THEME) -> str:
    global _note
    mode = resolve_mode(choice)
    style = ttk.Style(root)
    _note = ""
    if sv_ttk is not None:
        try:
            _set_sv_theme(mode, root)
        except Exception:
            style.theme_use("clam")
            _note = "O tema Sun Valley não carregou nesta abertura; a janela usa o tema simples (clam)."
    else:
        style.theme_use("clam")
    _plain_entry_style(style, mode)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        try:
            tkfont.nametofont(name).configure(family=UI_FONT, size=UI_SIZE)
        except tk.TclError:
            pass
    style.configure("Treeview", rowheight=int(UI_SIZE * 2.6))
    style.configure("Title.TLabel", font=(UI_FONT, UI_SIZE + 4, "bold"))
    style.configure("CardTitle.TLabel", font=(UI_FONT, UI_SIZE + 1, "bold"))
    style.configure("Muted.TLabel", foreground="#8a8a8a" if mode == "dark" else "#6b6b6b")
    return mode


def _plain_entry_style(style: ttk.Style, mode: str) -> None:
    if sv_ttk is None or style.theme_use() == "clam":
        return
    field, border, focus, disabled = _ENTRY_COLORS.get(mode, _ENTRY_COLORS["light"])
    try:
        try:
            style.element_create("Plain.field", "from", "clam", "field")
        except tk.TclError:
            pass
        style.layout(PLAIN_ENTRY, [("Plain.field", {"sticky": "nswe", "border": "1", "children": [
            ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
        style.configure(PLAIN_ENTRY, fieldbackground=field, bordercolor=border, lightcolor=border, darkcolor=border, padding=(6, 4))
        style.map(
            PLAIN_ENTRY,
            fieldbackground=[("disabled", disabled), ("readonly", disabled)],
            bordercolor=[("focus", focus)], lightcolor=[("focus", focus)], darkcolor=[("focus", focus)],
        )
    except tk.TclError:
        pass


CARD_COLORS = {
    "light": {"ok": "#e6f4ea", "info": "#e8f0fe", "warning": "#fff4d6", "error": "#fde8e8", "busy": "#eeeeee", "none": "#f3f3f3", "text": "#202020"},
    "dark": {"ok": "#1f3a2a", "info": "#1f2d4a", "warning": "#4a3b12", "error": "#4a1f1f", "busy": "#333333", "none": "#2b2b2b", "text": "#f0f0f0"},
}


def card_colors(mode: str, level: str) -> tuple[str, str]:
    palette = CARD_COLORS.get(mode, CARD_COLORS["light"])
    return palette.get(level, palette["none"]), palette["text"]
