"""Valida a folha de rotulagem preenchida (``tools/gerar_folha_rotulagem.py``) e acrescenta os rótulos a ``docs/gold_blocos_reais.csv`` sem apagar o que já está lá."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(ROOT / "experiments" / "medicao"))

from arbitros import block_matches  # noqa: E402

from arbitro_llm.arbitro import PONTOS  # noqa: E402

DEFAULT_GOLD = ROOT / "docs" / "gold_blocos_reais.csv"
REQUIRED = ["id", "pdf", "pagina", "trecho_anterior", "trecho_do_caso", "trecho_seguinte", "rotulo_parser", "rotulo_humano", "observacao"]
GOLD_FIELDS = ["id", "pdf", "pagina", "texto_curto", "rotulo_parser", "rotulo_assistente", "rotulo_autor", "rotulo_final", "rotulo_correto", "revisado_pelo_autor", "data_revisao",
               "ajuste_do_autor", "origem", "origem_revisao", "uso"]
UNSURE = "nao_sei"
FIRST_ORIGIN = "etapa 6: rótulo escrito à mão a partir da estrutura dos PDFs (por assistente de inteligência artificial, sem segunda conferência)"
USE = "avaliacao"


def assistant_label(key_row: dict) -> str:
    if "rotulo_assistente" in key_row:
        return key_row["rotulo_assistente"].strip()
    return next((value for name, value in key_row.items() if name.startswith("rotulo_") and name != "rotulo_parser"), "").strip()


class SheetError(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("⏎", " ").casefold()).strip()


def read_sheet(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
    return rows


def validate(rows: list[dict], lottery_ids: set[str] | None = None) -> list[str]:
    problems: list[str] = []
    if not rows:
        return ["a folha está vazia"]
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return [f"faltam colunas: {', '.join(missing)}"]
    seen_ids: dict[str, int] = {}
    seen_text: dict[tuple[str, str], str] = {}
    for line, row in enumerate(rows, 2):
        case_id = (row["id"] or "").strip()
        if not case_id and not any((v or "").strip() for v in row.values()):
            problems.append(f"linha {line}: linha vazia")
            continue
        if not case_id:
            problems.append(f"linha {line}: sem id")
            continue
        if case_id in seen_ids:
            problems.append(f"linha {line}: id repetido ({case_id}, já na linha {seen_ids[case_id]})")
        seen_ids[case_id] = line
        label = (row["rotulo_humano"] or "").strip()
        point = case_id.split(":", 1)[-1].split("@")[0]
        allowed = {*PONTOS.get(point, ()), UNSURE}
        if not label:
            problems.append(f"linha {line} ({case_id}): rotulo_humano vazio")
        elif label not in allowed:
            problems.append(f"linha {line} ({case_id}): valor não permitido {label!r}; no ponto {point!r} valem: {', '.join(sorted(allowed))}")
        if point not in PONTOS:
            problems.append(f"linha {line} ({case_id}): ponto de decisão desconhecido {point!r}")
        key = (row["pdf"], norm(row["trecho_do_caso"]))
        if key in seen_text:
            problems.append(f"linha {line} ({case_id}): o mesmo trecho do mesmo PDF já está em {seen_text[key]}")
        seen_text[key] = case_id
    if lottery_ids is not None:
        absent = sorted(lottery_ids - set(seen_ids))
        extra = sorted(set(seen_ids) - lottery_ids)
        if absent:
            problems.append(f"{len(absent)} caso(s) do sorteio foram apagados da folha (ex.: {', '.join(absent[:3])})")
        if extra:
            problems.append(f"{len(extra)} id(s) não estão no sorteio (ex.: {', '.join(extra[:3])})")
    return problems


def read_gold(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
    for row in rows:
        row.setdefault("origem", None)
        row.setdefault("uso", None)
        row["origem"] = row["origem"] or FIRST_ORIGIN
        row["uso"] = row["uso"] or USE
    return rows


def short_text(row: dict) -> str:
    return re.sub(r"\s+", " ", row["trecho_do_caso"].replace("⏎", " ")).strip()[:80]


def merge(gold: list[dict], rows: list[dict], origin: str) -> tuple[list[dict], dict]:

    merged = [dict(row) for row in gold]
    known = [(row["pdf"], norm(row["texto_curto"])) for row in gold]
    stats = {"acrescentados": 0, "nao_sei": 0, "ja_no_gold": 0}
    for row in rows:
        label = row["rotulo_humano"].strip()
        if label == UNSURE:
            stats["nao_sei"] += 1
            continue
        text = short_text(row)
        wanted = norm(text)
        if any(pdf == row["pdf"] and block_matches(wanted, old) for pdf, old in known):
            stats["ja_no_gold"] += 1
            continue
        merged.append({"pdf": row["pdf"], "pagina": row["pagina"], "texto_curto": text, "rotulo_parser": row["rotulo_parser"], "rotulo_correto": label, "origem": origin, "uso": USE})
        known.append((row["pdf"], wanted))
        stats["acrescentados"] += 1
    return merged, stats


def write_gold(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GOLD_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in GOLD_FIELDS} for row in rows)


REVIEW_ADJUSTMENTS = {
    **{code: ("preambulo", "ajuste dado pelo autor em 14/11/2026: a coluna dele diz secao, mas o 'QUESTÃO n' funciona como preâmbulo do exercício") for code in ("R041", "R072", "R087", "R168", "R197")},
    "R098": ("exercicio", "ajuste dado pelo autor em 14/11/2026: não é de fato um exercício, mas ele decidiu manter exercicio"),
}


AUTHOR_CORRECTIONS = {
    "R191": ("secao", "correção dada pelo autor em chat em 14/11/2026: o cabeçalho 'Matéria – Questões de X a Y' é seção, coerente com o gabarito de seções dos 17 PDFs"),
    "R009": ("secao", "correção dada pelo autor em chat em 14/11/2026: 'SANTANA (AP)' é seção, igual a 'MAZAGÃO (AP)' (R138)"),
}
CORRECTION_ORIGIN = "decisão do autor em chat em 14/11/2026"


def normalize_label(text: str) -> str:
    import unicodedata

    plain = "".join(c for c in unicodedata.normalize("NFKD", (text or "").strip().lower()) if not unicodedata.combining(c))
    plain = re.sub(r"\s+", " ", plain)
    return UNSURE if plain in ("nao sei", UNSURE) else plain


def read_semicolon(path: Path) -> list[dict]:
    return list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))


def apply_review(gold_path: Path, sheet_path: Path, review_path: Path, key_path: Path, rotulador: str, date_text: str) -> tuple[list[dict], list[dict], dict]:

    sheet = read_sheet(sheet_path)
    review = {r["id"].strip(): r for r in read_semicolon(review_path)}
    key = {r["id"].strip(): r for r in read_semicolon(key_path)}
    problems = []
    by_id = {r["id"].strip(): r for r in sheet}
    if set(review) != set(key):
        problems.append("os ids da revisão e da chave não são os mesmos")
    for case_id in review:
        if case_id not in by_id:
            problems.append(f"{case_id}: não está na folha")
            continue
        row, k = by_id[case_id], key.get(case_id, {})
        if k and normalize_label(row["rotulo_humano"]) != assistant_label(k):
            problems.append(f"{case_id}: o rótulo do assistente na folha ({row['rotulo_humano']}) difere da chave ({assistant_label(k)})")
        if k and row["rotulo_parser"].strip() != k["rotulo_parser"].strip():
            problems.append(f"{case_id}: o rótulo do parser na folha difere da chave")
    old = read_gold(gold_path)
    round6 = [r for r in old if (r.get("origem") or "").startswith("etapa 6")]
    old_sheet = [r for r in old if not (r.get("origem") or "").startswith("etapa 6")]
    if any(r.get("rotulo_assistente") for r in old_sheet):
        old_sheet = [*old_sheet, *read_gold(gold_path.with_name("gold_blocos_reais_fora_da_avaliacao.csv"))]
        old_sheet = [{**r, "rotulo_correto": r["rotulo_assistente"]} for r in old_sheet if r.get("rotulo_assistente") != UNSURE]
    if problems:
        raise SheetError(problems)
    out, outside, invalid = [], [], []
    for row in round6:
        out.append({**{f: row.get(f, "") for f in GOLD_FIELDS}, "rotulo_assistente": row["rotulo_correto"], "rotulo_final": row["rotulo_correto"], "revisado_pelo_autor": "nao"})
    old_by_text = [(r["pdf"], norm(r["texto_curto"]), r["rotulo_correto"]) for r in old_sheet]
    matched_old = 0
    for row in sheet:
        case_id = row["id"].strip()
        code = case_id.split(":", 1)[0]
        point = case_id.split(":", 1)[-1].split("@")[0]
        assistant = normalize_label(row["rotulo_humano"])
        author = normalize_label(review[case_id]["rotulo_humano"]) if case_id in review else ""
        text = short_text(row)
        wanted = norm(text)
        previous = next((lab for pdf, old_text, lab in old_by_text if pdf == row["pdf"] and block_matches(wanted, old_text)), None)
        if assistant != UNSURE:
            matched_old += 1
            if previous is not None and previous != assistant:
                problems.append(f"{case_id}: o gold antigo tinha {previous} e a folha diz {assistant}")
        note = ""
        corrected = case_id in review and code in AUTHOR_CORRECTIONS
        if corrected:
            written = author
            author, note = AUTHOR_CORRECTIONS[code]
            note = f"{note}; valor da coluna dele na revisão: {written}"
        if case_id in review:
            final = author
            if code in REVIEW_ADJUSTMENTS:
                final, note = REVIEW_ADJUSTMENTS[code]
                note = f"{note}; valor da coluna dele: {author}"
        else:
            final = assistant
        if final != UNSURE and final not in PONTOS.get(point, ()):
            invalid.append((case_id, point, final))
        new = {
            "id": case_id, "pdf": row["pdf"], "pagina": row["pagina"], "texto_curto": text, "rotulo_parser": row["rotulo_parser"].strip(), "rotulo_assistente": assistant,
            "rotulo_autor": author, "rotulo_final": final, "rotulo_correto": final if final != UNSURE else "", "revisado_pelo_autor": "sim" if case_id in review else "nao",
            "data_revisao": date_text if case_id in review else "", "ajuste_do_autor": note,
            "origem": f"folha 7.4: assistente de IA com revisão visual dos PDFs ({rotulador})",
            "origem_revisao": (f"{review_path.name} (chave {key_path.name})" + (f"; {CORRECTION_ORIGIN}" if corrected else "")) if case_id in review else "", "uso": USE,
        }
        (outside if final == UNSURE else out).append(new)
    if matched_old != len(old_sheet):
        problems.append(f"o gold antigo tinha {len(old_sheet)} casos da folha e a folha tem {matched_old} decididos pelo assistente")
    if problems:
        raise SheetError(problems)
    report = {"folha": len(sheet), "decididos": sum(1 for r in out if r["id"]), "fora": [r["id"] for r in outside], "revisados": len(review), "invalidos_no_ponto": invalid, "etapa6": len(round6),
              "corrigidos": sorted(r["id"].split(":", 1)[0] for r in out if r["id"].split(":", 1)[0] in AUTHOR_CORRECTIONS and r["revisado_pelo_autor"] == "sim")}
    return out, outside, report


def log_line(path: Path, text: str) -> None:
    note = path.with_suffix(".md")
    previous = note.read_text(encoding="utf-8") if note.exists() else ""
    note.write_text(previous.rstrip("\n") + "\n" + text + "\n" if previous else text + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folha", help="o CSV da folha de rotulagem, preenchido")
    parser.add_argument("--rotulador", required=True, help="quem rotulou (fica registrado no gold)")
    parser.add_argument("--data", default=date.today().isoformat(), help="quando rotulou (AAAA-MM-DD; padrão: hoje)")
    parser.add_argument("--destino", default=str(DEFAULT_GOLD))
    parser.add_argument("--sem-gravar", action="store_true", help="só valida e mostra as contagens")
    parser.add_argument("--revisao", help="o CSV da revisão do autor (separador ';'): refaz o gold com rotulo_final")
    parser.add_argument("--chave", help="o CSV com o grupo de cada caso revisado (id;grupo;rotulo_parser;rotulo_assistente)")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.data):
        parser.error("--data deve ser AAAA-MM-DD")
    sheet = Path(args.folha)
    rows = read_sheet(sheet)
    lottery = None
    found = re.search(r"semente(\d+)", sheet.name)
    sorteio = sheet.with_name(f"folha_sorteio_semente{found.group(1)}.json") if found else None
    if sorteio is not None and sorteio.exists():
        lottery = set(json.loads(sorteio.read_text(encoding="utf-8"))["casos"])
    problems = validate(rows, lottery)
    if problems:
        print(f"{len(problems)} problema(s); nada foi gravado:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    destination = Path(args.destino)
    if args.revisao:
        if not args.chave:
            parser.error("--revisao pede --chave")
        try:
            gold, outside, report = apply_review(destination, sheet, Path(args.revisao), Path(args.chave), args.rotulador.strip(), args.data)
        except SheetError as error:
            print(f"{len(error.problems)} problema(s); nada foi gravado:", file=sys.stderr)
            for problem in error.problems:
                print(f"  - {problem}", file=sys.stderr)
            return 2
        print(f"{report['folha']} casos da folha: {report['decididos']} decididos no gold (+ {report['etapa6']} da etapa 6), {len(report['fora'])} fora da avaliação ({', '.join(report['fora'])}), {report['revisados']} revisados pelo autor")
        for case_id, point, final in report["invalidos_no_ponto"]:
            print(f"  aviso: {case_id}: o rótulo {final!r} não vale no ponto {point!r}; registrado como está")
        if args.sem_gravar:
            return 0
        write_gold(destination, gold)
        write_gold(destination.with_name("gold_blocos_reais_fora_da_avaliacao.csv"), outside)
        extra = f" Correções posteriores do autor aplicadas: {', '.join(report['corrigidos'])}." if report["corrigidos"] else ""
        log_line(destination, f"- {args.data}: revisão do autor ({Path(args.revisao).name}) aplicada: {report['revisados']} casos revisados, {report['decididos']} casos da folha decididos, {len(report['fora'])} fora da avaliação.{extra}")
        print(f"gravado em {destination}")
        return 0
    origin = f"folha 7.4: rotulado por {args.rotulador.strip()} em {args.data}"
    merged, stats = merge(read_gold(destination), rows, origin)
    print(f"{len(rows)} casos válidos: {stats['acrescentados']} acrescentados, {stats['nao_sei']} nao_sei (fora do gold), {stats['ja_no_gold']} já estavam no gold")
    if args.sem_gravar:
        return 0
    write_gold(destination, merged)
    log_line(destination, f"- {args.data}: {stats['acrescentados']} caso(s) da folha {sheet.name} rotulados por {args.rotulador.strip()} ({stats['nao_sei']} nao_sei; {stats['ja_no_gold']} já presentes).")
    print(f"gravado em {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
