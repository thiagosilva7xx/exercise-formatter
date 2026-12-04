"""Gera ``src/exercise_formatter/pipeline/third_party_texts.py``: os textos de licença dos componentes de
terceiros que entram no pacote, copiados **dos arquivos instalados no ambiente de build** (o LICENSE de cada
distribuição Python e os textos que a própria instalação do Python traz), e não escritos de memória.

    python packaging/gen_third_party_texts.py          # regrava o módulo
    python packaging/gen_third_party_texts.py --check  # só confere: sai com 1 se o módulo está defasado

O teste ``tests/unit/test_third_party_texts.py`` repete a conferência (e pula onde o componente não está
instalado). Rode este script de novo depois de atualizar uma dependência.
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadata
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "src" / "exercise_formatter" / "pipeline" / "third_party_texts.py"
PYTHON_HOME = Path(sys.base_prefix)

# (chave, como achar o arquivo): ``("dist", nome, sufixo do arquivo no dist-info)`` ou ``("python", caminho)``.
SOURCES: dict[str, tuple] = {
    "python-docx": ("dist", "python-docx", "licenses/LICENSE"),
    "lxml": ("dist", "lxml", "licenses/LICENSE.txt"),
    "lxml-bundled": ("dist", "lxml", "licenses/LICENSES.txt"),
    "pillow": ("dist", "pillow", "licenses/LICENSE"),
    "typing_extensions": ("dist", "typing_extensions", "licenses/LICENSE"),
    "python": ("python", "LICENSE.txt"),
    "python-incorporated": ("rst", "Doc/html/_sources/license.rst.txt", "Licenses and Acknowledgements for Incorporated Software"),
}


def read_distribution_file(name: str, suffix: str) -> str:
    distribution = metadata.distribution(name)
    for entry in distribution.files or ():
        if str(entry).replace("\\", "/").endswith(suffix):
            return distribution.locate_file(entry).read_bytes().decode("utf-8")
    raise FileNotFoundError(f"{name}: {suffix} não está na distribuição instalada")


def read_python_file(relative: str) -> str:
    return (PYTHON_HOME / relative).read_bytes().decode("utf-8")


def read_rst_section(relative: str, title: str) -> str:
    """Do título da seção (sublinhado) até o fim do arquivo."""

    lines = read_python_file(relative).splitlines()
    for index, line in enumerate(lines[:-1]):
        if line.strip() == title and lines[index + 1] and set(lines[index + 1]) <= set("-=^~"):
            return "\n".join(lines[index:]).rstrip() + "\n"
    raise ValueError(f"seção {title!r} não encontrada em {relative}")


def collect() -> dict[str, str]:
    texts = {}
    for key, source in SOURCES.items():
        kind = source[0]
        if kind == "dist":
            texts[key] = read_distribution_file(source[1], source[2])
        elif kind == "python":
            texts[key] = read_python_file(source[1])
        else:
            texts[key] = read_rst_section(source[1], source[2])
        texts[key] = texts[key].replace("\r\n", "\n")
    return texts


def render(texts: dict[str, str]) -> str:
    lines = [
        '"""Textos de licença de terceiros, copiados dos arquivos instalados no ambiente de build.',
        "",
        "GERADO por ``packaging/gen_third_party_texts.py`` — não edite à mão. Cada texto é o do arquivo de licença da",
        "distribuição instalada (ou da instalação do Python, para o próprio Python e o que ele incorpora). O teste",
        "``tests/unit/test_third_party_texts.py`` confere que continuam iguais aos instalados.",
        '"""',
        "",
        "TEXTS: dict[str, str] = {",
    ]
    for key, text in texts.items():
        lines.append(f"    {key!r}: {text!r},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="só confere se o módulo está igual ao que seria gerado")
    args = parser.parse_args(argv)
    content = render(collect())
    if args.check:
        current = OUTPUT.read_bytes().decode("utf-8").replace("\r\n", "\n") if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT.name} está defasado: rode python packaging/gen_third_party_texts.py")
            return 1
        print(f"{OUTPUT.name} confere com os arquivos instalados")
        return 0
    OUTPUT.write_bytes(content.encode("utf-8"))
    print(f"gravado {OUTPUT} ({len(content)} caracteres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
