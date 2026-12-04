"""Regras de arquitetura entre ``extraction`` e ``parsing``, verificadas no
código-fonte por análise estática (``ast``), como em
``test_gui_architecture.py``.

``extraction`` não pode importar de ``parsing`` (README, seção
"Arquitetura"): os dois só se encontram no ``pipeline``. A remontagem de
parágrafo de PDF precisa dos mesmos regex de marcador que o parser usa,
e por isso eles moraram para ``exercise_formatter.patterns``, um módulo
neutro que não pertence a nenhuma das duas camadas — este arquivo também
confere que ele continua neutro (sem importar nada do pacote).
"""

import ast
from pathlib import Path

SRC = Path(__file__).parent.parent.parent / "src" / "exercise_formatter"
PACKAGE = "exercise_formatter"


def _imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def _package_imports_of(path: Path) -> set[str]:
    return {m for m in _imports_of(path) if m == PACKAGE or m.startswith(PACKAGE + ".")}


def test_extraction_does_not_import_parsing():
    for path in (SRC / "extraction").rglob("*.py"):
        forbidden = {
            m
            for m in _package_imports_of(path)
            if m == f"{PACKAGE}.parsing" or m.startswith(f"{PACKAGE}.parsing.")
        }
        assert not forbidden, f"{path.relative_to(SRC)} importa {forbidden} (de parsing/)"


def test_shared_patterns_module_is_pure():

    imports = _package_imports_of(SRC / "patterns.py")
    assert imports == set(), f"patterns.py importa {imports} do pacote"
