from __future__ import annotations

MIN_OVERLAP = 0.90


def _overlap(a: tuple, b: tuple) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    inter = width * height
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def duplicate_lines(blocks: list) -> set[tuple[int, int]]:
    seen: dict[str, list[tuple]] = {}
    found: set[tuple[int, int]] = set()
    for block_index, block in enumerate(blocks):
        if block.get("type") == 1:
            continue
        for line_index, line in enumerate(block["lines"]):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if not text:
                continue
            box = tuple(line["bbox"])
            if any(_overlap(box, earlier) >= MIN_OVERLAP for earlier in seen.get(text, ())):
                found.add((block_index, line_index))
            else:
                seen.setdefault(text, []).append(box)
    return found
