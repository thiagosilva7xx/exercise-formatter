from __future__ import annotations

from dataclasses import dataclass

from exercise_formatter.domain.models import VerticalAlign

SCRIPT_SIZE_RATIO = 0.8
SCRIPT_MIN_SHIFT = 0.1
SCRIPT_MAX_GAP = 1.0
NOT_A_BASE_END = frozenset(".=+−-–×·÷*/<>≤≥≠≈,;:([{")


@dataclass(frozen=True)
class ScriptSpan:
    """A geometria de um trecho: o tamanho da fonte, a linha de base (y da origem, que cresce para baixo) e o
    intervalo em x."""

    text: str
    size: float
    baseline: float
    x0: float
    x1: float


def _can_be_base(span: ScriptSpan) -> bool:
    text = span.text
    return bool(text.strip()) and not text[-1].isspace() and text[-1] not in NOT_A_BASE_END


def _base_of(
    spans: list[ScriptSpan], index: int, size_ratio: float, max_gap: float, marker_end: int, starts: list[int]
) -> ScriptSpan | None:

    reach = spans[index].x0
    spaced = False
    for position in range(index - 1, -1, -1):
        other = spans[position]
        if not other.text.strip():
            if other.size * size_ratio >= spans[index].size:
                return None
            spaced = True
            reach = other.x0
            continue
        if starts[position] + len(other.text) <= marker_end or reach - other.x1 > max_gap * other.size:
            return None
        if other.size * size_ratio >= spans[index].size:
            return other if _can_be_base(other) and not spaced else None
        spaced = False
        reach = other.x0
    return None


def positions(
    spans: list[ScriptSpan],
    marker_end: int = 0,
    size_ratio: float = SCRIPT_SIZE_RATIO,
    min_shift: float = SCRIPT_MIN_SHIFT,
    max_gap: float = SCRIPT_MAX_GAP,
) -> list[VerticalAlign]:

    result = [VerticalAlign.BASELINE] * len(spans)
    starts = [sum(len(s.text) for s in spans[:i]) for i in range(len(spans))]
    for index, span in enumerate(spans):
        if not span.text.strip() or span.size <= 0:
            continue
        base = _base_of(spans, index, size_ratio, max_gap, marker_end, starts)
        if base is None:
            continue
        shift = base.baseline - span.baseline
        if shift >= min_shift * base.size:
            result[index] = VerticalAlign.SUPERSCRIPT
        elif -shift >= min_shift * base.size:
            result[index] = VerticalAlign.SUBSCRIPT
    return result
