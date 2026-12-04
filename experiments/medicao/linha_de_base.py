"""Linha de base: roda o harness nos três conjuntos sintéticos e escreve ``linha_de_base.md`` e ``linha_de_base.csv``.

Uso: ``python experiments/medicao/linha_de_base.py [--raiz <DADOS>\\corpus\\sintetico]``. As tabelas são regeneradas; a seção
"## Diagnóstico", escrita à mão, é preservada.
"""

from __future__ import annotations

import os

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import medir  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus")) / "resultados"
MARK = "## Diagnóstico"
SETS = ("train", "val", "test")
MEASURED = ("train", "val")


def _sum_rows(rows: list[dict]) -> dict:
    total = {kind: Counter() for kind in medir.KINDS}
    for row in rows:
        for kind in medir.KINDS:
            for key in ("esperado", "obtido", "acertos", "extras", "perdidos"):
                total[kind][key] += int(row[f"{kind}_{key}"])
    return total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raiz", default=os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
    args = parser.parse_args()
    descriptions = {}
    with open(Path(args.raiz) / "templates.csv", encoding="utf-8", newline="") as handle:
        descriptions = {r["template_id"]: r["descricao"] for r in csv.DictReader(handle)}
    per_set, per_template, confusion = {}, [], Counter()
    previous = []
    if (HERE / "linha_de_base.csv").exists():
        with open(HERE / "linha_de_base.csv", encoding="utf-8", newline="") as handle:
            previous = list(csv.DictReader(handle))
    for name in SETS:
        if name not in MEASURED:
            kept = [r for r in previous if r["conjunto"] == name]
            if kept:
                per_set[name] = medir.metric_columns(_sum_rows(kept))
                per_template.extend(
                    {k: int(v) if k == "pdfs" or k.endswith(("_esperado", "_obtido", "_acertos", "_extras", "_perdidos")) else v
                     for k, v in r.items()} for r in kept
                )
            continue
        rows = medir.measure_dir(Path(args.raiz) / name)
        per_set[name] = medir.metric_columns(medir.aggregate(rows))
        confusion.update(pair for r in rows for pair in r["confusao"])
        by_template = defaultdict(list)
        for row in rows:
            by_template[row["template_id"]].append(row)
        for template, group in sorted(by_template.items()):
            per_template.append({"conjunto": name, "template_id": template, "pdfs": len(group),
                                 **medir.metric_columns(medir.aggregate(group))})
    with open(HERE / "linha_de_base.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(per_template[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(per_template)
    lines = ["# Linha de base no corpus sintético", "",
             "Gerado por `experiments/medicao/linha_de_base.py` (casamento por número e texto >= 0,9; o marcador do gabarito é ignorado).",
             "Dados completos por template em `linha_de_base.csv`.",
             "**Seções:** os títulos auxiliares (\"Exercícios\", \"Questões\", \"Gabarito\", \"Respostas\", \"Resolução\" e variantes, só com essas palavras) saem dos dois lados antes do F1 de seções; o programa os devolve como seção e eles são contados à parte (`secoes_auxiliares` em `por_pdf.csv`).",
             "", "## F1 por conjunto", "",
             "| conjunto | exercícios (esp./obt.) | F1 exerc. | soluções (esp./obt.) | F1 sol. | seções (esp./obt.) | F1 seç. |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for name in SETS:
        if name not in per_set:
            continue
        c = per_set[name]
        lines.append(f"| {name} | {c['exercicios_esperado']}/{c['exercicios_obtido']} | {c['exercicios_f1']} | {c['solucoes_esperado']}/{c['solucoes_obtido']} | "
                     f"{c['solucoes_f1']} | {c['secoes_esperado']}/{c['secoes_obtido']} | {c['secoes_f1']} |")
    before = {}
    for name in ("train", "val"):
        path = RESULTS / f"antes_{name}" / "por_template.csv"
        if path.exists():
            rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
            before[name] = medir.metric_columns(_sum_rows(rows))
    import subprocess

    old = subprocess.run(["git", "show", "d2e371f:experiments/medicao/linha_de_base.csv"], capture_output=True, text=True,
                         encoding="utf-8", cwd=HERE.parent.parent)
    if old.returncode == 0:
        old_rows = [r for r in csv.DictReader(old.stdout.splitlines()) if r["conjunto"] == "test"]
        before["test"] = medir.metric_columns(_sum_rows(old_rows))
    if before:
        lines += ["", "## Antes e depois (F1 de exercícios / soluções / seções)", "",
                  "| conjunto | exercícios antes | depois | soluções antes | depois | seções antes | depois |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for name in SETS:
            if name in before and name in per_set:
                b, c = before[name], per_set[name]
                note = " (def. antiga)" if name == "test" else ""
                lines.append(f"| {name} | {b['exercicios_f1']} | {c['exercicios_f1']} | {b['solucoes_f1']} | {c['solucoes_f1']} | {b['secoes_f1']}{note} | {c['secoes_f1']} |")
    lines += ["", "## F1 por template (do pior ao melhor em exercícios)", "",
              "| template | conjunto | PDFs | exerc. esp./obt. | F1 exerc. | F1 sol. | F1 seç. | descrição |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in sorted(per_template, key=lambda r: (float(r["exercicios_f1"]), -r["exercicios_esperado"], r["template_id"])):
        lines.append(f"| {r['template_id']} | {r['conjunto']} | {r['pdfs']} | {r['exercicios_esperado']}/{r['exercicios_obtido']} | "
                     f"{r['exercicios_f1']} | {r['solucoes_f1']} | {r['secoes_f1']} | {descriptions.get(r['template_id'], '')[:70]} |")
    per_role = defaultdict(lambda: [0, 0])
    for (expected, got), n in confusion.items():
        per_role[expected][1] += n
        per_role[expected][0] += n if expected == got else 0
    lines += ["", "## Acurácia por papel de bloco (train e val; o papel lido é inferido da estrutura, ver `medir.py`)", "",
              "| papel | blocos | acurácia |", "| --- | --- | --- |"]
    lines += [f"| {role} | {n} | {hit / n:.4f} |" for role, (hit, n) in sorted(per_role.items())]
    out = HERE / "linha_de_base.md"
    kept = out.read_text(encoding="utf-8").split(MARK, 1)[1] if out.exists() and MARK in out.read_text(encoding="utf-8") else "\n\n(a escrever)\n"
    out.write_text("\n".join(lines) + "\n\n" + MARK + kept, encoding="utf-8", newline="\n")
    print("ok")


if __name__ == "__main__":
    main()
