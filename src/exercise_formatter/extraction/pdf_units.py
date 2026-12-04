from __future__ import annotations

from exercise_formatter.extraction.pdf_reflow import _ends_paragraph, _starts_marker
from exercise_formatter.extraction.pdf_regions import Box, Line

CONTINUATION_MAX_GAP = 0.5
CONTINUATION_MAX_INDENT = 30.0
CONTINUATION_RIGHT_SLACK = 8.0
CONTINUATION_SIZE_TOLERANCE = 0.5
CONTINUATION_SAME_INDENT = 1.5
LATERAL_MIN_OVERLAP = 0.3
LATERAL_TOUCH = 3.0
LATERAL_MIN_CHARS = 12


def _text(line: dict) -> str:
    return "".join(span["text"] for span in line["spans"])


def _size(line: dict) -> float:
    return line["spans"][0]["size"] if line["spans"] else 0.0


def _continues(previous_lines: list[dict], lines: list[dict]) -> bool:
    last, first = previous_lines[-1], lines[0]
    last_text, first_text = _text(last), _text(first)
    if not last_text.strip() or not first_text.strip() or _ends_paragraph(last_text, first_text):
        return False
    if not first_text.lstrip()[0].islower() or abs(_size(last) - _size(first)) > CONTINUATION_SIZE_TOLERANCE:
        return False
    height = max(last["bbox"][3] - last["bbox"][1], 0.01)
    gap = first["bbox"][1] - last["bbox"][3]
    if not -CONTINUATION_MAX_GAP * height <= gap <= CONTINUATION_MAX_GAP * height:
        return False
    indent = first["bbox"][0] - min(line["bbox"][0] for line in previous_lines)
    if not -2.0 <= indent <= CONTINUATION_MAX_INDENT:
        return False
    local_right = max(line["bbox"][2] for line in [*previous_lines, *lines])
    return last["bbox"][2] >= local_right - CONTINUATION_RIGHT_SLACK


def soft_colon_lines(page_number: int, blocks: list, dropped_lines) -> set[tuple[int, int]]:
    found: set[tuple[int, int]] = set()
    for index, block in enumerate(blocks):
        if block.get("type") == 1:
            continue
        kept = [(number, line) for number, line in enumerate(block["lines"]) if (page_number, index, number) not in dropped_lines]
        local_right = max((line["bbox"][2] for _n, line in kept), default=0.0)
        for (number, line), (_next_number, following) in zip(kept, kept[1:]):
            text, next_text = _text(line), _text(following)
            if not text.rstrip().endswith(":") or not next_text.strip() or _starts_marker(next_text):
                continue
            same_size = abs(_size(line) - _size(following)) <= CONTINUATION_SIZE_TOLERANCE
            same_indent = abs(line["bbox"][0] - following["bbox"][0]) <= CONTINUATION_SAME_INDENT
            if same_size and same_indent and line["bbox"][2] >= local_right - CONTINUATION_RIGHT_SLACK:
                found.add((index, number))
    return found


def continuation_joins(page_number: int, blocks: list, dropped_lines) -> dict[int, int]:
    joins: dict[int, int] = {}
    previous: tuple[int, list[dict]] | None = None
    for index, block in enumerate(blocks):
        if block.get("type") == 1:
            previous = None
            continue
        lines = [line for number, line in enumerate(block["lines"]) if (page_number, index, number) not in dropped_lines]
        if not lines:
            previous = None
            continue
        if previous is not None and _continues(previous[1], lines):
            joins[index] = previous[0]
        previous = (index, lines)
    return joins


def paragraph_units(lines: list[Line], joins: dict[int, int], soft: set | frozenset = frozenset()) -> list[list[Line]]:
    units: list[list[Line]] = []
    current: list[Line] = []
    for line in lines:
        if current:
            previous = current[-1]
            if previous.key[0] == line.key[0]:
                same = not _ends_paragraph(previous.text, line.text, previous.key in soft)
            else:
                same = joins.get(line.key[0]) == previous.key[0]
            if not same:
                units.append(current)
                current = []
        current.append(line)
    if current:
        units.append(current)
    return units


def snap_before(units: list[list[Line]], unit_of: dict, key, figure: Box) -> tuple[str, tuple[int, int]]:
    index = unit_of.get(key)
    if index is None or units[index][0].key == key:
        return "before", key
    unit = units[index]
    top, bottom = unit[0].bbox[1], unit[-1].bbox[3]
    if (figure[1] + figure[3]) / 2 < (top + bottom) / 2:
        return "before", unit[0].key
    return "after", unit[-1].key


def snap_after(units: list[list[Line]], unit_of: dict, key) -> tuple[int, int]:
    index = unit_of.get(key)
    return key if index is None else units[index][-1].key


def extend_anchor(units: list[list[Line]], unit_of: dict, side: str, key, glued) -> tuple[int, int]:
    index = unit_of.get(key)
    if index is None:
        return key
    if side == "after":
        while index + 1 < len(units) and glued(units[index], units[index + 1]):
            index += 1
        return units[index][-1].key
    while index > 0 and glued(units[index - 1], units[index]):
        index -= 1
    return units[index][0].key


def lateral_lines(figure: Box, lines: list[Line]) -> list[Line]:
    found = []
    for line in lines:
        x0, y0, x1, y1 = line.bbox
        height = max(y1 - y0, 0.01)
        if len("".join(line.text.split())) < LATERAL_MIN_CHARS:
            continue
        if min(y1, figure[3]) - max(y0, figure[1]) < LATERAL_MIN_OVERLAP * height:
            continue
        if x1 <= figure[0] + LATERAL_TOUCH or x0 >= figure[2] - LATERAL_TOUCH:
            found.append(line)
    return found
