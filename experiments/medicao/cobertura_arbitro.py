"""Cobertura do árbitro: dos erros que o parser comete, quantos caem em blocos que chegariam ao árbitro (confiança média ou baixa).

Uso: ``python experiments/medicao/cobertura_arbitro.py`` (escreve ``cobertura_arbitro.md``). Só train e val do corpus sintético e os blocos errados
conhecidos dos PDFs reais (``docs/gold_blocos_reais.csv``); o test não entra.

Para cada bloco que o árbitro poderia ver (``arbitro.collect_requests`` com os três níveis de confiança) o gabarito do corpus diz o rótulo certo
(``arbitros.OracleArbiter.role_of``); o bloco está **errado** quando o grupo do rótulo do parser (``arbitros.group``) é outro. Há também os erros de
**omissão**: uma seção do gabarito que a leitura não leu e que nem sequer é um título grande candidato (nunca chegaria ao árbitro).
"""

from __future__ import annotations

import os

import csv
import re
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
from arbitros import ROLE_TO_LABEL, OracleArbiter, block_matches, group  # noqa: E402

from exercise_formatter.domain.models import Confidence  # noqa: E402
from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from arbitro_llm.arbitro import collect_requests  # noqa: E402

ROOT = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "sintetico"))
GOLD_REAIS = HERE.parent.parent / "docs" / "gold_blocos_reais.csv"
ALL = (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW)
LEVELS = ("alta", "media", "baixa")


def read_full(pdf: Path):

    rich = PdfExtractor(pdf).extract()
    parsed = parse_docx_document_full(rich)
    view = DocumentView(rich)
    return parsed, collect_requests(view, *parsed, levels=ALL), view


def read(pdf: Path):
    parsed, requests, _view = read_full(pdf)
    return parsed, requests


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def synthetic() -> tuple[dict, list, list]:
    tally: dict[tuple[str, str], Counter] = defaultdict(Counter)
    errors, omissions = [], []
    for part in ("train", "val"):
        for gt_path in sorted((ROOT / part).glob("*.gt.json")):
            import json

            pdf = gt_path.with_name(gt_path.name[: -len(".gt.json")] + ".pdf")
            gt = json.loads(gt_path.read_text(encoding="utf-8"))
            (exercises, preamble, sections), requests = read(pdf)
            oracle = OracleArbiter(gt.get("blocks", []))
            for request in requests:
                role = oracle.role_of(request.texto)
                cell = tally[(request.ponto, request.confianca)]
                if role is None:
                    cell["sem_gabarito"] += 1
                    continue
                right = ROLE_TO_LABEL[role]
                wrong = group(request.rotulo_atual) != group(right)
                cell["blocos"] += 1
                cell["errados"] += wrong
                if wrong:
                    errors.append((gt["template_id"], pdf.stem, request.ponto, request.confianca, request.texto[:48], request.rotulo_atual, right))
            got = [s.title for s in sections]
            for item in gt.get("sections", []):
                title = item.get("title", "")
                if medir.is_auxiliary(title) or any(medir.similar(g, title) >= medir.SIMILARITY or norm(title) in norm(g) for g in got):
                    continue
                reached = any(
                    r.ponto == "titulo_recusado" and (medir.similar(r.texto, title) >= medir.SIMILARITY or norm(title) in norm(r.texto))
                    for r in requests
                )
                omissions.append((gt["template_id"], pdf.stem, title[:48], reached))
    return tally, errors, omissions


def real() -> list[dict]:
    rows = list(csv.DictReader(open(GOLD_REAIS, encoding="utf-8-sig", newline="")))
    rows = [r for r in rows if group(r["rotulo_parser"]) != group(r["rotulo_correto"])]
    by_name = {p.name: p for p in gold_real.pdf_files()}
    cache: dict[str, list] = {}
    result = []
    for row in rows:
        name = row["pdf"]
        if name not in cache:
            cache[name] = read(by_name[name])[1]
        wanted = norm(row["texto_curto"])
        found = None
        for request in cache[name]:
            text = norm(request.texto)
            if block_matches(text, wanted):
                found = request
                break
        result.append({**row, "pedido": found})
    return result


def main() -> None:
    tally, errors, omissions = synthetic()
    lines = ["# Cobertura do árbitro", "",
             "Gerado por `experiments/medicao/cobertura_arbitro.py`: train e val do corpus sintético (o test não entra) e os blocos errados conhecidos dos PDFs reais "
             "(`docs/gold_blocos_reais.csv`). Bloco errado: o grupo do rótulo do parser difere do rótulo do gabarito (exercício, solução, seção ou 'não abre nada').", "",
             "## Blocos por ponto de decisão e confiança (train e val)", "",
             "Seções e títulos grandes não têm confiança própria no modelo do documento: a política de consulta dá a elas a da base de leitura "
             "(`arbitro.CONFIANCA_DA_BASE`: palavra de seção = alta, numeração ou capítulo = média, só fonte maior = baixa; título grande que o parser recusou = baixa).", "",
             "| ponto | confiança | blocos | errados | % certos | sem bloco no gabarito |", "| --- | --- | --- | --- | --- | --- |"]
    totals = Counter()
    for (ponto, level), cell in sorted(tally.items(), key=lambda kv: (kv[0][0], LEVELS.index(kv[0][1]))):
        n, wrong = cell["blocos"], cell["errados"]
        lines.append(f"| {ponto} | {level} | {n} | {wrong} | {100 * (n - wrong) / n:.1f} | {cell['sem_gabarito']} |" if n else f"| {ponto} | {level} | 0 | 0 | n/d | {cell['sem_gabarito']} |")
        totals[level, "n"] += n
        totals[level, "errados"] += wrong
    lines += ["", "## Erros por confiança do parser (train e val)", "", "| confiança | blocos | errados | chega ao árbitro |", "| --- | --- | --- | --- |"]
    wrong_total = sum(totals[level, "errados"] for level in LEVELS)
    for level in LEVELS:
        lines.append(f"| {level} | {totals[level, 'n']} | {totals[level, 'errados']} | {'sim' if level != 'alta' else 'não'} |")
    reached = totals["media", "errados"] + totals["baixa", "errados"]
    lines += ["", f"Erros de rótulo em blocos que o árbitro vê: **{reached} de {wrong_total}**." if wrong_total else "Nenhum erro de rótulo.", ""]
    grouped = Counter((t, ponto, level, atual, certo) for t, _pdf, ponto, level, _txt, atual, certo in errors)
    lines += ["### Erros (train e val), por template", "", "| template | ponto | confiança | parser | certo | PDFs |", "| --- | --- | --- | --- | --- | --- |"]
    for (t, ponto, level, atual, certo), n in sorted(grouped.items()):
        lines.append(f"| {t} | {ponto} | {level} | {atual} | {certo} | {n} |")
    reach, lost = [o for o in omissions if o[3]], [o for o in omissions if not o[3]]
    lines += ["", "## Seções do gabarito que a leitura não leu (omissões; train e val)", "",
              f"Total: {len(omissions)}; o título é um candidato grande que o árbitro vê (``titulo_recusado``): {len(reach)}; **fora do alcance** (nunca chega ao árbitro): {len(lost)}.", "",
              "| template | PDFs | seção | chega ao árbitro |", "| --- | --- | --- | --- |"]
    by_title = Counter((t, title, r) for t, _pdf, title, r in omissions)
    for (t, title, r), n in sorted(by_title.items()):
        lines.append(f"| {t} | {n} | {title} | {'sim' if r else 'não'} |")
    lines += ["", "## PDFs reais: blocos errados conhecidos (`docs/gold_blocos_reais.csv`)", "",
              "| PDF | pág. | bloco | parser | confiança | certo | chega ao árbitro |", "| --- | --- | --- | --- | --- | --- | --- |"]
    shown = Counter()
    for row in real():
        request = row["pedido"]
        level = request.confianca if request else "sem pedido"
        arrives = "sim" if request and request.confianca != "alta" else "não"
        shown[arrives] += 1
        lines.append(f"| {row['pdf'][:32]} | {row['pagina']} | {row['texto_curto'][:40]} | {row['rotulo_parser']} | {level} | {row['rotulo_correto']} | {arrives} |")
    lines += ["", f"Chegam ao árbitro: {shown['sim']} de {shown['sim'] + shown['não']}."]
    out = HERE / "cobertura_arbitro.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
