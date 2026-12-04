"""Compara os árbitros (nenhum, oráculo, aleatório, fake) em train e val e nos 17 PDFs reais; escreve ``comparacao_arbitros.md``.

Uso: ``python experiments/medicao/comparar_arbitros.py [--so-reais]``. O test do corpus sintético não é lido. Cada PDF é extraído uma vez e cada árbitro lê o mesmo documento.

Train e val: F1 de exercícios, soluções e seções por árbitro e, para as trocas, quantas **corrigiram**, quantas **estragaram** (o rótulo de antes estava certo) e a taxa de dano
(estragaram / trocas). O oráculo usa o gabarito por bloco (``.gt.json``): é o teto de ganho de qualquer modelo. O aleatório (sementes 1, 2 e 3) é o piso.

PDFs reais: não há gabarito por bloco. O oráculo vale só nos blocos de ``docs/gold_blocos_reais.csv`` (os 6 errados da etapa 6 e, desde a folha da 7.4, os 199 da folha, rotulados por um assistente de inteligência artificial e revisados em parte pelo Thiago em 14/11/2026) (``OracleCSVArbiter``); uma troca fora deles não dá para julgar
(conta como "fora do gold"). Também se confere a contagem exercícios / soluções / seções contra ``gold_real.csv`` (status ``ok``), com e sem árbitro.
"""

from __future__ import annotations

import os

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_real  # noqa: E402
import medir  # noqa: E402
from arbitros import OracleCSVArbiter  # noqa: E402

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.leitura import document_from_rich  # noqa: E402

ROOT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
RESULTS = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "resultados"))
GOLD_REAIS = HERE.parent.parent / "docs" / "gold_blocos_reais.csv"
KEYS = [("nenhum", 0), ("oraculo", 0), ("aleatorio", 1), ("aleatorio", 2), ("aleatorio", 3), ("fake", 0)]


def label(key: tuple[str, int]) -> str:
    return f"{key[0]} (semente {key[1]})" if key[0] == "aleatorio" else key[0]


def synthetic(part: str) -> dict:
    rows = defaultdict(list)
    for gt_path in sorted((ROOT / part).glob("*.gt.json")):
        pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        rich = PdfExtractor(pdf).extract()
        for key in KEYS:
            document = document_from_rich(rich, medir.make_arbiter(key[0], gt, key[1]))
            rows[key].append(medir.measure_pdf(pdf, gt, document=document))
    return rows


def summarize(rows: list[dict]) -> dict:
    columns = medir.metric_columns(medir.aggregate(rows))
    arbiter = Counter()
    for row in rows:
        arbiter.update(row.get("arbitro", {}))
    return {"ex": columns["exercicios_f1"], "sol": columns["solucoes_f1"], "sec": columns["secoes_f1"], **{k: arbiter[k] for k in medir.ARBITER_KEYS}}


def counts_of(document) -> tuple[str, str, str]:
    kinds = [e.kind.value for e in document.exercises]
    content, _aux = medir.split_sections([s.title for s in document.sections])
    return str(len(kinds) - kinds.count("solution")), str(kinds.count("solution")), str(len(content))


def real() -> dict:
    known = list(csv.DictReader(open(GOLD_REAIS, encoding="utf-8", newline="")))
    expected = {r["pdf"]: r for r in gold_real.read_rows().values() if r["status"] == "ok"}
    keys = [k for k in KEYS if k[0] != "oraculo"] + [("oraculo_csv", 0)]
    out = {key: {"confere": 0, "total": 0, "consultados": 0, "trocas": 0, "corrigiu": 0, "fora_do_gold": 0, "truncados": 0, "divergem": []} for key in keys}
    for path in gold_real.pdf_files():
        try:
            rich = PdfExtractor(path).extract()
        except Exception:  # noqa: BLE001  (o PDF só de imagem)
            continue
        mine = [k for k in known if k["pdf"] == path.name]
        for key in keys:
            arbiter = OracleCSVArbiter(mine) if key[0] == "oraculo_csv" else medir.make_arbiter(key[0], {}, key[1])
            document = document_from_rich(rich, arbiter)
            cell = out[key]
            if document.arbiter is not None:
                cell["consultados"] += document.arbiter.queried
                cell["truncados"] += document.arbiter.truncated
                cell["trocas"] += len(document.arbiter.changes)
                oracle = OracleCSVArbiter(mine)
                for change in document.arbiter.changes:
                    wanted = oracle.label_of(change.text)
                    if wanted is None:
                        cell["fora_do_gold"] += 1
                    elif wanted == change.new_label:
                        cell["corrigiu"] += 1
            row = expected.get(path.name)
            if row:
                got = counts_of(document)
                want = (row["ex_esperado"], row["sol_esperado"], row["secoes_esperado"])
                ok = all(w == "" or g == w for g, w in zip(got, want))
                if row.get("secoes_com_aux_esperado"):
                    ok = ok and str(len(document.sections)) == row["secoes_com_aux_esperado"]
                cell["total"] += 1
                cell["confere"] += ok
                if not ok:
                    cell["divergem"].append(path.name[:24])
    return out


def main(argv=None) -> None:
    only_real = "--so-reais" in (argv if argv is not None else sys.argv[1:])
    lines = ["# Medição com e sem árbitro", "",
             "Gerado por `experiments/medicao/comparar_arbitros.py` (train e val do corpus sintético e os 17 PDFs reais; o test não entra). `nenhum` é a leitura de sempre; `oraculo` usa o gabarito por bloco "
             "(o teto de ganho de qualquer modelo; só train e val); `aleatorio` escolhe um rótulo qualquer do conjunto permitido, com confiança 1,0 (o piso e o teste do invariante); `fake` é um `FakeArbiter` "
             "que sempre mantém (confere o encanamento). Limiar do modelo 0,9; teto de 120 consultas por documento.", ""]
    saved = {}
    previous = json.loads((RESULTS / "arbitros.json").read_text(encoding="utf-8")) if only_real else {}
    for part in ("train", "val"):
        if only_real:
            saved[part] = previous[part]
        else:
            saved[part] = {label(k): summarize(v) for k, v in synthetic(part).items()}
        lines += [f"## {part}", "", "| árbitro | F1 exerc. | F1 sol. | F1 seç. | consultados | trocas | corrigiram | estragaram | sem gabarito | taxa de dano |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for key in KEYS:
            r = saved[part][label(key)]
            damage = f"{r['estragou'] / r['trocas']:.3f}" if r["trocas"] else "—"
            lines.append(f"| {label(key)} | {r['ex']} | {r['sol']} | {r['sec']} | {r['consultados']} | {r['trocas']} | {r['corrigiu']} | {r['estragou']} | {r['sem_gabarito']} | {damage} |")
        lines.append("")
    reais = real()
    saved["reais"] = {label(k) if k[0] != "oraculo_csv" else "oraculo_csv": {**v, "divergem": ", ".join(v["divergem"])} for k, v in reais.items()}
    from arbitros import group

    gold_rows = list(csv.DictReader(open(GOLD_REAIS, encoding="utf-8-sig", newline="")))
    rows = len(gold_rows)
    wrong = sum(1 for r in gold_rows if group(r["rotulo_parser"]) != group(r["rotulo_correto"]))
    lines += ["## 17 PDFs reais", "", f"Sem gabarito por bloco: o oráculo (`oraculo_csv`) só conhece os {rows} blocos de `docs/gold_blocos_reais.csv` ({wrong} com rótulo diferente do do parser); \"fora do gold\" são trocas que não dá para julgar. "
              "\"Conferem\" é a contagem exercícios / soluções / seções contra `gold_real.csv` nos PDFs de status `ok`.", "",
              f"| árbitro | consultados | cortados pelo teto | trocas | corrigiram (dos {wrong} errados do gold) | fora do gold | conferem | divergem |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for key, r in reais.items():
        name = label(key) if key[0] != "oraculo_csv" else "oraculo_csv"
        lines.append(f"| {name} | {r['consultados']} | {r['truncados']} | {r['trocas']} | {r['corrigiu']} | {r['fora_do_gold']} | {r['confere']} de {r['total']} | {', '.join(r['divergem'])} |")
    out = HERE / "comparacao_arbitros.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "arbitros.json").write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
