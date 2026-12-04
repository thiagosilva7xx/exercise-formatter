"""Diagnóstico dos caracteres de controle no texto extraído de PDF."""

from __future__ import annotations

import argparse
import io
import re
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

try:
    from fontTools.cffLib import CFFFontSet
    from fontTools.ttLib import TTFont
except ImportError:
    CFFFontSet = TTFont = None

FORBIDDEN = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")
DPI = 200


def differences(doc: pymupdf.Document, font_xref: int) -> dict[int, str]:

    kind, value = doc.xref_get_key(font_xref, "Encoding")
    if kind == "xref":
        kind, value = doc.xref_get_key(int(value.split()[0]), "Differences")
        if kind == "null":
            return {}
    elif kind == "dict":
        match = re.search(r"/Differences\s*\[(.*?)\]", value, re.S)
        if not match:
            return {}
        value = match.group(1)
    else:
        return {}
    names, code = {}, 0
    for token in re.findall(r"\d+|/[^\s/\[\]]+", value):
        if token.startswith("/"):
            names[code] = token[1:]
            code += 1
        else:
            code = int(token)
    return names


def cff_program(doc: pymupdf.Document, font_xref: int):

    if CFFFontSet is None:
        return None
    _, ext, _, buffer = doc.extract_font(font_xref)
    if ext != "cff" or not buffer:
        return None
    fonts = CFFFontSet()
    fonts.decompile(io.BytesIO(buffer), None)
    top = fonts[fonts.fontNames[0]]
    encoding = top.Encoding if isinstance(getattr(top, "Encoding", None), list) else None
    return top.charset, encoding


def symbol_cmap(path: Path | None) -> dict[str, int]:

    if path is None or TTFont is None:
        return {}
    font = TTFont(str(path))
    order = font.getGlyphOrder()
    by_name = {name: code for table in font["cmap"].tables for code, name in table.cmap.items()}
    return {f"g{gid}": by_name[name] for gid, name in enumerate(order) if name in by_name}


def short_name(basefont: str) -> str:
    return basefont.split("+")[-1]


def collect(doc: pymupdf.Document):

    programs: dict[str, object] = {}
    font_objects: dict[int, dict] = {}
    pairs: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for page in doc:
        on_page = []
        for xref, ext, _, basefont, *_ in page.get_fonts(full=True):
            name = short_name(basefont)
            if xref not in font_objects:
                font_objects[xref] = {
                    "name": name,
                    "subtype": doc.xref_get_key(xref, "Subtype")[1],
                    "tounicode": doc.xref_get_key(xref, "ToUnicode")[0] != "null",
                    "encoding": doc.xref_get_key(xref, "Encoding")[1],
                    "differences": differences(doc, xref),
                }
            if ext == "cff" and name not in programs:
                programs[name] = cff_program(doc, xref)
            on_page.append(xref)
        drawn = {}
        for span in page.get_texttrace():
            for _, gid, origin, _ in span["chars"]:
                drawn[(round(origin[0], 1), round(origin[1], 1))] = gid
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                context = "".join(c["c"] for s in line["spans"] for c in s["chars"])
                for span in line["spans"]:
                    for char in span["chars"]:
                        if not FORBIDDEN.match(char["c"]):
                            continue
                        code = ord(char["c"])
                        gid = drawn.get((round(char["origin"][0], 1), round(char["origin"][1], 1)))
                        program = programs.get(span["font"])
                        program_name = program[0][gid] if program and gid is not None and gid < len(
                            program[0]) else None
                        candidates = [x for x in on_page if font_objects[x]["name"] == span["font"]]
                        agreeing = [x for x in candidates
                                    if program_name and font_objects[x]["differences"].get(code) == program_name]
                        pairs[(span["font"], code)].append({
                            "page": page.number,
                            "bbox": pymupdf.Rect(char["bbox"]),
                            "line_bbox": pymupdf.Rect(line["bbox"]),
                            "context": context,
                            "gid": gid,
                            "program_name": program_name,
                            "builtin_name": program[1][code] if program and program[1] else None,
                            "objects": agreeing or candidates,
                        })
    return pairs, font_objects


def report(path: Path, pairs, font_objects, symbol: dict[str, int]) -> None:
    print(f"== {path.name}")
    total = sum(len(o) for o in pairs.values())
    print(f"   {total} caractere(s) de controle em {len(pairs)} par(es) (fonte, código)")
    for (font, code), occurrences in sorted(pairs.items(), key=lambda kv: -len(kv[1])):
        objects = sorted({x for o in occurrences for x in o["objects"]})
        tounicode = sorted({font_objects[x]["tounicode"] for x in objects})
        diff_names = sorted({str(font_objects[x]["differences"].get(code)) for x in objects})
        program = sorted({f"{o['gid']}:{o['program_name']}" for o in occurrences})
        builtin = sorted({str(o["builtin_name"]) for o in occurrences})
        unicode_hint = sorted({f"U+{symbol[o['program_name']]:04X}" for o in occurrences
                               if o["program_name"] in symbol})
        pages = sorted({o["page"] + 1 for o in occurrences})
        print(f"   {font} 0x{code:02X}: {len(occurrences)}x, páginas {pages}")
        print(f"      ToUnicode={tounicode} Differences={diff_names} programa(id:nome)={program}"
              f" codificação embutida={builtin}" + (f" na --symbol-ttf={unicode_hint}" if unicode_hint else ""))
        print(f"      trecho: {occurrences[0]['context'][:100]!r}")
    print("   -- objetos de fonte envolvidos")
    involved = sorted({x for o in pairs.values() for occ in o for x in occ["objects"]})
    for xref in involved:
        info = font_objects[xref]
        print(f"      xref {xref}: {info['name']} {info['subtype']} ToUnicode={info['tounicode']}"
              f" Encoding={info['encoding']}")


def contact_sheet(doc: pymupdf.Document, path: Path, pairs, top: int, output: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    tiles = []
    ranked = sorted(pairs.items(), key=lambda kv: -len(kv[1]))[:top]
    for rank, ((font, code), occurrences) in enumerate(ranked, 1):
        first = occurrences[0]
        page = doc[first["page"]]
        box = first["bbox"]
        clip = first["line_bbox"] | box
        clip = pymupdf.Rect(clip.x0 - 30, clip.y0 - 12, max(clip.x1, clip.x0 + 120) + 30, clip.y1 + 12)
        if clip.width > 380:
            middle = (box.x0 + box.x1) / 2
            clip = pymupdf.Rect(middle - 190, clip.y0, middle + 190, clip.y1)
        clip &= page.rect
        image = Image.open(io.BytesIO(page.get_pixmap(clip=clip, dpi=DPI).tobytes("png"))).convert("RGB")
        scale = DPI / 72
        ImageDraw.Draw(image).rectangle(
            [(box.x0 - clip.x0) * scale - 2, (box.y0 - clip.y0) * scale - 2,
             (box.x1 - clip.x0) * scale + 2, (box.y1 - clip.y0) * scale + 2],
            outline=(220, 0, 0), width=3)
        label = (f"#{rank} {font} 0x{code:02X} ({len(occurrences)}x) p{first['page'] + 1}"
                 f" glifo {first['gid']}:{first['program_name']}")
        tiles.append((label, image))
    if not tiles:
        return None
    sheet = Image.new("RGB", (max(t.width for _, t in tiles) + 20, sum(t.height + 40 for _, t in tiles) + 10),
                      "white")
    draw = ImageDraw.Draw(sheet)
    label_font = ImageFont.load_default(size=22)
    y = 5
    for label, tile in tiles:
        draw.text((10, y), label, fill=(0, 0, 160), font=label_font)
        sheet.paste(tile, (10, y + 30))
        y += tile.height + 40
    target = output / f"folha_{path.stem}.png"
    sheet.save(target)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="+", type=Path)
    parser.add_argument("--saida", type=Path, help="pasta das folhas de contato (fora do projeto)")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--symbol-ttf", type=Path)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if CFFFontSet is None:
        print("(fontTools ausente: sem os nomes de glifo do programa embutido)")
    symbol = symbol_cmap(args.symbol_ttf)
    for path in args.pdfs:
        with pymupdf.open(path) as doc:
            pairs, font_objects = collect(doc)
            report(path, pairs, font_objects, symbol)
            if args.saida and pairs:
                args.saida.mkdir(parents=True, exist_ok=True)
                print(f"   folha de contato: {contact_sheet(doc, path, pairs, args.top, args.saida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
