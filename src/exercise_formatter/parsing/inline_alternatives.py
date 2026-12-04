from __future__ import annotations

import re
from collections.abc import Sequence

from exercise_formatter.patterns import ALTERNATIVE_PATTERN

_MARKER = re.compile(r"(?P<open>\()?(?P<label>[A-Fa-f])\)(?=[ \t])")
_SENTENCE_END = "?:.!"
_CONJUNCTIONS = frozenset({"e", "ou", "ao", "a", "o", "e/ou", "&"})
MIN_AFTER_SENTENCE = 2
MIN_FROM_LINE_START = 3

ISSUE = (
    "alternativas na mesma linha do enunciado, separadas pela sequência de rótulos a), b), c)…: "
    "confira a divisão"
)
MULTIPLE_ISSUE = "enumeração dentro do enunciado mantida como texto; confira as alternativas"


def _is_sentence_end(text: str, bold: Sequence[bool], marker_start: int) -> bool:
    before = text[:marker_start].rstrip(" \t")
    if not before:
        return False
    last = len(before) - 1
    if before[last] in _SENTENCE_END:
        return True
    return bool(bold[last]) and not bold[marker_start]


def _next_label(label: str) -> str:
    return chr(ord(label) + 1)


def _same_form(first: re.Match[str], other: re.Match[str]) -> bool:
    return (first.group("label").isupper() == other.group("label").isupper()) and (
        bool(first.group("open")) == bool(other.group("open"))
    )


def _sequence(text: str, first: re.Match[str]) -> list[re.Match[str]]:
    found = [first]
    expected = _next_label(first.group("label").lower())
    for match in _MARKER.finditer(text, first.end()):
        if match.group("label").lower() != expected or not _same_form(first, match):
            continue
        if text[match.start() - 1] not in " \t":
            continue
        between = text[found[-1].end():match.start()].strip().lower()
        if not between or between in _CONJUNCTIONS:
            break
        found.append(match)
        expected = _next_label(expected)
    return found


def _next_paragraph_continues(first: re.Match[str], next_text: str | None) -> bool:
    if not next_text:
        return False
    following = _MARKER.match(next_text.lstrip(" 	"))
    return (
        following is not None
        and following.group("label").lower() == _next_label(first.group("label").lower())
        and _same_form(first, following)
    )


def _sequence_closes_below(sequence: list[re.Match[str]], next_text: str | None, later_text: str | None) -> bool:
    return len(sequence) == 1 and leading_label(next_text or "") == "b" and leading_label(later_text or "") == "c"


def inline_alternative_plan(
    text: str, bold: Sequence[bool], next_text: str | None = None, later_text: str | None = None
) -> tuple[list[int], bool]:

    candidates: list[list[int]] = []
    for first in _MARKER.finditer(text):
        if first.group("label").lower() != "a":
            continue
        start = first.start()
        sequence = _sequence(text, first)
        if start == 0:
            if len(sequence) >= MIN_FROM_LINE_START:
                candidates.append([m.start() - 1 for m in sequence[1:]])
            continue
        if text[start - 1] not in " \t":
            continue
        if not _is_sentence_end(text, bold, start) and not _sequence_closes_below(sequence, next_text, later_text):
            continue
        continued = len(sequence) >= MIN_AFTER_SENTENCE or (
            len(sequence) == 1 and _next_paragraph_continues(first, next_text)
        )
        if continued:
            candidates.append([m.start() - 1 for m in sequence])
    if not candidates:
        return [], False
    return candidates[-1], len(candidates) > 1


_LEAD = re.compile(r"^[ \t]*\(?(?P<label>[A-Fa-f])\)(?:[ \t]|$)")


def leading_label(text: str) -> str | None:
    match = _LEAD.match(text)
    return match.group("label").lower() if match else None


def label_at(text: str, position: int) -> str | None:
    match = _MARKER.match(text, position)
    return match.group("label").lower() if match else None


def continuation_plan(text: str, open_label: str) -> tuple[list[int], str | None]:
    expected = _next_label(open_label.lower())
    for first in _MARKER.finditer(text):
        if first.group("label").lower() != expected:
            continue
        if first.start() > 0 and text[first.start() - 1] not in " \t":
            continue
        sequence = _sequence(text, first)
        if len(sequence) < 2:
            return [], None
        return [m.start() - 1 for m in sequence if m.start() > 0], sequence[-1].group("label").lower()
    return [], None


def inline_alternative_breaks(text: str, bold: Sequence[bool], next_text: str | None = None) -> list[int]:
    return inline_alternative_plan(text, bold, next_text)[0]
