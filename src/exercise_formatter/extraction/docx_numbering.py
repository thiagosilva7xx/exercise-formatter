from __future__ import annotations

from dataclasses import dataclass, field

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def qn(name: str) -> str:
    return _W_NS + name.split(":", 1)[1]

_MAX_STYLE_DEPTH = 20
_MAX_LEVELS = 9


@dataclass
class _Level:
    """Um nível de uma lista numerada do Word: formato do número, texto do rótulo e valor inicial."""
    fmt: str = "decimal"
    text: str = "%1."
    start: int = 1


@dataclass
class _Abstract:
    """Uma definição de lista numerada do Word, com seus níveis e a contagem corrente de cada um."""
    levels: dict[int, _Level] = field(default_factory=dict)
    counters: dict[int, int] = field(default_factory=dict)


def _val(element, name: str = "w:val"):
    return None if element is None else element.get(qn(name))


def _int(value, default: int | None = None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _letters(value: int, upper: bool) -> str:
    out = ""
    while value > 0:
        value, rest = divmod(value - 1, 26)
        out = chr(ord("a") + rest) + out
    return out.upper() if upper else out


def _roman(value: int, upper: bool) -> str:
    if not 0 < value < 4000:
        return str(value)
    out = ""
    for number, symbol in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while value >= number:
            out += symbol
            value -= number
    return out.upper() if upper else out


def format_number(value: int, fmt: str) -> str | None:
    if fmt == "decimal":
        return str(value)
    if fmt == "decimalZero":
        return f"{value:02d}"
    if fmt in ("lowerLetter", "upperLetter"):
        return _letters(value, fmt == "upperLetter")
    if fmt in ("lowerRoman", "upperRoman"):
        return _roman(value, fmt == "upperRoman")
    return None


class AutoNumbering:
    """Os rótulos da numeração automática de um documento, parágrafo a parágrafo, **na ordem do documento**."""

    def __init__(self, document) -> None:
        self._abstracts: dict[str, _Abstract] = {}
        self._nums: dict[str, tuple[str, dict[int, int]]] = {}
        self._used: set[str] = set()
        self._styles: dict[str, object] = {}
        self._linked: dict[str, tuple[str, int]] = {}
        self._load(document)

    @property
    def empty(self) -> bool:
        return not self._nums

    def _load(self, document) -> None:
        part = None
        for relationship in document.part.rels.values():
            if not relationship.is_external and relationship.reltype.endswith("/numbering"):
                part = relationship.target_part
        if part is None:
            return
        root = part.element
        for abstract in root.findall(qn("w:abstractNum")):
            levels = {}
            for level in abstract.findall(qn("w:lvl")):
                index = _int(level.get(qn("w:ilvl")))
                if index is None:
                    continue
                levels[index] = _Level(
                    fmt=_val(level.find(qn("w:numFmt"))) or "decimal",
                    text=_val(level.find(qn("w:lvlText"))) or "",
                    start=_int(_val(level.find(qn("w:start"))), 1),
                )
            self._abstracts[abstract.get(qn("w:abstractNumId"))] = _Abstract(levels)
        for num in root.findall(qn("w:num")):
            overrides = {}
            for override in num.findall(qn("w:lvlOverride")):
                index = _int(override.get(qn("w:ilvl")))
                start = _int(_val(override.find(qn("w:startOverride"))))
                if index is not None and start is not None:
                    overrides[index] = start
            abstract_id = _val(num.find(qn("w:abstractNumId")))
            if abstract_id in self._abstracts:
                self._nums[num.get(qn("w:numId"))] = (abstract_id, overrides)
        for style in document.styles.element.findall(qn("w:style")) if document.styles is not None else ():
            self._styles[style.get(qn("w:styleId"))] = style
        self._linked = self._level_links(root)

    def _level_links(self, root) -> dict[str, tuple[str, int]]:
        first_num: dict[str, str] = {}
        for num_id, (abstract_id, _overrides) in self._nums.items():
            first_num.setdefault(abstract_id, num_id)
        links: dict[str, tuple[str, int]] = {}
        for abstract in root.findall(qn("w:abstractNum")):
            num_id = first_num.get(abstract.get(qn("w:abstractNumId")))
            if num_id is None:
                continue
            for level in abstract.findall(qn("w:lvl")):
                style_id = _val(level.find(qn("w:pStyle")))
                index = _int(level.get(qn("w:ilvl")))
                if style_id and index is not None:
                    links.setdefault(style_id, (num_id, index))
        return links

    def _style_numbering(self, style_id: str | None) -> tuple[str | None, int | None]:
        numeral, level = None, None
        for _ in range(_MAX_STYLE_DEPTH):
            style = self._styles.get(style_id)
            if style is None:
                break
            num_pr = style.find(f"{qn('w:pPr')}/{qn('w:numPr')}")
            if num_pr is not None:
                numeral = numeral if numeral is not None else _val(num_pr.find(qn("w:numId")))
                level = level if level is not None else _int(_val(num_pr.find(qn("w:ilvl"))))
            if numeral is None and style_id in self._linked:
                numeral, linked_level = self._linked[style_id]
                level = level if level is not None else linked_level
            if numeral is not None:
                break
            style_id = _val(style.find(qn("w:basedOn")))
        return numeral, level

    def label(self, paragraph_element) -> str | None:
        if self.empty:
            return None
        properties = paragraph_element.find(qn("w:pPr"))
        num_pr = None if properties is None else properties.find(qn("w:numPr"))
        numeral = None if num_pr is None else _val(num_pr.find(qn("w:numId")))
        level = None if num_pr is None else _int(_val(num_pr.find(qn("w:ilvl"))))
        if numeral is None or level is None:
            style_numeral, style_level = self._style_numbering(None if properties is None else _val(properties.find(qn("w:pStyle"))))
            numeral = numeral if numeral is not None else style_numeral
            level = level if level is not None else style_level
        if numeral is None or numeral == "0" or numeral not in self._nums:
            return None
        level = min(max(level or 0, 0), _MAX_LEVELS - 1)
        abstract_id, overrides = self._nums[numeral]
        abstract = self._abstracts[abstract_id]
        if abstract.levels.get(level) is None:
            return None

        first_use = numeral not in self._used
        self._used.add(numeral)
        if first_use:
            for index, start in overrides.items():
                abstract.counters[index] = start - 1
        current = abstract.levels[level]
        abstract.counters[level] = abstract.counters.get(level, current.start - 1) + 1
        for deeper in [index for index in abstract.counters if index > level]:
            del abstract.counters[deeper]

        text = current.text
        if format_number(1, current.fmt) is None:
            return None
        for index in range(level + 1):
            shallow = abstract.levels.get(index)
            value = abstract.counters.get(index, shallow.start if shallow else 1)
            written = format_number(value, shallow.fmt if shallow else "decimal")
            text = text.replace(f"%{index + 1}", written if written is not None else str(value))
        return text.strip() or None
