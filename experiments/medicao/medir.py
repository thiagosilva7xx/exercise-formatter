"""Harness de medição: o resultado do programa contra o gabarito (``<id>.gt.json``, ver ``docs/formato_gt.md``)."""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent.parent / "src")))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SIMILARITY = 0.9
TEXT_CHARS = 80
ABSENT = "(ausente)"
KINDS = ("exercicios", "solucoes", "secoes")


def norm(text: str) -> str:

    return " ".join((text or "").split())[:TEXT_CHARS]


def similar(a: str, b: str) -> float:

    b = norm(lead(without_marker(b)))
    a = norm(lead(a))
    a = a[: len(b)] if b else a
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def number_of(value) -> str:
    text = str(value or "").strip()
    return text.lstrip("0") or ("0" if text else "")


_MARKER = re.compile(r"^\s*(?:Quest[aã]o|Exerc[ií]cio)?\s*\d+\s*[.)\-:]?\s*", re.IGNORECASE)


_LEAD = re.compile(r"^[\s–—\-:.]+")


def lead(text: str) -> str:

    return _LEAD.sub("", text or "")


def without_marker(text: str) -> str:
    return _MARKER.sub("", text or "", count=1)




AUX_WORDS = {
    "exercicio", "exercicios", "questao", "questoes", "gabarito", "gabaritos", "resposta", "respostas", "resolucao", "resolucoes",
    "solucao", "solucoes", "comentado", "comentada", "comentados", "comentadas", "enunciado", "enunciados", "lista", "listas",
    "problema", "problemas", "de", "dos", "das", "do", "da", "e", "com",
}


def is_auxiliary(title: str) -> bool:

    folded = "".join(c for c in unicodedata.normalize("NFKD", (title or "").lower()) if not unicodedata.combining(c))
    words = re.findall(r"[a-z]+", folded)
    return bool(words) and all(word in AUX_WORDS for word in words) and not re.search(r"\d", folded)


def split_sections(titles: list[str]) -> tuple[list[str], list[str]]:

    from exercise_formatter.parsing.docx_parser import _is_answer_key_title

    content, aux, in_key = [], [], False
    for title in titles:
        if in_key or is_auxiliary(title) or _is_answer_key_title(title):
            aux.append(title)
        else:
            content.append(title)
        in_key = in_key or _is_answer_key_title(title)
    return content, aux


def obtained(document) -> dict[str, list[dict]]:

    result: dict[str, list[dict]] = {key: [] for key in (*KINDS, "auxiliares")}
    for exercise in document.exercises:
        item = {"number": number_of(exercise.identifier), "text": without_marker(exercise.raw_text),
                "confidence": exercise.confidence.value}
        result["solucoes" if exercise.kind.value == "solution" else "exercicios"].append(item)
    content, _aux = split_sections([s.title.strip() for s in document.sections])
    for section in document.sections:
        title = section.title.strip()
        if title not in content:
            result["auxiliares"].append({"number": "", "text": title})
            continue
        match = re.match(r"^\s*(\d+)\s*[.·)\-]\s*(.*)$", title)
        result["secoes"].append({"number": match.group(1) if match else "", "text": match.group(2) if match else title})
    return result


def inferred_blocks(document) -> list[tuple[str, str]]:

    def text_of(blocks) -> str:
        return " ".join(getattr(b, "text", "") for b in blocks if getattr(b, "text", "").strip())

    units: list[tuple[str, str]] = []
    if document.preamble is not None:
        for paragraph in text_of(document.preamble.blocks).split("\n"):
            if paragraph.strip():
                units.append(("cover", paragraph))
    for section in document.sections:
        units.append(("section_title", section.title))
        for paragraph in text_of(section.blocks).split("\n"):
            if paragraph.strip():
                units.append(("section_body", paragraph))
    for exercise in document.exercises:
        solution = exercise.kind.value == "solution"
        start, rest = ("solution_start", "solution_continuation") if solution else ("exercise_start", "exercise_continuation")
        lines = [line for line in without_marker(exercise.raw_text).split("\n") if line.strip()]
        alternatives = {a.label: text_of(a.blocks) for a in exercise.alternatives}
        for index, line in enumerate(lines):
            units.append((start if index == 0 else rest, line))
        for text in alternatives.values():
            units.append(("alternative", text))
    for element in document.discarded:
        role = {"page_number": "page_number", "header_footer": "header"}.get(element.kind.value)
        if role and element.example:
            units.append((role, element.example))
    return units




def matched_flags(expected: list[dict], got: list[dict]) -> list[bool]:

    free = list(range(len(got)))
    flags = [False] * len(got)
    for item in expected:
        best, best_score = None, SIMILARITY
        for index in free:
            if got[index]["number"] != number_of(item.get("number")):
                continue
            score = similar(got[index]["text"], item.get("first_text") or item.get("title") or "")
            if score >= best_score:
                best, best_score = index, score
        if best is not None:
            free.remove(best)
            flags[best] = True
    return flags


def match_items(expected: list[dict], got: list[dict], numbered: bool = True) -> tuple[int, list[dict], list[dict]]:

    free = list(range(len(got)))
    hits, lost = 0, []
    for item in expected:
        best, best_score = None, SIMILARITY
        for index in free:
            candidate = got[index]
            if (numbered or candidate["number"]) and candidate["number"] != number_of(item.get("number")):
                continue
            score = similar(candidate["text"], item.get("first_text") or item.get("title") or "")
            if score >= best_score:
                best, best_score = index, score
        if best is None:
            lost.append(item)
        else:
            free.remove(best)
            hits += 1
    return hits, [got[i] for i in free], lost


def prf(hits: int, expected: int, got: int) -> tuple[float, float, float]:
    precision = hits / got if got else (1.0 if not expected else 0.0)
    recall = hits / expected if expected else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def roles_confusion(gt_blocks: list[dict], units: list[tuple[str, str]]) -> list[tuple[str, str]]:

    free = list(range(len(units)))
    pairs = []
    for block in gt_blocks:
        best, best_score = None, SIMILARITY
        for index in free:
            score = similar(units[index][1], block.get("text", ""))
            if score >= best_score:
                best, best_score = index, score
        if best is None:
            pairs.append((block["role"], ABSENT))
        else:
            free.remove(best)
            pairs.append((block["role"], units[best][0]))
    return pairs




ARBITERS = ("nenhum", "oraculo", "aleatorio", "fake")
ARBITER_KEYS = ("consultados", "trocas", "corrigiu", "estragou", "sem_gabarito")


def make_arbiter(name: str, gt: dict, seed: int = 0):

    if name == "nenhum":
        return None
    from arbitros import OracleArbiter, RandomArbiter
    from arbitro_llm.arbitro import FakeArbiter

    if name == "oraculo":
        return OracleArbiter(gt.get("blocks", []))
    if name == "aleatorio":
        return RandomArbiter(seed)
    if name == "fake":
        return FakeArbiter()
    raise ValueError(name)


def judge_changes(document, gt: dict) -> dict:

    from arbitros import ROLE_TO_LABEL, OracleArbiter, group

    counts = dict.fromkeys(ARBITER_KEYS, 0)
    summary = getattr(document, "arbiter", None)
    if summary is None:
        return counts
    counts["consultados"] = summary.queried
    counts["trocas"] = len(summary.changes)
    oracle = OracleArbiter(gt.get("blocks", []))
    for change in summary.changes:
        role = oracle.role_of(change.text)
        if role is None:
            counts["sem_gabarito"] += 1
            continue
        right = group(ROLE_TO_LABEL[role])
        before, after = group(change.previous_label) == right, group(change.new_label) == right
        counts["corrigiu"] += (not before) and after
        counts["estragou"] += before and not after
    return counts


def measure_pdf(pdf: Path, gt: dict, arbiter_name: str = "nenhum", seed: int = 0, document=None) -> dict:

    from exercise_formatter.pipeline.pipeline import run_file

    row = {"id": gt.get("id", pdf.stem), "template_id": gt.get("template_id", ""), "features": sorted(gt.get("features", []))}
    try:
        if document is None:
            arbiter = make_arbiter(arbiter_name, gt, seed)
            if arbiter is None:
                document = run_file(str(pdf))
            else:
                from arbitro_llm.leitura import run_pdf

                document = run_pdf(str(pdf), arbiter)
    except Exception as error:  # noqa: BLE001  (um PDF só de imagem, protegido ou corrompido não derruba o lote)
        from exercise_formatter.pipeline.messages import friendly_message

        empty = {"esperado": 0, "obtido": 0, "acertos": 0, "extras": 0, "perdidos": 0}
        for kind, key in (("exercicios", "exercises"), ("solucoes", "solutions"), ("secoes", "sections")):
            row[kind] = {**empty, "esperado": len(gt.get(key, [])), "perdidos": len(gt.get(key, []))}
        row["confusao"] = []
        row["auxiliares"] = 0
        row["erro"] = friendly_message(error, pdf)
        return row
    got = obtained(document)
    expected = {"exercicios": gt.get("exercises", []), "solucoes": gt.get("solutions", []),
                "secoes": [x for x in gt.get("sections", []) if not is_auxiliary(x.get("title", ""))]}
    for kind in KINDS:
        hits, extras, lost = match_items(expected[kind], got[kind], numbered=kind != "secoes")
        row[kind] = {"esperado": len(expected[kind]), "obtido": len(got[kind]), "acertos": hits, "extras": len(extras),
                     "perdidos": len(lost)}
    row["auxiliares"] = len(got["auxiliares"])
    row["confusao"] = roles_confusion(gt["blocks"], inferred_blocks(document)) if gt.get("blocks") else []
    row["arbitro"] = judge_changes(document, gt)
    return row


def aggregate(rows: list[dict]) -> dict:
    total = {kind: Counter() for kind in KINDS}
    for row in rows:
        for kind in KINDS:
            total[kind].update({k: row[kind][k] for k in ("esperado", "obtido", "acertos", "extras", "perdidos")})
    return total


def metric_columns(counts: dict) -> dict:
    columns = {}
    for kind in KINDS:
        c = counts[kind]
        precision, recall, f1 = prf(c["acertos"], c["esperado"], c["obtido"])
        columns.update({f"{kind}_esperado": c["esperado"], f"{kind}_obtido": c["obtido"], f"{kind}_acertos": c["acertos"],
                        f"{kind}_extras": c["extras"], f"{kind}_perdidos": c["perdidos"], f"{kind}_precisao": f"{precision:.4f}",
                        f"{kind}_revocacao": f"{recall:.4f}", f"{kind}_f1": f"{f1:.4f}"})
    return columns


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        if rows:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def measure_dir(directory: Path, arbiter_name: str = "nenhum", seed: int = 0) -> list[dict]:
    rows = []
    for gt_path in sorted(directory.glob("*.gt.json")):
        pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
        if pdf.is_file():
            rows.append(measure_pdf(pdf, json.loads(gt_path.read_text(encoding="utf-8")), arbiter_name, seed))
    return rows


def write_outputs(rows: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    per_pdf = [{"id": r["id"], "template_id": r["template_id"], "features": ";".join(r["features"]),
                **metric_columns({k: Counter(r[k]) for k in KINDS}), "secoes_auxiliares": r["auxiliares"]} for r in rows]
    write_csv(out / "por_pdf.csv", per_pdf)
    by_template, by_feature = defaultdict(list), defaultdict(list)
    for r in rows:
        by_template[r["template_id"]].append(r)
        for feature in r["features"]:
            by_feature[feature].append(r)
    write_csv(out / "por_template.csv", [{"template_id": k, "pdfs": len(v), **metric_columns(aggregate(v))}
                                          for k, v in sorted(by_template.items())])
    write_csv(out / "por_feature.csv", [{"feature": k, "pdfs": len(v), **metric_columns(aggregate(v))}
                                         for k, v in sorted(by_feature.items())])
    confusion = Counter(pair for r in rows for pair in r["confusao"])
    roles = sorted({p for pair in confusion for p in pair})
    if confusion:
        write_csv(out / "confusao.csv", [{"esperado": e, **{g: confusion.get((e, g), 0) for g in roles}}
                                         for e in sorted({e for e, _ in confusion})])
    (out / "resumo.md").write_text(summary(rows, confusion), encoding="utf-8", newline="\n")


def summary(rows: list[dict], confusion: Counter) -> str:
    total = metric_columns(aggregate(rows))
    lines = ["# Resumo da medição", "", f"PDFs medidos: {len(rows)}", "",
             "| item | esperado | obtido | acertos | extras | perdidos | precisão | revocação | F1 |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for kind in KINDS:
        lines.append("| {k} | {a} | {b} | {c} | {d} | {e} | {f} | {g} | {h} |".format(
            k=kind, a=total[f"{kind}_esperado"], b=total[f"{kind}_obtido"], c=total[f"{kind}_acertos"], d=total[f"{kind}_extras"],
            e=total[f"{kind}_perdidos"], f=total[f"{kind}_precisao"], g=total[f"{kind}_revocacao"], h=total[f"{kind}_f1"]))
    arbiter = Counter()
    for r in rows:
        arbiter.update(r.get("arbitro", {}))
    if arbiter["consultados"]:
        damage = arbiter["estragou"] / arbiter["trocas"] if arbiter["trocas"] else 0.0
        lines += ["", "## Árbitro", "", "| consultados | trocas | corrigiram | estragaram | sem gabarito | taxa de dano |", "| --- | --- | --- | --- | --- | --- |",
                  f"| {arbiter['consultados']} | {arbiter['trocas']} | {arbiter['corrigiu']} | {arbiter['estragou']} | {arbiter['sem_gabarito']} | {damage:.4f} |"]
    failed = [r for r in rows if r.get("erro")]
    if failed:
        lines += ["", "## PDFs não lidos (contam como tudo perdido)", ""]
        lines += [f"- {r['id']}: {r['erro']}" for r in failed]
    lines += ["", f"Títulos auxiliares devolvidos (\"Exercícios\", \"Gabarito\" etc.; fora da métrica de seção): {sum(r['auxiliares'] for r in rows)}"]
    worst = sorted(rows, key=lambda r: (r["exercicios"]["acertos"] / max(r["exercicios"]["esperado"], 1), r["id"]))[:5]
    lines += ["", "## Piores PDFs (revocação de exercícios)", ""]
    lines += [f"- {r['id']} ({r['template_id']}): {r['exercicios']['acertos']}/{r['exercicios']['esperado']}" for r in worst]
    if confusion:
        per_role = defaultdict(lambda: [0, 0])
        for (expected_role, got_role), n in sorted(confusion.items()):
            per_role[expected_role][1] += n
            per_role[expected_role][0] += n if expected_role == got_role else 0
        lines += ["", "## Acurácia por papel", "", "| papel | blocos | acurácia |", "| --- | --- | --- |"]
        lines += [f"| {role} | {n} | {hit / n:.4f} |" for role, (hit, n) in sorted(per_role.items())]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Mede o programa contra o gabarito (<id>.gt.json ao lado de cada <id>.pdf).")
    parser.add_argument("--dir", required=True, help="pasta com os PDFs e os .gt.json (ex.: <DADOS>\\corpus\\sintetico\\val)")
    parser.add_argument("--out", help="pasta de saída (padrão: <dir>/_medicao)")
    parser.add_argument("--arbitro", choices=ARBITERS, default="nenhum", help="árbitro de blocos (ver arbitros.py); o padrão é a leitura de sempre")
    parser.add_argument("--semente", type=int, default=0, help="semente do árbitro aleatório")
    args = parser.parse_args(argv)
    directory = Path(args.dir)
    rows = measure_dir(directory, args.arbitro, args.semente)
    if not rows:
        print(f"nenhum par .pdf/.gt.json em {directory}", file=sys.stderr)
        return 2
    write_outputs(rows, Path(args.out) if args.out else directory / "_medicao")
    print(f"{len(rows)} PDF(s) medido(s); resultado em {Path(args.out) if args.out else directory / '_medicao'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
