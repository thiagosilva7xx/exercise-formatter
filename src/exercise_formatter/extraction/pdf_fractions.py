from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from exercise_formatter.domain.models import SUBSCRIPT_CHARS, SUPERSCRIPT_CHARS
from exercise_formatter.extraction.pdf_regions import THIN, Box, Line
from exercise_formatter.extraction.pdf_scripts import SCRIPT_MAX_GAP, SCRIPT_MIN_SHIFT, SCRIPT_SIZE_RATIO
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

FRACTION_MAX_CHARS = 6
FRACTION_ALIGNMENT = 0.25
FRACTION_MIN_SHIFT = 0.3
FRACTION_MAX_SHIFT = 0.9
FRACTION_MAX_SHIFT_BAR = 1.4
FRACTION_MAX_BAR_WIDTH = 2.0
FRACTION_MAX_BAR_SLACK = 4.0

FRACTION_MAX_SCRIPT_CHARS = 3
_WORD = re.compile(r"^[A-Za-zÀ-ÿ]{3,}$")
_VARIATION_SELECTORS = re.compile("[\ufe00-\ufe0f]")

_PIECE = re.compile(r"^[0-9A-Za-zÀ-ÿͰ-Ͽ\U0001D400-\U0001D7FF+\-−]{1,%d}$" % FRACTION_MAX_CHARS)
_CLOSING = re.compile(r"^[\s)\]}.,;:!?]+$")


@dataclass(frozen=True)
class StackedFraction:
    """Uma fração empilhada em fonte comum: onde estão o numerador e o denominador."""

    numerator_line: tuple[int, int]
    span: int
    start: int
    end: int
    numerator: str
    denominator_line: tuple[int, int]
    denominator: str
    bbox: Box
    bar: bool
    end_span: int = -1
    denominator_spans: int = 0
    last_end: int | None = None
    pieces: tuple = ()

    def __post_init__(self) -> None:
        if self.end_span < 0:
            object.__setattr__(self, "end_span", self.span)


def _is_piece(text: str) -> bool:
    return bool(_PIECE.match(text)) and any(char.isalnum() for char in text) and not _WORD.match(text)


def _after_opening_parenthesis(line: Line, word: tuple) -> bool:
    before = "".join(span.text for span in line.spans[: word[0]]) + line.spans[word[0]].text[: word[1]]
    return _VARIATION_SELECTORS.sub("", before).rstrip().endswith("(")


def _marker_end(line: Line) -> int:
    text = line.text
    lead = len(text) - len(text.lstrip())
    rest = text[lead:]
    for pattern in (*EXERCISE_PATTERNS, ALTERNATIVE_PATTERN):
        found = pattern.match(rest)
        if found:
            return lead + found.end()
    return 0


_NOT_A_NUMERATOR = "not-a-numerator"


def _script_run(line: Line, index: int) -> tuple[int, str, Box] | str | None:
    base = line.spans[index].bbox
    height = base[3] - base[1]
    if height <= 0:
        return None
    reach, text, box, last, table = base[2], "", None, index, None
    for position in range(index + 1, len(line.spans)):
        span = line.spans[position]
        x0, y0, x1, y1 = span.bbox
        if not span.text.strip():
            break
        small = y1 - y0 <= SCRIPT_SIZE_RATIO * height
        base_line, line_of = line.spans[index].baseline, span.baseline
        shift = base_line - line_of if base_line is not None and line_of is not None else base[3] - y1
        direction = SUPERSCRIPT_CHARS if shift >= SCRIPT_MIN_SHIFT * height else SUBSCRIPT_CHARS if -shift >= SCRIPT_MIN_SHIFT * height else None
        if not (small and direction is not None and x0 - reach <= SCRIPT_MAX_GAP * height) or (table is not None and direction is not table):
            break
        if not all(char in direction for char in span.text.strip()):
            return _NOT_A_NUMERATOR
        table = direction
        text += "".join(direction[char] for char in span.text.strip())
        box = span.bbox if box is None else (min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1))
        reach, last = x1, position
    if box is None:
        return None
    if len(text) > FRACTION_MAX_SCRIPT_CHARS:
        return _NOT_A_NUMERATOR
    return last, text, box


def _words(line: Line) -> list[tuple]:
    found = []
    consumed: set[int] = set()
    for index, span in enumerate(line.spans):
        if index in consumed or not span.text.strip():
            continue
        x0, y0, x1, y1 = span.bbox
        text = span.text
        width = (x1 - x0) / max(len(text), 1)
        matches = list(re.finditer(r"\S+", text))
        for number, match in enumerate(matches):
            box = (x0 + width * match.start(), y0, x0 + width * match.end(), y1)
            last, script = index, ""
            run = _script_run(line, index) if number == len(matches) - 1 and match.end() == len(text) else None
            if run == _NOT_A_NUMERATOR:
                continue
            if run:
                last, script, script_box = run
                box = (
                    min(box[0], script_box[0]), min(box[1], script_box[1]),
                    max(box[2], script_box[2]), max(box[3], script_box[3]),
                )
                consumed.update(range(index + 1, last + 1))
            found.append((index, match.start(), match.end(), match.group(), box, last, script))
    return found


def _scripted(line: Line, count: int, text: str) -> str:
    if count > 1:
        run = _script_run(line, 0)
        if isinstance(run, tuple) and run[0] == count - 1:
            return line.spans[0].text.strip() + run[1]
    return text


def _denominator_core(line: Line) -> tuple[str, Box, int] | None:
    text = line.text.strip()
    if _is_piece(text):
        return _scripted(line, len(line.spans), text), line.bbox, len(line.spans)
    if _marker_end(line):
        return None
    for count in range(1, len(line.spans)):
        head, tail = line.spans[:count], line.spans[count:]
        head_text, tail_text = "".join(s.text for s in head).strip(), "".join(s.text for s in tail)
        if not _is_piece(head_text):
            continue
        right = max(s.bbox[2] for s in head)
        if _CLOSING.match(tail_text) and all(s.bbox[0] >= right - 1.0 for s in tail if s.text.strip()):
            boxes = [s.bbox for s in head]
            box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            return _scripted(line, count, head_text), box, count
    return None


def _ends_the_line(line: Line, word: tuple) -> bool:
    if word[5] == word[0] and line.spans[word[0]].text[word[2]:].strip():
        return False
    return not any(span.text.strip() for span in line.spans[word[5] + 1:])


def _bar_between(numerator: Box, denominator: Box, rules: list[Box]) -> bool:
    top, bottom = (numerator[1] + numerator[3]) / 2, (denominator[1] + denominator[3]) / 2
    x0, x1 = min(numerator[0], denominator[0]), max(numerator[2], denominator[2])
    for rule in rules:
        if rule[3] - rule[1] > THIN or not top <= (rule[1] + rule[3]) / 2 <= bottom:
            continue
        width = max(numerator[2] - numerator[0], denominator[2] - denominator[0])
        if rule[2] - rule[0] > FRACTION_MAX_BAR_WIDTH * width + FRACTION_MAX_BAR_SLACK:
            continue
        if min(x1, rule[2]) - max(x0, rule[0]) >= 0.5 * min(numerator[2] - numerator[0], denominator[2] - denominator[0]):
            return True
    return False


def _pairs(lines: list[Line], rules: list[Box], skip: set[tuple[int, int]]) -> list[tuple[Line, tuple, Line, bool, tuple]]:
    pairs = []
    candidates = [line for line in lines if line.key not in skip]
    for denominator in candidates:
        core = _denominator_core(denominator)
        if core is None:
            continue
        _text, dbox, head_spans = core
        dheight = dbox[3] - dbox[1]
        found = []
        for line in candidates:
            if line is denominator:
                continue
            nheight = line.bbox[3] - line.bbox[1]
            if dheight > nheight + 0.5:
                continue
            marker_end = _marker_end(line)
            for word in _words(line):
                if not _is_piece(word[3]):
                    continue
                if head_spans < len(denominator.spans) and not _ends_the_line(line, word):
                    continue
                if sum(len(span.text) for span in line.spans[: word[0]]) + word[1] < marker_end:
                    continue
                wbox = word[4]
                shift = (dbox[1] + dbox[3]) / 2 - (wbox[1] + wbox[3]) / 2
                wide = max(wbox[2] - wbox[0], dbox[2] - dbox[0])
                offset = abs((wbox[0] + wbox[2]) / 2 - (dbox[0] + dbox[2]) / 2)
                if offset > FRACTION_ALIGNMENT * wide:
                    continue
                bar = _bar_between(wbox, dbox, rules)
                if not bar and (
                    not any(char.isdigit() for char in word[3] + word[6] + core[0]) or _after_opening_parenthesis(line, word)
                ):
                    continue
                limit = FRACTION_MAX_SHIFT_BAR if bar else FRACTION_MAX_SHIFT
                if not FRACTION_MIN_SHIFT * nheight <= shift <= limit * nheight:
                    continue
                found.append((offset, line, word, bar))
        if len(found) == 1:
            _, line, word, bar = found[0]
            pairs.append((line, word, denominator, bar, core))
    return pairs


def stacked_fractions(
    lines: list[Line], rules: list[Box], skip: set[tuple[int, int]] = frozenset()
) -> list[StackedFraction]:

    pairs = _pairs(lines, rules, skip)
    uses = Counter((line.key, word[0], word[1]) for line, word, _d, _b, _c in pairs)
    lower = {denominator.key for _l, _w, denominator, _b, _c in pairs}
    upper = {line.key for line, _w, _d, _b, _c in pairs}
    found = []
    for line, word, denominator, bar, (den_text, den_box, den_spans) in pairs:
        if uses[(line.key, word[0], word[1])] > 1:
            continue
        if denominator.key in upper or line.key in lower:
            continue
        found.append(
            StackedFraction(
                numerator_line=line.key,
                span=word[0],
                start=word[1],
                end=word[2],
                numerator=word[3] + word[6],
                denominator_line=denominator.key,
                denominator=den_text,
                bbox=(
                    min(word[4][0], den_box[0]), min(word[4][1], den_box[1]),
                    max(word[4][2], den_box[2]), max(word[4][3], den_box[3]),
                ),
                bar=bar,
                end_span=word[5],
                denominator_spans=den_spans,
            )
        )
    return found
