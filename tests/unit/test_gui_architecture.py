"""Regras de arquitetura da interface gráfica, verificadas no código-fonte.

A GUI é uma camada de entrada como a CLI: fala só com o ``pipeline``. Estes
testes leem os imports por análise estática (``ast``), então rodam sem abrir
janela e sem exigir o Tkinter.
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent.parent / "src" / "exercise_formatter"
PACKAGE = "exercise_formatter"


def _imports(filename: str) -> set[str]:

    tree = ast.parse((SRC / filename).read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def _package_imports(filename: str) -> set[str]:
    return {m for m in _imports(filename) if m == PACKAGE or m.startswith(PACKAGE + ".")}


def _is_pipeline(module: str) -> bool:
    return module == f"{PACKAGE}.pipeline" or module.startswith(f"{PACKAGE}.pipeline.")


def _is_output(module: str) -> bool:
    return module == f"{PACKAGE}.output" or module.startswith(f"{PACKAGE}.output.")


GUI_LAYER = ["gui.py", "gui_controller.py", "gui_dialogs.py", "gui_theme.py", "gui_tooltip.py", "gui_config.py", "gui_selftest.py"]


def _is_gui_sibling(module: str) -> bool:
    return module.startswith(f"{PACKAGE}.gui_") or module == f"{PACKAGE}.gui"


def _names_used_in(filenames) -> set[str]:
    return set().union(*(_names_used(f) for f in filenames))


def _attributes_used_in(filenames) -> set[str]:
    return set().union(*(_attributes_used(f) for f in filenames))


def _strings_in(filenames) -> list[str]:
    return [s for f in filenames for s in _string_constants(f)]


def _is_entry_dependency(module: str) -> bool:

    return _is_pipeline(module) or _is_output(module)


@pytest.mark.parametrize("filename", GUI_LAYER)
def test_the_gui_layer_imports_only_from_the_pipeline_the_output_and_its_own_modules(filename):

    for module in _package_imports(filename):
        assert _is_entry_dependency(module) or _is_gui_sibling(module), f"{filename} importa {module}"


@pytest.mark.parametrize("filename", GUI_LAYER)
def test_the_gui_layer_does_not_reach_into_the_inner_layers(filename):
    for forbidden in ("domain", "extraction", "parsing"):
        assert not any(
            m == f"{PACKAGE}.{forbidden}" or m.startswith(f"{PACKAGE}.{forbidden}.")
            for m in _package_imports(filename)
        ), forbidden


@pytest.mark.parametrize("filename", GUI_LAYER)
def test_the_gui_layer_does_not_import_the_cli(filename):
    assert f"{PACKAGE}.cli" not in _package_imports(filename)


@pytest.mark.parametrize("filename", ["gui_controller.py", "gui_config.py"])
def test_the_controller_and_the_config_have_no_tkinter_and_no_threads(filename):

    imported = _imports(filename)
    assert not any(m == "tkinter" or m.startswith("tkinter.") for m in imported)
    assert "queue" not in imported
    if filename == "gui_controller.py":
        assert "threading" not in imported
    else:
        assert "Thread(" not in (SRC / filename).read_text(encoding="utf-8")


def test_the_controller_does_not_import_the_window_or_the_dialogs():

    for module in _package_imports("gui_controller.py"):
        assert module not in (f"{PACKAGE}.gui", f"{PACKAGE}.gui_dialogs", f"{PACKAGE}.gui_theme"), module


def test_gui_model_is_pure():

    imported = _imports("gui_model.py")

    assert _package_imports("gui_model.py") == set()
    assert not any(m == "tkinter" or m.startswith("tkinter.") for m in imported)


def test_cli_imports_only_from_the_pipeline_and_the_output():

    for module in _package_imports("cli.py"):
        assert _is_entry_dependency(module), f"cli.py importa {module}"


def test_the_cli_does_not_reach_into_the_inner_layers():

    for forbidden in ("domain", "extraction", "parsing"):
        assert not any(
            m == f"{PACKAGE}.{forbidden}" or m.startswith(f"{PACKAGE}.{forbidden}.")
            for m in _package_imports("cli.py")
        ), forbidden




def _names_used(filename: str) -> set[str]:
    tree = ast.parse((SRC / filename).read_text(encoding="utf-8"))
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def _string_constants(filename: str) -> list[str]:

    tree = ast.parse((SRC / filename).read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def test_the_gui_takes_the_column_choice_from_the_model():

    from exercise_formatter.gui_model import COLUMN_CHOICES

    used = _names_used_in(["gui.py", "gui_controller.py"])
    assert {"COLUMN_CHOICES", "columns_from_choice"} <= used

    escritos = [s for s in _strings_in(["gui.py", "gui_controller.py"]) if s in COLUMN_CHOICES]
    assert escritos == [], escritos


def test_the_gui_takes_the_formatting_controls_from_the_model():

    from exercise_formatter.gui_model import (
        CHECKED_MARK,
        FORMATTING_FIELDS,
        FORMATTING_LABELS,
        UNAVAILABLE_MARK,
        UNCHECKED_MARK,
    )

    used = _names_used_in(["gui.py", "gui_controller.py"])
    assert {"ExamAssembly", "FORMATTING_FIELDS", "FORMATTING_LABELS"} <= used

    proibidos = {
        CHECKED_MARK,
        UNCHECKED_MARK,
        UNAVAILABLE_MARK,
        *FORMATTING_FIELDS,
        *FORMATTING_LABELS.values(),
    }
    escritos = [s for s in _strings_in(["gui.py", "gui_controller.py"]) if s in proibidos]
    assert escritos == [], escritos


def test_the_cli_knows_nothing_about_formatting_choices():

    assert "FormattingChoices" not in _names_used("cli.py")
    assert not any("strip" in s for s in _string_constants("cli.py"))
    assert "gui_model" not in " ".join(_imports("cli.py"))


def test_the_gui_takes_the_suggested_file_names_from_the_model():

    used = _names_used_in(["gui.py", "gui_controller.py"])
    assert {"default_export_name", "default_combined_word_name"} <= used


def test_cli_does_not_import_the_gui():
    assert not any("gui" in m for m in _package_imports("cli.py"))


@pytest.mark.parametrize("filename", ["gui_model.py", *GUI_LAYER])
def test_gui_files_have_no_parsing_regexes(filename):

    source = (SRC / filename).read_text(encoding="utf-8")

    assert "EXERCISE_PATTERNS" not in source
    assert "ALTERNATIVE_PATTERN" not in source
    assert "segment_exercises" not in source
    assert "parse_exercises" not in source


def test_pipeline_messages_is_the_single_home_of_the_hint_text():

    holders = [
        path.name
        for path in SRC.rglob("*.py")
        if "Experimente digitar os números" in path.read_text(encoding="utf-8")
    ]

    assert holders == ["messages.py"]




def _attributes_used(filename: str) -> set[str]:
    tree = ast.parse((SRC / filename).read_text(encoding="utf-8"))
    return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}


def test_the_gui_takes_inclusion_and_order_from_the_model():

    usados = _attributes_used_in(["gui.py", "gui_controller.py"])

    assert {
        "export_order",
        "move_up",
        "move_down",
        "toggle_included",
        "toggle_preamble",
        "included_preambles",
        "strip_formatting",
        "order_label",
    } <= usados


@pytest.mark.parametrize("filename", ["gui.py", "gui_controller.py"])
def test_the_gui_does_not_reorder_anything_itself(filename):

    fonte = (SRC / filename).read_text(encoding="utf-8")
    tree = ast.parse(fonte)

    chamadas = {
        node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    }
    assert not {"sort", "sorted", "reverse", "reversed"} & chamadas

    trocas = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Tuple)
        and all(isinstance(e, ast.Subscript) for e in node.targets[0].elts)
    ]
    assert trocas == []


def test_the_gui_model_reads_vertical_align_with_the_domain_values_without_importing_them():

    from exercise_formatter.domain.models import VerticalAlign
    from exercise_formatter.gui_model import _VERTICAL_ALIGN

    assert not _package_imports("gui_model.py")
    assert set(_VERTICAL_ALIGN.values()) == {v.value for v in VerticalAlign} - {
        VerticalAlign.BASELINE.value
    }
    escritos = _strings_in(["gui.py", "gui_controller.py"])
    assert "vertical_align" not in escritos
    assert not any(s in escritos for s in _VERTICAL_ALIGN.values())


@pytest.mark.parametrize(
    "filename",
    [
        "domain/models.py",
        "pipeline/json_export.py",
        "output/docx_writer.py",
        "gui_model.py",
        "gui.py",
        "gui_controller.py",
        "cli.py",
    ],
)
def test_the_inference_stays_between_the_extractor_and_the_parser(filename):

    assert "vertical_align_inferred" not in (SRC / filename).read_text(encoding="utf-8")


def test_the_gui_takes_the_pdf_decisions_from_the_model():

    used = _names_used_in(["gui.py", "gui_controller.py"])
    assert "default_combined_pdf_name" in used
    nomes = [s for s in _strings_in(["gui.py", "gui_controller.py"]) if s.endswith("_formatado.pdf") or s == "prova_montada.pdf"]
    assert nomes == [], nomes


@pytest.mark.parametrize("filename", ["cli.py", *GUI_LAYER, "gui_model.py"])
def test_only_the_output_layer_starts_processes(filename):

    assert "subprocess" not in _imports(filename)


def test_the_gui_and_the_cli_reach_the_converter_only_through_the_output_layer():
    for filename in ("gui.py", "cli.py"):
        assert f"{PACKAGE}.output.pdf_writer" in _package_imports(filename)
        assert all(_is_entry_dependency(m) or _is_gui_sibling(m) for m in _package_imports(filename))


def test_only_the_pdf_writer_and_the_llm_backend_start_processes():

    modulos = sorted(
        str(path.relative_to(SRC)).replace("\\", "/")
        for path in SRC.rglob("*.py")
        if "subprocess" in _imports(str(path.relative_to(SRC)))
    )

    assert modulos == ["output/pdf_writer.py", "pipeline/llm.py"]


def test_the_discarded_labels_of_the_gui_model_match_the_cli_message():

    from exercise_formatter.domain.models import DiscardedKind
    from exercise_formatter.gui_model import _DISCARDED_LABELS
    from exercise_formatter.pipeline.messages import _DISCARDED_LABELS as MESSAGE_LABELS

    assert _DISCARDED_LABELS == {kind.value: label for kind, label in MESSAGE_LABELS.items()}
    assert set(_DISCARDED_LABELS) == {kind.value for kind in DiscardedKind}
