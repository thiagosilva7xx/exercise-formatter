from __future__ import annotations

import re

from collections.abc import Sequence
from dataclasses import dataclass

from exercise_formatter.domain.models import (
    Preamble,
    SourcePosition,
    TextBlock,
    make_position,
)
from exercise_formatter.patterns import EXERCISE_PATTERNS, WEAK_EXERCISE_PATTERNS


@dataclass
class RawExerciseBlock:
    """Um exercício ainda não interpretado: apenas seus limites no texto."""

    identifier: str
    text: str
    marker_end_offset: int
    position: SourcePosition


OPEN_OPERATORS = "-−–+×÷=<>≤≥≠≈*/"
YEAR_MIN, YEAR_MAX = 1900, 2100


def _lonely_year(full_text: str, match: re.Match[str]) -> bool:
    identifier = match.group("id")
    if len(identifier) != 4 or not YEAR_MIN <= int(identifier) <= YEAR_MAX:
        return False
    return not full_text[match.end():].split("\n", 1)[0].strip()


def _after_operator(full_text: str, start: int) -> bool:
    before = full_text[:start].rstrip(" \t")
    if not before.endswith("\n"):
        return False
    previous_line = before.rstrip("\n").rstrip(" \t")
    return bool(previous_line) and previous_line[-1] in OPEN_OPERATORS


def _find_markers_core(
    full_text: str, blocked: Sequence[tuple[int, int]] = ()
) -> list[tuple[int, int, str]]:

    candidates: list[tuple[int, int, str]] = []
    style_of: dict[int, int] = {}
    for style, pattern in enumerate(EXERCISE_PATTERNS):
        for match in pattern.finditer(full_text):
            if any(start <= match.start() < end for start, end in blocked):
                continue
            if style not in STRONG_STYLES and _after_operator(full_text, match.start()):
                continue
            if style == 0 and _lonely_year(full_text, match):
                continue
            candidates.append((match.start(), match.end(), match.group("id")))
            style_of[match.start()] = style

    candidates.sort(key=lambda item: item[0])
    candidates = _drop_inside_other_styles(candidates, style_of)

    markers: list[tuple[int, int, str]] = []
    last_end = -1
    for start, end, identifier in candidates:
        if start < last_end:
            continue
        markers.append((start, end, identifier))
        last_end = end
    dotted = _dotted_chain(full_text, blocked)
    if len(dotted) >= DOTTED_MIN_CHAIN:
        first, last = dotted[0][0], dotted[-1][0]
        if len(dotted) >= DOTTED_DOMINANCE * len(markers):
            markers = []
        markers = [m for m in markers if not first <= m[0] <= last]
        return sorted([*markers, *dotted], key=lambda item: item[0])
    chain = _weak_chain(full_text, blocked, markers)
    inside = sum(1 for m in markers if chain and chain[0][0] < m[0] < chain[-1][0])
    nested = inside >= 2 and len(chain) <= WEAK_NESTED * (inside + 1)
    if len(chain) >= WEAK_MIN_CHAIN and not nested:
        markers = sorted(
            [*markers, *(m for m in chain if not any(s <= m[0] < e for s, e, _ in markers))], key=lambda item: item[0]
        )
    return markers


WEAK_MIN_CHAIN = 3
WEAK_NESTED = 3


def _weak_chain(full_text: str, blocked, strong) -> list[tuple[int, int, str]]:
    best: list[tuple[int, int, str]] = []
    for pattern in WEAK_EXERCISE_PATTERNS:
        found = [
            (m.start(), m.end(), m.group("id"))
            for m in pattern.finditer(full_text)
            if not any(start <= m.start() < end for start, end in blocked)
        ]
        chain: list[tuple[int, int, str]] = []
        last = 0
        for item in found:
            number = int(item[2])
            if number == last + 1 or (number == 1 and chain):
                chain.append(item)
                last = number
        if len(chain) > len(best):
            best = chain
    return best


STYLE_MIN_CHAIN = 5


def _style_runs(candidates, style_of) -> dict[int, list[list[int]]]:
    runs: dict[int, list[list[int]]] = {}
    for start, _end, identifier in candidates:
        if not identifier.isdigit():
            continue
        style, number = style_of[start], int(identifier)
        current = runs.setdefault(style, [[]])[-1]
        if number == 1:
            if current:
                runs[style].append([])
            runs[style][-1].append((start, 1))
        elif current and number == current[-1][1] + 1:
            current.append((start, number))
    return {style: [[offset for offset, _ in run] for run in items if run] for style, items in runs.items()}


STRONG_STYLES = (3, 4)


def _drop_inside_other_styles(candidates, style_of):
    runs = _style_runs(candidates, style_of)
    long_runs = [(style, run) for style, items in runs.items() for run in items if len(run) >= STYLE_MIN_CHAIN]
    strong = [(style, run) for style, run in long_runs if style in STRONG_STYLES]
    if not strong:
        return candidates
    in_long_run = {offset for _style, run in long_runs for offset in run}
    spans = []
    for _style, run in strong:
        later = [offset for offset in in_long_run if offset > run[-1]]
        spans.append((run[0], min(later) if later else float("inf")))
    kept = []
    for item in candidates:
        weak = style_of[item[0]] not in STRONG_STYLES
        if weak and item[0] not in in_long_run and any(first < item[0] < last for first, last in spans):
            continue
        kept.append(item)
    return kept


DOTTED_DOMINANCE = 4
DOTTED_MIN_CHAIN = 4
_DOTTED = re.compile(r"^[ 	]*(?P<id>\d{1,2}\.\d{1,2})(?:[ 	]*$|[ 	]+(?=\S))", re.MULTILINE)


def _dotted_chain(full_text: str, blocked) -> list[tuple[int, int, str]]:
    chain: list[tuple[int, int, str]] = []
    chapter = item = 0
    for match in _DOTTED.finditer(full_text):
        if any(start <= match.start() < end for start, end in blocked):
            continue
        number, sub = (int(part) for part in match.group("id").split("."))
        if (number == chapter and sub == item + 1) or (sub == 1 and (number == chapter + 1 or number == 1)):
            chain.append((match.start(), match.end(), match.group("id")))
            chapter, item = number, sub
    return chain


def _find_markers(
    full_text: str, blocked: Sequence[tuple[int, int]] = (), extra: Sequence[tuple[int, int, str]] = ()
) -> list[tuple[int, int, str]]:

    markers = _find_markers_core(full_text, blocked)
    for item in extra:
        if not any(start <= item[0] < end for start, end, _ in markers):
            markers.append(item)
    return sorted(markers, key=lambda item: item[0])


def segment_exercises(
    full_text: str, blocked: Sequence[tuple[int, int]] = (), extra: Sequence[tuple[int, int, str]] = ()
) -> list[RawExerciseBlock]:

    markers = _find_markers(full_text, blocked, extra)
    blocks: list[RawExerciseBlock] = []

    for i, (start, marker_end, identifier) in enumerate(markers):
        end = markers[i + 1][0] if i + 1 < len(markers) else len(full_text)
        block_text = full_text[start:end]
        position = make_position(full_text, start, end)
        blocks.append(
            RawExerciseBlock(
                identifier=identifier,
                text=block_text,
                marker_end_offset=marker_end,
                position=position,
            )
        )

    return blocks


def extract_preamble(full_text: str, blocks: list[RawExerciseBlock]) -> Preamble | None:
    end = blocks[0].position.start_offset if blocks else len(full_text)
    if end == 0:
        return None

    text = full_text[:end]
    if not text.strip():
        return None

    return Preamble(
        blocks=[TextBlock(text=text.strip())],
        position=make_position(full_text, 0, end),
    )
