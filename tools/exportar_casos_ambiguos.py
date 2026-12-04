"""Exporta os casos do árbitro de blocos em JSONL: o pedido (``pipeline/arbitro.Pedido``) e o rótulo do gabarito, para treinar e avaliar um modelo.

Uso: ``python tools/exportar_casos_ambiguos.py [--saida PASTA] [--semente N] [--alta-por-ambiguo K]``. Escreve, em ``PASTA`` (padrão
``C:\\TCC\\corpus\\casos_ambiguos``, **fora do repositório**: tem texto de provas), um arquivo por origem: ``casos_train.jsonl`` (o único que pode
treinar), ``casos_val.jsonl`` e ``casos_reais.jsonl`` (só avaliação: nunca vão para treino) e ``contagens.md``. O formato está em
``tools/README_casos_ambiguos.md``. O conjunto test do corpus sintético não é lido.
"""

from __future__ import annotations

import os

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))
sys.stdout.reconfigure(encoding="utf-8")

import cobertura_arbitro as cobertura  # noqa: E402
import gold_real  # noqa: E402
from arbitros import ROLE_TO_LABEL, OracleArbiter, block_matches, group  # noqa: E402

CORPUS = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
DEFAULT_OUT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "casos_ambiguos"))
MARCA_ALTA = "alta"


def record(origin: str, document: str, request, gt_role: str | None, gold_label: str | None, sample: bool, axes: dict | None = None) -> dict:

    known = gold_label is not None
    target = "manter"
    if known and group(gold_label) != group(request.rotulo_atual) and gold_label in request.permitidos:
        target = gold_label
    return {
        "origem": origin, "documento": document, "id": request.id, "ponto": request.ponto, "confianca": request.confianca,
        "amostra_alta": sample,
        "pedido": {
            "texto": request.texto, "contexto_antes": list(request.contexto_antes), "contexto_depois": list(request.contexto_depois),
            "rotulo_atual": request.rotulo_atual, "permitidos": list(request.permitidos), "layout": request.layout,
        },
        "rotulo_parser": request.rotulo_atual,
        "papel_gt": gt_role, "rotulo_gold": gold_label, "gold_conhecido": known,
        "decisao_gold": target if known else None,
        "eixos": ({"leitura": axes.leitura, "estrutura": axes.estrutura, "sinais_estrutura": list(axes.sinais)} if axes is not None and request.ponto in ("exercicio", "solucao") else None),
    }


def choose(requests: list, per_ambiguous: int, rng: random.Random) -> list[tuple[object, bool]]:

    ambiguous = [r for r in requests if r.confianca != MARCA_ALTA]
    high = [r for r in requests if r.confianca == MARCA_ALTA]
    sampled = rng.sample(high, min(len(high), per_ambiguous * len(ambiguous)))
    return [(r, False) for r in ambiguous] + [(r, True) for r in sampled]


def synthetic(part: str, per_ambiguous: int, seed: int) -> list[dict]:
    rows = []
    for gt_path in sorted((CORPUS / part).glob("*.gt.json")):
        pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        oracle = OracleArbiter(gt.get("blocks", []))
        parsed, requests, view = cobertura.read_full(pdf)
        axes = view.axes(parsed[0])
        rng = random.Random(f"{seed}:{pdf.stem}")
        for request, sample in choose(requests, per_ambiguous, rng):
            role = oracle.role_of(request.texto)
            rows.append(record(part, pdf.stem, request, role, ROLE_TO_LABEL.get(role) if role else None, sample, axes.get(request.inicio)))
    return rows


def real(per_ambiguous: int, seed: int) -> list[dict]:

    known = list(csv.DictReader(open(cobertura.GOLD_REAIS, encoding="utf-8", newline="")))
    rows = []
    for path in gold_real.pdf_files():
        try:
            parsed, requests, view = cobertura.read_full(path)
        except Exception:  # noqa: BLE001  (o PDF só de imagem)
            continue
        axes = view.axes(parsed[0])
        mine = [(re.sub(r"\s+", " ", k["texto_curto"].casefold()).strip(), k["rotulo_correto"]) for k in known if k["pdf"] == path.name]

        def label_of(request) -> str | None:
            text = re.sub(r"\s+", " ", request.texto.casefold()).strip()
            return next((label for wanted, label in mine if block_matches(text, wanted)), None)

        rng = random.Random(f"{seed}:{path.stem}")
        for request, sample in choose(requests, per_ambiguous, rng):
            rows.append(record("reais", path.stem, request, None, label_of(request), sample, axes.get(request.inicio)))
    return rows


def write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def counts_markdown(sets: dict[str, list[dict]]) -> str:
    lines = ["# Contagens dos casos exportados", "", "| origem | casos | ambíguos (média/baixa) | amostra de alta | com gabarito |", "| --- | --- | --- | --- | --- |"]
    for name, rows in sets.items():
        lines.append(f"| {name} | {len(rows)} | {sum(not r['amostra_alta'] for r in rows)} | {sum(r['amostra_alta'] for r in rows)} | {sum(r['gold_conhecido'] for r in rows)} |")
    lines += ["", "## Por rótulo do parser", "", "| origem | " + " | ".join(("exercicio", "solucao", "secao", "preambulo", "continuacao")) + " |", "| --- | --- | --- | --- | --- | --- |"]
    for name, rows in sets.items():
        c = Counter(r["rotulo_parser"] for r in rows)
        lines.append(f"| {name} | " + " | ".join(str(c[k]) for k in ("exercicio", "solucao", "secao", "preambulo", "continuacao")) + " |")
    lines += ["", "## Por rótulo do gabarito (rotulo_gold; casos com gabarito)", ""]
    labels = sorted({r["rotulo_gold"] for rows in sets.values() for r in rows if r["rotulo_gold"]})
    lines += ["| origem | " + " | ".join(labels) + " |", "| --- | " + " | ".join("---" for _ in labels) + " |"]
    for name, rows in sets.items():
        c = Counter(r["rotulo_gold"] for r in rows if r["rotulo_gold"])
        lines.append(f"| {name} | " + " | ".join(str(c[k]) for k in labels) + " |")
    lines += ["", "## Decisão do gabarito (decisao_gold: manter ou o rótulo a trocar; casos com gabarito)", ""]
    decisions = sorted({r["decisao_gold"] for rows in sets.values() for r in rows if r["decisao_gold"]})
    lines += ["| origem | " + " | ".join(decisions) + " |", "| --- | " + " | ".join("---" for _ in decisions) + " |"]
    for name, rows in sets.items():
        c = Counter(r["decisao_gold"] for r in rows if r["decisao_gold"])
        lines.append(f"| {name} | " + " | ".join(str(c[k]) for k in decisions) + " |")
    lines += ["", "## Por papel do gabarito (papel_gt, os 17 papéis; só train e val)", ""]
    roles = sorted({r["papel_gt"] for rows in sets.values() for r in rows if r["papel_gt"]})
    lines += ["| origem | " + " | ".join(roles) + " |", "| --- | " + " | ".join("---" for _ in roles) + " |"]
    for name, rows in sets.items():
        c = Counter(r["papel_gt"] for r in rows if r["papel_gt"])
        lines.append(f"| {name} | " + " | ".join(str(c[k]) for k in roles) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", default=str(DEFAULT_OUT))
    parser.add_argument("--semente", type=int, default=0)
    parser.add_argument("--alta-por-ambiguo", type=int, default=3, help="blocos de confiança alta por bloco ambíguo (no mínimo 3)")
    args = parser.parse_args(argv)
    if args.alta_por_ambiguo < 3:
        parser.error("a amostra de confiança alta tem de ter ao menos 3 blocos por bloco ambíguo")
    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)
    sets = {
        "train": synthetic("train", args.alta_por_ambiguo, args.semente),
        "val": synthetic("val", args.alta_por_ambiguo, args.semente),
        "reais": real(args.alta_por_ambiguo, args.semente),
    }
    for name, rows in sets.items():
        write(out / f"casos_{name}.jsonl", rows)
    (out / "contagens.md").write_text(counts_markdown(sets), encoding="utf-8", newline="\n")
    print(counts_markdown(sets))
    return 0


if __name__ == "__main__":
    sys.exit(main())
