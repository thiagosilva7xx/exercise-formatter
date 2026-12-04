from __future__ import annotations

import re
from dataclasses import dataclass, field

from exercise_formatter.domain.models import FrameKind
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

ROW_OVERLAP = 0.2
ROW_GAP = 24.0
DISPLAY_MATH_RATIO = 0.8
CENTERED_MATH_RATIO = 0.5
INDENT = 15.0
ISOLATION = 0.5
INLINE_MIN_MATH = 8
STACK_OFFSET = 0.25
SATELLITE_MAX_WIDTH = 0.6
THIN = 2.5
BOX_REACH = 6.0

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Span:
    """Um trecho de texto de uma linha do PDF, com a caixa e a marca de fonte de matemática."""
    text: str
    bbox: Box
    is_math: bool
    big_symbol: bool = False
    restored: tuple[str, ...] = ()
    baseline: float | None = None


@dataclass(frozen=True)
class Line:
    """Uma linha do PyMuPDF."""

    key: tuple[int, int]
    bbox: Box
    spans: tuple[Span, ...]

    @property
    def text(self) -> str:
        return "".join(span.text for span in self.spans)

    @property
    def math_chars(self) -> int:
        return sum(len(s.text.strip()) for s in self.spans if s.is_math)

    @property
    def prose_chars(self) -> int:
        return sum(len(s.text.strip()) for s in self.spans if not s.is_math)


@dataclass(frozen=True)
class Marker:
    """Onde termina o marcador (o número ou a letra) no começo de uma linha."""

    line: tuple[int, int]
    span: int
    chars: int

    def split(self, line: Line) -> tuple[str, list[Span]]:
        head = line.spans[self.span] if self.span < len(line.spans) else None
        marker = "".join(s.text for s in line.spans[: self.span]) + (head.text[: self.chars] if head else "")
        rest = list(line.spans[self.span + (1 if head and self.chars else 0):])
        if head is not None and self.chars:
            remaining = head.text[self.chars:]
            if remaining:
                x0, y0, x1, y1 = head.bbox
                cut = x0 + (x1 - x0) * self.chars / max(len(head.text), 1)
                rest.insert(0, Span(remaining, (cut, y0, x1, y1), head.is_math, head.big_symbol, head.restored))
        return marker, rest


@dataclass
class FormulaRegion:
    """Uma região de fórmula: as linhas (ou, na primeira, os spans depois do marcador) que ela leva, o
    retângulo e o modo."""

    mode: str
    members: list[Line]
    bbox: Box
    marker: Marker | None = None
    drawings: list[int] = field(default_factory=list)
    stacked: bool = False
    frame: FrameKind | None = None


FRAME_REACH = 12.0


def _union(boxes) -> Box:
    boxes = list(boxes)
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _height(box: Box) -> float:
    return max(box[3] - box[1], 0.01)


def _vertical_overlap(a: Box, b: Box) -> float:
    return min(a[3], b[3]) - max(a[1], b[1])


def _horizontal_gap(a: Box, b: Box) -> float:
    return max(a[0], b[0]) - min(a[2], b[2])


def _same_row(a: Line, b: Line) -> bool:
    overlap = _vertical_overlap(a.bbox, b.bbox)
    return overlap >= ROW_OVERLAP * min(_height(a.bbox), _height(b.bbox)) and _horizontal_gap(a.bbox, b.bbox) <= ROW_GAP


def rows(lines: list[Line]) -> list[list[Line]]:
    parent = list(range(len(lines)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            if _same_row(lines[i], lines[j]):
                parent[find(i)] = find(j)
    groups: dict[int, list[Line]] = {}
    for i, line in enumerate(lines):
        groups.setdefault(find(i), []).append(line)
    return list(groups.values())


def _math(row: list[Line]) -> int:
    return sum(line.math_chars for line in row)


def _prose(row: list[Line]) -> int:
    return sum(line.prose_chars for line in row)


def _attach_satellites(row_list: list[list[Line]]) -> list[list[Line]]:
    merged = [list(r) for r in row_list]
    changed = True
    while changed:
        changed = False
        for i, small in enumerate(merged):
            if not small or _prose(small) or not _math(small):
                continue
            box = _union(line.bbox for line in small)
            for j, big in enumerate(merged):
                if i == j or not big or not _math(big):
                    continue
                other = _union(line.bbox for line in big)
                width = box[2] - box[0]
                covered = box[0] >= other[0] - 2 and box[2] <= other[2] + 2
                gap = max(box[1] - other[3], other[1] - box[3])
                if covered and width <= SATELLITE_MAX_WIDTH * (other[2] - other[0]) and gap <= 0.5 * _height(box):
                    big.extend(small)
                    merged[i] = []
                    changed = True
                    break
    return [r for r in merged if r]


def is_stacked(row: list[Line]) -> bool:
    return _stacked(row)


def _stacked(row: list[Line]) -> bool:
    base = max(row, key=lambda line: _height(line.bbox))
    center = (base.bbox[1] + base.bbox[3]) / 2
    return any(
        line.math_chars and abs((line.bbox[1] + line.bbox[3]) / 2 - center) > STACK_OFFSET * _height(base.bbox)
        for line in row
        if line is not base
    )


DOTTED_LABEL = re.compile(r"^[ 	]*\d{1,2}\.\d{1,2}[ 	]+(?=\S)")


def leading_marker(line: Line) -> Marker | None:
    text = line.text
    match = (
        next((m for m in (p.match(text) for p in EXERCISE_PATTERNS) if m), None)
        or ALTERNATIVE_PATTERN.match(text)
        or DOTTED_LABEL.match(text)
    )
    if not match:
        return None
    end = match.end()
    start = 0
    for index, span in enumerate(line.spans):
        if start + len(span.text) >= end:
            chars = end - start
            if chars == len(span.text):
                return Marker(line.key, index + 1, 0)
            return Marker(line.key, index, chars)
        start += len(span.text)
    return Marker(line.key, len(line.spans), 0)


def _isolated_and_indented(row: list[Line], row_list: list[list[Line]], left: float) -> bool:
    box = _union(line.bbox for line in row)
    if box[0] < left + INDENT:
        return False
    height = _height(box)
    for other in row_list:
        if other is row:
            continue
        o = _union(line.bbox for line in other)
        if _horizontal_gap(box, o) < 0 and -height < max(o[1] - box[3], box[1] - o[3]) < ISOLATION * height:
            return False
    return True


def _first(row: list[Line]) -> Line:
    base = max(row, key=lambda line: _height(line.bbox))
    on_base = [line for line in row if _vertical_overlap(line.bbox, base.bbox) >= 0.5 * _height(line.bbox)]
    return min(on_base or row, key=lambda line: line.bbox[0])


def formula_regions(
    lines: list[Line], rules: list[Box], frames: list[tuple[int, Box]] = ()
) -> list[FormulaRegion]:

    regions: list[FormulaRegion] = []
    row_list = _attach_satellites(rows(lines))
    left = min((line.bbox[0] for line in lines), default=0.0)
    for row in row_list:
        math, prose = _math(row), _prose(row)
        if not math:
            continue
        if sum(leading_marker(line) is not None for line in row) >= 2:
            continue
        first = _first(row)
        marker = leading_marker(first)
        marker_chars = len(marker.split(first)[0].strip()) if marker else 0
        prose_without_marker = prose - marker_chars
        alternative = marker is not None and ALTERNATIVE_PATTERN.match(first.text) is not None
        ratio = math / (math + max(prose_without_marker, 0))
        display = (
            prose_without_marker <= 0
            or ratio >= DISPLAY_MATH_RATIO
            or (ratio >= CENTERED_MATH_RATIO and not alternative and _isolated_and_indented(row, row_list, left))
        )
        if not display and not (_stacked(row) or math >= INLINE_MIN_MATH):
            continue
        boxes = [
            span.bbox
            for line in row
            for span in (marker.split(line)[1] if marker and line.key == marker.line else line.spans)
            if span.text.strip()
        ]
        if not boxes:
            continue
        regions.append(FormulaRegion("display" if display else "inline", row, _union(boxes), marker, stacked=_stacked(row)))

    regions = _merge_display(regions)
    for region in regions:
        _take_rules(region, rules)
        _take_frame(region, frames, lines)
    return regions


_NUMBER_ONLY = re.compile(r"\s*\d+\s*[.)]?\s*$")
STACK_CENTER_SHIFT = 0.4
STACK_MAX_GAP = 1.0
PARTNER_WIDTH = 3.0
PARTNER_SLACK = 10.0
STACK_ALIGNMENT = 0.25
BAR_WIDTH = 1.6
BAR_SLACK = 4.0
RADICAL_REACH = 8.0
RADICAL = "√"


def _stacked_with(box: Box, others: list[Line], skip: Line) -> bool:
    x0, y0, x1, y1 = box
    for other in others:
        if other is skip:
            continue
        ox0, oy0, ox1, oy1 = other.bbox
        if ox1 - ox0 > PARTNER_WIDTH * (x1 - x0) + PARTNER_SLACK:
            continue
        if abs((x0 + x1) / 2 - (ox0 + ox1) / 2) > STACK_ALIGNMENT * max(x1 - x0, ox1 - ox0):
            continue
        height = max(y1 - y0, oy1 - oy0)
        shift = abs((y0 + y1) / 2 - (oy0 + oy1) / 2)
        gap = max(y0, oy0) - min(y1, oy1)
        if shift >= STACK_CENTER_SHIFT * height and gap <= STACK_MAX_GAP * height:
            return True
    return False


def _bar_near(box: Box, rules: list[Box]) -> bool:
    x0, y0, x1, y1 = box
    height = y1 - y0
    for rule in rules:
        thin = rule[3] - rule[1] <= THIN
        short = rule[2] - rule[0] <= BAR_WIDTH * (x1 - x0) + BAR_SLACK
        overlap = min(x1, rule[2]) - max(x0, rule[0])
        if thin and short and overlap >= 0.5 * (x1 - x0) and y0 - height <= rule[1] <= y1 + height:
            return True
    return False


def _after_radical(box: Box, lines: list[Line], skip: Line) -> bool:
    x0, y0, x1, y1 = box
    for other in lines:
        if other is skip or not other.text.rstrip().endswith(RADICAL):
            continue
        overlap = min(y1, other.bbox[3]) - max(y0, other.bbox[1])
        if abs(other.bbox[2] - x0) <= RADICAL_REACH and overlap >= 0.5 * (y1 - y0):
            return True
    return False


def _marker_box(line: Line, marker: Marker) -> Box:
    _, rest = marker.split(line)
    return (line.bbox[0], line.bbox[1], rest[0].bbox[0] if rest else line.bbox[2], line.bbox[3])


def formula_fragment_lines(lines: list[Line], formulas: list[FormulaRegion], rules: list[Box]) -> set[tuple[int, int]]:
    found = set()
    for line in lines:
        marker = leading_marker(line)
        if marker is None or not _NUMBER_ONLY.match(marker.split(line)[0]):
            continue
        box = _marker_box(line, marker)
        whole = bool(_NUMBER_ONLY.match(line.text))
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        inside = any(f.bbox[0] <= cx <= f.bbox[2] and f.bbox[1] <= cy <= f.bbox[3] for f in formulas)
        if (
            _after_radical(box, lines, line)
            or _bar_near(box, rules)
            or (inside and whole and _stacked_with(box, lines, line))
        ):
            found.add(line.key)
    return found


def _merge_display(regions: list[FormulaRegion]) -> list[FormulaRegion]:
    ordered = sorted(regions, key=lambda r: (r.bbox[1], r.bbox[0]))
    result: list[FormulaRegion] = []
    for region in ordered:
        previous = result[-1] if result else None
        if (
            previous is not None
            and previous.mode == region.mode == "display"
            and region.marker is None
            and region.bbox[1] - previous.bbox[3] <= 0.8 * min(_height(line.bbox) for line in region.members)
            and _horizontal_gap(previous.bbox, region.bbox) < 0
        ):
            previous.members.extend(region.members)
            previous.bbox = _union([previous.bbox, region.bbox])
            continue
        result.append(region)
    return result


def _take_frame(region: FormulaRegion, frames: list[tuple[int, Box]], lines: list[Line]) -> None:
    members = {line.key for line in region.members}
    for index, rect in frames:
        if not any(span.text.strip() and _center_inside(span.bbox, rect) for line in region.members for span in line.spans):
            continue
        outsiders = any(
            line.key not in members and line.text.strip() and _center_inside(line.bbox, rect) for line in lines
        )
        if not outsiders and _inside(rect, _expanded(region.bbox, FRAME_REACH)):
            region.drawings.append(index)
            region.bbox = _union([region.bbox, rect])
            region.frame = FrameKind.INCLUDED
        elif outsiders and region.frame is None:
            region.frame = FrameKind.NOT_SIMPLE


def _take_rules(region: FormulaRegion, rules: list[Box]) -> None:
    x0, y0, x1, y1 = region.bbox
    for index, rule in enumerate(rules):
        thin = rule[3] - rule[1] <= THIN or rule[2] - rule[0] <= THIN
        crosses = (
            rule[0] < x1 + BOX_REACH and rule[2] > x0 - BOX_REACH
            and rule[1] < y1 + BOX_REACH and rule[3] > y0 - BOX_REACH
        )
        fits = rule[2] - rule[0] <= (x1 - x0) + 2 * BOX_REACH and rule[3] - rule[1] <= (y1 - y0) + 2 * BOX_REACH
        if thin and crosses and fits:
            region.drawings.append(index)
            region.bbox = _union([region.bbox, rule])


CLUSTER_GAP = 12.0
ROW_MERGE_GAP = 72.0
STACK_MERGE_GAP = 36.0
FIGURE_MIN_SIDE = 12.0
BACKGROUND_SHARE = 0.5
FRAME_DRAWINGS_SHARE = 0.15
FIGURE_MAX_PROSE = 120
NODE_MAX_AREA = 2500.0
SEPARATOR_WIDTH_SHARE = 0.9
SEPARATOR_MAX_HEIGHT = 6.0
LABEL_MAX_CHARS = 8
LABEL_REACH = 14.0
SIDE_LABEL_MAX_CHARS = 32
MARGIN_BAND = 0.12
FRAME_FIGURE_MIN_AREA = 1200.0
FRAME_FIGURE_MAX_ASPECT = 4.0
FRAME_FIGURE_MAX_PAGE_SHARE = 0.25
FRAME_FIGURE_MAX_PIECES = 4
FRAME_FIGURE_MAX_WORDS = 1
BAR_ASPECT = 8.0
SUSPECT_MIN_LINES = 2
FIGURE_MIN_WIDTH = 30.0
FIGURE_MIN_HEIGHT = 20.0
FLOW_TOUCH = 4.0
FLOW_CONNECTOR_MAX_LENGTH = 90.0
FLOW_ARROWHEAD_MAX_AREA = 60.0
FLOW_MAX_PROSE = 480
FLOW_MAX_HEIGHT_SHARE = 0.7


@dataclass(frozen=True)
class Drawing:
    """Um desenho vetorial da página do PDF, usado para achar figuras e molduras."""
    rect: Box
    closed: bool
    straight: bool
    horizontal: int = 0
    vertical: int = 0
    filled: bool = False

    @property
    def boxed(self) -> bool:
        width, height = self.rect[2] - self.rect[0], self.rect[3] - self.rect[1]
        return (
            self.straight and not self.filled and self.horizontal >= 2 and self.vertical >= 2
            and width > THIN and height > THIN
        )


@dataclass
class FigureRegion:
    """Uma figura vetorial achada na página: a caixa, os desenhos que a formam e as linhas de texto dentro."""
    bbox: Box
    drawings: list[int]
    members: list[Line] = field(default_factory=list)
    possible_table: bool = False


@dataclass(frozen=True)
class RejectedFigure:
    """Desenhos que não viraram figura, com as linhas de texto de dentro, que podem ser o rótulo de uma
    figura."""

    bbox: Box
    lines: tuple[Line, ...]
    reason: str


def _inside(inner: Box, outer: Box, slack: float = 0.5) -> bool:
    return (
        inner[0] >= outer[0] - slack
        and inner[1] >= outer[1] - slack
        and inner[2] <= outer[2] + slack
        and inner[3] <= outer[3] + slack
    )


def _center_inside(box: Box, outer: Box, margin: float = 0.0) -> bool:
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] - margin <= cx <= outer[2] + margin and outer[1] - margin <= cy <= outer[3] + margin


def _expanded(box: Box, by: float) -> Box:
    return (box[0] - by, box[1] - by, box[2] + by, box[3] + by)


def _intersects(a: Box, b: Box) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _area(box: Box) -> float:
    return max(box[2] - box[0], 0) * max(box[3] - box[1], 0)


def _overlap_area(a: Box, b: Box) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _frames(drawings: list[Drawing], candidates: list[int], lines: list[Line], page_area: float = 0.0) -> set[int]:
    holding_text = {
        i for i in candidates
        if drawings[i].closed and _holds_text(drawings[i].rect, lines) and not _figure_frame(drawings[i], page_area, lines)
    }
    frames = set()
    for i in holding_text:
        rect = drawings[i].rect
        inside = sum(
            _area(drawings[j].rect)
            for j in candidates
            if j != i and j not in holding_text and _inside(drawings[j].rect, rect)
        )
        if inside < FRAME_DRAWINGS_SHARE * _area(rect):
            frames.add(i)
    return frames


def _holds_text(box: Box, lines: list[Line]) -> bool:
    return any(span.text.strip() and _center_inside(span.bbox, box) for line in lines for span in line.spans)


def _flow_diagrams(drawings: list[Drawing], nodes: set[int], candidates: list[int]) -> list[list[int]]:
    def connector(i: int) -> bool:
        d = drawings[i]
        x0, y0, x1, y1 = d.rect
        stroke = d.straight and not d.closed and not d.boxed and max(x1 - x0, y1 - y0) <= FLOW_CONNECTOR_MAX_LENGTH
        head = d.filled and _area(d.rect) <= FLOW_ARROWHEAD_MAX_AREA
        return stroke or head

    connectors = [i for i in candidates if i not in nodes and connector(i)]
    members = sorted(nodes | set(connectors))
    parent = {i: i for i in members}

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for position, a in enumerate(members):
        grown = _expanded(drawings[a].rect, FLOW_TOUCH)
        for b in members[position + 1:]:
            if a in nodes and b in nodes:
                continue
            if _intersects(grown, drawings[b].rect):
                parent[find(a)] = find(b)
    groups: dict[int, list[int]] = {}
    for i in members:
        groups.setdefault(find(i), []).append(i)
    found = []
    for group in groups.values():
        boxes = [i for i in group if i in nodes]
        if len(boxes) < 2 or len(boxes) == len(group):
            continue
        touching = any(
            _intersects(_expanded(drawings[a].rect, FLOW_TOUCH), drawings[b].rect) for a in boxes for b in boxes if a < b
        )
        if not touching:
            found.append(sorted(group))
    return found


def _drawn_box(group: list[int], drawings: list[Drawing], lines: list[Line]) -> bool:
    items = [drawings[i] for i in group]
    if all(d.straight for d in items):
        if (
            sum(d.horizontal for d in items) == 2
            and sum(d.vertical for d in items) == 2
            and _holds_text(_union(d.rect for d in items), lines)
        ):
            return True
        frame = _rectangle_of_strokes(items)
        if frame is not None:
            box, used = frame
            rest = [d for k, d in enumerate(items) if k not in used]
            return bool(rest) and all(_fraction_bar(d, lines) for d in rest) and _holds_text(box, lines)
    return False


FRAME_CORNER_TOLERANCE = 1.5
FRAME_MIN_SIDE = 6.0
FRACTION_BAR_REACH = 14.0
FRACTION_BAR_MAX_LENGTH = 60.0


def _rectangle_of_strokes(items: list[Drawing]) -> tuple[Box, set[int]] | None:
    horizontals = [k for k, d in enumerate(items) if d.vertical == 0 and d.rect[3] - d.rect[1] <= THIN and d.rect[2] - d.rect[0] >= FRAME_MIN_SIDE]
    verticals = [k for k, d in enumerate(items) if d.horizontal == 0 and d.rect[2] - d.rect[0] <= THIN and d.rect[3] - d.rect[1] >= FRAME_MIN_SIDE]
    tolerance = FRAME_CORNER_TOLERANCE
    for top in horizontals:
        for bottom in horizontals:
            a, b = items[top].rect, items[bottom].rect
            if b[1] - a[1] < FRAME_MIN_SIDE or abs(a[0] - b[0]) > tolerance or abs(a[2] - b[2]) > tolerance:
                continue
            sides = [v for v in verticals if abs(items[v].rect[1] - a[1]) <= tolerance and abs(items[v].rect[3] - b[1]) <= tolerance]
            left = next((v for v in sides if abs(items[v].rect[0] - a[0]) <= tolerance), None)
            right = next((v for v in sides if v != left and abs(items[v].rect[0] - a[2]) <= tolerance), None)
            if left is not None and right is not None:
                return (min(a[0], b[0]), a[1], max(a[2], b[2]), b[3]), {top, bottom, left, right}
    return None


def _framed_strokes(drawings: list[Drawing], candidates: list[int], lines: list[Line]) -> set[int]:
    strokes = [i for i in candidates if drawings[i].straight and (drawings[i].vertical == 0) != (drawings[i].horizontal == 0)]
    found: set[int] = set()
    while True:
        frame = _rectangle_of_strokes([drawings[i] for i in strokes])
        if frame is None:
            return found
        box, used = frame
        members = {strokes[k] for k in used}
        if _holds_text(box, lines):
            found |= members
            for i in strokes:
                rect = drawings[i].rect
                if i not in members and box[0] < rect[0] and rect[2] < box[2] and box[1] < rect[1] < box[3] and _fraction_bar(drawings[i], lines):
                    found.add(i)
        strokes = [i for i in strokes if i not in members]


def _fraction_bar(drawing: Drawing, lines: list[Line]) -> bool:
    x0, y0, x1, y1 = drawing.rect
    if drawing.vertical or y1 - y0 > THIN or x1 - x0 > FRACTION_BAR_MAX_LENGTH:
        return False
    above = below = False
    for line in lines:
        for span in line.spans:
            if not span.text.strip() or min(x1, span.bbox[2]) - max(x0, span.bbox[0]) < 0.5 * min(x1 - x0, span.bbox[2] - span.bbox[0]):
                continue
            above = above or y0 - FRACTION_BAR_REACH <= span.bbox[3] <= y1 + 3
            below = below or y0 - 3 <= span.bbox[1] <= y1 + FRACTION_BAR_REACH
    return above and below


def _cluster(drawings: list[Drawing], candidates: list[int]) -> list[list[int]]:
    parent = {i: i for i in candidates}

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a_index, a in enumerate(candidates):
        grown = _expanded(drawings[a].rect, CLUSTER_GAP / 2)
        for b in candidates[a_index + 1:]:
            if _intersects(grown, _expanded(drawings[b].rect, CLUSTER_GAP / 2)):
                parent[find(a)] = find(b)
    groups: dict[int, list[int]] = {}
    for i in candidates:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _beside(a: Box, b: Box) -> Box | None:
    if _vertical_overlap(a, b) < 0.5 * min(_height(a), _height(b)) or _horizontal_gap(a, b) > ROW_MERGE_GAP:
        return None
    return (min(a[2], b[2]), max(a[1], b[1]), max(a[0], b[0]), min(a[3], b[3]))


def _stacked_figures(a: Box, b: Box) -> Box | None:
    overlap = min(a[2], b[2]) - max(a[0], b[0])
    gap = max(a[1], b[1]) - min(a[3], b[3])
    if overlap < 0.5 * min(a[2] - a[0], b[2] - b[0]) or gap > STACK_MERGE_GAP:
        return None
    return (max(a[0], b[0]), min(a[3], b[3]), min(a[2], b[2]), max(a[1], b[1]))


BAND_TOUCH = 2.0


def _split_band(clusters: list[list[int]], drawings: list[Drawing], lines: list[Line], band: set[int]) -> list[list[int]]:
    result = []
    for group in clusters:
        inside = [i for i in group if i in band]
        outside = [i for i in group if i not in band]
        if not inside or not outside or not _drawn_box(outside, drawings, lines):
            result.append(group)
            continue
        touching = any(
            _intersects(_expanded(drawings[a].rect, BAND_TOUCH), drawings[b].rect) for a in inside for b in outside
        )
        result.extend([group] if touching else [inside, outside])
    return result


def _merge_side_by_side(
    clusters: list[list[int]], drawings: list[Drawing], lines: list[Line], band: set[int] = frozenset()
) -> list[list[int]]:

    boxes = [_union(drawings[i].rect for i in group) for group in clusters]
    merged = True
    while merged:
        merged = False
        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                ba, bb = boxes[a], boxes[b]
                if (all(i in band for i in clusters[a]) and _drawn_box(clusters[b], drawings, lines)) or (
                    all(i in band for i in clusters[b]) and _drawn_box(clusters[a], drawings, lines)
                ):
                    continue
                between = _beside(ba, bb) or _stacked_figures(ba, bb)
                if between is None:
                    continue
                if any(
                    line.prose_chars > LABEL_MAX_CHARS and _overlap_area(line.bbox, between) > 0 for line in lines
                ):
                    continue
                clusters[a] = clusters[a] + clusters[b]
                boxes[a] = _union([ba, bb])
                del clusters[b], boxes[b]
                merged = True
                break
            if merged:
                break
    return clusters


def _is_underline(drawing: Drawing, lines: list[Line]) -> bool:
    x0, y0, x1, y1 = drawing.rect
    if y1 - y0 > THIN:
        return False
    return any(
        x0 >= span.bbox[0] - 2
        and x1 <= span.bbox[2] + 2
        and x1 - x0 >= 0.5 * (span.bbox[2] - span.bbox[0])
        and span.bbox[3] - 3 <= y0 <= span.bbox[3] + 3
        for line in lines
        for span in line.spans
        if span.text.strip()
    )


def _strokes(drawings: list[Drawing], indexes: list[int]) -> list[list[int]]:
    thin = sorted(
        (i for i in indexes if drawings[i].rect[3] - drawings[i].rect[1] <= THIN),
        key=lambda i: (round(drawings[i].rect[1] * 2), drawings[i].rect[0]),
    )
    strokes: list[list[int]] = []
    for i in thin:
        rect = drawings[i].rect
        if strokes:
            last = drawings[strokes[-1][-1]].rect
            if abs(last[1] - rect[1]) <= 0.5 and rect[0] <= last[2] + 1:
                strokes[-1].append(i)
                continue
        strokes.append([i])
    return strokes


def _underlines(drawings: list[Drawing], indexes: list[int], lines: list[Line]) -> set[int]:
    found: set[int] = set()
    for stroke in _strokes(drawings, indexes):
        rect = _union(drawings[i].rect for i in stroke)
        if _is_underline(Drawing(rect, False, True), lines):
            found.update(stroke)
    return found


def _in_a_text_row(line: Line, lines: list[Line]) -> bool:
    return any(
        len(other.text.strip()) > LABEL_MAX_CHARS
        and _vertical_overlap(line.bbox, other.bbox) >= 0.5 * min(_height(line.bbox), _height(other.bbox))
        and _horizontal_gap(line.bbox, other.bbox) <= ROW_MERGE_GAP
        for other in lines
        if other is not line
    )


def _side_label(line: Line, box: Box, lines: list[Line]) -> bool:
    text = line.text.strip()
    if len(text) > SIDE_LABEL_MAX_CHARS or text.endswith((".", "!")):
        return False
    if any(pattern.match(text) for pattern in (*EXERCISE_PATTERNS, ALTERNATIVE_PATTERN)):
        return False
    center = (line.bbox[1] + line.bbox[3]) / 2
    if not box[1] - 3.0 <= center <= box[3] + 3.0:
        return False
    gap_x = max(box[0] - line.bbox[2], line.bbox[0] - box[2], 0)
    return gap_x <= LABEL_REACH and not _in_a_text_row(line, lines)


def _is_label(line: Line, box: Box, lines: list[Line]) -> bool:
    visible = len(line.text.strip())
    if visible > LABEL_MAX_CHARS:
        return _inside(line.bbox, box, slack=3.0) or _side_label(line, box, lines)
    if not visible:
        return False
    if ALTERNATIVE_PATTERN.match(line.text):
        return False
    if _center_inside(line.bbox, box, margin=3.0):
        return True
    if _in_a_text_row(line, lines):
        return False
    gap_x = max(box[0] - line.bbox[2], line.bbox[0] - box[2], 0)
    gap_y = max(box[1] - line.bbox[3], line.bbox[1] - box[3], 0)
    return gap_x <= LABEL_REACH and gap_y <= LABEL_REACH


def _lone_rectangle(group: list[int], drawings: list[Drawing]) -> bool:
    if len(group) != 1:
        return False
    drawing = drawings[group[0]]
    return drawing.straight and drawing.horizontal == 2 == drawing.vertical


def _bar(group: list[int], drawings: list[Drawing]) -> bool:
    if not _lone_rectangle(group, drawings):
        return False
    x0, y0, x1, y1 = drawings[group[0]].rect
    return max(x1 - x0, y1 - y0) >= 8 * max(min(x1 - x0, y1 - y0), 0.01)


def _drawn(box: Box) -> bool:
    width, height = box[2] - box[0], box[3] - box[1]
    return max(width, height) >= FIGURE_MIN_SIDE and min(width, height) > THIN


_WORD = re.compile(r"[^\W\d_]{3,}")


def _words_inside(box: Box, lines: list[Line]) -> int:
    return sum(
        1
        for line in lines
        if _center_inside(line.bbox, box, 3.0)
        for word in _WORD.findall(line.text)
        if any(char.islower() for char in word)
    )


def _figure_frame(drawing: Drawing, page_area: float, lines: list[Line] = ()) -> bool:
    x0, y0, x1, y1 = drawing.rect
    width, height = x1 - x0, y1 - y0
    if not (drawing.closed and drawing.filled) or min(width, height) <= THIN:
        return False
    area = width * height
    if area < FRAME_FIGURE_MIN_AREA or (page_area and area > FRAME_FIGURE_MAX_PAGE_SHARE * page_area):
        return False
    if max(width, height) > FRAME_FIGURE_MAX_ASPECT * min(width, height):
        return False
    return _words_inside(drawing.rect, lines) <= FRAME_FIGURE_MAX_WORDS


def _flat(drawing: Drawing) -> bool:
    x0, y0, x1, y1 = drawing.rect
    width, height = x1 - x0, y1 - y0
    return min(width, height) <= THIN or max(width, height) >= BAR_ASPECT * max(min(width, height), 0.01)


def _lines_inside(box: Box, lines: list[Line]) -> list[Line]:
    return [line for line in lines if line.text.strip() and _center_inside(line.bbox, box, 3.0)]


COLUMN_MIN_LINES = 4
COLUMN_MIN_CHARS = 12
COLUMN_LEFT_TOLERANCE = 8.0
COLUMN_MIN_SEPARATION = 0.2
COLUMN_OVERLAP = 0.3
COLUMN_MAX_WIDTH = 0.6


def page_columns(lines: list[Line], page_width: float | None) -> list[tuple[float, float]]:
    if not page_width:
        return []
    body = [
        line for line in lines
        if len(line.text.strip()) >= COLUMN_MIN_CHARS and line.bbox[2] - line.bbox[0] <= COLUMN_MAX_WIDTH * page_width
    ]
    groups: list[list[Line]] = []
    for line in sorted(body, key=lambda l: l.bbox[0]):
        if groups and line.bbox[0] - groups[-1][0].bbox[0] <= COLUMN_LEFT_TOLERANCE:
            groups[-1].append(line)
        else:
            groups.append([line])
    groups = [g for g in groups if len(g) >= COLUMN_MIN_LINES]
    if len(groups) < 2:
        return []
    groups = sorted(groups, key=len, reverse=True)[:2]
    groups.sort(key=lambda g: g[0].bbox[0])
    left, right = groups
    left_x0 = min(l.bbox[0] for l in left)
    right_x0 = min(l.bbox[0] for l in right)
    if right_x0 - left_x0 < COLUMN_MIN_SEPARATION * page_width:
        return []
    left_x1 = max(l.bbox[2] for l in left)
    if left_x1 > right_x0 + COLUMN_LEFT_TOLERANCE:
        return []
    return [(left_x0, left_x1), (right_x0, max(l.bbox[2] for l in right))]


def column_of(box: Box, columns: list[tuple[float, float]]) -> int | None:
    width = max(box[2] - box[0], 0.01)
    inside = [
        index for index, (x0, x1) in enumerate(columns)
        if min(box[2], x1) - max(box[0], x0) >= COLUMN_OVERLAP * min(width, x1 - x0)
    ]
    return inside[0] if len(inside) == 1 else None


def figure_regions(
    lines: list[Line],
    drawings: list[Drawing],
    page_height: float,
    page_width: float | None = None,
    used: set[int] = frozenset(),
    images: list[Box] = (),
    formulas: list[Box] = (),
    rejected: list[RejectedFigure] | None = None,
) -> list[FigureRegion]:

    top, bottom = MARGIN_BAND * page_height, (1 - MARGIN_BAND) * page_height
    page_area = (page_width or 0) * page_height
    band = {i for i, d in enumerate(drawings) if d.rect[3] <= top or d.rect[1] >= bottom}
    framed = _framed_strokes(drawings, [i for i in range(len(drawings)) if i not in used], lines)
    candidates = [
        i for i, d in enumerate(drawings)
        if i not in used
        and not (i in band and _flat(d) and i not in framed)
        and not (page_area and _area(d.rect) >= BACKGROUND_SHARE * page_area)
        and not (
            page_width
            and d.rect[2] - d.rect[0] >= SEPARATOR_WIDTH_SHARE * page_width
            and d.rect[3] - d.rect[1] <= SEPARATOR_MAX_HEIGHT
        )
    ]
    underlines = _underlines(drawings, candidates, lines) - framed
    candidates = [i for i in candidates if i not in underlines]
    frames = _frames(drawings, candidates, lines, page_area)
    pieces = {
        i for i in candidates
        if i not in frames and _figure_frame(drawings[i], page_area, lines) and _holds_text(drawings[i].rect, lines)
    }
    candidates = [
        i for i in candidates
        if i not in frames and not any(_inside(drawings[i].rect, drawings[f].rect) for f in frames)
    ]

    flows = _flow_diagrams(drawings, frames | pieces, candidates)
    flow_members = {i for flow in flows for i in flow}
    candidates = [i for i in candidates if i not in flow_members]
    frames = frames - flow_members
    pieces = pieces - flow_members
    figures: list[FigureRegion] = []
    taken: set[tuple[int, int]] = set()
    skipped: list[tuple[Box, str]] = []
    for frame in sorted(frames):
        skipped.append((drawings[frame].rect, "moldura"))
    clusters = [
        group for group in _cluster(drawings, candidates)
        if _drawn(_union(drawings[i].rect for i in group)) and not _bar(group, drawings)
    ]
    for frame in sorted(frames):
        if _area(drawings[frame].rect) > NODE_MAX_AREA:
            continue
        grown = _expanded(drawings[frame].rect, CLUSTER_GAP / 2)
        for group in clusters:
            if any(_intersects(grown, drawings[i].rect) for i in group):
                group.append(frame)
                break
    def accept(group: list[int], max_prose: int = FIGURE_MAX_PROSE) -> FigureRegion | None:
        box = _union(drawings[i].rect for i in group)
        if any(_overlap_area(box, image) >= 0.5 * _area(box) for image in images):
            return None
        if any(_overlap_area(box, formula) >= 0.6 * max(_area(box), 0.01) for formula in formulas):
            return None
        members: list[Line] = []
        while True:
            found = [
                line for line in lines
                if line.key not in taken and line not in members and _is_label(line, box, lines)
            ]
            if not found:
                break
            members.extend(found)
            box = _union([box, *(line.bbox for line in found)])
        if sum(len(line.text.strip()) for line in members if len(line.text.strip()) > LABEL_MAX_CHARS) > max_prose:
            return None
        side_a, side_b = box[2] - box[0], box[3] - box[1]
        if (side_a < FIGURE_MIN_WIDTH and side_b < FIGURE_MIN_HEIGHT) or (side_b < FIGURE_MIN_WIDTH and side_a < FIGURE_MIN_HEIGHT):
            skipped.append((box, "figura pequena"))
            return None
        taken.update(line.key for line in members)
        items = [drawings[i] for i in group]
        table = (
            all(d.straight for d in items)
            and sum(d.horizontal for d in items) >= 3
            and sum(d.vertical for d in items) >= 2
            and len(members) >= 4
        )
        return FigureRegion(box, sorted(group), members, table)

    for flow in flows:
        flow_box = _union(drawings[i].rect for i in flow)
        if flow_box[3] - flow_box[1] > FLOW_MAX_HEIGHT_SHARE * page_height:
            skipped.append((flow_box, "figura grande"))
            continue
        figure = accept(flow, FLOW_MAX_PROSE)
        if figure is not None:
            figures.append(figure)
    for group in _merge_side_by_side(_split_band(clusters, drawings, lines, band), drawings, lines, band):
        if _lone_rectangle(group, drawings) or _drawn_box(group, drawings, lines):
            continue
        box = _union(drawings[i].rect for i in group)
        if all(i in band for i in group):
            skipped.append((box, "faixa de margem"))
            continue
        in_group = [i for i in group if i in pieces]
        if len(in_group) > FRAME_FIGURE_MAX_PIECES:
            skipped.append((box, "tabela de células"))
            continue
        figure = accept(group)
        if figure is not None:
            figures.append(figure)
        elif in_group:
            rest = [i for i in group if i not in pieces]
            for sub in _cluster(drawings, rest) if rest else []:
                if _drawn(_union(drawings[i].rect for i in sub)) and not _bar(sub, drawings) and not _lone_rectangle(sub, drawings):
                    retry = accept(sub)
                    if retry is not None:
                        figures.append(retry)
            skipped.extend((drawings[i].rect, "moldura") for i in in_group)
    if rejected is not None:
        reported: set[tuple[int, int]] = set()
        for box, reason in skipped:
            inside = [line for line in _lines_inside(box, lines) if line.key not in taken and line.key not in reported]
            labels = [line for line in inside if len(line.text.strip()) <= SIDE_LABEL_MAX_CHARS]
            minimum = 1 if reason in ("figura pequena", "figura grande") else SUSPECT_MIN_LINES
            if len(labels) == len(inside) >= minimum and sum(len(line.text.strip()) for line in inside) <= FIGURE_MAX_PROSE:
                reported.update(line.key for line in inside)
                rejected.append(RejectedFigure(box, tuple(inside), reason))
    return figures
