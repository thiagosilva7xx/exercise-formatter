from __future__ import annotations

MIN_LINES = 3
NARROW_SHARE = 0.35
CENTERED_MAX_SHARE = 0.80
CENTER_TOLERANCE = 3.0
EDGE_TOLERANCE = 3.0


def _text_width(blocks: list, dropped) -> float:
    lefts, rights = [], []
    for block_index, block in enumerate(blocks):
        if block.get("type") == 1:
            continue
        for line_index, line in enumerate(block["lines"]):
            if (block_index, line_index) in dropped or not "".join(s["text"] for s in line["spans"]).strip():
                continue
            lefts.append(line["bbox"][0])
            rights.append(line["bbox"][2])
    return (max(rights) - min(lefts)) if lefts else 0.0


def verse_blocks(blocks: list, dropped=frozenset()) -> set[int]:
    width = _text_width(blocks, dropped)
    found = set()
    for block_index, block in enumerate(blocks):
        if block.get("type") == 1 or width <= 0:
            continue
        lines = [
            line
            for line_index, line in enumerate(block["lines"])
            if (block_index, line_index) not in dropped and "".join(s["text"] for s in line["spans"]).strip()
        ]
        if len(lines) < MIN_LINES:
            continue
        lefts = [line["bbox"][0] for line in lines]
        rights = [line["bbox"][2] for line in lines]
        centers = [(left + right) / 2 for left, right in zip(lefts, rights)]
        extent = max(rights) - min(lefts)
        aligned = max(lefts) - min(lefts) <= EDGE_TOLERANCE
        if extent <= NARROW_SHARE * width and aligned:
            found.add(block_index)
        elif (
            extent < CENTERED_MAX_SHARE * width
            and max(centers) - min(centers) <= CENTER_TOLERANCE
            and max(lefts) - min(lefts) > EDGE_TOLERANCE
            and max(rights) - min(rights) > EDGE_TOLERANCE
        ):
            found.add(block_index)
    return found
