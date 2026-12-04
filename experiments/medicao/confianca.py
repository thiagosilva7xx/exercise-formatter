"""Diagnóstico da confiança (alta/média/baixa) dos exercícios: distribuição por PDF, os motivos mais frequentes de cada nível e,
onde há gabarito por item, a fração de itens corretos por nível. Só mede; não muda nenhuma regra.

Uso: ``python experiments/medicao/confianca.py`` (escreve ``experiments/medicao/confianca.md`` com a parte medida; a leitura
dos números, no fim do arquivo, é escrita à mão e o script a preserva).

Gabarito por item: só o Geometria Analítica tem (os enunciados 1..49 e as soluções 1..49, cada número uma vez, em ordem). Um
item é **correto** se o número dele é o esperado para a posição (o enunciado ou a solução de índice i tem o número i+1).
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_real  # noqa: E402

OUT = Path(__file__).with_name("confianca.md")
LEVELS = ("high", "medium", "low")
NAMES = {"high": "alta", "medium": "média", "low": "baixa"}
MARK = "## Leitura"


def reason(issue: str) -> str:

    text = re.sub(r'"[^"]*"', '"…"', issue)
    text = re.sub(r"\d+", "#", text)
    return text[:110]


def correct(exercises) -> list[bool] | None:
    kinds = {"statement": 0, "solution": 0}
    flags = []
    for e in exercises:
        k = e.kind.value
        if k not in kinds:
            flags.append(False)
            continue
        kinds[k] += 1
        flags.append(e.identifier.lstrip("0") == str(kinds[k]) and kinds[k] <= 49)
    return flags


def main() -> None:
    from exercise_formatter.pipeline.pipeline import run_file

    rows, reasons, by_level_correct = [], {level: Counter() for level in LEVELS}, {level: [0, 0] for level in LEVELS}
    for path in gold_real.pdf_files():
        try:
            document = run_file(str(path))
        except Exception:  # noqa: BLE001
            continue
        count = Counter(e.confidence.value for e in document.exercises)
        rows.append((path.name, len(document.exercises), count))
        for e in document.exercises:
            for issue in e.issues:
                reasons[e.confidence.value][reason(issue)] += 1
        if path.name.startswith("Geometria Analitica"):
            for e, ok in zip(document.exercises, correct(document.exercises)):
                by_level_correct[e.confidence.value][1] += 1
                by_level_correct[e.confidence.value][0] += ok
    lines = ["# Confiança dos exercícios: diagnóstico (sem mudar regra)", "",
             "Gerado por `experiments/medicao/confianca.py`. PDFs reais e próprios de validação + o SAS 6º ano.", "",
             "## Distribuição por PDF", "", "| PDF | itens | alta | média | baixa |", "| --- | --- | --- | --- | --- |"]
    for name, total, count in rows:
        lines.append(f"| {name[:60]} | {total} | {count['high']} | {count['medium']} | {count['low']} |")
    total = Counter()
    for _name, _n, count in rows:
        total.update(count)
    lines.append(f"| **todos** | {sum(total.values())} | {total['high']} | {total['medium']} | {total['low']} |")
    lines += ["", "## Os 5 motivos mais frequentes de cada nível", ""]
    for level in LEVELS:
        lines.append(f"**{NAMES[level]}** ({total[level]} itens)")
        top = reasons[level].most_common(5)
        lines += [f"- {n}× {text}" for text, n in top] or ["- (sem avisos)"]
        lines.append("")
    lines += ["## Itens corretos por nível (só onde há gabarito por item: Geometria Analítica)", "",
              "| nível | itens | corretos | fração |", "| --- | --- | --- | --- |"]
    for level in LEVELS:
        ok, n = by_level_correct[level]
        lines.append(f"| {NAMES[level]} | {n} | {ok} | {ok / n:.2f} |" if n else f"| {NAMES[level]} | 0 | 0 | n/d |")
    kept = ""
    if OUT.exists() and MARK in OUT.read_text(encoding="utf-8"):
        kept = OUT.read_text(encoding="utf-8").split(MARK, 1)[1]
    lines += ["", MARK + (kept if kept else "\n\n(a escrever)\n")]
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("ok")


if __name__ == "__main__":
    main()
