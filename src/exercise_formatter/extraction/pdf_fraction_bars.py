from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace

from exercise_formatter.domain.models import SUBSCRIPT_CHARS, SUPERSCRIPT_CHARS
from exercise_formatter.extraction.pdf_fractions import _CLOSING, _WORD, StackedFraction, _marker_end
from exercise_formatter.extraction.pdf_regions import THIN, Box, Line, Span
from exercise_formatter.extraction.pdf_scripts import SCRIPT_MAX_GAP, SCRIPT_MIN_SHIFT, SCRIPT_SIZE_RATIO

FRACTION_BAR_MAX_THICKNESS = 1.2
FRACTION_BAR_MIN_WIDTH = 3.0
FRACTION_BAR_MAX_WIDTH = 200.0
FRACTION_BAR_NUM_GAP = (-0.3, 0.6)
FRACTION_BAR_DEN_GAP = (-0.2, 0.6)
FRACTION_BAR_CENTER = 0.25
FRACTION_BAR_WIDTH_SLACK = 3.0
FRACTION_BAR_EDGE_SLACK = 2.0
FRACTION_BAR_MAX_CHARS = 60
FRACTION_BAR_MAX_LETTERS = 11
FRACTION_BAR_STACK_ROWS = 2.0
FRACTION_BAR_STACK_SLACK = 3.0
FRACTION_BAR_TABLE_TOUCH = 2.0
FRACTION_BAR_TABLE_MIN_HEIGHT = 4.0


def thin_bars(rules: list[Box]) -> list[Box]:
    return [
        rule for rule in rules
        if rule[3] - rule[1] <= FRACTION_BAR_MAX_THICKNESS
        and FRACTION_BAR_MIN_WIDTH <= rule[2] - rule[0] <= FRACTION_BAR_MAX_WIDTH
    ]


def _closes_a_table(bar: Box, rules: list[Box]) -> bool:
    y = (bar[1] + bar[3]) / 2
    for other in thin_bars(rules):
        if other is bar or other == bar:
            continue
        near = abs(other[0] - bar[0]) <= FRACTION_BAR_STACK_SLACK and abs(other[2] - bar[2]) <= FRACTION_BAR_STACK_SLACK
        if near and 0 < abs((other[1] + other[3]) / 2 - y) <= FRACTION_BAR_STACK_ROWS * 11.0:
            return True
    for rule in rules:
        if rule[2] - rule[0] > THIN or rule[3] - rule[1] < FRACTION_BAR_TABLE_MIN_HEIGHT:
            continue
        if not rule[1] - 1.0 <= y <= rule[3] + 1.0:
            continue
        x = (rule[0] + rule[2]) / 2
        if min(abs(x - bar[0]), abs(x - bar[2])) <= FRACTION_BAR_TABLE_TOUCH:
            return True
    return False


def _line_words(line: Line) -> list[tuple[int, int, int, Box]]:
    words = []
    for index, span in enumerate(line.spans):
        if not span.text.strip():
            continue
        x0, y0, x1, y1 = span.bbox
        width = (x1 - x0) / max(len(span.text), 1)
        for match in re.finditer(r"\S+", span.text):
            words.append((index, match.start(), match.end(), (x0 + width * match.start(), y0, x0 + width * match.end(), y1)))
    return words


def _is_script(base: Span, span: Span) -> str | None:
    height = base.bbox[3] - base.bbox[1]
    if height <= 0 or span.bbox[3] - span.bbox[1] > SCRIPT_SIZE_RATIO * height:
        return None
    if span.bbox[0] - base.bbox[2] > SCRIPT_MAX_GAP * height:
        return None
    if base.baseline is None or span.baseline is None:
        shift = base.bbox[3] - span.bbox[3]
    else:
        shift = base.baseline - span.baseline
    if shift >= SCRIPT_MIN_SHIFT * height:
        return "sup"
    if -shift >= SCRIPT_MIN_SHIFT * height:
        return "sub"
    return None


def piece_text(spans: list[Span]) -> str:
    out: list[str] = []
    base: Span | None = None
    for span in spans:
        text = span.text
        kind = _is_script(base, span) if base is not None and text.strip() else None
        if kind and not (base.text.rstrip()[-1:].isalnum() or base.text.rstrip()[-1:] in ")]|}"):
            kind = None
        if kind:
            table = SUPERSCRIPT_CHARS if kind == "sup" else SUBSCRIPT_CHARS
            body = text.strip()
            if body and all(char in "◦°" for char in body):
                out.append("°")
            elif all(char in table for char in body):
                out.append("".join(table[char] for char in body))
            else:
                out.append(("^{" if kind == "sup" else "_{") + body + "}")
        else:
            out.append(text)
            if text.strip():
                base = span
    return " ".join("".join(out).split())


def _inside(box: Box, bar: Box) -> bool:
    return bar[0] - FRACTION_BAR_EDGE_SLACK <= box[0] and box[2] <= bar[2] + FRACTION_BAR_EDGE_SLACK


def _numerator(line: Line, bar: Box):
    y = (bar[1] + bar[3]) / 2
    words = _line_words(line)
    inside = [w for w in words if _inside(w[3], bar)]
    if not inside:
        return None
    reference = max(w[3][3] - w[3][1] for w in inside)
    low, high = FRACTION_BAR_NUM_GAP
    chosen = [w for w in inside if low * reference <= y - w[3][3] <= high * reference and w[3][3] <= y + 0.3 * reference]
    if not chosen:
        return None
    first, last = words.index(chosen[0]), words.index(chosen[-1])
    while last + 1 < len(words) and _inside(words[last + 1][3], bar) and _is_script(line.spans[words[last][0]], line.spans[words[last + 1][0]]):
        last += 1
        chosen = [*chosen, words[last]]
    if [w for w in words[first:last + 1] if w not in chosen]:
        return None
    selected = words[first:last + 1]
    box = (min(w[3][0] for w in selected), min(w[3][1] for w in selected), max(w[3][2] for w in selected), max(w[3][3] for w in selected))
    return selected[0], selected[-1], box


FRACTION_BAR_SENTENCE_RATIO = 1.2


def _sentence_continues(line: Line, last, reference: float) -> bool:
    if not _CLOSING.match(line.spans[last[0]].text[last[2]:] or " "):
        return False
    later = [span for span in line.spans[last[0] + 1:] if span.text.strip()]
    return bool(later) and all(span.bbox[3] - span.bbox[1] >= FRACTION_BAR_SENTENCE_RATIO * reference for span in later)


def _denominator(line: Line, bar: Box):
    y = (bar[1] + bar[3]) / 2
    words = _line_words(line)
    inside = [w for w in words if _inside(w[3], bar)]
    if not inside or words.index(inside[0]) != 0 or [w for w in words[: words.index(inside[-1]) + 1] if w not in inside]:
        return None
    reference = max(w[3][3] - w[3][1] for w in inside)
    low, high = FRACTION_BAR_DEN_GAP
    gaps = [w[3][1] - y for w in inside]
    if max(gaps) > high * reference or min(gaps) < -3 * abs(low) * reference or not any(g >= low * reference for g in gaps):
        return None
    last = inside[-1]
    tail = line.spans[last[0]].text[last[2]:] + "".join(span.text for span in line.spans[last[0] + 1:])
    if tail.strip() and not _CLOSING.match(tail) and not _sentence_continues(line, last, reference):
        return None
    head = list(line.spans[: last[0] + 1])
    if _marker_end(Line(line.key, line.bbox, tuple(head))):
        return None
    box = (min(w[3][0] for w in inside), min(w[3][1] for w in inside), max(w[3][2] for w in inside), max(w[3][3] for w in inside))
    return piece_text([replace(s, text=s.text[: last[2]]) if i == last[0] else s for i, s in enumerate(head)]), head, box, last[0] + 1, bool(tail.strip())


def _centred(box: Box, bar: Box) -> bool:
    width = bar[2] - bar[0]
    return abs((box[0] + box[2]) / 2 - (bar[0] + bar[2]) / 2) <= FRACTION_BAR_CENTER * width + 1.0


def _useful(text: str) -> bool:
    if _WORD.match(text):
        return False
    letters = sum(char.isalpha() for char in text)
    return 0 < len(text) <= FRACTION_BAR_MAX_CHARS and any(char.isalnum() for char in text) and letters <= FRACTION_BAR_MAX_LETTERS


def bar_fractions(
    lines: list[Line], rules: list[Box], skip: set[tuple[int, int]] = frozenset()
) -> list[StackedFraction]:

    candidates = [line for line in lines if line.key not in skip]
    found = []
    for bar in thin_bars(rules):
        if _closes_a_table(bar, rules):
            continue
        y = (bar[1] + bar[3]) / 2
        above = []
        for line in candidates:
            if line.bbox[3] < y - 40 or line.bbox[1] > y + 40:
                continue
            numerator = _numerator(line, bar)
            if numerator:
                above.append((line, numerator))
        below = []
        for line in candidates:
            if line.bbox[3] < y - 40 or line.bbox[1] > y + 40:
                continue
            denominator = _denominator(line, bar)
            if denominator:
                below.append((line, denominator))
        if len(above) != 1 or len(below) != 1:
            continue
        (top, (first, last, nbox)), (bottom, (den_text, den_spans, dbox, head_count, has_tail)) = above[0], below[0]
        if top is bottom or not _centred(nbox, bar) or not _centred(dbox, bar):
            continue
        widest = max(nbox[2] - nbox[0], dbox[2] - dbox[0])
        if abs((bar[2] - bar[0]) - widest) > max(FRACTION_BAR_WIDTH_SLACK, 0.15 * (bar[2] - bar[0])):
            continue
        if _marker_end(top) and sum(len(s.text) for s in top.spans[: first[0]]) + first[1] < _marker_end(top):
            continue
        if has_tail and (any(s.text.strip() for s in top.spans[last[0] + 1:]) or top.spans[last[0]].text[last[2]:].strip()):
            continue
        spans = _slice(top, first, last)
        numerator = piece_text(spans)
        if not _useful(numerator) or not _useful(den_text):
            continue
        found.append(
            StackedFraction(
                numerator_line=top.key, span=first[0], start=first[1], end=last[2] if last[0] == first[0] else len(top.spans[first[0]].text),
                numerator=numerator, denominator_line=bottom.key, denominator=den_text,
                bbox=(
                    min(nbox[0], dbox[0], bar[0]), min(nbox[1], dbox[1]), max(nbox[2], dbox[2], bar[2]), max(nbox[3], dbox[3], bar[3]),
                ),
                bar=True, end_span=last[0], denominator_spans=head_count, last_end=last[2],
                pieces=tuple(spans) + tuple(s for s in den_spans if s.text.strip()),
            )
        )
    lower = Counter(item.denominator_line for item in found)
    upper = {item.numerator_line for item in found}
    return [
        item for item in found
        if lower[item.denominator_line] == 1 and item.denominator_line not in upper
    ]


def _slice(line: Line, first, last) -> list[Span]:
    spans = []
    for index in range(first[0], last[0] + 1):
        span = line.spans[index]
        start = first[1] if index == first[0] else 0
        end = last[2] if index == last[0] else len(span.text)
        spans.append(replace(span, text=span.text[start:end]))
    return spans
