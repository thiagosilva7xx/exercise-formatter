from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox, simpledialog, ttk

from exercise_formatter.pipeline.model import BlockInfo

KIND_LABELS = {
    "paragraph": "parágrafo", "table": "tabela", "cell": "célula",
    "content_control": "controle de conteúdo", "other": "outro",
}


@dataclass(frozen=True)
class MarkChoice:
    """A escolha do professor no diálogo "Marcar onde inserir"."""

    path: str
    mode: str
    through: str | None = None


class Dialogs:
    """Os diálogos reais (Tk)."""

    def __init__(self, root: tk.Misc) -> None:
        self.root = root


    def open_file(self, title: str, filetypes: list[tuple[str, str]]) -> str | None:
        return filedialog.askopenfilename(parent=self.root, title=title, filetypes=filetypes) or None

    def choose_directory(self, initial: str) -> str | None:
        return filedialog.askdirectory(parent=self.root, title="Pasta de saída", initialdir=initial) or None

    def error(self, title: str, message: str) -> None:
        messagebox.showerror(title, message, parent=self.root)

    def info(self, title: str, message: str) -> None:
        messagebox.showinfo(title, message, parent=self.root)

    def confirm(self, title: str, message: str) -> bool:
        return bool(messagebox.askyesno(title, message, parent=self.root))

    def ask_text(self, title: str, prompt: str, initial: str = "") -> str | None:
        return simpledialog.askstring(title, prompt, initialvalue=initial, parent=self.root)


    def _window(self, title: str, size: str) -> tk.Toplevel:
        top = tk.Toplevel(self.root)
        top.title(title)
        top.geometry(size)
        top.transient(self.root)
        top.minsize(480, 320)
        return top

    def show_blocks(self, title: str, intro: str, blocks: list[BlockInfo]) -> None:
        top = self._window(title, "720x420")
        top.columnconfigure(0, weight=1)
        top.rowconfigure(1, weight=1)
        ttk.Label(top, text=intro, wraplength=680, justify="left").grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        tree = _blocks_tree(top, blocks, with_suggestion=False)
        tree.master.grid(row=1, column=0, sticky="nsew", padx=12)
        close = ttk.Button(top, text="Fechar", command=top.destroy)
        close.grid(row=2, column=0, sticky="e", padx=12, pady=12)
        top.bind("<Escape>", lambda _e: top.destroy())
        top.bind("<Return>", lambda _e: top.destroy())
        close.focus_set()
        top.grab_set()
        top.wait_window()

    def mark_dialog(self, blocks: list[BlockInfo]) -> MarkChoice | None:
        top = self._window("Marcar onde inserir", "820x560")
        top.columnconfigure(0, weight=1)
        top.rowconfigure(1, weight=1)
        ttk.Label(
            top, wraplength=780, justify="left",
            text="Selecione o bloco do modelo e diga o que fazer com as questões. Os blocos com ★ são os que o "
                 "programa sugere. Para trocar uma faixa de questões de exemplo, escolha Substituir e o bloco final em até.",
        ).grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        tree = _blocks_tree(top, blocks, with_suggestion=True)
        tree.master.grid(row=1, column=0, sticky="nsew", padx=12)
        suggested = [b.path for b in blocks if b.suggested]
        if suggested:
            tree.selection_set(suggested[0])
            tree.see(suggested[0])

        options = ttk.Frame(top)
        options.grid(row=2, column=0, sticky="ew", padx=12, pady=8)
        mode = tk.StringVar(value="before")
        for column, (value, text) in enumerate((("before", "Inserir antes"), ("after", "Inserir depois"), ("replace", "Substituir"))):
            ttk.Radiobutton(options, text=text, value=value, variable=mode).grid(row=0, column=column, padx=(0, 16))
        ttk.Label(options, text="até:").grid(row=0, column=3, padx=(8, 4))
        through = tk.StringVar()
        top_level = [""] + [b.path for b in blocks if "/" not in b.path and b.kind != "cell"]
        through_box = ttk.Combobox(options, textvariable=through, values=top_level, width=8, state="disabled")
        through_box.grid(row=0, column=4)
        ttk.Label(options, text="(só em nível superior)", style="Muted.TLabel").grid(row=0, column=5, padx=8)

        def refresh(*_args) -> None:
            selected = tree.selection()
            allowed = mode.get() == "replace" and bool(selected) and "/" not in selected[0]
            through_box.config(state="readonly" if allowed else "disabled")
            if not allowed:
                through.set("")

        mode.trace_add("write", refresh)
        tree.bind("<<TreeviewSelect>>", refresh)
        refresh()

        result: list[MarkChoice | None] = [None]
        buttons = ttk.Frame(top)
        buttons.grid(row=3, column=0, sticky="e", padx=12, pady=(0, 12))

        def confirm(_event=None) -> None:
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Marcar onde inserir", "Selecione um bloco da lista.", parent=top)
                return
            result[0] = MarkChoice(selected[0], mode.get(), through.get() or None)
            top.destroy()

        ok = ttk.Button(buttons, text="Confirmar", command=confirm)
        ok.grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="Cancelar", command=top.destroy).grid(row=0, column=1)
        top.bind("<Return>", confirm)
        top.bind("<Escape>", lambda _e: top.destroy())
        tree.focus_set()
        top.grab_set()
        top.wait_window()
        return result[0]

    def explicit_marker_dialog(self, message: str) -> str:
        top = self._window("Falta o marcador no modelo", "560x260")
        top.columnconfigure(0, weight=1)
        ttk.Label(top, text=message, wraplength=520, justify="left").grid(row=0, column=0, sticky="ew", padx=16, pady=16)
        answer = ["cancel"]

        def pick(value: str) -> None:
            answer[0] = value
            top.destroy()

        buttons = ttk.Frame(top)
        buttons.grid(row=1, column=0, sticky="e", padx=16, pady=(0, 16))
        first = ttk.Button(buttons, text="Abrir o modelo no Word", command=lambda: pick("open"))
        first.grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="Verificar de novo", command=lambda: pick("retry")).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(buttons, text="Cancelar", command=lambda: pick("cancel")).grid(row=0, column=2)
        top.bind("<Return>", lambda _e: pick("open"))
        top.bind("<Escape>", lambda _e: pick("cancel"))
        first.focus_set()
        top.grab_set()
        top.wait_window()
        return answer[0]


def _blocks_tree(parent: tk.Misc, blocks: list[BlockInfo], with_suggestion: bool) -> ttk.Treeview:
    frame = ttk.Frame(parent)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    columns = (("sugerido", "★", 36), ("path", "Caminho", 90), ("kind", "Tipo", 110), ("style", "Estilo", 150), ("text", "Trecho", 420))
    if not with_suggestion:
        columns = columns[1:]
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", selectmode="browse")
    for name, heading, width in columns:
        tree.heading(name, text=heading)
        tree.column(name, width=width, anchor="center" if name == "sugerido" else "w", stretch=name == "text")
    for block in blocks:
        values = [KIND_LABELS.get(block.kind, block.kind), block.style, block.text]
        row = [block.path, *values]
        if with_suggestion:
            row.insert(0, "★" if block.suggested else "")
        tree.insert("", "end", iid=block.path, values=row)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.grid(row=0, column=0, sticky="nsew")
    scroll.grid(row=0, column=1, sticky="ns")
    return tree


class ScriptedDialogs(Dialogs):
    """Responde sem mostrar nada: para os testes e para o autoteste sem janela."""

    def __init__(self, answers: dict | None = None) -> None:
        self.root = None
        self.answers = {name: (list(value) if isinstance(value, list) else value) for name, value in (answers or {}).items()}
        self.calls: list[tuple[str, tuple]] = []
        self.errors: list[tuple[str, str]] = []
        self.infos: list[tuple[str, str]] = []

    def _answer(self, name: str, args: tuple):
        self.calls.append((name, args))
        if name not in self.answers:
            raise AssertionError(f"diálogo sem resposta combinada: {name}{args!r}")
        value = self.answers[name]
        if isinstance(value, list):
            if not value:
                raise AssertionError(f"as respostas combinadas de {name} acabaram")
            return value.pop(0)
        return value

    def open_file(self, title, filetypes):
        return self._answer("open_file", (title,))

    def choose_directory(self, initial):
        return self._answer("choose_directory", (initial,))

    def error(self, title, message):
        self.calls.append(("error", (title, message)))
        self.errors.append((title, message))

    def info(self, title, message):
        self.calls.append(("info", (title, message)))
        self.infos.append((title, message))

    def confirm(self, title, message):
        return self._answer("confirm", (title, message))

    def ask_text(self, title, prompt, initial=""):
        return self._answer("ask_text", (title, prompt, initial))

    def show_blocks(self, title, intro, blocks):
        self.calls.append(("show_blocks", (title, tuple(b.path for b in blocks))))

    def mark_dialog(self, blocks):
        return self._answer("mark_dialog", (tuple(b.path for b in blocks),))

    def explicit_marker_dialog(self, message):
        return self._answer("explicit_marker_dialog", (message,))
