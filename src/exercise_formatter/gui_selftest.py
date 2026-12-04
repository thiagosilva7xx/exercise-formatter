from __future__ import annotations

import tempfile
import threading
import time
import tkinter as tk
import traceback
import zipfile
from datetime import date
from pathlib import Path

import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from exercise_formatter.gui import App, BackgroundRunner, DeferredRunner, ImmediateRunner, _ascii
from exercise_formatter.gui_config import ConfigStore, ModelLibrary
from exercise_formatter.gui_controller import CHOOSE_FILE_LABEL, NO_MODEL_LABEL, Controller
from exercise_formatter.gui_dialogs import MarkChoice, ScriptedDialogs

TODAY = date(2026, 3, 9)
DOCENTE = "Profa. Autoteste"

EXAM_TEXT = """PROVA DE TESTE

1. Quanto vale 1 + 1?
a) um
b) dois
c) tres

2. Qual é a capital do Brasil?
a) Brasília
b) Lisboa
c) Madri

3. Quanto vale 3 x 3?
a) seis
b) nove
c) doze
"""

TEXT_BOX = (
    f'<w:r {nsdecls("w")} xmlns:v="urn:schemas-microsoft-com:vml"><w:pict>'
    '<v:shape id="caixa1" style="width:300pt;height:150pt"><v:textbox><w:txbxContent>'
    "<w:p><w:r><w:t>1. Quanto vale 1 + 1?</w:t></w:r></w:p>"
    "<w:p><w:r><w:t>a) um</w:t></w:r></w:p><w:p><w:r><w:t>b) dois</w:t></w:r></w:p>"
    "</w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
)


class SelfTestFailure(AssertionError):
    """A falha de uma etapa do autoteste da janela."""
    pass


def _check(condition: bool, what: str) -> None:
    if not condition:
        raise SelfTestFailure(what)


def _example_questions(document, count: int = 2) -> None:
    for number in range(1, count + 1):
        document.add_paragraph(f"{number}. Quanto vale {number} + {number}?")
        document.add_paragraph("a) um")
        document.add_paragraph("b) dois")


def _build_models(folder: Path) -> dict[str, Path]:
    paths = {name: folder / f"modelo_{name}.docx" for name in ("marcador", "detectado", "tabela", "caixa")}

    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "Prof. {docente} - Turma {turma}"
    document.add_paragraph("PROVA BIMESTRAL")
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Boa prova!")
    document.save(str(paths["marcador"]))

    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph("Responda com atenção.")
    document.add_paragraph("")
    _example_questions(document, 3)
    document.add_paragraph("")
    document.add_paragraph("Boa prova!")
    document.save(str(paths["detectado"]))

    document = docx.Document()
    document.add_paragraph("PROVA")
    table = document.add_table(1, 1)
    cell = table.cell(0, 0)
    cell.paragraphs[0].text = "1. Quanto vale 1 + 1?"
    cell.add_paragraph("a) um")
    cell.add_paragraph("b) dois")
    document.add_paragraph("Fim.")
    document.save(str(paths["tabela"]))

    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph()._p.append(parse_xml(TEXT_BOX))
    document.save(str(paths["caixa"]))
    return paths


def _build_formatted_exam(path: Path) -> Path:
    document = docx.Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("1. ")
    paragraph.add_run("Quanto vale 2 + 2?").bold = True
    document.add_paragraph("a) tres")
    alternative = document.add_paragraph()
    alternative.add_run("b) ")
    alternative.add_run("quatro").italic = True
    document.save(str(path))
    return path


def _explicit(paragraph, tag: str) -> list[str]:
    from docx.oxml.ns import qn

    found = []
    for run in paragraph.runs[1:]:
        node = None if run._r.rPr is None else run._r.rPr.find(qn(tag))
        if node is not None:
            found.append(node.get(qn("w:val"), "true"))
    return found


def _docx_text(path: str) -> str:
    with zipfile.ZipFile(path) as archive:
        return " ".join(archive.read(name).decode("utf-8", "ignore") for name in archive.namelist() if name.endswith(".xml"))


def _check_close_with_a_running_task(controller: Controller) -> None:
    other = tk.Tk()
    other.withdraw()
    errors: list = []
    started, release = threading.Event(), threading.Event()

    def slow(path):
        started.set()
        release.wait(10)
        raise RuntimeError("falha depois de a janela fechar")

    controller.load_file = slow
    window = App(other, controller, ScriptedDialogs(), BackgroundRunner(other), theme="claro")
    other.report_callback_exception = lambda *info: errors.append(info)
    window.open_path("qualquer.txt")
    _check(started.wait(10), "a tarefa de fundo começou")
    window.on_close()
    release.set()
    time.sleep(0.3)
    _check(not errors and window.runner.closed, f"fechar com tarefa pendente não levanta nada: {errors}")
    _check(
        not [t for t in threading.enumerate() if t is not threading.main_thread() and t.is_alive() and not t.daemon],
        "nenhum fio de fundo mantém o processo vivo",
    )


def _walk(root: tk.Tk, folder: Path) -> list[str]:
    steps: list[str] = []
    config_dir = folder / "config"
    output = folder / "saida"
    exam = folder / "prova_autoteste.txt"
    exam.write_text(EXAM_TEXT, encoding="utf-8")
    models = _build_models(folder)

    def new_controller() -> Controller:
        return Controller(ConfigStore(config_dir), ModelLibrary(config_dir / "modelos"), today=TODAY)

    controller = new_controller()
    dialogs = ScriptedDialogs({
        "open_file": [str(exam)],
        "ask_text": ["Modelo do autoteste"],
        "confirm": [True],
        "choose_directory": [str(output)],
    })
    opened: list[str] = []
    app = App(root, controller, dialogs, ImmediateRunner(), opener=opened.append, theme="claro")

    def pass_step(name: str) -> None:
        steps.append(name)

    app.choose_file()
    _check(len(controller.rows()) == 3 and controller.included_count() == 3, "carregar a prova de teste (3 exercícios)")
    app.select_none()
    app._on_files_click_row(1)
    _check(controller.included_count() == 0 and app.generate_button.instate(["disabled"]), "desmarcar tudo desabilita o Gerar")
    app._on_files_click_row(1)
    app.select_all()
    _check(controller.included_count() == 3 and not app.generate_button.instate(["disabled"]), "marcar tudo habilita o Gerar")
    pass_step("arquivo e exercícios")

    app.choose_folder()
    _check(controller.output_directory() == str(output), "escolher a pasta de saída")

    app.generate()
    first = controller.planned_files()[0].path
    _check(Path(first).is_file() and not dialogs.errors, "gerar o Word sem modelo")
    _check(app.open_file_button.instate(["!disabled"]), "Abrir arquivo habilitado depois de gerar")
    app.open_result_file()
    app.open_result_folder()
    _check(len(opened) == 2, "Abrir arquivo e Abrir pasta chamam o sistema")
    pass_step("sem modelo")

    def choose_model(path: Path) -> None:
        dialogs.answers["open_file"] = [str(path)]
        app.model_var.set(CHOOSE_FILE_LABEL)
        app.on_model_chosen()

    choose_model(models["marcador"])
    card = controller.card()
    _check(card.status == "explicit_marker" and card.level == "ok", "estado: marcador encontrado")
    _check(controller.enabled_fields() == {"docente", "turma"}, "campos habilitados são só os que o modelo tem")
    _check(app.field_widgets["docente"].instate(["!disabled"]) and app.field_widgets["cidade"].instate(["disabled"]), "formulário de campos")
    app.field_vars["docente"].set(DOCENTE)
    app.generate()
    marked = controller.planned_files()[0].path
    _check(DOCENTE in _docx_text(marked) and not dialogs.errors, "o campo preenchido entra no cabeçalho")
    pass_step("modelo com marcador e campos")

    choose_model(models["detectado"])
    card = controller.card()
    _check(card.status == "auto_detected" and card.can_view_removed, "estado: posição detectada")
    app.view_removed()
    _check(dialogs.calls[-1][0] == "show_blocks", "ver o que será substituído")
    dialogs.answers["mark_dialog"] = [MarkChoice("1", "before")]
    app.mark_dialog()
    _check(controller.card().title == "Posição marcada por você" and controller.can_generate()[0], "marcar por conta própria")
    app.clear_mark()
    _check(controller.card().status == "auto_detected", "voltar à detecção automática")
    pass_step("posição detectada e marcação")

    dialogs.answers["mark_dialog"] = [None, MarkChoice("1/0/0/0", "replace")]
    choose_model(models["tabela"])
    _check(controller.card().needs_mark and not controller.can_generate()[0], "estado: falta marcar o lugar")
    _check(app.generate_button.instate(["disabled"]), "o Gerar fica desabilitado até marcar")
    app.mark_dialog()
    _check(controller.can_generate()[0] and not app.generate_button.instate(["disabled"]), "marcar libera o Gerar")
    app.generate()
    _check(Path(controller.planned_files()[0].path).is_file() and not dialogs.errors, "gerar com a marcação do professor")
    pass_step("falta marcar o lugar")

    dialogs.answers["explicit_marker_dialog"] = ["cancel", "open", "retry", "cancel"]
    choose_model(models["caixa"])
    _check(controller.card().needs_marker and app.generate_button.instate(["disabled"]), "estado: falta o marcador")
    app.explicit_marker_flow()
    _check(opened[-1] == str(models["caixa"]), "abrir o modelo no Word")
    app.explicit_marker_flow()
    _check(controller.card().needs_marker, "continua pedindo o marcador enquanto o modelo não tem")
    pass_step("falta o marcador")

    choose_model(models["marcador"])
    app.add_to_library()
    _check([m.name for m in controller.library.list()] == ["Modelo do autoteste"], "adicionar à biblioteca")
    _check("Modelo do autoteste" in controller.choice_labels(), "o seletor lista o modelo da biblioteca")
    app.model_var.set(NO_MODEL_LABEL)
    app.on_model_chosen()
    _check(not controller.has_model() and controller.card().level == "none", "voltar a sem modelo")
    app.model_var.set("Modelo do autoteste")
    app.on_model_chosen()
    _check(controller.card().status == "explicit_marker", "escolher o modelo da biblioteca")
    app.remove_from_library()
    _check(controller.library.list() == [] and models["marcador"].is_file(), "remover da biblioteca (o original fica)")
    pass_step("biblioteca")

    formatted = _build_formatted_exam(folder / "prova_formatada.docx")
    app.files_tree.selection_set("1")
    app.remove_selected_file()
    dialogs.answers["open_file"] = [str(formatted)]
    app.choose_file()
    app.table.selection_set("2:0")
    app.root.update()
    _check([app.parts_tree.set(i, "parte") for i in app.parts_tree.get_children()] == ["Enunciado", "A)", "B)"], "as partes do exercício")
    _check(not app.part_checks["is_bold"].instate(["disabled"]) and app.part_checks["is_italic"].instate(["disabled"]), "controles só do que a parte tem")
    app.part_vars["is_bold"].set(False)
    app.toggle_part_formatting("is_bold")
    app.generate()
    document = docx.Document(app.last_result.files[0].path)
    statement = next(p for p in document.paragraphs if p.text.startswith("1."))
    alternative = next(p for p in document.paragraphs if p.text.startswith("b)"))
    _check(_explicit(statement, "w:b") == ["0"], "o negrito do enunciado saiu do Word")
    _check(_explicit(alternative, "w:i") == ["true"], "o itálico da alternativa b) continua no Word")
    pass_step("formatação por parte")

    def widget_count(widget: tk.Misc) -> int:
        return 1 + sum(widget_count(child) for child in widget.winfo_children())

    before = widget_count(root)
    for index in (1, 2, 3, 0, 3, 1, 2, 0):
        app.notebook.select(index)
        root.update()
        _check(widget_count(root) == before, f"a aba {index + 1} criou controles ao ser mostrada")
        shown = [i for i, tab in enumerate(app.tabs) if tab.winfo_manager()]
        _check(shown == [index], f"só a aba {index + 1} fica à mostra (à mostra: {shown})")
    pass_step("troca de abas")

    real_runner, app.runner = app.runner, DeferredRunner()
    dialogs.answers["open_file"] = [str(formatted), str(formatted)]
    asked = len([call for call in dialogs.calls if call[0] == "open_file"])
    app.choose_file()
    app.choose_file()
    _check(len(app.runner.queue) == 1, "a segunda leitura, com a primeira em andamento, foi ignorada")
    _check(len([call for call in dialogs.calls if call[0] == "open_file"]) == asked + 1, "o diálogo não abriu de novo enquanto ocupado")
    app.runner.flush()
    _check(app._busy == 0 and not dialogs.errors, "a leitura terminou e a janela voltou a ficar livre")
    app.runner = real_runner
    pass_step("duas leituras seguidas")

    _check_close_with_a_running_task(new_controller())
    pass_step("fechar com tarefa pendente")

    again = new_controller()
    again.set_model(models["marcador"])
    _check(again.model.fields.get("docente") == DOCENTE, "o campo preenchido é lembrado por modelo")
    again.set_model(models["tabela"])
    _check(again.model.mark is not None and again.model.mark.path == "1/0/0/0", "a marcação é lembrada por modelo")
    _check(again.config.recents == [str(formatted), str(exam)], "os recentes são lembrados")
    pass_step("configuração lembrada")

    _check(not dialogs.errors, f"nenhum erro inesperado: {dialogs.errors}")
    root.update()
    return steps


def run_gui_selftest() -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="exercise_formatter_gui_selftest_") as folder:
            root = tk.Tk()
            try:
                root.withdraw()
                steps = _walk(root, Path(folder))
            finally:
                root.destroy()
    except SelfTestFailure as failure:
        print(f"gui-selftest FALHOU: {_ascii(str(failure))}")
        return 1
    except Exception:
        print("gui-selftest FALHOU (erro inesperado):")
        print(traceback.format_exc())
        return 1
    print(f"gui-selftest OK: {len(steps)} etapas ({_ascii(', '.join(steps))}), 0 erros")
    return 0
