from __future__ import annotations

import argparse
import functools
import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import traceback
from dataclasses import replace
from pathlib import Path
from tkinter import ttk

from exercise_formatter.gui_controller import (
    CHOOSE_FILE_LABEL,
    FIELD_LABELS,
    NO_MODEL_LABEL,
    Controller,
    GenerationResult,
    UserError,
    run_inspection,
)
from exercise_formatter.gui_dialogs import Dialogs
import exercise_formatter.gui_theme as gui_theme
import exercise_formatter.gui_tooltip as gui_tooltip
from exercise_formatter.gui_model import (
    CONFIDENCE_STYLES,
    FORMATTING_FIELDS,
    FORMATTING_LABELS,
    FORMATTING_SHORT,
    MATH_CHOICES,
    MATH_HELP,
    FIGURES_HELP,
    ImageSegment,
    TextSegment,
    count_equations,
    count_images,
    build_view,
    render_image,
)
from exercise_formatter.gui_theme import (
    DEFAULT_THEME,
    PLAIN_ENTRY,
    THEME_CHOICES,
    apply_theme,
    card_colors,
    enable_dpi_awareness,
)
from exercise_formatter.output.docx_writer import ExamLayout, write_docx
from exercise_formatter.output.pdf_writer import find_soffice, unavailable_message, write_pdf
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.messages import friendly_message
from exercise_formatter.pipeline.pipeline import run_file
from exercise_formatter.pipeline.third_party import full_text

APP_TITLE = "Provarq — beta 1.0"
LOG_NAME = "exercise_formatter_erro.log"
READY_TEXT = "Pronto. Escolha um arquivo .txt, .docx ou .pdf na área 1."
DETAIL_PLACEHOLDER = "Selecione um exercício para ver o texto completo aqui."
FILE_DETAIL_PLACEHOLDER = "Selecione um arquivo para ver o texto introdutório e o que foi retirado como elemento de página."

INPUT_FILETYPES = [
    ("Provas (.txt, .docx, .pdf)", "*.txt *.docx *.pdf"),
    ("Texto (.txt)", "*.txt"),
    ("Word (.docx)", "*.docx"),
    ("PDF (.pdf)", "*.pdf"),
]
MODEL_FILETYPES = [("Modelos de prova (.docx, .dotx)", "*.docx *.dotx"), ("Word (.docx)", "*.docx"), ("Modelo do Word (.dotx)", "*.dotx")]

TAB_TITLES = ("1  Arquivos", "2  Exercícios", "3  Modelo e campos", "4  Exportar")

HELP = {
    "exercise_format": "Marca ou desmarca esta formatação em todas as partes do exercício (enunciado e alternativas) "
                       "que a têm. Desmarcada, ela não vai para o Word, mesmo que o estilo do modelo a tenha.",
    "part_format": "Mantém ou tira esta formatação só desta parte. Só fica habilitada se a parte tem a formatação "
                   "(nada é acrescentado); tirar vence o estilo do modelo.",
    "apply_alternatives": "Aplica o estado dos controles ao lado a todas as alternativas deste exercício que têm "
                          "a formatação.",
    "apply_selected": "Aplica o estado dos controles ao lado à mesma parte (o enunciado, ou todas as alternativas) "
                      "de todos os exercícios selecionados na tabela (Ctrl ou Shift + clique).",
    "columns": "Colunas do Word e do PDF. Com um modelo, \"As do modelo\" usa as colunas dele.",
    "pdf": "O PDF sai do Word, convertido pelo LibreOffice (a versão em pasta do programa já o traz).",
    "word": "Grava o Word (.docx) com os exercícios marcados, na ordem da área 2.",
    "json": "Grava o JSON de cada arquivo, com todos os exercícios, igual ao da linha de comando.",
    "preamble": "Inclui o texto que vem antes do primeiro exercício do documento original (fora por padrão, "
                "quando há modelo).",
    "model": "Sem modelo, as questões saem num documento novo; com um modelo, entram no lugar que ele indica.",
    "add_library": "Copia o modelo para a biblioteca, para escolhê-lo depois sem procurar o arquivo.",
    "generate": "Gera os arquivos marcados com a seleção, a ordem e a formatação das áreas 2 e 3.",
    "today": "Escreve a data de hoje no campo Data do modelo.",
    "skill": "A habilidade deste exercício (código da BNCC), escrita no espaço do cabeçalho da questão do modelo. "
             "Só vale quando o modelo escolhido tem esse espaço (um cabeçalho com \"H:\" ou parênteses); em branco por padrão.",
}


def _set_text(widget: tk.Text, text: str, muted: bool = False) -> None:
    widget.config(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text, ("muted",) if muted else ())
    widget.config(state="disabled")


class BackgroundRunner:
    """Roda uma função num fio de fundo e entrega o resultado no fio da janela (``done(resultado, erro)``),
    para a janela nunca congelar."""

    def __init__(self, root: tk.Misc) -> None:
        self.root = root
        self._results: queue.Queue = queue.Queue()
        self._pending = 0
        self._after_id = None
        self.closed = False

    def run(self, work, done) -> None:
        if self.closed:
            return
        self._pending += 1

        def target() -> None:
            try:
                self._results.put((done, work(), None))
            except BaseException as error:
                self._results.put((done, None, error))

        threading.Thread(target=target, daemon=True).start()
        self._schedule()

    def _schedule(self) -> None:
        if self._after_id is None and not self.closed:
            self._after_id = self.root.after(30, self._poll)

    def _poll(self) -> None:
        self._after_id = None
        if self.closed:
            return
        try:
            while True:
                done, result, error = self._results.get_nowait()
                self._pending -= 1
                if not self.closed:
                    done(result, error)
        except queue.Empty:
            pass
        if self._pending > 0:
            self._schedule()

    def close(self) -> None:
        self.closed = True
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None


class DeferredRunner:
    """Executor de tarefas que só roda quando mandado, para os testes simularem a janela ocupada."""

    def __init__(self) -> None:
        self.queue: list = []
        self.closed = False

    def run(self, work, done) -> None:
        if not self.closed:
            self.queue.append((work, done))

    def flush(self) -> None:
        while self.queue:
            work, done = self.queue.pop(0)
            try:
                result = work()
            except BaseException as error:
                done(None, error)
            else:
                done(result, None)

    def close(self) -> None:
        self.closed = True
        self.queue.clear()


class ImmediateRunner:
    """O mesmo contrato, no mesmo fio: para os testes e para o autoteste sem janela."""

    def run(self, work, done) -> None:
        try:
            result = work()
        except BaseException as error:
            done(None, error)
        else:
            done(result, None)


def _idle_only(method=None, *, result=None, revert=None):
    def decorate(function):
        @functools.wraps(function)
        def wrapper(self, *args, **kwargs):
            if self._busy:
                if revert:
                    getattr(self, revert)()
                return result
            return function(self, *args, **kwargs)

        return wrapper

    return decorate(method) if method is not None else decorate


def _open_with_system(path: str) -> None:
    if not hasattr(os, "startfile"):  # pragma: no cover - fora do Windows
        raise OSError("este sistema não sabe abrir o arquivo pelo programa padrão")
    os.startfile(path)  # noqa: S606 - o caminho é do próprio usuário

class App:
    """A janela principal: quatro áreas em abas, a barra de status e o painel de avisos."""

    def __init__(
        self,
        root: tk.Tk,
        controller: Controller | None = None,
        dialogs: Dialogs | None = None,
        runner=None,
        opener=None,
        theme: str | None = None,
    ) -> None:
        self.root = root
        self.controller = controller or Controller()
        self.dialogs = dialogs or Dialogs(root)
        self.runner = runner or BackgroundRunner(root)
        self.opener = opener or _open_with_system
        self.last_result: GenerationResult | None = None
        self._busy = 0
        self._busy_widgets: list[ttk.Widget] = []
        self._model_choice_before = NO_MODEL_LABEL
        self._photos: dict[tk.Text, list[tk.PhotoImage]] = {}

        root.title(APP_TITLE)
        root.geometry("1120x740")
        root.minsize(940, 620)
        root.report_callback_exception = self._on_callback_exception
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        theme_choice = theme or self.controller.config.pref("theme", DEFAULT_THEME)
        if theme_choice not in THEME_CHOICES:
            theme_choice = DEFAULT_THEME
        self.theme_var = tk.StringVar(value=theme_choice)
        self.mode = apply_theme(root, theme_choice)

        self.status_var = tk.StringVar(value=READY_TEXT)
        self.model_var = tk.StringVar(value=NO_MODEL_LABEL)
        self.reason_var = tk.StringVar(value="")
        self.use_today_var = tk.BooleanVar(value=False)
        self.field_vars: dict[str, tk.StringVar] = {}
        self.format_vars: dict[str, tk.BooleanVar] = {}
        self.part_vars: dict[str, tk.BooleanVar] = {}
        self.part_checks: dict[str, ttk.Checkbutton] = {}
        self.format_checks: dict[str, ttk.Checkbutton] = {}
        self._build_widgets()
        self._build_menu()
        self._bind_keys()
        self._attach_tooltips()
        self.refresh_all()


    def _build_widgets(self) -> None:
        outer = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        self.notebook = ttk.Notebook(outer)
        self.notebook.grid(row=0, column=0, sticky="ew")
        self.notebook.enable_traversal()
        self.pages = ttk.Frame(outer)
        self.pages.grid(row=1, column=0, sticky="nsew")
        self.pages.columnconfigure(0, weight=1)
        self.pages.rowconfigure(0, weight=1)
        self.tab_files, self.tab_exercises, self.tab_model, self.tab_export = (ttk.Frame(self.pages, padding=12) for _ in range(4))
        self.tabs = (self.tab_files, self.tab_exercises, self.tab_model, self.tab_export)
        for tab, title in zip(self.tabs, TAB_TITLES):
            self.notebook.add(ttk.Frame(self.notebook), text=title)
            tab.grid(row=0, column=0, sticky="nsew")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self._build_files_tab()
        self._build_exercises_tab()
        self._build_model_tab()
        self._build_export_tab()
        self._on_tab_changed()

        self.warnings_frame = ttk.Frame(outer)
        self.warnings_frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.warnings_frame.columnconfigure(0, weight=1)
        self.warnings_button = ttk.Button(self.warnings_frame, text="▸ Avisos (0)", command=self.toggle_warnings, style="Toolbutton")
        self.warnings_button.grid(row=0, column=0, sticky="w")
        self.warnings_body = ttk.Frame(self.warnings_frame)
        self.warnings_text = tk.Text(self.warnings_body, height=5, wrap="word", state="disabled", relief="flat", borderwidth=0)
        self.warnings_text.tag_configure("muted", foreground="#8a8a8a")
        warn_scroll = ttk.Scrollbar(self.warnings_body, orient="vertical", command=self.warnings_text.yview)
        self.warnings_text.configure(yscrollcommand=warn_scroll.set)
        self.warnings_body.columnconfigure(0, weight=1)
        self.warnings_text.grid(row=0, column=0, sticky="ew")
        warn_scroll.grid(row=0, column=1, sticky="ns")
        self._warnings_open = False

        status = ttk.Frame(outer)
        status.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        status.columnconfigure(0, weight=1)
        ttk.Label(status, textvariable=self.status_var, anchor="w").grid(row=0, column=0, sticky="ew")
        self.progress = ttk.Progressbar(status, mode="indeterminate", length=140)
        self.progress.grid(row=0, column=1, padx=(8, 0))
        self.progress.grid_remove()

    def on_close(self) -> None:
        close = getattr(self.runner, "close", None)
        if close is not None:
            close()
        try:
            self.progress.stop()
        except tk.TclError:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def select_tab(self, tab: ttk.Frame | int) -> None:
        self.notebook.select(tab if isinstance(tab, int) else self.tabs.index(tab))
        self._on_tab_changed()

    def _on_tab_changed(self, _event=None) -> None:
        current = self.tabs[self.notebook.index("current")]
        for tab in self.tabs:
            if tab is not current:
                tab.grid_remove()
        current.grid()

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Escolher arquivo…", accelerator="Ctrl+O", command=self.choose_file)
        file_menu.add_command(label="Gerar", accelerator="Ctrl+G", command=self.generate)
        file_menu.add_separator()
        file_menu.add_command(label="Sair", command=self.on_close)
        menubar.add_cascade(label="Arquivo", menu=file_menu)
        view_menu = tk.Menu(menubar, tearoff=False)
        theme_menu = tk.Menu(view_menu, tearoff=False)
        for choice in THEME_CHOICES:
            theme_menu.add_radiobutton(label=choice.capitalize(), value=choice, variable=self.theme_var, command=self.change_theme)
        view_menu.add_cascade(label="Tema", menu=theme_menu)
        menubar.add_cascade(label="Exibir", menu=view_menu)
        self.root.config(menu=menubar)

    def _attach_tooltips(self) -> None:
        for widget, text in (
            (self.math_box, MATH_HELP), (self.figures_check, FIGURES_HELP), (self.columns_box, HELP["columns"]),
            (self.pdf_check, HELP["pdf"]), (self.word_check, HELP["word"]), (self.json_check, HELP["json"]),
            (self.preamble_check, HELP["preamble"]), (self.model_box, HELP["model"]),
            (self.add_library_button, HELP["add_library"]), (self.generate_button, HELP["generate"]),
            (self.today_check, HELP["today"]),
        ):
            gui_tooltip.attach(widget, text)

    def _bind_keys(self) -> None:
        self.root.bind_all("<Control-o>", lambda _e: self.choose_file())
        self.root.bind_all("<Control-g>", lambda _e: self.generate())
        for number in range(4):
            self.root.bind_all(f"<Control-Key-{number + 1}>", lambda _e, n=number: self.select_tab(n))


    def _build_files_tab(self) -> None:
        tab = self.tab_files
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)
        tab.rowconfigure(6, weight=1)
        ttk.Label(tab, text="Arquivos da prova", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        bar = ttk.Frame(tab)
        bar.grid(row=1, column=0, sticky="ew", pady=8)
        self.choose_button = ttk.Button(bar, text="Escolher arquivo…", command=self.choose_file, style="Accent.TButton")
        self.choose_button.grid(row=0, column=0, padx=(0, 8))
        self.remove_button = ttk.Button(bar, text="Remover da sessão", command=self.remove_selected_file)
        self.remove_button.grid(row=0, column=1)
        ttk.Label(
            bar, style="Muted.TLabel",
            text="TXT, DOCX ou PDF. Vários arquivos juntos formam uma prova montada.",
        ).grid(row=0, column=2, padx=12)
        self._busy_widgets += [self.choose_button, self.remove_button]

        frame = ttk.Frame(tab)
        frame.grid(row=2, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        self.files_tree = ttk.Treeview(frame, columns=("arquivo", "formato", "resumo", "intro"), show="headings", selectmode="browse", height=6)
        for name, heading, width, stretch in (
            ("arquivo", "Arquivo", 260, False), ("formato", "Formato", 70, False),
            ("resumo", "O que foi lido", 420, True), ("intro", "Texto introdutório", 130, False),
        ):
            self.files_tree.heading(name, text=heading)
            self.files_tree.column(name, width=width, stretch=stretch, anchor="center" if name in ("formato", "intro") else "w")
        self.files_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.files_tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.files_tree.configure(yscrollcommand=scroll.set)
        self.files_tree.bind("<Button-1>", self._on_files_click)
        self.files_tree.bind("<<TreeviewSelect>>", self._on_file_select)

        self.file_detail_box = ttk.LabelFrame(tab, text="Texto introdutório e elementos retirados", padding=4)
        self.file_detail_box.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.file_detail_box.columnconfigure(0, weight=1)
        self.file_detail_text = tk.Text(self.file_detail_box, height=5, wrap="word", state="disabled", relief="flat", borderwidth=0)
        self.file_detail_text.tag_configure("muted", foreground="#8a8a8a")
        self.file_detail_text.grid(row=0, column=0, sticky="ew")
        file_scroll = ttk.Scrollbar(self.file_detail_box, orient="vertical", command=self.file_detail_text.yview)
        file_scroll.grid(row=0, column=1, sticky="ns")
        self.file_detail_text.configure(yscrollcommand=file_scroll.set)
        self._show_text(self.file_detail_text, FILE_DETAIL_PLACEHOLDER, muted=True)

        ttk.Label(tab, text="Recentes", style="CardTitle.TLabel").grid(row=5, column=0, sticky="w", pady=(12, 4))
        recents = ttk.Frame(tab)
        recents.grid(row=6, column=0, sticky="nsew")
        recents.columnconfigure(0, weight=1)
        recents.rowconfigure(0, weight=1)
        self.recents_list = tk.Listbox(recents, height=5, activestyle="dotbox", exportselection=False)
        self.recents_list.grid(row=0, column=0, sticky="nsew")
        self.recents_list.bind("<Double-Button-1>", lambda _e: self.open_selected_recent())
        self.recents_list.bind("<Return>", lambda _e: self.open_selected_recent())

    @_idle_only
    def choose_file(self) -> None:
        path = self.dialogs.open_file("Escolher a prova", INPUT_FILETYPES)
        if path:
            self.open_path(path)

    @_idle_only
    def open_path(self, path: str) -> None:
        self._begin_busy(f"Lendo {os.path.basename(path)}…")

        def done(result, error) -> None:
            self._end_busy()
            if error is not None:
                self.status_var.set("Não foi possível processar o arquivo.")
                self._report_error(error, "Não foi possível processar o arquivo")
            else:
                self.status_var.set(f"{result.name}: {result.summary}")
                self.select_tab(self.tab_exercises)
            self.refresh_all()

        self.runner.run(lambda: self.controller.load_file(path), done)

    @_idle_only
    def open_selected_recent(self) -> None:
        selected = self.recents_list.curselection()
        if not selected:
            return
        path = self.controller.config.recents[selected[0]]
        if not os.path.exists(path):
            self.controller.config.forget_recent(path)
            self.controller.config.save()
            self.dialogs.error("Arquivo não encontrado", f"O arquivo não está mais em {path}.")
            self.refresh_files()
            return
        self.open_path(path)

    @_idle_only
    def remove_selected_file(self) -> None:
        selected = self.files_tree.selection()
        if selected:
            self.controller.remove_file(int(selected[0]))
            self.status_var.set("Arquivo removido da sessão.")
            self.refresh_all()

    def _on_files_click(self, event: tk.Event) -> None:
        row = self.files_tree.identify_row(event.y)
        if row and self.files_tree.identify_column(event.x) == "#4":
            self._on_files_click_row(int(row))

    @_idle_only
    def _on_files_click_row(self, number: int) -> None:
        if self.controller.toggle_preamble(number):
            self.refresh_files()
            self.refresh_export()

    def _on_file_select(self, _event=None) -> None:
        selected = self.files_tree.selection()
        if not selected:
            self._show_text(self.file_detail_text, FILE_DETAIL_PLACEHOLDER, muted=True)
            return
        number = int(selected[0])
        if self.controller.file_has_detail(number):
            self._show_segments(self.file_detail_text, self.controller.file_detail_segments(number), number)
        else:
            self._show_text(self.file_detail_text, "Este documento não tem texto antes do primeiro exercício.", muted=True)

    def refresh_files(self) -> None:
        selected = self.files_tree.selection()
        self.files_tree.delete(*self.files_tree.get_children())
        for number in self.controller.assembly.documents():
            view = self.controller.assembly.view(number)
            mark = self.controller.assembly.preamble_mark(number)
            self.files_tree.insert(
                "", "end", iid=str(number),
                values=(os.path.basename(view.source_path), view.source_format.upper(), view.summary, mark),
            )
        for iid in selected:
            if self.files_tree.exists(iid):
                self.files_tree.selection_set(iid)
        if not self.files_tree.selection():
            self._show_text(self.file_detail_text, FILE_DETAIL_PLACEHOLDER, muted=True)
        self.recents_list.delete(0, "end")
        for path in self.controller.config.recents:
            self.recents_list.insert("end", path)
        has_files = bool(self.controller.assembly.documents())
        self.remove_button.config(state="normal" if has_files and not self._busy else "disabled")


    def _build_exercises_tab(self) -> None:
        tab = self.tab_exercises
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)
        bar = ttk.Frame(tab)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        for column, (text, command) in enumerate((
            ("Marcar tudo", self.select_all), ("Desmarcar tudo", self.select_none), ("Só enunciados", self.select_statements),
        )):
            ttk.Button(bar, text=text, command=command).grid(row=0, column=column, padx=(0, 8))
        self.count_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.count_var, style="Muted.TLabel").grid(row=0, column=3, padx=8)

        main = ttk.PanedWindow(tab, orient="horizontal")
        main.grid(row=1, column=0, columnspan=2, sticky="nsew")
        left = ttk.Frame(main)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=3)
        left.rowconfigure(2, weight=3)
        frame = ttk.Frame(left)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        columns = ("incluir", "arquivo", "numero", "tipo", "linha", "aviso", "icone", "confianca")
        self.table = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")
        for name, heading, width, stretch, anchor in (
            ("incluir", "Incluir", 56, False, "center"), ("arquivo", "Arquivo", 90, False, "w"), ("numero", "Nº", 40, False, "center"),
            ("tipo", "Tipo", 120, False, "w"), ("linha", "Primeira linha", 200, True, "w"), ("aviso", "Problemas", 130, False, "w"),
            ("icone", "Conf.", 52, False, "center"), ("confianca", "Confiança", 64, False, "center"),
        ):
            self.table.heading(name, text=heading)
            self.table.column(name, width=width, stretch=stretch, anchor=anchor)
        for level, style in CONFIDENCE_STYLES.items():
            self.table.tag_configure(level, background=style.background, foreground=style.foreground)
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.bind("<Button-1>", self._on_table_click)
        self.table.bind("<space>", self._on_table_space)
        self.table.bind("<<TreeviewSelect>>", self._on_table_select)

        format_frame = ttk.Frame(left)
        format_frame.grid(row=1, column=0, sticky="ew", pady=6)
        ttk.Label(format_frame, text="Manter no exercício selecionado:").grid(row=0, column=0, padx=(0, 8))
        for column, name in enumerate(FORMATTING_FIELDS, start=1):
            var = tk.BooleanVar(value=True)
            self.format_vars[name] = var
            check = ttk.Checkbutton(
                format_frame, text=FORMATTING_LABELS[name], variable=var, command=lambda n=name: self.toggle_formatting(n)
            )
            check.grid(row=0, column=column, padx=4)
            self.format_checks[name] = check
            gui_tooltip.attach(check, HELP["exercise_format"])
        self.format_frame = format_frame
        bottom = ttk.PanedWindow(left, orient="horizontal")
        bottom.grid(row=2, column=0, sticky="nsew")
        parts_box = ttk.LabelFrame(bottom, text="Partes e formatação do exercício", padding=6)
        self._build_parts_panel(parts_box)
        bottom.add(parts_box, weight=3)
        detail_box = ttk.LabelFrame(bottom, text="Detalhe do exercício selecionado", padding=4)
        bottom.add(detail_box, weight=2)
        detail_box.columnconfigure(0, weight=1)
        detail_box.rowconfigure(0, weight=1)
        self.detail_text = tk.Text(detail_box, height=8, wrap="word", state="disabled", relief="flat", borderwidth=0)
        self.detail_text.tag_configure("muted", foreground="#8a8a8a")
        self.detail_text.grid(row=0, column=0, sticky="nsew")
        detail_scroll = ttk.Scrollbar(detail_box, orient="vertical", command=self.detail_text.yview)
        detail_scroll.grid(row=0, column=1, sticky="ns")
        self.detail_text.configure(yscrollcommand=detail_scroll.set)
        self._show_text(self.detail_text, DETAIL_PLACEHOLDER, muted=True)
        main.add(left, weight=4)

        right = ttk.LabelFrame(main, text="Ordem de saída", padding=6)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.order_list = tk.Listbox(right, width=34, activestyle="dotbox", exportselection=False)
        self.order_list.grid(row=0, column=0, sticky="nsew")
        order_buttons = ttk.Frame(right)
        order_buttons.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.up_button = ttk.Button(order_buttons, text="▲ Subir", command=lambda: self.move_selected(-1))
        self.up_button.grid(row=0, column=0, padx=(0, 6))
        self.down_button = ttk.Button(order_buttons, text="▼ Descer", command=lambda: self.move_selected(+1))
        self.down_button.grid(row=0, column=1)
        self.order_refs: list = []
        main.add(right, weight=1)

    def _build_parts_panel(self, box: ttk.LabelFrame) -> None:
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        frame = ttk.Frame(box)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        self.parts_tree = ttk.Treeview(frame, columns=("parte", "formatacao", "previa"), show="headings", selectmode="browse", height=4)
        for name, heading, width, stretch in (("parte", "Parte", 84, False), ("formatacao", "Mantém", 80, False), ("previa", "Início", 200, True)):
            self.parts_tree.heading(name, text=heading)
            self.parts_tree.column(name, width=width, stretch=stretch, anchor="w")
        self.parts_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.parts_tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.parts_tree.configure(yscrollcommand=scroll.set)
        self.parts_tree.bind("<<TreeviewSelect>>", self._on_part_select)

        checks = ttk.Frame(box)
        checks.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        for column, name in enumerate(FORMATTING_FIELDS):
            var = tk.BooleanVar(value=False)
            self.part_vars[name] = var
            check = ttk.Checkbutton(checks, text=FORMATTING_LABELS[name], variable=var, command=lambda n=name: self.toggle_part_formatting(n))
            check.grid(row=column // 3, column=column % 3, sticky="w", padx=(0, 10), pady=1)
            check.state(["disabled"])
            self.part_checks[name] = check
            gui_tooltip.attach(check, HELP["part_format"])
        skill = ttk.Frame(box)
        skill.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        skill.columnconfigure(1, weight=1)
        ttk.Label(skill, text="Habilidade (BNCC):").grid(row=0, column=0, padx=(0, 6))
        self.skill_var = tk.StringVar()
        self.skill_entry = ttk.Entry(skill, textvariable=self.skill_var, style=PLAIN_ENTRY)
        self.skill_entry.grid(row=0, column=1, sticky="ew")
        self.skill_var.trace_add("write", lambda *_a: self._on_skill_changed())
        gui_tooltip.attach(self.skill_entry, HELP["skill"])
        self._skill_ref = None
        buttons = ttk.Frame(box)
        buttons.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self.apply_alternatives_button = ttk.Button(buttons, text="Aplicar às alternativas", command=self.apply_to_alternatives)
        self.apply_alternatives_button.grid(row=0, column=0, padx=(0, 6))
        self.apply_selected_button = ttk.Button(buttons, text="Aplicar aos selecionados", command=self.apply_to_selected)
        self.apply_selected_button.grid(row=0, column=1)
        gui_tooltip.attach(self.apply_alternatives_button, HELP["apply_alternatives"])
        gui_tooltip.attach(self.apply_selected_button, HELP["apply_selected"])
        self.apply_alternatives_button.state(["disabled"])
        self.apply_selected_button.state(["disabled"])

    def _iid(self, ref) -> str:
        return f"{ref[0]}:{ref[1]}"

    def _ref(self, iid: str):
        document, index = iid.split(":")
        return int(document), int(index)

    def refresh_table(self) -> None:
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        for row in self.controller.rows():
            self.table.insert(
                "", "end", iid=self._iid(row.ref), tags=(row.confidence,),
                values=(row.mark, row.file_name, row.identifier, row.type_label, row.first_line, row.issues, row.confidence_icon, row.confidence_label),
            )
        for iid in selected:
            if self.table.exists(iid):
                self.table.selection_add(iid)
        self.count_var.set(f"{self.controller.included_count()} exercício(s) marcado(s) para sair")

    def refresh_order(self) -> None:
        selected = self.order_list.curselection()
        self.order_list.delete(0, "end")
        self.order_refs = []
        for _position, ref, label in self.controller.export_rows():
            self.order_list.insert("end", label)
            self.order_refs.append(ref)
        for index in selected:
            if index < len(self.order_refs):
                self.order_list.selection_set(index)

    @_idle_only
    def _on_table_click(self, event: tk.Event) -> None:
        iid = self.table.identify_row(event.y)
        if iid and self.table.identify_column(event.x) == "#1":
            self.controller.toggle_included(self._ref(iid))
            self._after_selection_change()
            return "break"

    @_idle_only(result="break")
    def _on_table_space(self, _event: tk.Event) -> str:
        for iid in self.table.selection():
            self.controller.toggle_included(self._ref(iid))
        self._after_selection_change()
        return "break"

    def _after_selection_change(self) -> None:
        self.refresh_table()
        self.refresh_order()
        self.refresh_export()

    @_idle_only
    def select_all(self) -> None:
        self.controller.select_all()
        self._after_selection_change()

    @_idle_only
    def select_none(self) -> None:
        self.controller.select_none()
        self._after_selection_change()

    @_idle_only
    def select_statements(self) -> None:
        self.controller.select_statements_only()
        self._after_selection_change()

    @_idle_only
    def move_selected(self, step: int) -> None:
        selected = self.order_list.curselection()
        if not selected:
            return
        ref = self.order_refs[selected[0]]
        if self.controller.move(ref, step):
            self.refresh_order()
            self.order_list.selection_clear(0, "end")
            self.order_list.selection_set(self.order_refs.index(ref))

    def _on_table_select(self, _event=None) -> None:
        selected = self.table.selection()
        if len(selected) != 1:
            self._show_text(self.detail_text, DETAIL_PLACEHOLDER, muted=True)
            self._refresh_formatting(None)
            self._refresh_parts()
            return
        ref = self._ref(selected[0])
        self._show_segments(self.detail_text, self.controller.detail_segments(ref), ref[0])
        self._refresh_formatting(ref)
        self._refresh_parts()


    def _current_ref(self):
        selected = self.table.selection()
        return self._ref(selected[0]) if selected else None

    def _selected_position(self) -> int | None:
        selected = self.parts_tree.selection()
        return int(selected[0]) if selected else None

    def _refresh_parts(self, keep_position: int | None = None) -> None:
        wanted = keep_position if keep_position is not None else self._selected_position()
        self.parts_tree.delete(*self.parts_tree.get_children())
        ref = self._current_ref()
        parts = self.controller.parts(ref) if ref is not None else []
        for part in parts:
            kept = " ".join(FORMATTING_SHORT[name] for name in FORMATTING_FIELDS if name in part.kept) or "—"
            self.parts_tree.insert("", "end", iid=str(part.position), values=(part.label, kept, part.preview))
        if parts:
            target = wanted if wanted is not None and wanted < len(parts) else 0
            self.parts_tree.selection_set(str(target))
        self._refresh_part_controls()

    def _on_part_select(self, _event=None) -> None:
        self._refresh_part_controls()

    def _on_skill_changed(self) -> None:
        if self._skill_ref is not None and self._skill_ref == self._current_ref():
            self.controller.set_skill(self._skill_ref, self.skill_var.get())

    def _refresh_skill(self) -> None:
        ref = self._current_ref()
        self._skill_ref = None
        self.skill_var.set(self.controller.skill(ref) if ref is not None else "")
        self._skill_ref = ref
        enabled = ref is not None and self.controller.has_skill_slot()
        self.skill_entry.state(["!disabled"] if enabled else ["disabled"])

    def _refresh_part_controls(self) -> None:
        self._refresh_skill()
        ref, position = self._current_ref(), self._selected_position()
        part = None
        if ref is not None and position is not None:
            part = next((p for p in self.controller.parts(ref) if p.position == position), None)
        for name, var in self.part_vars.items():
            on = part is not None and name in part.available
            var.set(name in part.kept if on else False)
            self.part_checks[name].state(["!disabled"] if on else ["disabled"])
        self.apply_alternatives_button.state(["!disabled"] if part is not None and len(self.controller.parts(ref)) > 1 else ["disabled"])
        self.apply_selected_button.state(["!disabled"] if part is not None else ["disabled"])

    @_idle_only(revert="_refresh_part_controls")
    def toggle_part_formatting(self, name: str) -> None:
        ref, position = self._current_ref(), self._selected_position()
        if ref is None or position is None:
            return
        self.controller.toggle_part_formatting(ref, position, name)
        self._refresh_parts(keep_position=position)
        self._refresh_formatting(ref if len(self.table.selection()) == 1 else None)

    def _part_states(self) -> dict[str, bool]:
        return {name: bool(var.get()) for name, var in self.part_vars.items() if self.part_checks[name].instate(["!disabled"])}

    @_idle_only
    def apply_to_alternatives(self) -> None:
        ref = self._current_ref()
        if ref is None:
            return
        changed = self.controller.apply_part_formatting([ref], "alternatives", self._part_states())
        self.status_var.set(f"Formatação aplicada às alternativas do exercício ({changed} controle(s) mudaram).")
        self._refresh_parts()
        self._refresh_formatting(ref if len(self.table.selection()) == 1 else None)

    @_idle_only
    def apply_to_selected(self) -> None:
        position = self._selected_position()
        refs = [self._ref(iid) for iid in self.table.selection()]
        if position is None or not refs:
            return
        which = "statement" if position == 0 else "alternatives"
        changed = self.controller.apply_part_formatting(refs, which, self._part_states())
        self.status_var.set(f"Formatação aplicada a {len(refs)} exercício(s) selecionado(s) ({changed} controle(s) mudaram).")
        self._refresh_parts()
        self._refresh_formatting(refs[0] if len(refs) == 1 else None)

    def _refresh_formatting(self, ref) -> None:
        available = self.controller.formatting_available(ref) if ref is not None else frozenset()
        for name, var in self.format_vars.items():
            on = name in available
            var.set(self.controller.formatting_kept(ref, name) if on else False)
            self.format_checks[name].config(state="normal" if on else "disabled")

    @_idle_only
    def toggle_formatting(self, name: str) -> None:
        selected = self.table.selection()
        if len(selected) == 1:
            self.controller.toggle_formatting(self._ref(selected[0]), name)
            self._refresh_formatting(self._ref(selected[0]))
            self._refresh_parts()


    def _show_text(self, widget: tk.Text, text: str, muted: bool = False) -> None:
        self._photos[widget] = []
        _set_text(widget, text, muted=muted)

    def _show_segments(self, widget: tk.Text, segments, number: int) -> None:
        photos: list[tk.PhotoImage] = []
        widget.config(state="normal")
        widget.delete("1.0", "end")
        for segment in segments:
            if isinstance(segment, TextSegment):
                widget.insert("end", segment.text)
                continue
            photo = self._photo_for(number, segment)
            if photo is None:
                widget.insert("end", segment.placeholder)
            else:
                widget.image_create("end", image=photo, padx=2)
                photos.append(photo)
        widget.config(state="disabled")
        self._photos[widget] = photos

    def _photo_for(self, number: int, segment: ImageSegment) -> tk.PhotoImage | None:
        if segment.key is None:
            return None
        rendered = self.controller.rendered_image(number, segment.key)
        if rendered is None:
            return None
        try:
            return tk.PhotoImage(data=rendered.png, master=self.root)
        except Exception:
            return None


    def _build_model_tab(self) -> None:
        tab = self.tab_model
        tab.columnconfigure(0, weight=1)
        ttk.Label(tab, text="Modelo de prova", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        picker = ttk.Frame(tab)
        picker.grid(row=1, column=0, sticky="ew", pady=8)
        picker.columnconfigure(0, weight=1)
        self.model_box = ttk.Combobox(picker, textvariable=self.model_var, state="readonly", values=[NO_MODEL_LABEL, CHOOSE_FILE_LABEL])
        self.model_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.model_box.bind("<<ComboboxSelected>>", lambda _e: self.on_model_chosen())
        self.add_library_button = ttk.Button(picker, text="Adicionar à biblioteca…", command=self.add_to_library)
        self.add_library_button.grid(row=0, column=1, padx=(0, 8))
        self.remove_library_button = ttk.Button(picker, text="Remover da biblioteca", command=self.remove_from_library)
        self.remove_library_button.grid(row=0, column=2, padx=(0, 8))
        self.open_word_button = ttk.Button(picker, text="Abrir no Word", command=self.open_model_in_word)
        self.open_word_button.grid(row=0, column=3)
        self._busy_widgets += [self.model_box, self.add_library_button, self.remove_library_button]

        self.card = tk.Frame(tab, padx=14, pady=10, highlightthickness=1)
        self.card.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self.card.columnconfigure(0, weight=1)
        self.card_title = tk.Label(self.card, anchor="w", font=("Segoe UI", 11, "bold"))
        self.card_title.grid(row=0, column=0, sticky="ew")
        self.card_text = tk.Label(self.card, anchor="w", justify="left", wraplength=900)
        self.card_text.grid(row=1, column=0, sticky="ew", pady=(2, 6))
        self.card.bind("<Configure>", lambda e: self.card_text.config(wraplength=max(e.width - 40, 300)))
        card_buttons = tk.Frame(self.card)
        card_buttons.grid(row=2, column=0, sticky="w")
        self.card_buttons = card_buttons
        self.view_removed_button = ttk.Button(card_buttons, text="Ver o que será substituído", command=self.view_removed)
        self.mark_button = ttk.Button(card_buttons, text="Marcar onde inserir…", command=self.mark_dialog)
        self.clear_mark_button = ttk.Button(card_buttons, text="Voltar à detecção automática", command=self.clear_mark)
        self.marker_open_button = ttk.Button(card_buttons, text="Abrir o modelo no Word", command=self.open_model_in_word)
        self.marker_retry_button = ttk.Button(card_buttons, text="Verificar de novo", command=self.reinspect)
        self._card_buttons = (self.view_removed_button, self.mark_button, self.clear_mark_button, self.marker_open_button, self.marker_retry_button)

        self.fields_box = ttk.LabelFrame(tab, text="Campos do modelo", padding=10)
        self.fields_box.grid(row=3, column=0, sticky="ew")
        self.fields_box.columnconfigure(1, weight=1)
        self.field_widgets: dict[str, ttk.Entry] = {}
        for row, (name, label) in enumerate(FIELD_LABELS):
            ttk.Label(self.fields_box, text=label + ":").grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
            var = tk.StringVar()
            self.field_vars[name] = var
            entry = ttk.Entry(self.fields_box, textvariable=var, style=PLAIN_ENTRY)
            entry.grid(row=row, column=1, sticky="ew", pady=3)
            entry.bind("<FocusOut>", lambda _e: self.controller.remember_model())
            var.trace_add("write", lambda *_a, n=name, v=var: self._on_field_changed(n, v))
            self.field_widgets[name] = entry
        self.today_check = ttk.Checkbutton(
            self.fields_box, text="Usar a data de hoje", variable=self.use_today_var, command=self.on_use_today
        )
        self.today_check.grid(row=len(FIELD_LABELS) - 1, column=2, padx=(10, 0))
        self.fields_hint = ttk.Label(self.fields_box, style="Muted.TLabel", wraplength=900)
        self.fields_hint.grid(row=len(FIELD_LABELS), column=0, columnspan=3, sticky="w", pady=(6, 0))

    def refresh_model_choices(self) -> None:
        self.model_box.config(values=self.controller.choice_labels())

    @_idle_only(revert="refresh_model_choices")
    def on_model_chosen(self) -> None:
        choice = self.model_var.get()
        if choice == CHOOSE_FILE_LABEL:
            path = self.dialogs.open_file("Escolher o modelo de prova", MODEL_FILETYPES)
            if not path:
                self.model_var.set(self._model_choice_before)
                return
            self.use_model(path, label=None)
        elif choice == NO_MODEL_LABEL:
            self.controller.set_model(None)
            self._model_choice_before = choice
            self.refresh_all()
        else:
            model = self.controller.library.find(choice)
            if model is None:
                self.dialogs.error("Modelo não encontrado", f"O modelo {choice!r} não está mais na biblioteca.")
                self.model_var.set(self._model_choice_before)
                self.refresh_model_choices()
                return
            self.use_model(str(model.path), label=choice)

    @_idle_only
    def use_model(self, path: str, label: str | None) -> None:
        self.controller.set_model(path)
        shown = label or os.path.basename(path)
        self.model_var.set(shown)
        self._model_choice_before = shown
        self.reinspect()

    @_idle_only
    def reinspect(self) -> None:
        path = self.controller.model_path
        if path is None:
            return
        mark = self.controller.model.mark
        self.controller.model.outcome = None
        self.refresh_model_card()
        self.refresh_export()
        self._begin_busy("Lendo o modelo…")

        def done(outcome, error) -> None:
            self._end_busy()
            if self.controller.model_path != path or self.controller.model.mark != mark:
                return
            if error is not None:
                self._report_error(error, "Não foi possível ler o modelo")
                return
            self.controller.accept_inspection(outcome)
            self.status_var.set(self.controller.card().title + ".")
            self.refresh_all()
            self._after_inspection()

        self.runner.run(lambda: run_inspection(path, mark), done)

    def _after_inspection(self) -> None:
        card = self.controller.card()
        if card.needs_marker:
            self.explicit_marker_flow()
        elif card.needs_mark:
            self.mark_dialog()

    def explicit_marker_flow(self) -> None:
        answer = self.dialogs.explicit_marker_dialog(self.controller.card().text)
        if answer == "open":
            self.open_model_in_word()
        elif answer == "retry":
            self.reinspect()

    @_idle_only
    def mark_dialog(self) -> None:
        try:
            blocks = self.controller.list_blocks()
        except UserError as error:
            self.dialogs.error(error.title, error.message)
            return
        choice = self.dialogs.mark_dialog(blocks)
        if choice is None:
            return
        try:
            self.controller.set_mark(choice.path, choice.mode, choice.through)
        except UserError as error:
            self.dialogs.error(error.title, error.message)
            return
        self.status_var.set("Posição marcada: as questões entrarão onde você indicou.")
        self.refresh_all()

    @_idle_only
    def clear_mark(self) -> None:
        self.controller.clear_mark()
        self.refresh_all()

    def view_removed(self) -> None:
        blocks = self.controller.removed_summaries()
        self.dialogs.show_blocks(
            "O que será substituído",
            "Estes blocos do modelo (as questões de exemplo) serão trocados pelas questões da prova; "
            "o que vem antes e depois fica como está.",
            blocks,
        )

    @_idle_only
    def add_to_library(self) -> None:
        path = self.controller.model_path
        if path is None:
            return
        name = self.dialogs.ask_text("Adicionar à biblioteca", "Nome do modelo:", path.stem)
        if not name:
            return
        try:
            model = self.controller.library.add(path, name)
        except ValueError as error:
            self.dialogs.error("Não foi possível adicionar", str(error))
            return
        self.status_var.set(f"Modelo {model.name!r} guardado na biblioteca.")
        self.refresh_model_choices()
        self.use_model(str(model.path), label=model.name)

    @_idle_only
    def remove_from_library(self) -> None:
        name = self._library_name()
        if name is None:
            return
        if not self.dialogs.confirm(
            "Remover da biblioteca",
            f"Remover o modelo {name!r} da biblioteca? A cópia da biblioteca será apagada; o arquivo original "
            "que você adicionou não é tocado.",
        ):
            return
        try:
            self.controller.library.remove(name)
        except ValueError as error:
            self.dialogs.error("Não foi possível remover", str(error))
            return
        self.controller.set_model(None)
        self.model_var.set(NO_MODEL_LABEL)
        self._model_choice_before = NO_MODEL_LABEL
        self.status_var.set(f"Modelo {name!r} removido da biblioteca.")
        self.refresh_all()

    def _library_name(self) -> str | None:
        path = self.controller.model_path
        if path is None:
            return None
        found = next((m for m in self.controller.library.list() if m.path == path), None)
        return found.name if found else None

    def open_model_in_word(self) -> None:
        path = self.controller.model_path
        if path is None:
            return
        try:
            self.opener(str(path))
        except OSError as error:
            self.dialogs.error("Não foi possível abrir o modelo", f"O Windows não conseguiu abrir o modelo ({error}).")

    def _on_field_changed(self, name: str, var: tk.StringVar) -> None:
        self.controller.set_field(name, var.get())

    @_idle_only(revert="refresh_fields")
    def on_use_today(self) -> None:
        self.controller.set_use_today(self.use_today_var.get())
        self.refresh_fields()
        self.controller.remember_model()

    def refresh_model_card(self) -> None:
        card = self.controller.card()
        background, text_color = card_colors(self.mode, card.level)
        border = {"ok": "#2e7d32", "info": "#1565c0", "warning": "#b26a00", "error": "#c62828"}.get(card.level, "#9e9e9e")
        self.card.config(background=background, highlightbackground=border, highlightcolor=border)
        self.card_title.config(text=card.title, background=background, foreground=text_color)
        self.card_text.config(text=card.text, background=background, foreground=text_color)
        self.card_buttons.config(background=background)
        for button in self._card_buttons:
            button.grid_forget()
        shown = []
        if card.can_view_removed:
            shown.append(self.view_removed_button)
        if card.can_mark:
            if card.needs_mark:
                label = "Marcar onde inserir…"
            else:
                label = "Alterar a marcação…" if card.can_clear_mark else "Prefiro marcar eu mesmo…"
            self.mark_button.config(text=label)
            shown.append(self.mark_button)
        if card.can_clear_mark:
            shown.append(self.clear_mark_button)
        if card.needs_marker:
            shown += [self.marker_open_button, self.marker_retry_button]
        for column, button in enumerate(shown):
            button.grid(row=0, column=column, padx=(0, 8))
        has_model = self.controller.has_model()
        in_library = self._library_name() is not None
        self.open_word_button.config(state="normal" if has_model else "disabled")
        self.add_library_button.config(state="normal" if has_model and not in_library and not self._busy else "disabled")
        self.remove_library_button.config(state="normal" if in_library and not self._busy else "disabled")

    def refresh_fields(self) -> None:
        enabled = self.controller.enabled_fields()
        has_model = self.controller.has_model()
        for name, entry in self.field_widgets.items():
            on = name in enabled
            var = self.field_vars[name]
            wanted = self.controller.model.fields.get(name, "")
            if var.get() != wanted:
                var.set(wanted)
            today = name == "data" and self.controller.model.use_today
            entry.config(state="normal" if on and not today else "disabled")
        self.use_today_var.set(self.controller.model.use_today)
        self.today_check.config(state="normal" if "data" in enabled else "disabled")
        if not has_model:
            self.fields_hint.config(text="Escolha um modelo para preencher os campos.")
        elif self.controller.inspecting():
            self.fields_hint.config(text="Lendo o modelo…")
        elif not enabled:
            self.fields_hint.config(text="Este modelo não tem campos ({docente}, {turma}…): nada a preencher.")
        else:
            self.fields_hint.config(text="Só os campos que o modelo contém ficam habilitados. Um campo em branco sai vazio, com aviso.")


    def _build_export_tab(self) -> None:
        tab = self.tab_export
        tab.columnconfigure(0, weight=1)
        ttk.Label(tab, text="Exportar", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        options = self.controller.options
        self.word_var = tk.BooleanVar(value=options.word)
        self.pdf_var = tk.BooleanVar(value=options.pdf)
        self.json_var = tk.BooleanVar(value=options.json)
        self.figures_var = tk.BooleanVar(value=options.figures)
        self.preamble_var = tk.BooleanVar(value=options.include_preamble)
        self.columns_var = tk.StringVar()
        self.math_var = tk.StringVar()

        formats = ttk.LabelFrame(tab, text="Formatos", padding=10)
        formats.grid(row=1, column=0, sticky="ew", pady=8)
        self.word_check = ttk.Checkbutton(formats, text="Word (.docx)", variable=self.word_var, command=self.on_options_changed)
        self.word_check.grid(row=0, column=0, padx=(0, 16))
        self.pdf_check = ttk.Checkbutton(formats, text="PDF (.pdf)", variable=self.pdf_var, command=self.on_options_changed)
        self.pdf_check.grid(row=0, column=1, padx=(0, 16))
        self.json_check = ttk.Checkbutton(formats, text="JSON (.json)", variable=self.json_var, command=self.on_options_changed)
        self.json_check.grid(row=0, column=2)
        self.pdf_hint = ttk.Label(formats, style="Muted.TLabel", wraplength=900)
        self.pdf_hint.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        layout = ttk.LabelFrame(tab, text="Layout", padding=10)
        layout.grid(row=2, column=0, sticky="ew")
        layout.columnconfigure(3, weight=1)
        ttk.Label(layout, text="Colunas:").grid(row=0, column=0, padx=(0, 6), pady=3, sticky="w")
        self.columns_box = ttk.Combobox(layout, textvariable=self.columns_var, state="readonly", width=14)
        self.columns_box.grid(row=0, column=1, padx=(0, 20), sticky="w")
        self.columns_box.bind("<<ComboboxSelected>>", lambda _e: self.on_columns_chosen())
        ttk.Label(layout, text="Fórmulas:").grid(row=0, column=2, padx=(0, 6), sticky="w")
        self.math_box = ttk.Combobox(layout, textvariable=self.math_var, values=list(MATH_CHOICES), state="readonly", width=14)
        self.math_box.grid(row=0, column=3, sticky="w")
        self.math_box.bind("<<ComboboxSelected>>", lambda _e: self.on_math_chosen())
        self.figures_check = ttk.Checkbutton(layout, text="Figuras como imagem", variable=self.figures_var, command=self.on_options_changed)
        self.figures_check.grid(row=1, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(layout, text="Numeração: os exercícios saem renumerados a partir de 1, e as alternativas em a), b), c)…", style="Muted.TLabel").grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(3, 0)
        )
        self.preamble_check = ttk.Checkbutton(
            layout, text="Incluir o texto introdutório do documento original", variable=self.preamble_var, command=self.on_options_changed
        )
        self.preamble_check.grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.math_help = ttk.Label(layout, text=MATH_HELP + " " + FIGURES_HELP, style="Muted.TLabel", wraplength=900)
        self.math_help.grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))

        folder = ttk.LabelFrame(tab, text="Pasta de saída", padding=10)
        folder.grid(row=3, column=0, sticky="ew", pady=8)
        folder.columnconfigure(0, weight=1)
        self.folder_var = tk.StringVar()
        ttk.Entry(folder, textvariable=self.folder_var, state="readonly", style=PLAIN_ENTRY).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(folder, text="Escolher pasta…", command=self.choose_folder).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(folder, text="Ao lado do arquivo", command=self.reset_folder).grid(row=0, column=2)

        actions = ttk.Frame(tab)
        actions.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        actions.columnconfigure(3, weight=1)
        self.generate_button = ttk.Button(actions, text="Gerar", command=self.generate, style="Accent.TButton")
        self.generate_button.grid(row=0, column=0, padx=(0, 12))
        self.open_file_button = ttk.Button(actions, text="Abrir arquivo", command=self.open_result_file, state="disabled")
        self.open_file_button.grid(row=0, column=1, padx=(0, 8))
        self.open_folder_button = ttk.Button(actions, text="Abrir pasta", command=self.open_result_folder, state="disabled")
        self.open_folder_button.grid(row=0, column=2)
        ttk.Label(tab, textvariable=self.reason_var, wraplength=900, justify="left", foreground="#b26a00").grid(row=5, column=0, sticky="w", pady=(8, 0))
        self.result_var = tk.StringVar(value="")
        ttk.Label(tab, textvariable=self.result_var, wraplength=900, justify="left").grid(row=6, column=0, sticky="w", pady=(4, 0))
        self._busy_widgets.append(self.generate_button)

    @_idle_only(revert="refresh_export")
    def on_options_changed(self) -> None:
        options = self.controller.options
        options.word, options.pdf, options.json = self.word_var.get(), self.pdf_var.get(), self.json_var.get()
        options.figures, options.include_preamble = self.figures_var.get(), self.preamble_var.get()
        self.controller.save_preferences()
        self.refresh_export()

    @_idle_only(revert="refresh_export")
    def on_columns_chosen(self) -> None:
        self.controller.set_columns_choice(self.columns_var.get())
        self.controller.save_preferences()

    @_idle_only(revert="refresh_export")
    def on_math_chosen(self) -> None:
        self.controller.set_math_choice(self.math_var.get())
        self.controller.save_preferences()

    @_idle_only
    def choose_folder(self) -> None:
        folder = self.dialogs.choose_directory(self.controller.output_directory())
        if folder:
            self.controller.options.output_dir = folder
            self.controller.save_preferences()
            self.refresh_export()

    @_idle_only
    def reset_folder(self) -> None:
        self.controller.options.output_dir = None
        self.controller.save_preferences()
        self.refresh_export()

    def refresh_export(self) -> None:
        options = self.controller.options
        for var, value in ((self.word_var, options.word), (self.pdf_var, options.pdf), (self.json_var, options.json),
                           (self.figures_var, options.figures), (self.preamble_var, options.include_preamble)):
            var.set(value)
        self.columns_box.config(values=self.controller.columns_choices())
        self.columns_var.set(self.controller.columns_choice())
        self.math_var.set(self.controller.math_choice())
        pdf_ok = self.controller.pdf_available()
        self.pdf_check.config(state="normal" if pdf_ok else "disabled")
        hint = self.controller.pdf_unavailable_text()
        self.pdf_hint.config(text="" if pdf_ok else hint[:1].upper() + hint[1:])
        if not pdf_ok and options.pdf:
            options.pdf = False
            self.pdf_var.set(False)
        if self.controller.has_model():
            self.preamble_check.grid()
        else:
            self.preamble_check.grid_remove()
        self.folder_var.set(self.controller.output_directory() + ("" if options.output_dir else "  (ao lado do arquivo)"))
        ok, reason = self.controller.can_generate()
        busy = bool(self._busy)
        self.generate_button.config(state="normal" if ok and not busy else "disabled")
        self.reason_var.set("" if ok else reason)

    def generate(self) -> None:
        if self._busy:
            return
        ok, reason = self.controller.can_generate()
        if not ok:
            self.dialogs.error("Ainda não dá para gerar", reason)
            return
        self._begin_busy("Gerando…")

        def done(result, error) -> None:
            self._end_busy()
            if error is not None:
                self.status_var.set("Não foi possível gerar.")
                self._report_error(error, "Não foi possível gerar")
            else:
                self.last_result = result
                names = ", ".join(os.path.basename(f.path) for f in result.files)
                self.status_var.set(f"Pronto: {names}")
                self.result_var.set("Gerado em " + self.controller.output_directory() + ": " + names)
                self.open_file_button.config(state="normal")
                self.open_folder_button.config(state="normal")
            self.refresh_all()

        self.runner.run(self.controller.generate, done)

    def open_result_file(self) -> None:
        if self.last_result and self.last_result.files:
            self._open(self.last_result.files[0].path)

    def open_result_folder(self) -> None:
        if self.last_result and self.last_result.files:
            self._open(os.path.dirname(self.last_result.files[0].path))

    def _open(self, path: str) -> None:
        try:
            self.opener(path)
        except OSError as error:
            self.dialogs.error("Não foi possível abrir", f"O Windows não conseguiu abrir {path} ({error}).")


    def change_theme(self) -> None:
        choice = self.theme_var.get()
        self.mode = apply_theme(self.root, choice)
        self.controller.config.set_pref("theme", choice)
        self.controller.config.save()
        self.refresh_model_card()

    def toggle_warnings(self) -> None:
        self._warnings_open = not self._warnings_open
        if self._warnings_open:
            self.warnings_body.grid(row=1, column=0, sticky="ew")
        else:
            self.warnings_body.grid_remove()
        self.refresh_warnings()

    def warnings_list(self) -> list[str]:
        note = gui_theme.theme_note()
        return [*self.controller.warnings(), *([note] if note else [])]

    def refresh_warnings(self) -> None:
        warnings = self.warnings_list()
        arrow = "▾" if self._warnings_open else "▸"
        self.warnings_button.config(text=f"{arrow} Avisos ({len(warnings)})")
        _set_text(self.warnings_text, "\n\n".join(f"• {w}" for w in warnings) or "(nenhum aviso)", muted=not warnings)

    def _begin_busy(self, text: str) -> None:
        self._busy += 1
        self.status_var.set(text)
        self.progress.grid()
        self.progress.start(12)
        for widget in self._busy_widgets:
            widget.config(state="disabled")
        self.root.config(cursor="watch")

    def _end_busy(self) -> None:
        self._busy = max(self._busy - 1, 0)
        if self._busy == 0:
            self.progress.stop()
            self.progress.grid_remove()
            self.root.config(cursor="")
            for widget in self._busy_widgets:
                widget.config(state="readonly" if isinstance(widget, ttk.Combobox) else "normal")
            self.refresh_all()

    def refresh_all(self) -> None:
        self.refresh_files()
        self.refresh_table()
        self.refresh_order()
        self.refresh_model_choices()
        self.refresh_model_card()
        self.refresh_fields()
        self.refresh_export()
        self.refresh_warnings()


    def _report_error(self, error: BaseException, fallback_title: str) -> None:
        if isinstance(error, UserError):
            self.dialogs.error(error.title, error.message)
            return
        log_path = self._write_log(type(error), error, error.__traceback__)
        detail = f"\n\nDetalhes gravados em:\n{log_path}" if log_path else ""
        self.dialogs.error(fallback_title, f"{friendly_message(error, '')}{detail}")

    def _on_callback_exception(self, exc_type, exc_value, exc_traceback) -> None:
        log_path = self._write_log(exc_type, exc_value, exc_traceback)
        detail = f"\n\nDetalhes gravados em:\n{log_path}" if log_path else ""
        self.dialogs.error("Erro inesperado", f"{exc_type.__name__}: {exc_value}{detail}")

    @staticmethod
    def _write_log(exc_type, exc_value, exc_traceback) -> Path | None:
        try:
            path = Path(tempfile.gettempdir()) / LOG_NAME
            with path.open("a", encoding="utf-8") as log:
                log.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
                log.write("".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))
            return path
        except Exception:
            return None


def _attach_parent_console() -> None:
    if sys.platform != "win32" or (sys.stdout is not None and sys.stderr is not None):
        return
    try:
        import ctypes

        if ctypes.windll.kernel32.AttachConsole(-1):
            sys.stdout = sys.stderr = open(
                "CONOUT$", "w", encoding="ascii", errors="backslashreplace"
            )
    except Exception:
        pass


SELF_TEST_COLUMNS = (1, 2)


def _counts(payload: dict) -> tuple[int, int, int]:
    return len(payload["exercises"]), count_equations(payload), count_images(payload)


def _export_round_trip(document, columns: int, folder: Path) -> tuple[int, int, int]:
    path = folder / f"self_test_{columns}col.docx"
    write_docx(document, path, ExamLayout(columns=columns))
    return _counts(document_to_dict(run_file(path)))


def _default_export(document):
    if all(exercise.kind.value != "solution" for exercise in document.exercises):
        return document
    return replace(document, exercises=[e for e in document.exercises if e.kind.value != "solution"])


def _round_trip_matches(source_format: str, expected: tuple[int, int, int], got: tuple[int, int, int]) -> bool:
    if source_format == "pdf":
        return got[0] >= expected[0] and got[1] == expected[1] and got[2] >= expected[2]
    return got == expected


def _all_round_trips(document, folder: Path) -> dict[int, tuple[int, int, int]]:
    return {
        columns: _export_round_trip(document, columns, folder)
        for columns in SELF_TEST_COLUMNS
    }


def run_self_test(path: str, output_dir: str | None = None) -> int:
    try:
        document = run_file(path)
        payload = document_to_dict(document)
        view = build_view(payload)
        exercises, equations, images = _counts(payload)
        files = len(view.images)
        decoded = sum(1 for data in view.images.values() if render_image(data) is not None)

        exported = _default_export(document)
        expected = _counts(document_to_dict(exported))
        if output_dir is None:
            with tempfile.TemporaryDirectory(prefix="exercise_formatter_self_test_") as folder:
                round_trips = _all_round_trips(exported, Path(folder))
        else:
            round_trips = _all_round_trips(exported, Path(output_dir))
        for columns, counts in round_trips.items():
            if not _round_trip_matches(payload["source_format"], expected, counts):
                raise RuntimeError(
                    f"a ida e volta da exportacao em {columns} coluna(s) nao bate com o "
                    f"original: esperado {expected[0]}/{expected[1]}/{expected[2]} "
                    f"(exercicio/equacao/imagem), obtido {counts[0]}/{counts[1]}/{counts[2]}"
                )

        root = tk.Tk()
        try:
            root.withdraw()
            root.update()
            tk_version = root.tk.call("info", "patchlevel")
        finally:
            root.destroy()
    except Exception:
        print(f"self-test FALHOU ({path}):")
        print(traceback.format_exc())
        return 1
    volta = ", ".join(
        f"{columns} coluna(s): {a}/{b}/{c}" for columns, (a, b, c) in round_trips.items()
    )
    print(
        f"self-test OK: {payload['source_format']}, {exercises} exercicio(s), "
        f"{equations} equacao(oes), {images} imagem(ns) em {files} arquivo(s), "
        f"{decoded} decodificada(s), Tcl/Tk {tk_version}, "
        f"ida e volta (exercicio/equacao/imagem) {volta}, 0 erros"
    )
    return 0


def _print_utf8(text: str) -> None:
    stream = sys.stdout
    if stream is None:
        return
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass
    try:
        print(text)
        stream.flush()
    except (OSError, ValueError):
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
        except (OSError, ValueError):
            pass


def _ascii(text: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def run_self_test_pdf(path: str, output_dir: str | None = None) -> int:
    soffice = find_soffice()
    if soffice is None:
        print("self-test-pdf INDISPONIVEL: " + _ascii(unavailable_message()))
        return 2
    try:
        document = _default_export(run_file(path))
        sizes = {}
        if output_dir is None:
            with tempfile.TemporaryDirectory(prefix="exercise_formatter_self_test_pdf_") as folder:
                sizes = _pdf_round(document, Path(folder))
        else:
            sizes = _pdf_round(document, Path(output_dir))
    except Exception:
        print(f"self-test-pdf FALHOU ({path}):")
        print(traceback.format_exc())
        return 1
    detail = ", ".join(f"{columns} coluna(s): {size} bytes" for columns, size in sizes.items())
    print(f"self-test-pdf OK: conversor {_ascii(str(soffice))}, {detail}")
    return 0


def _pdf_round(document, folder: Path) -> dict[int, int]:
    folder.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for columns in SELF_TEST_COLUMNS:
        target = folder / f"self_test_{columns}col.pdf"
        write_pdf(document, target, ExamLayout(columns=columns))
        data = target.read_bytes()
        if not data.startswith(b"%PDF-"):
            raise RuntimeError(f"o arquivo de {columns} coluna(s) nao e um PDF")
        sizes[columns] = len(data)
    return sizes


def main(argv: list[str] | None = None) -> int:
    _attach_parent_console()
    parser = argparse.ArgumentParser(prog="python -m exercise_formatter.gui", add_help=True)
    parser.add_argument("--self-test", metavar="ARQUIVO", help=argparse.SUPPRESS)
    parser.add_argument("--self-test-dir", metavar="PASTA", help=argparse.SUPPRESS)
    parser.add_argument("--self-test-pdf", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--gui-selftest", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--licenses", action="store_true", help="imprime os avisos de terceiros e a licença AGPL v3 e sai"
    )
    args = parser.parse_args(argv)

    if args.licenses:
        _print_utf8(full_text())
        return 0

    if args.gui_selftest:
        from exercise_formatter.gui_selftest import run_gui_selftest

        return run_gui_selftest()

    if args.self_test:
        code = run_self_test(args.self_test, args.self_test_dir)
        if code == 0 and args.self_test_pdf:
            code = run_self_test_pdf(args.self_test, args.self_test_dir)
        return code

    enable_dpi_awareness()
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
