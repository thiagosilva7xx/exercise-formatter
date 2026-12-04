"""Confere os comentários do código por tokenize e AST em src/, tools/, experiments/ e tests/.

Regras: sem comentário de linha inteira nem de fim de linha, exceto shebang, codificação, pragmas (# noqa, # type:, # pragma, # fmt:, # pylint:);
docstring só de módulo (curta) e de classe; função e método sem docstring. Sai com 1 se houver violação; --listar mostra as exceções aceitas.
Uso: python tools/verificar_comentarios.py [--listar] [--modulo-max N]"""

from __future__ import annotations

import ast
import io
import re
import subprocess
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASTAS = ("src", "tools", "experiments", "tests")
PERMITIDO = re.compile(r"#\s*(?:noqa|type:|pragma|fmt:|pylint:|-\*-)|#!|#\s*(?:coding[:=])")
MODULO_MAX = 12


def arquivos() -> list[Path]:
    saida = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
    return [ROOT / linha for linha in saida if linha and linha.split("/", 1)[0] in PASTAS]


def comentarios(texto: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    proibidos, aceitos = [], []
    for token in tokenize.generate_tokens(io.StringIO(texto).readline):
        if token.type == tokenize.COMMENT:
            (aceitos if PERMITIDO.match(token.string) else proibidos).append((token.start[0], token.string))
    return proibidos, aceitos


def docstrings(arvore: ast.AST, limite_modulo: int) -> list[tuple[int, str]]:
    problemas = []
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(no, clean=False) is not None:
            problemas.append((no.lineno, f"docstring de função/método: {no.name}"))
    modulo = ast.get_docstring(arvore, clean=False)
    if modulo is not None and len(modulo.strip().splitlines()) > limite_modulo:
        problemas.append((1, f"docstring de módulo com {len(modulo.strip().splitlines())} linhas"))
    return problemas


def main() -> int:
    listar = "--listar" in sys.argv
    limite = int(sys.argv[sys.argv.index("--modulo-max") + 1]) if "--modulo-max" in sys.argv else MODULO_MAX
    total_proibidos = total_docs = 0
    aceitos_total = 0
    for caminho in arquivos():
        texto = caminho.read_text(encoding="utf-8")
        proibidos, aceitos = comentarios(texto)
        docs = docstrings(ast.parse(texto), limite)
        aceitos_total += len(aceitos)
        for linha, conteudo in proibidos:
            print(f"{caminho.relative_to(ROOT)}:{linha}: comentário: {conteudo[:70]}")
        for linha, motivo in docs:
            print(f"{caminho.relative_to(ROOT)}:{linha}: {motivo}")
        total_proibidos += len(proibidos)
        total_docs += len(docs)
        if listar:
            for linha, conteudo in aceitos:
                print(f"  aceito {caminho.relative_to(ROOT)}:{linha}: {conteudo[:60]}")
    print(f"comentários proibidos: {total_proibidos} | docstrings fora da regra: {total_docs} | pragmas aceitos: {aceitos_total}")
    return 1 if total_proibidos or total_docs else 0


if __name__ == "__main__":
    sys.exit(main())
