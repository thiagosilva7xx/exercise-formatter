from __future__ import annotations

import re

from dataclasses import dataclass, field
from enum import Enum


class ExerciseType(str, Enum):
    """Classificação estrutural do exercício identificado."""

    MULTIPLE_CHOICE = "multiple_choice"
    OPEN = "open"
    UNKNOWN = "unknown"


class Confidence(str, Enum):
    """Nível de confiança do parser sobre a estrutura identificada."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class VerticalAlign(str, Enum):
    """Posição vertical de um trecho de texto: na linha, sobrescrito ou subscrito (o ``w:vertAlign`` do
    Word)."""

    BASELINE = "baseline"
    SUPERSCRIPT = "superscript"
    SUBSCRIPT = "subscript"


@dataclass(frozen=True)
class SourcePosition:
    """Posição de um trecho no texto de origem, para auditoria/rastreabilidade."""

    start_offset: int
    end_offset: int
    start_line: int
    end_line: int


def make_position(full_text: str, start_offset: int, end_offset: int) -> SourcePosition:
    start_line = full_text.count("\n", 0, start_offset) + 1
    end_line = full_text.count("\n", 0, end_offset) + 1
    return SourcePosition(start_offset, end_offset, start_line, end_line)


@dataclass
class RawDocument:
    """Saída da etapa de extração: texto puro do documento de origem."""

    source_path: str
    text: str


@dataclass
class Block:
    """Base de um trecho de conteúdo dentro de um enunciado, alternativa ou preâmbulo."""


@dataclass
class TextBlock(Block):
    """Trecho de texto puro, com marcação opcional de formatação."""

    text: str
    is_bold: bool = False
    is_italic: bool = False
    is_strikethrough: bool = False
    vertical_align: VerticalAlign = VerticalAlign.BASELINE
    region: str | None = None


@dataclass
class EquationBlock(Block):
    """Equação (Office MathML), preservada como XML e não como texto."""

    xml: str
    is_display: bool = False


class RegionKind(str, Enum):
    """Se a região recortada de um PDF é uma fórmula ou uma figura vetorial."""
    FORMULA = "formula"
    FIGURE = "figure"


class FrameKind(str, Enum):
    """A moldura (uma caixa de resposta) em volta de uma fórmula recortada."""

    INCLUDED = "included"
    NOT_SIMPLE = "not_simple"


class RegionMode(str, Enum):
    """Como a região recortada entra na exibição: no lugar do texto (display) ou à parte, com o texto mantido
    (inline)."""
    DISPLAY = "display"
    INLINE = "inline"


@dataclass(frozen=True)
class Region:
    """Uma região recortada da página de um PDF: uma fórmula ou uma figura vetorial, como **imagem** da
    página original."""

    kind: RegionKind
    mode: RegionMode
    page: int
    bbox: tuple[float, float, float, float]
    text: str
    alt_text: str
    image: str | None = None
    latex: str | None = None
    possible_table: bool = False
    exercise_kind: ExerciseKind | None = None
    unresolved: tuple[str, ...] = ()
    frame: FrameKind | None = None
    fraction: tuple[str, str] | None = None
    inside: str | None = None
    beside_text: bool = False
    restored: tuple[str, ...] = ()


SUPERSCRIPT_CHARS = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "−": "⁻", "-": "⁻", "n": "ⁿ", "i": "ⁱ",
}
SUBSCRIPT_CHARS = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "−": "₋", "-": "₋", "n": "ₙ", "i": "ᵢ", "j": "ⱼ",
}


def _split_script(text: str, table: dict[str, str]) -> tuple[str, str]:
    plain = {script: char for char, script in reversed(table.items())}
    cut = len(text)
    while cut > 0 and text[cut - 1] in plain:
        cut -= 1
    if cut == 0 or cut == len(text):
        return text, ""
    return text[:cut], "".join(plain[char] for char in text[cut:])


def split_scripts(text: str) -> list[tuple[str, str]]:
    sup = {script: char for char, script in reversed(SUPERSCRIPT_CHARS.items())}
    sub = {script: char for char, script in reversed(SUBSCRIPT_CHARS.items())}
    tokens: list[tuple[str, str]] = []
    plain = ""
    index = 0
    while index < len(text):
        char = text[index]
        if char in "^_" and text[index + 1:index + 2] == "{" and "}" in text[index + 2:]:
            end = text.index("}", index + 2)
            tokens.extend([("", plain)] if plain else [])
            tokens.append(("sup" if char == "^" else "sub", text[index + 2:end]))
            plain, index = "", end + 1
            continue
        table = sup if char in sup else sub if char in sub else None
        if table is not None:
            end = index
            while end < len(text) and text[end] in table:
                end += 1
            tokens.extend([("", plain)] if plain else [])
            tokens.append(("sup" if table is sup else "sub", "".join(table[c] for c in text[index:end])))
            plain, index = "", end
            continue
        plain += char
        index += 1
    if plain:
        tokens.append(("", plain))
    return tokens


def fraction_text(numerator: str, denominator: str) -> str:
    def piece(text: str) -> str:
        text = re.sub(r"([\^_])\{([^}]*)\}", r"\1\2", text)
        return f"({text})" if needs_parentheses(text) else text

    return f"{piece(numerator)}/{piece(denominator)}"


def needs_parentheses(text: str) -> bool:
    plain = re.sub(r"([\^_])\{([^}]*)\}", r"\1\2", text)
    return any(sign in plain[1:] for sign in "+−- ")


def split_superscript(text: str) -> tuple[str, str]:
    return _split_script(text, SUPERSCRIPT_CHARS)


def split_subscript(text: str) -> tuple[str, str]:
    return _split_script(text, SUBSCRIPT_CHARS)


@dataclass
class DocumentImage:
    """Uma imagem **física** do documento, guardada uma única vez."""

    part_name: str
    content_type: str
    data: bytes


SECTION_TITLE_STYLE = "Provarq Section Title"
LEGACY_SECTION_TITLE_STYLE = "Exercise Formatter Section Title"
SECTION_TITLE_STYLES = (SECTION_TITLE_STYLE, LEGACY_SECTION_TITLE_STYLE)


class DiscardedKind(str, Enum):
    """Os tipos de elemento repetido de página que a extração retira do texto."""
    HEADER_FOOTER = "header_footer"
    PAGE_NUMBER = "page_number"
    DECORATIVE_IMAGE = "decorative_image"
    PAGE_BACKGROUND = "page_background"
    CARD_FRAME = "card_frame"
    DUPLICATE_TEXT = "duplicate_text"
    DOCX_PART = "docx_part"


@dataclass(frozen=True)
class DiscardedElement:
    """Um elemento repetido de página (cabeçalho, rodapé, número de página, imagem decorativa) retirado do
    texto do documento antes do parsing."""

    kind: DiscardedKind
    pages: tuple[int, ...]
    normalized: str | None = None
    example: str | None = None
    image: str | None = None


@dataclass
class ImageBlock(Block):
    """Uma imagem do documento de origem, na posição em que estava."""

    image: str | None = None
    content_type: str | None = None
    width_emu: int | None = None
    height_emu: int | None = None
    region: str | None = None


@dataclass
class Preamble:
    """Texto que antecede o primeiro exercício identificado."""

    blocks: list[Block]
    position: SourcePosition
    issues: list[str] = field(default_factory=list)


@dataclass
class Statement:
    """Enunciado de um exercício."""

    blocks: list[Block]
    position: SourcePosition


@dataclass
class Alternative:
    """Uma alternativa de um exercício de múltipla escolha."""

    label: str
    blocks: list[Block]
    position: SourcePosition


class ExerciseKind(str, Enum):
    """De que parte do documento é o exercício: enunciado, solução de um enunciado ou ainda indefinido."""

    STATEMENT = "statement"
    SOLUTION = "solution"
    UNDEFINED = "undefined"


@dataclass
class Exercise:
    """Um exercício identificado e estruturado a partir do documento de origem."""

    identifier: str
    statement: Statement
    alternatives: list[Alternative]
    exercise_type: ExerciseType
    position: SourcePosition
    raw_text: str
    confidence: Confidence = Confidence.HIGH
    issues: list[str] = field(default_factory=list)
    kind: ExerciseKind = ExerciseKind.STATEMENT


@dataclass
class Section:
    """Um título de seção do documento (Exercícios, Soluções, Gabarito...) e o texto de abertura que vem
    depois dele."""

    title: str
    page: int | None
    kind: ExerciseKind | None
    blocks: list[Block]
    position: SourcePosition
    issues: list[str] = field(default_factory=list)


@dataclass
class ExerciseDocument:
    """Representação intermediária completa de um documento processado."""

    source_path: str
    source_format: str
    exercises: list[Exercise]
    preamble: Preamble | None = None
    images: dict[str, DocumentImage] = field(default_factory=dict)
    discarded: list[DiscardedElement] = field(default_factory=list)
    regions: dict[str, Region] = field(default_factory=dict)
    sections: list[Section] = field(default_factory=list)
