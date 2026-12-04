from __future__ import annotations

import re

from exercise_formatter.extraction.pdf_regions import Line
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

ORPHAN_MAX_CHARS = 3
ORPHAN_MIN_SHIFT = 0.15
ORPHAN_MAX_SHIFT = 1.6
ORPHAN_MARGIN = 2.0
ORPHAN_REACH = 1.0
ORPHAN_ROW_GAP = 1.5

_LONE_LABEL = re.compile(r"^\(?[A-Za-z]\)$")

_SHORT = re.compile(r"^[0-9A-Za-zÀ-ÿ+\-−]{1,%d}[)\]}.,;:!?]{0,2}$" % ORPHAN_MAX_CHARS)


def _is_marker(line: Line) -> bool:
    text = line.text.strip()
    return bool(_LONE_LABEL.match(text)) or any(pattern.match(text) for pattern in (*EXERCISE_PATTERNS, ALTERNATIVE_PATTERN))


def _has_row_neighbour(orphan: Line, others: list[Line]) -> bool:
    x0, y0, x1, y1 = orphan.bbox
    height = max(y1 - y0, 0.01)
    for other in others:
        if other is orphan or not other.text.strip():
            continue
        ox0, oy0, ox1, oy1 = other.bbox
        overlap = min(y1, oy1) - max(y0, oy0)
        if overlap < 0.6 * min(height, max(oy1 - oy0, 0.01)):
            continue
        if min(x1, ox1) - max(x0, ox0) > 0:
            continue
        if max(x0, ox0) - min(x1, ox1) <= ORPHAN_ROW_GAP * height:
            return True
    return False


def orphan_lines(lines: list[Line], skip: set[tuple[int, int]] = frozenset()) -> list[tuple[Line, Line]]:
    candidates = [line for line in lines if line.key not in skip]
    others = lines
    long_blocks = {line.key[0] for line in lines if len("".join(line.text.split())) > ORPHAN_MAX_CHARS}
    found = []
    for orphan in candidates:
        if orphan.key[0] in long_blocks:
            continue
        text = "".join(orphan.text.split())
        if len(text) > ORPHAN_MAX_CHARS or not _SHORT.match(text) or not any(char.isalnum() for char in text) or _is_marker(orphan):
            continue
        x0, y0, x1, y1 = orphan.bbox
        height = max(y1 - y0, 0.01)
        centre = (y0 + y1) / 2
        if _has_row_neighbour(orphan, others):
            continue
        above = []
        for other in others:
            if other is orphan or other.key[0] == orphan.key[0] or len(other.text.strip()) <= ORPHAN_MAX_CHARS:
                continue
            ox0, oy0, ox1, oy1 = other.bbox
            gap = centre - (oy0 + oy1) / 2
            if not ORPHAN_MIN_SHIFT * height <= gap <= ORPHAN_MAX_SHIFT * max(height, oy1 - oy0):
                continue
            if x0 < ox0 + ORPHAN_MARGIN * height or x1 > ox1 + ORPHAN_REACH * height:
                continue
            above.append((gap, other))
        if above:
            found.append((orphan, min(above, key=lambda item: item[0])[1]))
    return found
