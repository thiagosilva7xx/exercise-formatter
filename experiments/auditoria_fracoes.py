"""Auditoria das frações reconstruídas: folhas de contato e auditoria.csv. Só leitura."""

import csv
import re
import sys
from pathlib import Path

import os; sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent / "src")))
sys.stdout.reconfigure(encoding="utf-8")

import pymupdf  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from exercise_formatter.domain.models import Alternative  # noqa: E402,F401
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

MAX_PIECE_CHARS = 25
MIN_BAR_WIDTH = 8.0
DPI = 150
MARGIN_X, MARGIN_Y = 28.0, 8.0
CELL_W, CELL_H = 520, 215
COLUMNS, ROWS = 2, 6
FONT = "C:/Windows/Fonts/seguisym.ttf"


def _plain(text: str) -> str:
    return re.sub(r"([\^_])\{([^}]*)\}", r"\1\2", text)


def _marker(text: str) -> bool:
    return any(pattern.match(text.lstrip()) for pattern in (*EXERCISE_PATTERNS, ALTERNATIVE_PATTERN))


def _owner(document, region_id):

    for index, exercise in enumerate(document.exercises):
        blocks = [*exercise.statement.blocks, *(b for a in exercise.alternatives for b in a.blocks)]
        if any(getattr(b, "region", None) == region_id for b in blocks):
            return f"ex. {index} ({exercise.identifier})"
    return "fora de exercício (preâmbulo/seção)"


def _bar_width(page, box):

    found = []
    for drawing in page.get_drawings():
        rect = drawing["rect"]
        if rect.y1 - rect.y0 <= 1.2 and box[0] - 2 <= rect.x0 and rect.x1 <= box[2] + 2 and box[1] - 1 <= rect.y0 <= box[3] + 1:
            found.append(rect.x1 - rect.x0)
    return max(found) if found else None


def collect(paths):
    rows = []
    for path in paths:
        try:
            document = run_file(path)
        except Exception as error:  # noqa: BLE001
            print("sem leitura:", Path(path).name, type(error).__name__)
            continue
        pdf = pymupdf.open(path)
        for region_id, region in document.regions.items():
            if region.fraction is None:
                continue
            numerator, denominator = region.fraction
            container = document.regions.get(region.inside) if region.inside else None
            treatment = "imagem" if container is not None and container.unresolved else "OMML"
            page = pdf[region.page - 1]
            width = _bar_width(page, region.bbox)
            reasons = []
            if len(_plain(numerator)) > MAX_PIECE_CHARS or len(_plain(denominator)) > MAX_PIECE_CHARS:
                reasons.append("peça com mais de 25 caracteres")
            if _marker(denominator):
                reasons.append("denominador começa por marcador")
            if width is not None and width < MIN_BAR_WIDTH:
                reasons.append("barra < 8 pt")
            if not numerator.strip() or not denominator.strip():
                reasons.append("peça vazia")
            rows.append({
                "arquivo": Path(path).name, "pagina": region.page, "exercicio": _owner(document, region_id),
                "numerador": numerator, "denominador": denominator, "tratamento": treatment,
                "len_numerador": len(_plain(numerator)), "len_denominador": len(_plain(denominator)),
                "barra_pt": "" if width is None else round(width, 1), "suspeita": "sim" if reasons else "",
                "motivo": "; ".join(reasons), "_bbox": tuple(region.bbox), "_path": str(path),
            })
    return rows


def _crop(row):
    page = pymupdf.open(row["_path"])[row["pagina"] - 1]
    x0, y0, x1, y1 = row["_bbox"]
    clip = pymupdf.Rect(x0 - MARGIN_X, y0 - MARGIN_Y, x1 + MARGIN_X, y1 + MARGIN_Y) & page.rect
    pixmap = page.get_pixmap(clip=clip, dpi=DPI)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    scale = min((CELL_W - 20) / image.width, 120 / image.height, 1.0)
    return image.resize((max(int(image.width * scale), 1), max(int(image.height * scale), 1)))


def sheets(rows, folder: Path):
    font = ImageFont.truetype(FONT, 13)
    small = ImageFont.truetype(FONT, 12)
    per_sheet = COLUMNS * ROWS
    count = 0
    for sheet_number, start in enumerate(range(0, len(rows), per_sheet), start=1):
        sheet = Image.new("RGB", (COLUMNS * CELL_W, ROWS * CELL_H), "white")
        draw = ImageDraw.Draw(sheet)
        for offset, row in enumerate(rows[start:start + per_sheet]):
            x, y = (offset % COLUMNS) * CELL_W, (offset // COLUMNS) * CELL_H
            color = (200, 0, 0) if row["suspeita"] else (0, 0, 0)
            draw.rectangle([x + 2, y + 2, x + CELL_W - 3, y + CELL_H - 3], outline=(150, 150, 150))
            draw.text((x + 8, y + 5), f"#{start + offset + 1}  {row['arquivo'][:34]} | p.{row['pagina']} | {row['exercicio']}", font=font, fill=color)
            crop = _crop(row)
            sheet.paste(crop, (x + 10, y + 26))
            ty = y + 26 + max(crop.height, 30) + 6
            draw.text((x + 8, ty), f"num: {row['numerador'][:60]}", font=small, fill=color)
            draw.text((x + 8, ty + 16), f"den: {row['denominador'][:60]}", font=small, fill=color)
            draw.text((x + 8, ty + 32), f"auto: {row['tratamento']} | texto: {_text(row)[:40]}" + (f" | SUSPEITA: {row['motivo']}" if row["suspeita"] else ""), font=small, fill=color)
        sheet.save(folder / f"folha_{sheet_number:02d}.png")
        count += 1
    return count


def _text(row):
    from exercise_formatter.domain.models import fraction_text

    return fraction_text(row["numerador"], row["denominador"])


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    rows = collect(sys.argv[2:])
    with open(folder / "auditoria.csv", "w", newline="", encoding="utf-8-sig") as handle:
        fields = ["arquivo", "pagina", "exercicio", "numerador", "denominador", "tratamento", "len_numerador", "len_denominador", "barra_pt", "suspeita", "motivo"]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    count = sheets(rows, folder)
    print(f"{len(rows)} frações, {sum(bool(r['suspeita']) for r in rows)} suspeitas, {count} folhas em {folder}")
