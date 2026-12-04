from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Hashable
from dataclasses import dataclass

from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

TEXT_MARGIN_BAND = 0.12
IMAGE_MARGIN_BAND = 0.15
MIN_PAGES = 3


@dataclass(frozen=True)
class PageText:
    """Uma linha de texto, com a posição vertical como fração da altura da página (0 = topo, 1 = base)."""

    page: int
    text: str
    top: float
    bottom: float


@dataclass(frozen=True)
class PageImage:
    """Uma ocorrência de imagem; ``source`` identifica os bytes."""

    page: int
    source: Hashable
    top: float
    bottom: float


def _band(top: float, bottom: float, margin: float) -> str | None:
    if bottom <= margin:
        return "top"
    if top >= 1 - margin:
        return "bottom"
    return None


def normalize(text: str) -> str:
    return " ".join(re.sub(r"\d+", "#", text).split())


def is_page_number(text: str) -> bool:
    return text.strip().isdecimal()


def _is_marker(text: str) -> bool:
    return any(p.match(text) for p in EXERCISE_PATTERNS) or bool(ALTERNATIVE_PATTERN.match(text))


def _repeated(keys: list[Hashable | None], pages: list[int], enough) -> set[int]:
    pages_by_key: dict[Hashable, set[int]] = defaultdict(set)
    for key, page in zip(keys, pages):
        if key is not None:
            pages_by_key[key].add(page)
    return {i for i, key in enumerate(keys) if key is not None and enough(len(pages_by_key[key]))}


def repeated_texts(lines: list[PageText], page_count: int) -> set[int]:
    keys = []
    for line in lines:
        band = _band(line.top, line.bottom, TEXT_MARGIN_BAND)
        stripped = line.text.strip()
        if band is None or not stripped or _is_marker(line.text):
            keys.append(None)
        elif is_page_number(stripped):
            keys.append((band, normalize(stripped), int(stripped) - line.page))
        else:
            keys.append((band, normalize(line.text)))
    return _repeated(
        keys,
        [line.page for line in lines],
        lambda n: n >= MIN_PAGES and 2 * n >= page_count,
    )


def repeated_images(images: list[PageImage]) -> set[int]:
    keys = []
    for image in images:
        band = _band(image.top, image.bottom, IMAGE_MARGIN_BAND)
        keys.append(None if band is None else (band, image.source))
    return _repeated(keys, [image.page for image in images], lambda n: n >= MIN_PAGES)
