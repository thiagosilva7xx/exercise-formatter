"""Verificador de zero perda: nenhum caractere do original some ou aparece sem registro."""
import collections
import os
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent / "src")))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

from exercise_formatter.domain.document import ImageRun, MathRun, RawRun  # noqa: E402
from exercise_formatter.domain.models import RegionMode  # noqa: E402
from exercise_formatter.extraction import pdf as P  # noqa: E402
from exercise_formatter.extraction import pdf_orphans  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402

OBJ = "\ufffc"


def chars(text: str) -> collections.Counter:
    return collections.Counter(c for c in text if not c.isspace() and c != OBJ)


def pdf_source(path):
    import pymupdf

    doc = pymupdf.open(str(path))
    pages = [
        (p.rect.height, p.get_text("dict")["blocks"], {i["number"]: i["xref"] for i in p.get_image_info(xrefs=True)}, p.get_drawings(), p.rect.width)
        for p in doc
    ]
    pages = P._restore_font_codes(pages, P._t1_type3_fonts(doc))
    dropped, _ = P._repeated_elements(pages)
    kept, gone = [], []
    for pn, (_h, blocks, *_r) in enumerate(pages):
        for bi, block in enumerate(blocks):
            if block.get("type") == 1:
                continue
            for li, line in enumerate(block["lines"]):
                text = "".join(s.get("raw_text", s["text"]) for s in line["spans"])
                (gone if (pn, bi, li) in dropped else kept).append(text)
    doc.close()
    return "".join(kept), "".join(gone)


def flow_text(rich):
    out, restored, generated = [], [], []
    for p in rich.paragraphs:
        for r in p.runs:
            if isinstance(r, RawRun):
                out.append(r.text)
                restored.extend(r.restored)
                if r.generated:
                    generated.append(r.text)
            else:
                out.append(OBJ)
    return "".join(out), restored, "".join(generated)


NEG = {"=": "≠", "<": "≮", ">": "≯", "≤": "≰", "≥": "≱", "⩽": "≰", "⩾": "≱", "∈": "∉", "∋": "∌", "⊂": "⊄", "⊃": "⊅", "⊆": "⊈", "⊇": "⊉",
       "≡": "≢", "≈": "≉", "∼": "≁", "≃": "≄", "≅": "≇", "∣": "∤", "|": "∤", "∥": "∦", "≺": "⊀", "≻": "⊁", "⊢": "⊬", "∃": "∄"}


def classify(src: collections.Counter, out: collections.Counter, restored: list[str], bar_budget: int, generated: str = ""):
    missing = src - out
    extra = out - src
    a = 0
    kinds = collections.Counter()
    for c in list(missing):
        if ord(c) < 32 or c == "\u0338":
            a += missing.pop(c)
    if extra.get("\ufffd"):
        a += extra.pop("\ufffd")
    made = collections.Counter(generated)
    for c in list(extra):
        take = min(extra[c], made.get(c, 0))
        if take:
            a += take
            kinds["barra e parenteses de fracao reconstruida (texto acrescentado)"] += take
            extra[c] -= take
            if not extra[c]:
                del extra[c]
    pool = collections.Counter("".join(restored))
    for c in list(extra):
        take = min(extra[c], pool.get(c, 0))
        if take:
            a += take
            kinds["texto restaurado por tabela T1 (ligadura, aspas, travessao)"] += take
            extra[c] -= take
            if not extra[c]:
                del extra[c]
    for src_char, neg_char in NEG.items():
        k = min(extra.get(neg_char, 0), missing.get(src_char, 0))
        if k:
            a += 2 * k
            kinds["relacao negada (barra de negacao)"] += 2 * k
            extra[neg_char] -= k
            missing[src_char] -= k
    for c in list(extra):
        name = unicodedata.name(c, "")
        if "DOUBLE-STRUCK CAPITAL" in name:
            letter = name.rsplit(" ", 1)[-1]
            k = min(extra[c], missing.get(letter, 0))
            if k:
                a += 2 * k
                kinds["quadro-negro da MSBM"] += 2 * k
                extra[c] -= k
                missing[letter] -= k
    missing = +missing
    extra = +extra
    b = sum(missing.values()) + sum(extra.values())
    detail = {"faltam": {c: n for c, n in missing.most_common(8)}, "sobram": {c: n for c, n in extra.most_common(8)}}
    detail['a_por_tipo'] = dict(kinds)
    return a, b, detail


def doc_text(d):
    parts = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("text", "title", "raw_text") and isinstance(v, str):
                    if k != "text" or True:
                        parts.append(v)
                elif k in ("issues", "regions", "images", "discarded_page_elements"):
                    continue
                else:
                    walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    parts.extend(e["raw_text"] for e in d["exercises"])
    if d["preamble"]:
        walk(d["preamble"]["blocks"])
    walk(d["sections"])
    return "".join(parts)


def pdf_orphans_report(path, rich):
    import pymupdf

    doc = pymupdf.open(str(path))
    pages = [
        (p.rect.height, p.get_text("dict")["blocks"], {i["number"]: i["xref"] for i in p.get_image_info(xrefs=True)}, p.get_drawings(), p.rect.width)
        for p in doc
    ]
    pages = P._restore_font_codes(pages, P._t1_type3_fonts(doc))
    dropped, _ = P._repeated_elements(pages)
    doc.close()
    remaining: dict[int, collections.Counter] = {}
    for paragraph in rich.paragraphs:
        text = " ".join("".join(r.text for r in paragraph.runs if isinstance(r, RawRun)).split())
        remaining.setdefault(paragraph.page, collections.Counter())[text] += 1
    items = []
    for number, page in enumerate(pages):
        lines = P._region_lines(number, page[1], dropped, False)
        for orphan, above in pdf_orphans.orphan_lines(lines):
            text = " ".join(orphan.text.split())
            pool = remaining.get(number + 1, collections.Counter())
            standalone = pool[text] > 0
            if standalone:
                pool[text] -= 1
            items.append({"pagina": number + 1, "orfa": text, "acima": " ".join(above.text.split())[-70:], "na_saida": standalone})
    flagged = sum(isinstance(r, RawRun) and r.orphan_line for p in rich.paragraphs for r in p.runs)
    return {
        "candidatas": len(items), "na_saida": sum(i["na_saida"] for i in items), "avisadas": flagged,
        "itens": [i for i in items if i["na_saida"]],
    }


def verify(path, arbiter=None, config=None):
    from exercise_formatter.pipeline.pipeline import run_file

    entry = {}
    if str(path).lower().endswith(".pdf"):
        rich = P.PdfExtractor(path).extract()
        src_text, gone = pdf_source(path)
        flow, restored, generated = flow_text(rich)
        regions = "".join(r.text for r in rich.regions.values() if r.mode == RegionMode.DISPLAY)
        a, b, detail = classify(chars(src_text), chars(flow + regions), restored, 0, generated)
        entry["camada1"] = {"a": a, "b": b, "detalhe": detail, "retirados_registrados": len(chars(gone)) and sum(chars(gone).values())}
        entry["orfas"] = pdf_orphans_report(path, rich)
        exercises, preamble, sections = parse_docx_document_full(rich)
    else:
        from exercise_formatter.extraction.docx import DocxExtractor
        from exercise_formatter.parsing.docx_parser import parse_docx_document

        rich = DocxExtractor(path).extract()
        flow, restored, _generated = flow_text(rich)
    if callable(arbiter) and not hasattr(arbiter, "decidir"):
        arbiter = arbiter(path)
    if arbiter is not None and str(path).lower().endswith(".pdf"):
        from arbitro_llm.leitura import run_pdf

        document = run_pdf(path, arbiter, config)
    else:
        document = run_file(path)
    d = document_to_dict(document)
    a2, b2, detail2 = classify(chars(flow), chars(doc_text(d)), [], 0)
    entry["camada2"] = {"a": a2, "b": b2, "detalhe": detail2 if b2 else {}}
    entry["exercicios"] = len(document.exercises)
    return entry


if __name__ == "__main__":
    out = {}
    argv = sys.argv[1:]
    arbiter, config = None, None
    if argv and argv[0] == "--arbitro":
        kind, _, seed = argv[1].partition(":")
        sys.path.insert(0, str(Path(__file__).resolve().parent / "medicao"))
        argv = argv[2:]
        if kind == "aleatorio":
            from arbitros import RandomArbiter

            arbiter = RandomArbiter(int(seed or 0))
        else:
            assert kind == "cache", kind
            import json as _json

            from arbitros import CachedArbiter
            from arbitro_llm.arbitro import ArbiterConfig

            options = {}
            while argv and argv[0].startswith("--"):
                options[argv[0]] = argv[1]
                argv = argv[2:]
            log = {}
            for line in open(options["--cache"], encoding="utf-8"):
                item = _json.loads(line)
                log.setdefault(item["doc"], {})[item["id"]] = item
            config = ArbiterConfig(limiar=float(options.get("--tau", 0.9)))
            field = options.get("--campo", "confianca")
            arbiter = lambda path: CachedArbiter(log.get(Path(path).stem) or log.get(Path(path).name) or {}, field)  # noqa: E731
    for arg in argv[1:]:
        name = Path(arg).name
        try:
            out[name] = verify(arg, arbiter, config)
        except Exception as error:  # noqa: BLE001
            out[name] = {"erro": f"{type(error).__name__}: {str(error)[:80]}"}
        shown = {k: (v if k not in ("detalhe", "orfas") else "") for k, v in out[name].items()}
        orphans = out[name].get("orfas")
        if orphans:
            shown["orfas"] = {k: orphans[k] for k in ("candidatas", "na_saida", "avisadas")}
        print(name[:46], json.dumps(shown, ensure_ascii=False)[:260], flush=True)
    Path(argv[0]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
