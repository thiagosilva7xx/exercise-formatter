"""Calibração da confiança: por nível (alta/média/baixa), quantos itens e quantos corretos, no corpus sintético e no Geometria.

Uso:
  python experiments/medicao/calibracao.py medir antes|depois|etapa5   # mede e guarda calibracao_<fase>.json
  python experiments/medicao/calibracao.py md                    # escreve calibracao.md (junta as duas fases; preserva "## Leitura")

Item correto (corpus sintético): o item lido casa com um do gabarito (número e texto, como em ``medir.py``). No Geometria
Analítica (sem gabarito por item): o enunciado ou a solução de índice i tem o número i + 1.
"""

from __future__ import annotations

import os

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import medir  # noqa: E402

CORPUS = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
GEOMETRIA = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "pacotes", "amostras", "Geometria Analitica - Ponto e Reta 3a serie.pdf"))
LEVELS = ("high", "medium", "low")
NAMES = {"high": "alta", "medium": "média", "low": "baixa"}
MARK = "## Leitura"


def tally(counter: dict, level: str, ok: bool) -> None:
    counter.setdefault(level, [0, 0])
    counter[level][0] += 1
    counter[level][1] += bool(ok)


def measure() -> dict:
    from exercise_formatter.pipeline.pipeline import run_file

    result = {"sintetico": {}, "geometria": {}}
    for part in ("train", "val"):
        for gt_path in sorted((CORPUS / part).glob("*.gt.json")):
            pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
            gt = json.loads(gt_path.read_text(encoding="utf-8"))
            try:
                document = run_file(str(pdf))
            except Exception:  # noqa: BLE001
                continue
            got = medir.obtained(document)
            for kind, key in (("exercicios", "exercises"), ("solucoes", "solutions")):
                for item, ok in zip(got[kind], medir.matched_flags(gt.get(key, []), got[kind])):
                    tally(result["sintetico"], item["confidence"], ok)
    document = run_file(str(GEOMETRIA))
    counts = {"statement": 0, "solution": 0}
    for e in document.exercises:
        kind = "solution" if e.kind.value == "solution" else "statement"
        counts[kind] += 1
        tally(result["geometria"], e.confidence.value, e.identifier.lstrip("0") == str(counts[kind]) and counts[kind] <= 49)
    return result


def table(data: dict) -> list[str]:
    lines = ["| nível | itens | corretos | fração |", "| --- | --- | --- | --- |"]
    for level in LEVELS:
        n, ok = data.get(level, [0, 0])
        lines.append(f"| {NAMES[level]} | {n} | {ok} | {ok / n:.2f} |" if n else f"| {NAMES[level]} | 0 | 0 | n/d |")
    return lines


def main() -> None:
    action = sys.argv[1]
    if action == "medir":
        phase = sys.argv[2]
        (HERE / f"calibracao_{phase}.json").write_text(json.dumps(measure(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("ok", phase)
        return
    phases = [("antes", "Antes (antes de calibrar)"), ("apos34", "Depois da calibração das regras"),
              ("depois", "Depois dos marcadores, do tipo da lista pelo título e dos fragmentos (etapa 4)"),
              ("etapa5", "Depois da etapa 5 (capítulo.item, gabaritos sem marcador comum, operador no fim da linha, título quebrado) (HEAD)")]
    data = {k: json.loads((HERE / f"calibracao_{k}.json").read_text(encoding="utf-8")) for k, _ in phases}
    lines = ["# Calibração da confiança", "",
             "Meta: alta >= 95% corretos, média entre 80% e 95%, baixa abaixo de 80%. Gerado por `experiments/medicao/calibracao.py`. Corpus sintético: só train e val.", ""]
    for key, title in (("sintetico", "Corpus sintético (train e val; exercícios e soluções)"), ("geometria", "Geometria Analítica (49 + 49)")):
        lines += [f"## {title}", ""]
        for phase, label in phases:
            lines += [f"**{label}**", ""] + table(data[phase][key]) + [""]
    kept = ""
    out = HERE / "calibracao.md"
    if out.exists() and MARK in out.read_text(encoding="utf-8"):
        kept = out.read_text(encoding="utf-8").split(MARK, 1)[1]
    out.write_text("\n".join(lines) + "\n" + MARK + (kept or "\n\n(a escrever)\n"), encoding="utf-8", newline="\n")
    print("ok md")


if __name__ == "__main__":
    main()
