"""Mede o eixo de estrutura da confiança (``experiments/arbitro_llm/structure_axis.py``), sem mudar nada no programa; escreve ``eixo_estrutura.md``.

Uso: ``python experiments/medicao/eixo_estrutura.py`` (train e val do corpus sintético e os PDFs reais com gabarito de bloco; o test não entra).

- Reais: só a Isomeria tem exercícios com rótulo certo conhecido: os 5 passos de teoria de ``docs/gold_blocos_reais.csv`` (errados) e as 10 "Questão N" da p.7 (certas, gold conferido à mão
  na etapa 7). São 15 exercícios: **insuficiente para concluir**; a tabela só mostra como os 15 caem nas faixas.
- Train e val: nenhum exercício está errado, então a tabela mostra o **alarme falso**: quantos exercícios certos o eixo marca como média ou baixa.
"""

from __future__ import annotations

import os

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import cobertura_arbitro as cobertura  # noqa: E402
import gold_real  # noqa: E402
from arbitros import block_matches, group  # noqa: E402

ROOT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
LEVELS = ("alta", "media", "baixa")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def synthetic() -> dict:
    table = defaultdict(Counter)
    for part in ("train", "val"):
        for pdf in sorted((ROOT / part).glob("*.pdf")):
            parsed, _requests, view = cobertura.read_full(pdf)
            axes = view.axes(parsed[0])
            for exercise in parsed[0]:
                axis = axes[exercise.position.start_offset]
                table[part][("estrutura", axis.estrutura)] += 1
                table[part][("leitura", axis.leitura)] += 1
                table[part][("confianca", exercise.confidence.value)] += 1
                for signal in axis.sinais:
                    table[part][("sinal", signal)] += 1
                table[part][("total", "")] += 1
    return table


def isomeria() -> list[tuple[str, str, str, str, tuple[str, ...], str]]:

    known = [(norm(r["texto_curto"]), r["rotulo_correto"]) for r in csv.DictReader(open(cobertura.GOLD_REAIS, encoding="utf-8-sig", newline=""))
             if r["pdf"].startswith("Isomeria") and group(r["rotulo_parser"]) != group(r["rotulo_correto"])]
    path = next(p for p in gold_real.pdf_files() if p.name.startswith("Isomeria"))
    parsed, _requests, view = cobertura.read_full(path)
    axes = view.axes(parsed[0])
    rows = []
    for exercise in parsed[0]:
        if exercise.kind.value == "solution":
            continue
        text = norm(exercise.raw_text)
        wrong = any(block_matches(text, wanted) for wanted, _label in known)
        right = text.startswith("questão")
        if not (wrong or right):
            continue
        axis = axes[exercise.position.start_offset]
        rows.append(("errado" if wrong else "certo", exercise.confidence.value, axis.leitura, axis.estrutura, axis.sinais, exercise.raw_text[:40].replace("\n", " ")))
    return rows


def main() -> None:
    lines = ["# Eixo de estrutura da confiança (etapa 7A)", "",
             "Gerado por `experiments/medicao/eixo_estrutura.py`. **Só medição**: a confiança do exercício (`confidence`) e o critério de consulta do árbitro não mudaram. Eixos e sinais: `experiments/arbitro_llm/structure_axis.py`.", ""]
    rows = isomeria()
    lines += ["## PDFs reais com gabarito: Isomeria (15 exercícios: 5 errados do CSV + 10 \"Questão N\" certas)", "",
              "**Insuficiente para concluir** (um PDF, 15 casos, e os sinais foram propostos olhando justamente esse PDF): a tabela só mostra onde os 15 caem.", "",
              "| faixa de estrutura | certos | errados | % errados | confiança atual (certos / errados) |", "| --- | --- | --- | --- | --- |"]
    for level in LEVELS:
        right = [r for r in rows if r[0] == "certo" and r[3] == level]
        wrong = [r for r in rows if r[0] == "errado" and r[3] == level]
        n = len(right) + len(wrong)
        current = Counter(r[1] for r in right), Counter(r[1] for r in wrong)
        lines.append(f"| {level} | {len(right)} | {len(wrong)} | {100 * len(wrong) / n:.0f}% | " + " / ".join(", ".join(f"{k}: {v}" for k, v in sorted(c.items())) or "-" for c in current) + " |" if n
                     else f"| {level} | 0 | 0 | n/d | - |")
    lines += ["", "| exercício | rótulo certo | confiança atual | leitura | estrutura | sinais de estrutura |", "| --- | --- | --- | --- | --- | --- |"]
    for kind, confidence, reading, structure, signals, text in rows:
        lines.append(f"| {text} | {kind} | {confidence} | {reading} | {structure} | {', '.join(signals) or '-'} |")
    table = synthetic()
    lines += ["", "## Train e val (nenhum exercício errado): alarme falso do eixo", "",
              "| conjunto | exercícios | estrutura média | estrutura baixa | leitura média | confiança atual média ou baixa |", "| --- | --- | --- | --- | --- | --- |"]
    for part in ("train", "val"):
        t = table[part]
        lines.append(f"| {part} | {t[('total', '')]} | {t[('estrutura', 'media')]} | {t[('estrutura', 'baixa')]} | {t[('leitura', 'media')]} | {t[('confianca', 'medium')] + t[('confianca', 'low')]} |")
    signals = sorted({k[1] for t in table.values() for k in t if k[0] == "sinal"})
    lines += ["", "Sinais de estrutura disparados em exercícios certos (train e val):", "", "| sinal | train | val |", "| --- | --- | --- |"]
    for signal in signals:
        lines.append(f"| {signal} | {table['train'][('sinal', signal)]} | {table['val'][('sinal', signal)]} |")
    out = HERE / "eixo_estrutura.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
