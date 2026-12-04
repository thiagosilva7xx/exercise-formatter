"""Auditoria das figuras laterais: o contorno do exercício (parágrafos na ordem de saída, com [FIGURA] onde a figura
ancorou), com o código de um ``src``. Só leitura.

Uso: python experiments/auditoria_figuras.py contorno SAIDA.json ARQUIVO.pdf...     (um src por vez: ``EF_SRC``)
     python experiments/auditoria_figuras.py folhas PASTA ATUAL.json ANTES.json      (monta as folhas de contato)
"""

import json
import sys
from pathlib import Path

import os; sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent / "src")))
sys.stdout.reconfigure(encoding="utf-8")

WINDOW = 5
FONT = "C:/Windows/Fonts/seguisym.ttf"


def _outline(document, region_id, page, bbox):
    from exercise_formatter.domain.models import ImageBlock

    for index, exercise in enumerate(document.exercises):
        parts = [("", exercise.statement.blocks), *((f"{a.label}) ", a.blocks) for a in exercise.alternatives)]
        if not any(getattr(b, "region", None) == region_id for _l, blocks in parts for b in blocks):
            continue
        lines, current = [], ""
        for label, blocks in parts:
            if label:
                if current.strip():
                    lines.append(current.strip())
                current = label
            for block in blocks:
                if isinstance(block, ImageBlock):
                    if current.strip():
                        lines.append(current.strip())
                    current = ""
                    lines.append("[FIGURA]" if block.region == region_id else "[imagem]")
                    continue
                for number, piece in enumerate(getattr(block, "text", "").split("\n")):
                    if number:
                        lines.append(current.strip())
                        current = ""
                    current += piece
        if current.strip():
            lines.append(current.strip())
        return f"ex. {index} ({exercise.identifier})", [line for line in lines if line]
    return "fora de exercício (preâmbulo/seção)", []


def contour(output, paths):
    from exercise_formatter.domain.models import RegionKind
    from exercise_formatter.pipeline.pipeline import run_file

    result = []
    for path in paths:
        try:
            document = run_file(path)
        except Exception:  # noqa: BLE001
            continue
        for region_id, region in document.regions.items():
            if region.kind != RegionKind.FIGURE:
                continue
            label, lines = _outline(document, region_id, region.page, region.bbox)
            result.append({
                "arquivo": Path(path).name, "caminho": str(path), "pagina": region.page, "bbox": list(region.bbox),
                "lateral": bool(getattr(region, "beside_text", False)), "exercicio": label, "linhas": lines,
            })
    Path(output).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(result), "figuras,", sum(r["lateral"] for r in result), "laterais")


def sheets(folder, now_path, before_path):
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont

    now = json.loads(Path(now_path).read_text(encoding="utf-8"))
    before = {(r["arquivo"], r["pagina"], tuple(round(v) for v in r["bbox"])): r for r in json.loads(Path(before_path).read_text(encoding="utf-8"))}
    chosen = [r for r in now if r["lateral"]]
    font, small = ImageFont.truetype(FONT, 13), ImageFont.truetype(FONT, 12)
    cell_w, cell_h, per_sheet = 1060, 340, 3
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    table = []
    for number, start in enumerate(range(0, len(chosen), per_sheet), start=1):
        sheet = Image.new("RGB", (cell_w, cell_h * per_sheet), "white")
        draw = ImageDraw.Draw(sheet)
        for offset, row in enumerate(chosen[start:start + per_sheet]):
            y = offset * cell_h
            old = before.get((row["arquivo"], row["pagina"], tuple(round(v) for v in row["bbox"])))
            moved = old is not None and old["linhas"] != row["linhas"] and _marker_context(old["linhas"]) != _marker_context(row["linhas"])
            draw.rectangle([2, y + 2, cell_w - 3, y + cell_h - 3], outline=(150, 150, 150))
            draw.text((8, y + 5), f"#{start + offset + 1}  {row['arquivo'][:40]} | p.{row['pagina']} | {row['exercicio']} | " + ("MUDOU de posição" if moved else "mesma posição"), font=font, fill=(200, 0, 0) if moved else (0, 0, 0))
            page = pymupdf.open(row["caminho"])[row["pagina"] - 1]
            x0, y0, x1, y1 = row["bbox"]
            clip = pymupdf.Rect(0, y0 - 90, page.rect.width, y1 + 90) & page.rect
            pixmap = page.get_pixmap(clip=clip, dpi=85)
            crop = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            scale = 0.72
            ImageDraw.Draw(crop).rectangle([x0 * 85 / 72, (y0 - clip.y0) * 85 / 72, x1 * 85 / 72, (y1 - clip.y0) * 85 / 72], outline=(220, 0, 0), width=3)
            crop = crop.resize((int(crop.width * scale), int(crop.height * scale)))
            sheet.paste(crop.crop((0, 0, 430, min(crop.height, cell_h - 30))), (8, y + 26))
            ty = y + 26
            columns = [("DEPOIS (código atual)", row["linhas"])] + ([("ANTES", old["linhas"])] if moved else [])
            for column, (title, lines) in enumerate(columns):
                tx = 450 + column * 305
                draw.text((tx, ty), title, font=font, fill=(0, 0, 150))
                marker = next((i for i, text in enumerate(lines) if text == "[FIGURA]"), 0)
                window = lines[max(0, marker - WINDOW):marker + WINDOW + 1]
                for k, text in enumerate(window):
                    draw.text((tx, ty + 20 + 25 * k), text[:46 if moved else 90], font=small, fill=(200, 0, 0) if text == "[FIGURA]" else (0, 0, 0))
            table.append((start + offset + 1, row["arquivo"], row["pagina"], row["exercicio"], moved))
        sheet.save(folder / f"laterais_{number:02d}.png")
    Path(folder / "laterais.json").write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(chosen), "laterais em", number, "folhas;", sum(t[4] for t in table), "mudaram de posição")


def _marker_context(lines):
    marker = next((i for i, text in enumerate(lines) if text == "[FIGURA]"), None)
    if marker is None:
        return None
    return (lines[marker - 1][-25:] if marker else "", lines[marker + 1][:25] if marker + 1 < len(lines) else "")


if __name__ == "__main__":
    if sys.argv[1] == "contorno":
        contour(sys.argv[2], sys.argv[3:])
    else:
        sheets(sys.argv[2], sys.argv[3], sys.argv[4])
