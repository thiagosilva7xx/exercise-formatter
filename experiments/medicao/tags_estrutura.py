"""Mede o que a árvore de estrutura marcada do PDF (``/StructTreeRoot``) diz sobre os exercícios, **sem mudar o programa**; escreve ``tags_estrutura.md``."""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import cobertura_arbitro as cobertura  # noqa: E402
import gold_real  # noqa: E402
import pymupdf  # noqa: E402
import pypdf  # noqa: E402
from exercise_formatter.domain.models import ExerciseKind  # noqa: E402

OUT = HERE / "tags_estrutura.md"
EXTRA = Path.home() / "Downloads" / "2024_SISTEMATICA2_6oANO_prova.pdf.pdf"
NUMERIC = re.compile(r"^\(?(\d{1,3})[.)\-:]?$")


def marked_content_text(page) -> dict[int, str]:

    stack: list = []
    found: dict[int, str] = defaultdict(str)
    resources = page.get("/Resources")
    properties = resources.get("/Properties", {}) if resources is not None else {}

    def before(operator, args, _cm, _tm):
        if operator == b"BDC":
            mcid = None
            if len(args) >= 2:
                props = properties.get(args[1]) if isinstance(args[1], str) else args[1]
                if props is not None:
                    props = props.get_object() if hasattr(props, "get_object") else props
                    mcid = props.get("/MCID") if hasattr(props, "get") else None
            stack.append(mcid)
        elif operator == b"BMC":
            stack.append(None)
        elif operator == b"EMC" and stack:
            stack.pop()

    def text(value, _cm, _tm, _font, _size):
        for mcid in reversed(stack):
            if mcid is not None:
                found[mcid] += value
                break

    page.extract_text(visitor_operand_before=before, visitor_text=text)
    return found


class Tree:
    def __init__(self, path: Path) -> None:
        self.reader = pypdf.PdfReader(str(path))
        root = self.reader.trailer["/Root"]
        self.has_tree = "/StructTreeRoot" in root
        self.root = root["/StructTreeRoot"] if self.has_tree else None
        self.page_of = {page.indirect_reference.idnum: index for index, page in enumerate(self.reader.pages)}
        self._texts: dict[int, dict[int, str]] = {}

    def page_text(self, index: int | None) -> dict[int, str]:
        if index is None:
            return {}
        if index not in self._texts:
            self._texts[index] = marked_content_text(self.reader.pages[index])
        return self._texts[index]

    def text_of(self, node, page) -> str:
        node = node.get_object()
        page = self.page_index(node, page)
        out = ""
        for child in self._kids(node):
            if isinstance(child, int):
                out += self.page_text(page).get(child, "")
                continue
            child = child.get_object()
            if child.get("/Type") == "/MCR":
                where = self.page_index(child, page)
                out += self.page_text(where).get(child.get("/MCID"), "")
            elif "/S" in child or "/K" in child:
                out += self.text_of(child, page)
        return out

    def page_index(self, node, default):

        try:
            reference = node.raw_get("/Pg")
        except KeyError:
            return default
        return self.page_of.get(getattr(reference, "idnum", None), default)

    @staticmethod
    def _kids(node):
        kids = node.get("/K")
        return [] if kids is None else (kids if isinstance(kids, list) else [kids])

    def walk(self):

        seen: set[int] = set()

        def visit(node, page, depth):
            obj = node.get_object()
            if id(obj) in seen or depth > 300:
                return
            seen.add(id(obj))
            page = self.page_index(obj, page)
            if "/S" in obj:
                yield str(obj["/S"]), page, node
            for child in self._kids(obj):
                if isinstance(child, int):
                    continue
                child_obj = child.get_object()
                if hasattr(child_obj, "get") and child_obj.get("/Type") != "/MCR" and ("/S" in child_obj or "/K" in child_obj):
                    yield from visit(child, page, depth + 1)

        yield from visit(self.root, None, 0)


def pymupdf_view(path: Path) -> str:
    document = pymupdf.open(str(path))
    value = document.xref_get_key(document.pdf_catalog(), "StructTreeRoot")
    return f"{value[0]}: {value[1]}" if value[0] != "null" else "null"


def analyze(path: Path) -> dict:
    tree = Tree(path)
    info = {"name": path.name, "has_tree": tree.has_tree, "pymupdf": pymupdf_view(path), "types": Counter(), "labels": []}
    if not tree.has_tree:
        return info
    for kind, page, node in tree.walk():
        info["types"][kind] += 1
        if kind == "/Lbl":
            info["labels"].append((page, tree.text_of(node, page).strip()))
    return info


def label_kind(text: str) -> str:
    if NUMERIC.match(text):
        return "número"
    if re.match(r"^\(?[A-Za-z]\)?[.)]?$", text):
        return "letra"
    if text in ("•", "-", "–", "·", "◦", "▪", ""):
        return "marcador/vazio"
    return "outro"


def compare(path: Path, labels: list[tuple[int | None, str]]) -> dict:

    parsed, _requests, _view = cobertura.read_full(path)
    exercises = [e for e in parsed[0] if e.kind == ExerciseKind.STATEMENT]
    tag_numbers = [int(NUMERIC.match(t).group(1)) for _, t in labels if NUMERIC.match(t)]
    parser_numbers = [int(m.group()) for m in (re.match(r"\d+", e.identifier) for e in exercises) if m]
    matcher = SequenceMatcher(a=tag_numbers, b=parser_numbers, autojunk=False)
    only_parser: list = []
    only_tags: list[int] = []
    agree = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            agree += i2 - i1
        else:
            only_tags += tag_numbers[i1:i2]
            only_parser += [exercises[j] for j in range(j1, j2) if re.match(r"\d+", exercises[j].identifier)]
    by_confidence = Counter(e.confidence.value for e in exercises)
    return {
        "tags": len(tag_numbers), "parser": len(exercises), "agree": agree, "only_tags": only_tags, "only_parser": only_parser,
        "confidence": by_confidence,
        "low_or_medium": [e for e in exercises if e.confidence.value != "high"],
        "alternatives": sum(len(e.alternatives) for e in exercises),
        "issues": Counter(issue.split(":")[0][:60] for e in exercises if e.confidence.value != "high" for issue in e.issues),
    }


def main() -> int:
    paths = list(gold_real.pdf_files())
    if EXTRA.exists() and EXTRA not in paths:
        paths.append(EXTRA)
    lines = [
        "# Árvore de estrutura marcada dos PDFs (`/StructTreeRoot`)",
        "",
        "Medição, gerada por `experiments/medicao/tags_estrutura.py`; **nada foi mudado no parser, na confiança nem na janela**. "
        "Pergunta: as marcas de acessibilidade (`/Lbl`, `/LI`...) dizem onde estão os exercícios, e o parser concorda?",
        "",
        "## Quais PDFs têm a árvore",
        "",
        "| PDF | árvore | PyMuPDF vê (nível baixo) | tipos mais comuns |",
        "| --- | --- | --- | --- |",
    ]
    tagged = []
    for path in paths:
        info = analyze(path)
        top = ", ".join(f"`{k}` {v}" for k, v in info["types"].most_common(6)) or "—"
        mark = " (fora dos 17)" if path == EXTRA else ""
        lines.append(f"| {path.name[:60]}{mark} | {'sim' if info['has_tree'] else 'não'} | {info['pymupdf']} | {top} |")
        if info["has_tree"]:
            tagged.append((path, info))
    lines += ["", f"Com a árvore: **{sum(1 for p, _ in tagged if p != EXTRA)} dos 17** reais (mais o SAS 6º ano, fora dos 17). Os outros não têm `/StructTreeRoot` (LaTeX/Word sem marcação, slides, imagem).", ""]
    lines += [
        "**PyMuPDF:** na 1.28.2 não há API para a árvore (não existe leitura de `StructElem`); só o catálogo pelo nível baixo (`xref_get_key`) mostra que a raiz existe. "
        "O texto de cada rótulo vem do pypdf, casando o `/MCID` do elemento com o conteúdo marcado (`BDC`...`EMC`) do fluxo da página. Quem fosse usar as marcas no programa precisaria do pypdf (hoje só do extra de conferência `pdfcheck`) ou de reescrever esse casamento sobre o PyMuPDF.",
        "",
        "## Rótulos (`/Lbl`) por tipo",
        "",
        "| PDF | `/Lbl` | número | letra | marcador ou vazio | outro |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    names = {"high": "alta", "medium": "média", "low": "baixa"}
    comparisons = []
    for path, info in tagged:
        kinds = Counter(label_kind(t) for _, t in info["labels"])
        lines.append(f"| {path.name[:60]} | {len(info['labels'])} | {kinds['número']} | {kinds['letra']} | {kinds['marcador/vazio']} | {kinds['outro']} |")
        if kinds["número"]:
            comparisons.append((path, info))
    lines += [""]
    for path, info in tagged:
        if not info["labels"]:
            reason = "listas (`/L`, `/LI`, `/LBody`) sem `/Lbl`: o número da lista não é um elemento marcado" if info["types"]["/LI"] else "sem elementos de lista"
            lines.append(f"- `{path.name[:60]}`: {reason} (`/LI` {info['types']['/LI']}, `/L` {info['types']['/L']}, `/P` {info['types']['/P']}).")
    lines += ["", "## Os rótulos numéricos contra os exercícios do parser", ""]
    for path, info in comparisons:
        result = compare(path, info["labels"])
        lines += [
            f"### {path.name}" + (" (fora dos 17)" if path == EXTRA else ""),
            "",
            f"- rótulos numéricos nas marcas: **{result['tags']}**; exercícios (enunciados) do parser: **{result['parser']}**; "
            f"alinhados por número e ordem: **{result['agree']}**.",
            f"- só nas marcas (o parser não tem exercício com esse número, no ponto da sequência): {len(result['only_tags'])}"
            + (f" — {result['only_tags'][:20]}" if result["only_tags"] else "") + ".",
            f"- só no parser (as marcas não têm rótulo): {len(result['only_parser'])}"
            + (f" — {[e.identifier for e in result['only_parser'][:20]]}" if result["only_parser"] else "") + ".",
            f"- rótulos de letra nas marcas (alternativas): **{sum(1 for _, t in info['labels'] if label_kind(t) == 'letra')}**; alternativas que o parser achou: **{result['alternatives']}**.",
            f"- confiança do parser nos {result['parser']} exercícios: " + ", ".join(f"{names[k]} {v}" for k, v in sorted(result["confidence"].items())) + ".",
        ]
        flagged = result["low_or_medium"]
        only_ids = {id(e) for e in result["only_parser"]}
        crossed = Counter(("sem rótulo nas marcas" if id(e) in only_ids else "o número confere com um rótulo das marcas") for e in flagged)
        lines += [f"- exercícios de confiança **média ou baixa** ({len(flagged)}): " + (", ".join(f"{k}: {v}" for k, v in crossed.items()) if flagged else "nenhum") + ".",
                  "- motivos (`issues`) desses exercícios: " + ("; ".join(f"{text} ({count})" for text, count in result["issues"].most_common(4)) or "—") + ".", ""]
    if not comparisons:
        lines += ["Nenhum PDF tem rótulos numéricos nas marcas.", ""]
    lines += [
        "## Leitura",
        "",
        "- **Poucos PDFs, e só um com rótulo:** dos 17 reais, 4 têm a árvore; só o SAS do 7º ano (e o do 6º, fora dos 17) traz `/Lbl` com o número do exercício. O de física (`aquecimento`) tem listas sem `/Lbl`; o edital é tabela e parágrafo; a lista de questões usa `Text body` e cabeçalhos `H3/H4`. É **um** PDF de verdade com rótulos (dois, contando o 6º): **não dá para concluir nada geral**.",
        "- **Nos dois SAS, as marcas e o parser dizem exatamente o mesmo:** os 55 números de exercício e as 220 letras de alternativa das marcas batem, um a um e na mesma ordem, com os 55 exercícios e as 220 alternativas do parser. Não há exercício que só um dos dois veja. Logo as marcas **não achariam erro** de número nem de limite aqui, e confirmam que a **confiança média** (27 de 55 no 7º, 29 de 55 no 6º) vem de outra coisa: imagem, fração reconstruída, sobrescrito inferido pela geometria (o `issues` acima), e não de dúvida sobre onde o exercício começa. Para a confiança média, a marca não ajudaria nesses PDFs.",
        "- **Ressalva:** são **dois PDFs do mesmo gerador** (SAS, mesma editora), um deles fora dos 17: nenhum outro PDF real traz `/Lbl`. Concordância total em dois PDFs iguais não é evidência de que as marcas sirvam em geral (PDFs de outras origens costumam ter a árvore ausente, sem rótulo, ou errada).",
        "- As marcas **não** foram usadas no programa. Se um dia forem, seria um sinal a mais para o eixo de estrutura (concordância entre o número marcado e o número lido), e só onde existir a árvore.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"gravado {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
