"""Gera a folha de rotulagem dos PDFs reais: 200 casos para uma pessoa dizer qual é o rótulo certo de cada bloco."""

from __future__ import annotations

import os

import argparse
import csv
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))
sys.stdout.reconfigure(encoding="utf-8")

import cobertura_arbitro as cobertura  # noqa: E402
import gold_real  # noqa: E402
from arbitros import block_matches  # noqa: E402

from arbitro_llm.arbitro import PONTOS  # noqa: E402

DEFAULT_OUT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "rotulagem"))
DEFAULT_SEED = 20261108
AMBIGUOUS, HIGH = 150, 50
FIELDS = ["id", "pdf", "pagina", "trecho_anterior", "trecho_do_caso", "trecho_seguinte", "rotulo_parser", "rotulo_humano", "observacao"]
UNSURE = "nao_sei"
MEANING = {
    "exercicio": "o bloco abre um exercício (enunciado) de verdade",
    "solucao": "o bloco abre a solução/resposta de um exercício",
    "passo_de_teoria": "um passo numerado de uma explicação ou roteiro, não um exercício",
    "secao": "o bloco é o título de uma seção (abre uma parte do documento)",
    "titulo_do_documento": "o título da prova ou do documento, não de uma seção",
    "preambulo": "texto do cabeçalho ou da capa, antes do conteúdo (não abre exercício nem seção)",
    "continuacao": "continua o texto do bloco de antes (não abre nada)",
    UNSURE: "não dá para decidir olhando só este trecho (o caso sai da avaliação)",
}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def one_line(text: str) -> str:
    return re.sub(r"\s*\n\s*", " ⏎ ", text.strip())


def round_robin(strata: dict, quota: int, rng: random.Random) -> list:

    pools = {key: rng.sample(items, len(items)) for key, items in sorted(strata.items())}
    chosen = []
    while len(chosen) < quota and any(pools.values()):
        for key in sorted(pools):
            if pools[key] and len(chosen) < quota:
                chosen.append(pools[key].pop())
    return chosen


def load_cases(known_rows: list[dict]) -> list[dict]:

    status = {name: row["status"] for name, row in gold_real.read_rows().items()}
    known = [(row["pdf"], norm(row["texto_curto"])) for row in known_rows]
    cases = []
    for path in gold_real.pdf_files():
        if status.get(path.name) in ("fora_de_escopo", "sem_texto"):
            continue
        try:
            _parsed, requests = cobertura.read(path)
        except Exception:  # noqa: BLE001  (o PDF só de imagem não tem texto)
            continue
        for request in requests:
            text = norm(request.texto)
            if not text or any(pdf == path.name and block_matches(text, wanted) for pdf, wanted in known):
                continue
            cases.append({"pdf": path.name, "request": request})
    return cases


def build(seed: int, known_rows: list[dict]) -> tuple[list[dict], dict]:
    cases = load_cases(known_rows)
    rng = random.Random(f"folha:{seed}")
    seen, unique = set(), []
    for case in cases:
        key = (case["pdf"], case["request"].ponto, norm(case["request"].texto))
        if key not in seen:
            seen.add(key)
            unique.append(case)
    def strata(level_filter):
        groups: dict = {}
        for case in unique:
            if level_filter(case["request"].confianca):
                groups.setdefault((case["pdf"], case["request"].ponto), []).append(case)
        return groups

    ambiguous = round_robin(strata(lambda c: c != "alta"), AMBIGUOUS, rng)
    high = round_robin(strata(lambda c: c == "alta"), HIGH, rng)
    chosen = ambiguous + high
    rng.shuffle(chosen)
    rows, secret = [], {}
    for index, case in enumerate(chosen, 1):
        request = case["request"]
        case_id = f"R{index:03d}:{request.id}"
        rows.append({
            "id": case_id, "pdf": case["pdf"], "pagina": request.layout.get("pagina") or "",
            "trecho_anterior": one_line(" ".join(request.contexto_antes))[:400], "trecho_do_caso": one_line(request.texto)[:400],
            "trecho_seguinte": one_line(" ".join(request.contexto_depois))[:400], "rotulo_parser": request.rotulo_atual, "rotulo_humano": "", "observacao": "",
        })
        secret[case_id] = {"confianca": request.confianca, "estrato": [case["pdf"], request.ponto], "amostra": "alta" if request.confianca == "alta" else "ambigua"}
    return rows, secret


def write_sheet(out: Path, seed: int, rows: list[dict], secret: dict) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    sheet = out / f"folha_rotulagem_semente{seed}.csv"
    with open(sheet, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter=";", lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
    legend = out / f"folha_legenda_semente{seed}.csv"
    with open(legend, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";", lineterminator="\r\n")
        writer.writerow(["valor_permitido_em_rotulo_humano", "significado", "vale_nos_pontos"])
        points = {label: [p for p, labels in PONTOS.items() if label in labels] for label in MEANING}
        for label, meaning in MEANING.items():
            writer.writerow([label, meaning, ", ".join(points[label]) if label != UNSURE else "todos"])
        writer.writerow([])
        writer.writerow(["semente do sorteio", seed, ""])
        writer.writerow(["ponto de decisão", "o começo do id (exercicio@123); define quais rótulos valem, ver a coluna acima", ""])
        writer.writerow(["como preencher", "uma linha por caso, na coluna rotulo_humano: um valor desta lista; nao_sei se não der para decidir; não apague linhas", ""])
    secret_path = out / f"folha_sorteio_semente{seed}.json"
    secret_path.write_text(json.dumps({"semente": seed, "casos": secret}, ensure_ascii=False, indent=1), encoding="utf-8")
    return [sheet, legend, secret_path]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", default=str(DEFAULT_OUT))
    parser.add_argument("--semente", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    known = list(csv.DictReader(open(cobertura.GOLD_REAIS, encoding="utf-8", newline="")))
    rows, secret = build(args.semente, known)
    paths = write_sheet(Path(args.saida), args.semente, rows, secret)
    by_kind = {}
    for case_id, info in secret.items():
        key = (info["amostra"], case_id.split(":", 1)[1].split("@")[0])
        by_kind[key] = by_kind.get(key, 0) + 1
    print(f"{len(rows)} casos (semente {args.semente}):")
    for (sample, point), n in sorted(by_kind.items()):
        print(f"  {sample:7} {point:16} {n}")
    for pdf in sorted({r["pdf"] for r in rows}):
        print(f"  {sum(r['pdf'] == pdf for r in rows):3} {pdf[:60]}")
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
