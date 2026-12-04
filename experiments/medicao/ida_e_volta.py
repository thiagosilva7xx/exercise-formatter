"""Ida e volta: o Word (e o PDF) que o programa gera de um PDF, lido de novo, contra a primeira leitura.

Uso: ``python experiments/medicao/ida_e_volta.py [--dir PASTA] [--pdf]`` (padrão: os PDFs de ``<DADOS>\\pacotes\\amostras``).
Sem modelo, 1 coluna. Para cada PDF: lê, grava o ``.docx`` (e, com ``--pdf``, o ``.pdf``, que precisa do conversor: PATH ou a
pasta ``libreoffice`` do pacote), lê a saída de novo e compara a contagem de exercícios, de soluções e de seções. Escreve a
tabela em ``experiments/medicao/ida_e_volta.md``. Um Word não tem título de seção nem tipo de exercício: as seções e as soluções
da segunda leitura de um ``.docx`` são zero por construção, e a coluna "só enunciados" compara o que sobra.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent.parent / "src")))
sys.stdout.reconfigure(encoding="utf-8")

OUT = Path(__file__).with_name("ida_e_volta.md")
NOTES = """## Diagnóstico

- **Causa (corrigida para o .docx):** o leitor de DOCX não tinha título de seção nem gabarito (só o de PDF tem: o tamanho e o negrito da
  fonte). O Word de saída guardava "Gabarito" e os títulos como parágrafos comuns, então as soluções e os títulos numerados voltavam como
  exercícios (Geometria 112 / 0 / 0, Euclidiana 77 / 0 / 0, test_solutions 6 / 0 / 0). Agora a saída escreve o título de seção com o estilo
  `Provarq Section Title` (antes, `Exercise Formatter Section Title`; igual ao Normal), só esses dois estilos são título para o leitor de DOCX (um DOCX de outra origem não muda), e
  `run_docx` devolve as seções (antes as cortava do texto e as perdia).
- **Fragmentos "N)" (corrigido):** uma linha "3)" ou "10)" sozinha (o fim de uma fração) no meio de um item abria um exercício no leitor de DOCX
  (no PDF o leitor a protege como `formula_fragment`, e o Word não tem essa marca). O marcador `N)` agora exige texto na mesma linha. A Geometria
  voltou a 49 / 49 / 17. **Resto:** a Euclidiana ainda tem 1 item a mais, de um "3." sozinho na linha (o mesmo fim de fração, com ponto);
  um "N." sozinho continua valendo (o marcador do SAS vem sozinho: "01."), e filtrar pela sequência derrubaria a numeração que recomeça
  (21 a 25 duas vezes), então ficou como limitação. A Isomeria perde 1 seção.
- **Releitura do .pdf** gerado pelo LibreOffice: não melhora (Geometria 58 / 54 / 9): o PDF não tem estilo, e o título de seção da nossa
  saída tem a fonte do corpo (o leitor de PDF o reconhece pelo tamanho e pelo negrito). Fica como limitação.
"""


def counts(document) -> tuple[int, int, int]:
    kinds = [e.kind.value for e in document.exercises]
    return len(kinds) - kinds.count("solution"), kinds.count("solution"), len(document.sections)


def read(path: Path):
    from exercise_formatter.pipeline.pipeline import run_file

    try:
        return run_file(str(path))
    except Exception as error:  # noqa: BLE001
        return type(error).__name__


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default=os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "pacotes", "amostras"))
    parser.add_argument("--pdf", action="store_true", help="também o PDF de saída (precisa do LibreOffice)")
    args = parser.parse_args(argv)
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.output.pdf_writer import write_pdf

    rows = []
    with tempfile.TemporaryDirectory(prefix="ida_e_volta_") as work:
        for source in sorted(Path(args.dir).glob("*.pdf"), key=lambda p: p.name):
            first = read(source)
            if isinstance(first, str):
                rows.append((source.name, first, "", "", ""))
                continue
            first_counts = counts(first)
            row = [source.name, "{} / {} / {}".format(*first_counts)]
            docx = Path(work) / (source.stem + ".docx")
            write_docx(first, docx)
            back = read(docx)
            row.append("erro" if isinstance(back, str) else "{} / {} / {}".format(*counts(back)))
            if args.pdf:
                pdf = Path(work) / (source.stem + "_saida.pdf")
                try:
                    write_pdf(first, pdf)
                    back_pdf = read(pdf)
                    row.append("erro" if isinstance(back_pdf, str) else "{} / {} / {}".format(*counts(back_pdf)))
                except Exception as error:  # noqa: BLE001
                    row.append(type(error).__name__)
            else:
                row.append("(sem --pdf)")
            only = "" if isinstance(back, str) else str(counts(back)[0] - first_counts[0])
            row.append(only)
            rows.append(tuple(row))
    lines = ["# Ida e volta (sem modelo, 1 coluna)", "",
             "Contagens `exercícios / soluções / seções`. Diferença = exercícios da releitura do Word menos os da primeira leitura.", "",
             "| PDF | 1ª leitura | releitura do .docx | releitura do .pdf | diferença (exerc.) |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r[0][:55]} | " + " | ".join(r[1:]) + " |" for r in rows]
    lines += ["", NOTES]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
