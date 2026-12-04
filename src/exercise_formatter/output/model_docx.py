from __future__ import annotations

import copy
import io
import re
import unicodedata
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from exercise_formatter.extraction.zip_limits import UnsafeZipError, check_zip
from exercise_formatter.patterns import ALTERNATIVE_PATTERN, EXERCISE_PATTERNS

try:
    import docx
    from docx.enum.section import WD_SECTION
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.section import Section
    from docx.shared import Twips
except ImportError as _error:  # pragma: no cover - exercitado sem o extra
    docx = None
    _IMPORT_ERROR: ImportError | None = _error
else:
    _IMPORT_ERROR = None

STATUS_EXPLICIT_MARKER = "explicit_marker"
STATUS_AUTO_DETECTED = "auto_detected"
STATUS_NEEDS_USER_MARK = "needs_user_mark"
STATUS_NEEDS_EXPLICIT_MARKER = "needs_explicit_marker"

MODE_MARKER = "marker"
MODE_AUTO = "auto"
MODE_APPEND = "append"
MODES_MANUAL = ("before", "after", "replace")

MESSAGE_NEEDS_EXPLICIT_MARKER = (
    "Não consegui identificar onde ficam as questões neste modelo. Abra o modelo no Word e "
    "escreva {{QUESTOES}} sozinho em um parágrafo, no lugar onde as questões devem entrar. "
    "Depois tente de novo."
)

MESSAGE_NEEDS_USER_MARK = (
    "Não consegui decidir onde as questões entram neste modelo (nenhuma faixa de exemplos "
    "ou mais de uma possível). Marque o lugar: escreva {{QUESTOES}} sozinho em um parágrafo "
    "do modelo, ou indique a posição de um bloco (veja a lista de blocos do modelo)."
)

FORMATS_ACCEPTED = (".docx", ".dotx")
_MARKER_NAMES = ("questoes", "exercicios")
_OLE_MAGIC = bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1])
_MACRO_TYPE = "macroEnabled"
_TEMPLATE_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml"
_DOCUMENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"

EXCERPT_LIMIT = 60


class ModelError(ValueError):
    """Falha de uso do modelo (arquivo, caminho de bloco, posição), com a mensagem pronta, em português, para
    o usuário."""


def require_docx() -> None:
    if docx is None:
        raise ImportError(
            "o modelo de prova requer a biblioteca python-docx, que não está instalada. "
            'Instale com: pip install "exercise-formatter[docx]" (ou pip install python-docx).',
            name="docx",
        ) from _IMPORT_ERROR


def _normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in folded if not unicodedata.combining(char))


def read_model_bytes(path: str | Path) -> bytes:
    model = Path(path)
    suffix = model.suffix.lower()
    if not model.exists():
        raise ModelError(f"modelo não encontrado: {model}")
    if not model.is_file():
        raise ModelError(f"o caminho do modelo não é um arquivo: {model}")
    if suffix == ".doc":
        raise ModelError(
            f"o formato .doc (Word 97-2003) não é aceito como modelo ({model.name}): abra-o no "
            "Word e use Salvar como… .docx"
        )
    if suffix == ".docm":
        raise ModelError(
            f"modelo com macros (.docm) não é aceito ({model.name}): salve uma cópia como .docx; "
            "as macros não são preservadas"
        )
    if suffix not in FORMATS_ACCEPTED:
        raise ModelError(
            f"formato de modelo não suportado ({model.suffix or 'sem extensão'}): use .docx ou .dotx"
        )
    try:
        data = model.read_bytes()
    except OSError as error:
        raise ModelError(f"não foi possível ler o modelo {model}: {error.strerror or error}") from error
    if data.startswith(_OLE_MAGIC):
        raise ModelError(
            f"o modelo {model.name} está protegido por senha ou é um .doc antigo com a extensão "
            "trocada: remova a senha (ou salve como .docx) e tente de novo"
        )
    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise ModelError(f"o modelo {model.name} está corrompido ou não é um documento Word válido")
    try:
        check_zip(io.BytesIO(data))
    except UnsafeZipError as error:
        raise ModelError(f"não foi possível usar o modelo {model.name}: {error}") from error
    return _as_document_package(data, model.name)


def _as_document_package(data: bytes, name: str) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as source:
            types = source.read("[Content_Types].xml").decode("utf-8")
            if _MACRO_TYPE in types:
                raise ModelError(
                    f"modelo com macros ({name}) não é aceito: salve uma cópia como .docx; "
                    "as macros não são preservadas"
                )
            if _TEMPLATE_TYPE not in types:
                return data
            patched = types.replace(_TEMPLATE_TYPE, _DOCUMENT_TYPE).encode("utf-8")
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
                for item in source.infolist():
                    content = patched if item.filename == "[Content_Types].xml" else source.read(item.filename)
                    target.writestr(item, content)
            return out.getvalue()
    except (zipfile.BadZipFile, KeyError) as error:
        raise ModelError(f"o modelo {name} está corrompido ou não é um documento Word válido") from error


def open_model(path: str | Path):
    require_docx()
    data = read_model_bytes(path)
    try:
        return docx.Document(io.BytesIO(data))
    except Exception as error:
        raise ModelError(
            f"não foi possível abrir o modelo {Path(path).name} como documento Word: "
            "o arquivo está corrompido ou fora do padrão"
        ) from error


def has_macros(path: str | Path) -> bool:
    try:
        with zipfile.ZipFile(path) as package:
            return any(name.lower().endswith("vbaproject.bin") for name in package.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def body_blocks(document) -> list:
    return [child for child in document.element.body if child.tag != qn("w:sectPr")]


def block_kind(element) -> str:
    return {qn("w:p"): "paragraph", qn("w:tbl"): "table", qn("w:sdt"): "content_control"}.get(
        element.tag, "other"
    )


def _nearest_paragraph(node):
    parent = node.getparent()
    while parent is not None and parent.tag != qn("w:p"):
        parent = parent.getparent()
    return parent


def paragraph_text(paragraph) -> str:
    return "".join(t.text or "" for t in paragraph.iter(qn("w:t")) if _nearest_paragraph(t) is paragraph)


def has_drawing(paragraph) -> bool:
    return any(True for _ in paragraph.iter(qn("w:drawing"), qn("w:pict"), qn("w:object")))


def has_section_break(paragraph) -> bool:
    ppr = paragraph.find(qn("w:pPr"))
    return ppr is not None and ppr.find(qn("w:sectPr")) is not None


def is_empty_paragraph(element) -> bool:
    return element.tag == qn("w:p") and not paragraph_text(element).strip() and not has_drawing(element)


def excerpt(text: str, limit: int = EXCERPT_LIMIT) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class StyleNames:
    """Os nomes dos estilos do documento, por id."""

    def __init__(self, document) -> None:
        self.names = {style.style_id: style.name or style.style_id for style in document.styles}
        default = document.styles.default(WD_STYLE_TYPE.PARAGRAPH)
        self.default = default.name if default is not None else "Normal"

    def of_paragraph(self, paragraph) -> str:
        ppr = paragraph.find(qn("w:pPr"))
        style = None if ppr is None else ppr.find(qn("w:pStyle"))
        if style is None:
            return self.default
        value = style.get(qn("w:val"))
        return self.names.get(value, value)

    def of_table(self, table) -> str:
        pr = table.find(qn("w:tblPr"))
        style = None if pr is None else pr.find(qn("w:tblStyle"))
        if style is None:
            return ""
        value = style.get(qn("w:val"))
        return self.names.get(value, value)


@dataclass(frozen=True)
class BlockInfo:
    """Um bloco do modelo, como a lista e o resultado o mostram."""

    path: str
    kind: str
    style: str
    text: str
    suggested: bool = False


def _cells(table) -> Iterable[tuple[int, int, object]]:
    for row_index, row in enumerate(table.findall(qn("w:tr"))):
        for col_index, cell in enumerate(row.findall(qn("w:tc"))):
            yield row_index, col_index, cell


def _table_excerpt(table) -> str:
    for _, _, cell in _cells(table):
        for paragraph in cell.findall(qn("w:p")):
            text = paragraph_text(paragraph)
            if text.strip():
                return text
    return ""


def list_blocks(document, suggested: Iterable[str] = ()) -> list[BlockInfo]:
    names = StyleNames(document)
    marked = set(suggested)
    result: list[BlockInfo] = []
    for index, element in enumerate(body_blocks(document)):
        path, kind = str(index), block_kind(element)
        if kind == "paragraph":
            result.append(BlockInfo(path, kind, names.of_paragraph(element), excerpt(paragraph_text(element)), path in marked))
        elif kind == "table":
            result.append(BlockInfo(path, kind, names.of_table(element), excerpt(_table_excerpt(element)), path in marked))
            for row, col, cell in _cells(element):
                for number, paragraph in enumerate(cell.findall(qn("w:p"))):
                    cell_path = f"{index}/{row}/{col}/{number}"
                    result.append(BlockInfo(
                        cell_path, "cell", names.of_paragraph(paragraph),
                        excerpt(paragraph_text(paragraph)), cell_path in marked,
                    ))
        else:
            result.append(BlockInfo(path, kind, "", "", path in marked))
    return result


PATH_HELP = (
    "use o índice do bloco no corpo (por exemplo 12) ou, para um parágrafo de célula de tabela, "
    "tabela/linha/coluna/parágrafo (por exemplo 3/0/1/0); veja a lista de blocos do modelo"
)


def parse_path(text: str) -> tuple[int, ...]:
    parts = str(text).strip().split("/")
    try:
        numbers = tuple(int(part) for part in parts)
    except ValueError:
        numbers = ()
    if len(numbers) not in (1, 4) or any(number < 0 for number in numbers):
        raise ModelError(f"caminho de bloco inválido ({text!r}): {PATH_HELP}")
    return numbers


def resolve_path(document, text: str):
    numbers = parse_path(text)
    blocks = body_blocks(document)
    if numbers[0] >= len(blocks):
        if blocks:
            raise ModelError(
                f"o bloco {numbers[0]} não existe no modelo: o corpo tem {len(blocks)} bloco(s) "
                f"(de 0 a {len(blocks) - 1})"
            )
        raise ModelError(f"o bloco {numbers[0]} não existe: o corpo do modelo está vazio")
    block = blocks[numbers[0]]
    if len(numbers) == 1:
        return block, document.element.body
    if block.tag != qn("w:tbl"):
        raise ModelError(
            f"o bloco {numbers[0]} não é uma tabela (é {block_kind(block)}); "
            f"o caminho {text!r} aponta para uma célula"
        )
    _, row, col, number = numbers
    rows = block.findall(qn("w:tr"))
    if row >= len(rows):
        raise ModelError(f"a tabela {numbers[0]} tem {len(rows)} linha(s); a linha {row} não existe")
    cells = rows[row].findall(qn("w:tc"))
    if col >= len(cells):
        raise ModelError(f"a linha {row} da tabela {numbers[0]} tem {len(cells)} célula(s); a coluna {col} não existe")
    paragraphs = cells[col].findall(qn("w:p"))
    if number >= len(paragraphs):
        raise ModelError(
            f"a célula {numbers[0]}/{row}/{col} tem {len(paragraphs)} parágrafo(s); o parágrafo {number} não existe"
        )
    return paragraphs[number], cells[col]


_W_TXBX = None if docx is None else qn("w:txbxContent")
_W_SDT = None if docx is None else qn("w:sdt")


def _has_ancestor(node, tags: Sequence[str]) -> bool:
    parent = node.getparent()
    while parent is not None:
        if parent.tag in tags:
            return True
        parent = parent.getparent()
    return False


def is_marker_text(text: str) -> bool:
    match = re.fullmatch(r"\{\{\s*([a-z]+)\s*\}\}", _normalize(text).strip())
    return bool(match) and match.group(1) in _MARKER_NAMES


def find_markers(document) -> list:
    return [
        p for p in document.element.body.iter(qn("w:p"))
        if not _has_ancestor(p, (_W_TXBX, _W_SDT)) and is_marker_text(paragraph_text(p))
    ]


def path_of(document, element) -> str | None:
    blocks = body_blocks(document)
    for index, block in enumerate(blocks):
        if block is element:
            return str(index)
        if block.tag == qn("w:tbl"):
            for row, col, cell in _cells(block):
                for number, paragraph in enumerate(cell.findall(qn("w:p"))):
                    if paragraph is element:
                        return f"{index}/{row}/{col}/{number}"
    return None


def question_like(text: str) -> bool:
    text = text.strip()
    return bool(text) and any(pattern.match(text) for pattern in EXERCISE_PATTERNS)


_KEYWORD_QUESTION = re.compile(r"^\s*(quest[aã]o|exerc[íi]cio)\s+\d", re.IGNORECASE)


def _questions_of(container) -> list:
    paragraphs = [(p, paragraph_text(p)) for p in container.findall(qn("w:p"))]
    has_alternatives = any(ALTERNATIVE_PATTERN.match(text.strip()) for _, text in paragraphs)
    return [
        p for p, text in paragraphs
        if question_like(text) and (has_alternatives or _KEYWORD_QUESTION.match(text))
    ]


def question_paragraphs_in_cells(document) -> list:
    return [
        p for block in body_blocks(document) if block.tag == qn("w:tbl")
        for cell in block.iter(qn("w:tc")) if not _has_ancestor(cell, (_W_TXBX, _W_SDT))
        for p in _questions_of(cell)
    ]


def question_paragraphs_hidden(document) -> list:
    return [
        p for container in document.element.body.iter(_W_TXBX, qn("w:sdtContent"))
        for p in _questions_of(container)
    ]


def is_empty_body(document) -> bool:
    return all(is_empty_paragraph(block) for block in body_blocks(document))


def has_no_editable_body(document) -> bool:
    blocks = body_blocks(document)
    if not blocks:
        return False
    return not any(
        block.tag == qn("w:tbl") or (block.tag == qn("w:p") and not has_drawing(block)) for block in blocks
    )


FIELD_NAMES = ("docente", "disciplina", "serie", "turma", "estudante", "cidade", "data")


def field_name(raw: str) -> str | None:
    name = _normalize(raw)
    return name if name in FIELD_NAMES else None


def normalize_field_values(values: Mapping[str, str], today: date | None = None) -> dict[str, str]:
    result: dict[str, str] = {}
    for raw, value in values.items():
        name = field_name(raw)
        if name is None:
            raise ModelError(
                f"campo desconhecido: {raw!r} (campos do modelo: {', '.join(FIELD_NAMES)})"
            )
        if name == "data" and value.strip().casefold() == "auto":
            value = (today or date.today()).strftime("%d/%m/%Y")
        result[name] = value
    return result


def _header_footer_parts(document):
    seen: set[int] = set()
    for number, section in enumerate(document.sections, start=1):
        for kind, variants in (
            ("cabeçalho", (("", section.header), (" (primeira página)", section.first_page_header),
                           (" (páginas pares)", section.even_page_header))),
            ("rodapé", (("", section.footer), (" (primeira página)", section.first_page_footer),
                        (" (páginas pares)", section.even_page_footer))),
        ):
            for suffix, story in variants:
                if story.is_linked_to_previous:
                    continue
                element = story._element
                if id(element) in seen:
                    continue
                seen.add(id(element))
                yield f"{kind} da seção {number}{suffix}", element


def story_parts(document):
    yield "corpo", document.element.body
    yield from _header_footer_parts(document)


def _segments(root) -> list[tuple[object, list]]:
    grouped: dict[int, tuple[object, list]] = {}
    for text in root.iter(qn("w:t")):
        paragraph = _nearest_paragraph(text)
        if paragraph is None:
            continue
        grouped.setdefault(id(paragraph), (paragraph, []))[1].append(text)
    return list(grouped.values())


def _in_fallback(node) -> bool:
    parent = node.getparent()
    while parent is not None:
        if parent.tag.endswith("}Fallback"):
            return True
        parent = parent.getparent()
    return False


def _token_matches(text: str) -> list[tuple[int, int, str]]:
    found = []
    for match in re.finditer(r"[{]([^\W\d_]+)[}]", text):
        name = field_name(match.group(1))
        if name:
            found.append((match.start(), match.end(), name))
    return found


def find_tokens(document) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for label, root in story_parts(document):
        for _paragraph, texts in _segments(root):
            if all(_in_fallback(t) for t in texts):
                continue
            for _start, _end, name in _token_matches("".join(t.text or "" for t in texts)):
                found.setdefault(label, []).append("{" + name + "}")
    return found


@dataclass
class FieldReport:
    """Quantas vezes cada campo do modelo de prova foi preenchido e quais ficaram sem valor."""
    filled: dict[str, int] = field(default_factory=dict)
    without_value: list[str] = field(default_factory=list)


def _segment_at(starts: list[int], texts: list, offset: int) -> int:
    return max(index for index, start in enumerate(starts) if start <= offset)


def _replace_in_paragraph(texts: list, values: dict[str, str], report: FieldReport) -> None:
    joined = "".join(t.text or "" for t in texts)
    matches = _token_matches(joined)
    if not matches:
        return
    starts, position = [], 0
    for t in texts:
        starts.append(position)
        position += len(t.text or "")
    for start, end, name in reversed(matches):
        value = values.get(name, "")
        first = _segment_at(starts, texts, start)
        last = _segment_at(starts, texts, end - 1)
        original_first, original_last = texts[first].text or "", texts[last].text or ""
        offset_first, offset_last = start - starts[first], end - starts[last]
        if first == last:
            texts[first].text = original_first[:offset_first] + value + original_first[offset_last:]
        else:
            texts[first].text = original_first[:offset_first] + value
            for middle in range(first + 1, last):
                texts[middle].text = ""
            texts[last].text = original_last[offset_last:]
        for index in range(first, last + 1):
            texts[index].set(qn("xml:space"), "preserve")
        if value:
            report.filled[name] = report.filled.get(name, 0) + 1
        elif name not in report.without_value:
            report.without_value.append(name)


def fill_fields(document, values: Mapping[str, str], today: date | None = None) -> FieldReport:
    resolved = normalize_field_values(values, today)
    report = FieldReport()
    for _label, root in story_parts(document):
        for _paragraph, texts in _segments(root):
            _replace_in_paragraph(texts, resolved, report)
    report.without_value.sort(key=FIELD_NAMES.index)
    return report


BUNDLED_FREE_FAMILIES = frozenset(
    name.casefold() for name in (
        "Caladea", "Carlito", "DejaVu Math TeX Gyre", "DejaVu Sans", "DejaVu Sans Condensed",
        "DejaVu Sans Mono", "DejaVu Serif", "DejaVu Serif Condensed", "Liberation Mono",
        "Liberation Sans", "Liberation Sans Narrow", "Liberation Serif", "Linux Biolinum G",
        "Linux Libertine G", "Noto Sans", "Noto Serif", "Rubik", "OpenSymbol",
    )
)

FONT_EQUIVALENTS = {
    "calibri": "Carlito",
    "cambria": "Caladea",
    "arial": "Liberation Sans",
    "arial narrow": "Liberation Sans Narrow",
    "times new roman": "Liberation Serif",
    "courier new": "Liberation Mono",
    "helvetica": "Liberation Sans",
    "times": "Liberation Serif",
    "courier": "Liberation Mono",
    "symbol": "OpenSymbol",
    "cambria math": "DejaVu Math TeX Gyre",
}

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _theme_fonts(document) -> dict[str, str]:
    from lxml import etree

    fonts: dict[str, str] = {}
    for relationship in document.part.rels.values():
        if not relationship.reltype.endswith("/theme"):
            continue
        try:
            root = etree.fromstring(relationship.target_part.blob)
        except (etree.XMLSyntaxError, ValueError):
            continue
        for kind in ("major", "minor"):
            latin = root.find(f".//{{{_A_NS}}}{kind}Font/{{{_A_NS}}}latin")
            if latin is not None and latin.get("typeface"):
                fonts[kind] = latin.get("typeface")
    return fonts


def _rfonts_names(root, theme: dict[str, str]) -> set[str]:
    names: set[str] = set()
    for element in root.iter(qn("w:rFonts")):
        for attribute in ("w:ascii", "w:hAnsi"):
            value = element.get(qn(attribute))
            if value:
                names.add(value)
        for attribute in ("w:asciiTheme", "w:hAnsiTheme"):
            reference = element.get(qn(attribute), "")
            for kind in ("major", "minor"):
                if reference.startswith(kind) and kind in theme:
                    names.add(theme[kind])
    return names


def model_fonts(document) -> list[str]:
    theme = _theme_fonts(document)
    names = _rfonts_names(document.styles.element, theme)
    for _label, root in story_parts(document):
        names |= _rfonts_names(root, theme)
    return sorted(names, key=str.casefold)


def font_equivalent(name: str) -> str | None:
    key = name.casefold()
    if key in BUNDLED_FREE_FAMILIES:
        return name
    return FONT_EQUIVALENTS.get(key)


def font_warnings(fonts: Iterable[str]) -> list[str]:
    return [
        f"a fonte {name!r} do modelo não tem equivalente livre no LibreOffice embutido: "
        "o PDF vai usar uma fonte substituta (o Word mantém o nome original)"
        for name in fonts
        if font_equivalent(name) is None
    ]


@dataclass(frozen=True)
class SectionFeatures:
    """As características de uma seção do modelo de prova: colunas, bordas e primeira página diferente."""
    number: int
    columns: int
    page_borders: bool
    different_first_page: bool


def section_features(document) -> list[SectionFeatures]:
    result = []
    for number, section in enumerate(document.sections, start=1):
        sect = section._sectPr
        cols = sect.find(qn("w:cols"))
        count = int(cols.get(qn("w:num"), "1")) if cols is not None else 1
        result.append(SectionFeatures(
            number, count, sect.find(qn("w:pgBorders")) is not None, sect.find(qn("w:titlePg")) is not None,
        ))
    return result


def has_even_odd_headers(document) -> bool:
    return document.settings.odd_and_even_pages_header_footer


@dataclass(frozen=True)
class ExampleExercise:
    """Uma questão de exemplo do modelo de prova: os blocos que abrem o enunciado e cada alternativa."""

    marker_block: int
    alternative_blocks: tuple[int, ...] = ()


@dataclass(frozen=True)
class ExampleScan:
    """As questões de exemplo que o pipeline achou nos parágrafos de nível superior do corpo."""

    exercises: tuple[ExampleExercise, ...] = ()


@dataclass(frozen=True)
class ManualMark:
    """A marcação do professor de onde inserir as questões no modelo de prova."""

    path: str
    mode: str = "before"
    through: str | None = None


@dataclass
class Insertion:
    """O ponto de inserção das questões no modelo de prova, já resolvido, e o que sai do modelo."""

    container: object
    reference: object | None
    position: str
    remove: list = field(default_factory=list)


@dataclass
class ModelPlan:
    """O resultado estruturado do fluxo, que a GUI também reutiliza."""

    status: str
    mode: str | None = None
    candidates: list[BlockInfo] = field(default_factory=list)
    removed: list[BlockInfo] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    message: str | None = None
    resolved_by_mark: bool = False
    insertion: Insertion | None = field(default=None, repr=False, compare=False)

    @property
    def ready(self) -> bool:
        return self.insertion is not None

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "mode": self.mode,
            "ready": self.ready,
            "resolved_by_mark": self.resolved_by_mark,
            "message": self.message,
            "candidates": [vars(block) for block in self.candidates],
            "removed": [vars(block) for block in self.removed],
            "warnings": list(self.warnings),
        }


_KIND_NAMES = {"table": "uma tabela", "content_control": "um controle de conteúdo", "other": "um elemento"}


def _heading_like(style: str) -> bool:
    name = _normalize(style)
    return name.startswith(("heading", "titulo")) or name == "title"


def _detect_range(blocks: list, names: StyleNames, scan: ExampleScan) -> tuple[tuple[int, int] | None, list[str]]:
    exercises = scan.exercises
    first = exercises[0].marker_block
    ends = [max((*e.alternative_blocks, e.marker_block)) for e in exercises]
    last = ends[-1]
    reasons: list[str] = []
    for index in range(first, last + 1):
        if block_kind(blocks[index]) != "paragraph":
            reasons.append(f"há {_KIND_NAMES.get(block_kind(blocks[index]), 'um elemento')} no meio das questões (bloco {index})")
        elif _heading_like(names.of_paragraph(blocks[index])):
            reasons.append(f"há um título no meio das questões (bloco {index}): grupos separados?")
    for number in range(len(exercises) - 1):
        for index in range(ends[number] + 1, exercises[number + 1].marker_block):
            if blocks[index].tag == qn("w:p") and not is_empty_paragraph(blocks[index]):
                reasons.append(
                    f"há texto entre as questões (bloco {index}): não dá para saber se é da questão ou "
                    "um grupo separado"
                )
    following = last + 1
    if following < len(blocks):
        block = blocks[following]
        end_style = names.of_paragraph(blocks[last])
        clear = (
            block.tag != qn("w:p") or is_empty_paragraph(block) or has_section_break(block)
            or names.of_paragraph(block) != end_style
        )
        if not clear:
            reasons.append(
                f"o bloco {following} depois da última questão tem o mesmo estilo dela: não dá para "
                "saber onde a questão termina"
            )
    return (None, reasons) if reasons else ((first, last), [])


def _suggested(document, blocks: list, scan: ExampleScan, cells: list) -> list[str]:
    paths = [str(e.marker_block) for e in scan.exercises]
    paths += [p for p in (path_of(document, c) for c in cells) if p]
    if paths:
        return paths
    empty = [str(i) for i, block in enumerate(blocks) if is_empty_paragraph(block)]
    return empty or ([str(len(blocks) - 1)] if blocks else [])


def _summaries(document, elements: Iterable, names: StyleNames) -> list[BlockInfo]:
    result = []
    for element in elements:
        kind = block_kind(element)
        path = path_of(document, element) or "?"
        text = paragraph_text(element) if kind == "paragraph" else _table_excerpt(element) if kind == "table" else ""
        style = names.of_paragraph(element) if kind == "paragraph" else names.of_table(element) if kind == "table" else ""
        result.append(BlockInfo(path, "cell" if "/" in path else kind, style, excerpt(text)))
    return result


def _manual_insertion(document, mark: ManualMark) -> Insertion:
    if mark.mode not in MODES_MANUAL:
        raise ModelError(f"modo de inserção desconhecido: {mark.mode!r} (use {', '.join(MODES_MANUAL)})")
    target, container = resolve_path(document, mark.path)
    body = document.element.body
    if mark.through is not None:
        if mark.mode != "replace":
            raise ModelError("a faixa até um bloco final só vale com o modo replace")
        end, end_container = resolve_path(document, mark.through)
        if container is not body or end_container is not body:
            raise ModelError("a faixa a substituir só vale em nível superior do corpo, não dentro de uma tabela")
        blocks = body_blocks(document)
        start_index, end_index = blocks.index(target), blocks.index(end)
        if end_index < start_index:
            raise ModelError(
                f"o bloco final ({mark.through}) vem antes do inicial ({mark.path}): inverta a faixa"
            )
        return Insertion(container, target, "before", blocks[start_index:end_index + 1])
    if mark.mode == "replace":
        return Insertion(container, target, "before", [target])
    return Insertion(container, target, mark.mode)


def make_plan(document, scan: ExampleScan | None = None, mark: ManualMark | None = None) -> ModelPlan:
    scan = scan or ExampleScan()
    blocks, names = body_blocks(document), StyleNames(document)
    warnings: list[str] = []

    markers = find_markers(document)
    if markers:
        first, extra = markers[0], markers[1:]
        if mark is not None:
            warnings.append("a marcação por posição foi ignorada: o marcador {{QUESTOES}} do modelo tem prioridade")
        if extra:
            warnings.append(f"{len(extra)} marcador(es) a mais no modelo foram removidos; vale o primeiro")
        insertion = Insertion(first.getparent(), first, "before", [first, *extra])
        return ModelPlan(STATUS_EXPLICIT_MARKER, MODE_MARKER, warnings=warnings, insertion=insertion)

    hidden = question_paragraphs_hidden(document)
    cells = question_paragraphs_in_cells(document)

    if has_no_editable_body(document) or (hidden and not scan.exercises and not cells):
        return ModelPlan(
            STATUS_NEEDS_EXPLICIT_MARKER, message=MESSAGE_NEEDS_EXPLICIT_MARKER,
            warnings=[
                "as questões do modelo estão em caixa de texto, forma ou controle de conteúdo, "
                "ou o corpo não é editável"
            ],
        )

    reasons: list[str] = []
    detected: tuple[int, int] | None = None
    if hidden:
        reasons.append("há questões em caixa de texto ou controle de conteúdo além das do corpo")
    if cells and scan.exercises:
        reasons.append("há questões dentro de tabela além das do corpo")
    elif cells:
        reasons.append("as questões do modelo estão dentro de uma tabela")
    if scan.exercises:
        detected, why = _detect_range(blocks, names, scan)
        reasons += why
    if not scan.exercises and not cells and not hidden:
        if is_empty_body(document) and mark is None:
            insertion = Insertion(document.element.body, None, "append")
            return ModelPlan(
                STATUS_AUTO_DETECTED, MODE_APPEND, insertion=insertion,
                warnings=[
                    "o modelo não tem questões nem marcador e o corpo está vazio: "
                    "as questões entram no fim do corpo"
                ],
            )
        reasons.append("o modelo não tem questões de exemplo nem marcador")

    suggested = _suggested(document, blocks, scan, cells)
    candidates = [info for info in list_blocks(document, suggested) if info.suggested]
    status = STATUS_AUTO_DETECTED if detected is not None and not reasons else STATUS_NEEDS_USER_MARK

    if mark is not None:
        insertion = _manual_insertion(document, mark)
        through = f" até {mark.through}" if mark.through else ""
        plan = ModelPlan(
            status, mark.mode, candidates=candidates, resolved_by_mark=True, insertion=insertion,
            warnings=[f"posição dada pelo professor: {mark.mode} no bloco {mark.path}{through}"],
        )
        plan.removed = _summaries(document, insertion.remove, names)
        if plan.removed:
            plan.warnings.append(f"{len(plan.removed)} bloco(s) do modelo serão substituídos pelas questões")
        return plan

    if status == STATUS_AUTO_DETECTED:
        first, last = detected
        removed = blocks[first:last + 1]
        insertion = Insertion(document.element.body, blocks[first], "before", removed)
        plan = ModelPlan(STATUS_AUTO_DETECTED, MODE_AUTO, insertion=insertion)
        plan.removed = _summaries(document, removed, names)
        plan.warnings.append(
            f"{len(removed)} bloco(s) de questões de exemplo do modelo (blocos {first} a {last}) "
            "serão substituídos pelas questões"
        )
        return plan

    return ModelPlan(
        STATUS_NEEDS_USER_MARK, candidates=candidates, message=MESSAGE_NEEDS_USER_MARK, warnings=reasons,
    )


STATEMENT_STYLE_NAMES = ("questao", "enunciado", "exercicio")
ALTERNATIVE_STYLE_NAMES = ("alternativa",)

_RPR_COPIED = ("rFonts", "sz", "szCs", "color", "lang")
_RPR_ORDER = (
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
    "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
    "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
    "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath",
)
_PPR_DROPPED = ("numPr", "sectPr", "pPrChange", "rPr")


def _singular(name: str) -> str:
    folded = _normalize(name).strip()
    return folded[:-1] if folded.endswith("s") else folded


def find_named_style(document, wanted: Sequence[str]) -> str | None:
    for style in document.styles:
        if style.type == WD_STYLE_TYPE.PARAGRAPH and style.name and _singular(style.name) in wanted:
            return style.name
    return None


@dataclass
class RoleStyle:
    """De onde sai o formato de um papel (enunciado ou alternativa) no modelo de prova."""

    source: str = "default"
    style_name: str | None = None
    ppr: object | None = None
    rpr: list = field(default_factory=list)

    def describe(self) -> str:
        if self.source == "named":
            return f"estilo do modelo {self.style_name!r}"
        if self.source == "examples":
            return "formato das questões de exemplo do modelo"
        return "estilo Normal do modelo com os padrões do gerador"


def _first_text_runs(paragraph) -> tuple[object | None, object | None]:
    runs = [r for r in paragraph.findall(qn("w:r")) if "".join(t.text or "" for t in r.findall(qn("w:t"))).strip()]
    marker = runs[0] if runs else None
    return marker, (runs[1] if len(runs) > 1 else marker)


def _is_bold(run) -> bool:
    if run is None:
        return False
    properties = run.find(qn("w:rPr"))
    bold = None if properties is None else properties.find(qn("w:b"))
    return bold is not None and bold.get(qn("w:val"), "true").casefold() not in ("0", "false", "off")


def derive_from_example(paragraph) -> tuple[RoleStyle, bool]:
    marker, text = _first_text_runs(paragraph)
    ppr = paragraph.find(qn("w:pPr"))
    copy_ppr = None
    if ppr is not None:
        copy_ppr = copy.deepcopy(ppr)
        for name in _PPR_DROPPED:
            for child in copy_ppr.findall(qn("w:" + name)):
                copy_ppr.remove(child)
    rpr = []
    properties = None if text is None else text.find(qn("w:rPr"))
    if properties is not None:
        rpr = [copy.deepcopy(child) for name in _RPR_COPIED for child in properties.findall(qn("w:" + name))]
    meaningful = (copy_ppr is not None and any(child.tag != qn("w:pStyle") for child in copy_ppr)) or rpr
    style_only = copy_ppr is not None and copy_ppr.find(qn("w:pStyle")) is not None
    if not meaningful and not style_only:
        return RoleStyle(), _is_bold(marker)
    return RoleStyle("examples", ppr=copy_ppr, rpr=rpr), _is_bold(marker)


HEADER_BLANK = 6
_PARENTHESES = re.compile(r"\(([^)]*)\)")
_SLOT = re.compile(r"(\b[^\W\d_]{1,3}:)([ \t]*)((?:\S*\d\S*[ \t]*)+)")
_WORD = re.compile(r"[^\W\d_]{3,}")


def is_header_text(text: str) -> bool:
    rest = text.strip()
    for pattern in EXERCISE_PATTERNS:
        found = pattern.match(rest)
        if found:
            rest = rest[found.end():]
            break
    else:
        return False
    return "?" not in text and len(_WORD.findall(_PARENTHESES.sub(" ", rest))) <= 2


@dataclass
class HeaderStyle:
    """O formato do cabeçalho de questão do modelo de prova: parágrafo e texto, para repetir nas questões."""

    ppr: object
    rpr: object | None
    example: str

    def text(self, number: int, skill: str = "") -> str:
        text = self.example
        found = re.search(r"\d+", text)
        if found:
            digits = found.group()
            shown = str(number).zfill(len(digits)) if digits.startswith("0") else str(number)
            head, tail = text[: found.start()] + shown, text[found.end():]
        else:
            head, tail = "", text
        tail = _PARENTHESES.sub(lambda m: "(" + " " * max(len(m.group(1)), HEADER_BLANK) + ")", tail)
        skill = skill.strip()
        slot = _SLOT.search(tail)
        if slot:
            tail = tail[: slot.start(3)] + skill + tail[slot.end(3):]
            if not skill:
                tail = tail.rstrip(" 	")
        elif skill:
            groups = list(_PARENTHESES.finditer(tail))
            if groups:
                last = groups[-1]
                width = max(len(last.group(1)), HEADER_BLANK)
                tail = tail[: last.start()] + "(" + skill.center(width) + ")" + tail[last.end():]
        return head + tail


@dataclass
class QuestionStyle:
    """O formato das questões do modelo de prova: enunciado, alternativa e o negrito dos rótulos."""
    statement: RoleStyle = field(default_factory=RoleStyle)
    alternative: RoleStyle = field(default_factory=RoleStyle)
    marker_bold: bool = True
    alternative_marker_bold: bool = True
    header: HeaderStyle | None = None
    notes: list = field(default_factory=list)

    def role(self, name: str) -> RoleStyle:
        return self.statement if name == "statement" else self.alternative

    def describe(self) -> dict[str, str]:
        found = {"statement": self.statement.describe(), "alternative": self.alternative.describe()}
        if self.header is not None:
            found["header"] = "cabeçalho da questão no formato do exemplo do modelo"
        return found

    def write_header(self, out, number: int, skill: str = "") -> None:
        header = self.header
        paragraph = out.add_paragraph()
        element = paragraph._p
        current = element.find(qn("w:pPr"))
        if current is not None:
            element.remove(current)
        if header.ppr is not None:
            element.insert(0, copy.deepcopy(header.ppr))
        run = paragraph.add_run(header.text(number, skill))
        if header.rpr is not None:
            existing = run._r.find(qn("w:rPr"))
            if existing is not None:
                run._r.remove(existing)
            run._r.insert(0, copy.deepcopy(header.rpr))

    def prepare(self, paragraph, role: str) -> None:
        style = self.role(role)
        if style.source == "named":
            paragraph.style = style.style_name
        elif style.source == "examples" and style.ppr is not None:
            element = paragraph._p
            current = element.find(qn("w:pPr"))
            if current is not None:
                element.remove(current)
            element.insert(0, copy.deepcopy(style.ppr))

    def finish(self, paragraph, role: str) -> None:
        style = self.role(role)
        if style.source != "examples" or not style.rpr:
            return
        for run in paragraph._p.findall(qn("w:r")):
            properties = run.get_or_add_rPr()
            for template in style.rpr:
                if properties.find(template.tag) is None:
                    properties.append(copy.deepcopy(template))
            ordered = sorted(
                properties, key=lambda child: _RPR_ORDER.index(child.tag.rsplit("}", 1)[1])
                if child.tag.rsplit("}", 1)[1] in _RPR_ORDER else len(_RPR_ORDER)
            )
            for child in list(properties):
                properties.remove(child)
            for child in ordered:
                properties.append(child)


def detect_header(blocks: list, scan: ExampleScan):
    if not scan.exercises:
        return None, []
    first = scan.exercises[0]
    marker = blocks[first.marker_block]
    if marker.tag != qn("w:p") or not is_header_text(paragraph_text(marker)):
        return None, []
    reason = None
    following = scan.exercises[1].marker_block if len(scan.exercises) > 1 else None
    body = blocks[first.marker_block + 1:following] if following is not None else []
    if following is None:
        reason = "há uma questão de exemplo só"
    elif not body:
        reason = "não há parágrafo entre o cabeçalho e a próxima questão"
    elif any(block.tag != qn("w:p") for block in body):
        reason = "há uma tabela ou outro bloco entre o cabeçalho e a próxima questão"
    elif ALTERNATIVE_PATTERN.match(paragraph_text(body[0]).strip()):
        reason = "o parágrafo seguinte ao cabeçalho já é uma alternativa"
    if reason:
        return None, [
            "a estrutura da questão de exemplo do modelo é ambígua (" + reason + "): o cabeçalho e o enunciado "
            "saem juntos, no formato do cabeçalho do exemplo"
        ]
    ppr = None
    properties = marker.find(qn("w:pPr"))
    if properties is not None:
        ppr = copy.deepcopy(properties)
        for name in _PPR_DROPPED:
            for child in ppr.findall(qn("w:" + name)):
                ppr.remove(child)
    runs = [r for r in marker.findall(qn("w:r")) if "".join(t.text or "" for t in r.findall(qn("w:t"))).strip()]
    rpr = None if not runs or runs[0].find(qn("w:rPr")) is None else copy.deepcopy(runs[0].find(qn("w:rPr")))
    statement, _ = derive_from_example(body[0])
    notes = []
    answer_lines = sum(1 for block in body[1:] if is_empty_paragraph(block))
    if answer_lines:
        notes.append(
            f"o exemplo do modelo traz {answer_lines} parágrafo(s) vazio(s) de linhas de resposta por questão; "
            "eles não são gerados"
        )
    return (HeaderStyle(ppr, rpr, paragraph_text(marker)), statement, notes), []


def build_question_style(document, scan: ExampleScan | None = None) -> QuestionStyle:
    scan = scan or ExampleScan()
    blocks = body_blocks(document)
    style = QuestionStyle()
    statement_name = find_named_style(document, STATEMENT_STYLE_NAMES)
    alternative_name = find_named_style(document, ALTERNATIVE_STYLE_NAMES)
    found, warnings = detect_header(blocks, scan)
    style.notes.extend(warnings)
    if found is not None:
        style.header, derived, notes = found
        style.notes.extend(notes)
        style.statement = RoleStyle("named", statement_name) if statement_name else derived
    elif statement_name:
        style.statement = RoleStyle("named", statement_name)
    elif scan.exercises:
        derived, marker_bold = derive_from_example(blocks[scan.exercises[0].marker_block])
        style.statement = derived
        if derived.source == "examples":
            style.marker_bold = marker_bold
    if alternative_name:
        style.alternative = RoleStyle("named", alternative_name)
    else:
        alternatives = [b for e in scan.exercises for b in e.alternative_blocks]
        if alternatives:
            style.alternative, label_bold = derive_from_example(blocks[alternatives[0]])
            if style.alternative.source == "examples":
                style.alternative_marker_bold = label_bold
    return style


COLUMN_SPACE_TWIPS = 708
_SECT_AFTER_COLS = (
    "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection", "w:bidi", "w:rtlGutter",
    "w:docGrid", "w:printerSettings", "w:sectPrChange",
)


def _section_properties_of(body, element):
    node = element
    while node is not None:
        if node.tag == qn("w:p") and has_section_break(node):
            return node.find(qn("w:pPr")).find(qn("w:sectPr")), node
        node = node.getnext()
    return body.find(qn("w:sectPr")), None


def _previous_boundary(element):
    node = element.getprevious()
    while node is not None:
        if node.tag == qn("w:p") and has_section_break(node):
            return node
        node = node.getprevious()
    return None


def _set_columns(sect, columns: int) -> None:
    current = sect.find(qn("w:cols"))
    if current is not None:
        sect.remove(current)
    element = parse_xml(f"<w:cols {nsdecls('w')} w:num=\"{columns}\"/>")
    if columns > 1:
        element.set(qn("w:space"), str(COLUMN_SPACE_TWIPS))
    sect.insert_element_before(element, *_SECT_AFTER_COLS)


def _drop(sect, tag: str) -> None:
    for child in sect.findall(qn(tag)):
        sect.remove(child)


def _drop_page_restart(sect) -> None:
    numbering = sect.find(qn("w:pgNumType"))
    if numbering is not None and qn("w:start") in numbering.attrib:
        del numbering.attrib[qn("w:start")]


def _attach_section(paragraph, sect) -> None:
    paragraph.get_or_add_pPr().append(sect)


def trim_trailing_empty_paragraphs(body) -> int:
    final = body.find(qn("w:sectPr"))
    node = final.getprevious() if final is not None else body[-1] if len(body) else None
    removed = 0
    while node is not None and node.tag == qn("w:p") and is_empty_paragraph(node) and not has_section_break(node):
        previous = node.getprevious()
        if previous is None:
            break
        if previous.tag == qn("w:tbl"):
            break
        node.getparent().remove(node)
        removed += 1
        node = previous
    return removed


def _empty_paragraph():
    return parse_xml(f"<w:p {nsdecls('w')}/>")


def apply_range_columns(body, first, last, columns: int) -> None:
    sect, _holder = _section_properties_of(body, last)
    boundary = _previous_boundary(first)
    before = first.getprevious()
    has_before = before is not None and before is not boundary

    range_sect = copy.deepcopy(sect)
    _set_columns(range_sect, columns)
    if has_before:
        _drop(range_sect, "w:titlePg")
        _drop_page_restart(range_sect)
        range_sect.start_type = WD_SECTION.CONTINUOUS
        before_sect = copy.deepcopy(sect)
        if before.tag == qn("w:p") and not has_section_break(before):
            _attach_section(before, before_sect)
        else:
            separator = _empty_paragraph()
            first.addprevious(separator)
            _attach_section(separator, before_sect)
    _drop(sect, "w:titlePg")
    _drop_page_restart(sect)
    sect.start_type = WD_SECTION.CONTINUOUS
    if last.tag == qn("w:p") and not has_section_break(last):
        _attach_section(last, range_sect)
    else:
        closer = _empty_paragraph()
        last.addnext(closer)
        _attach_section(closer, range_sect)
        last = closer
    following = last.getnext()
    if following is None or following is body.find(qn("w:sectPr")):
        last.addnext(_empty_paragraph())


@dataclass
class ModelResult:
    """O que aconteceu na saída com modelo: estado, modo, blocos removidos, avisos, de onde saiu o estilo das
    questões e os campos."""

    status: str
    mode: str | None
    removed: list[BlockInfo]
    warnings: list[str]
    question_style: dict[str, str]
    fields_filled: dict[str, int]
    fields_without_value: list[str]

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "mode": self.mode,
            "removed": [vars(block) for block in self.removed],
            "warnings": list(self.warnings),
            "question_style": dict(self.question_style),
            "fields_filled": dict(self.fields_filled),
            "fields_without_value": list(self.fields_without_value),
        }


class PreparedModel:
    """O modelo aberto, com os campos preenchidos e o plano de inserção."""

    def __init__(
        self, document, plan: ModelPlan, style: QuestionStyle, report: FieldReport,
        columns: int | None = None, warnings: Sequence[str] = (),
    ) -> None:
        self.document, self.plan, self.style, self.report = document, plan, style, report
        self.columns = columns
        self.warnings = list(warnings)
        self._old: list = []

    def begin(self) -> None:
        self._old = list(self.document.element.body)

    def _anchor(self):
        body = self.document.element.body
        insertion = self.plan.insertion
        node = insertion.reference if insertion is not None else None
        if node is None:
            blocks = body_blocks(self.document)
            return blocks[-1] if blocks else None
        while node.getparent() is not body:
            node = node.getparent()
        return node

    def max_width(self) -> int | None:
        body = self.document.element.body
        anchor = self._anchor()
        sect = body.find(qn("w:sectPr")) if anchor is None else _section_properties_of(body, anchor)[0]
        section = Section(sect, self.document.part)
        if section.page_width is None or section.left_margin is None or section.right_margin is None:
            return None
        cols = sect.find(qn("w:cols"))
        count = self.columns or (int(cols.get(qn("w:num"), "1")) if cols is not None else 1)
        space = COLUMN_SPACE_TWIPS if self.columns else (int(cols.get(qn("w:space"), "720")) if cols is not None else 0)
        usable = int(section.page_width) - int(section.left_margin) - int(section.right_margin)
        if count > 1:
            usable = (usable - int(Twips(space)) * (count - 1)) // count
        container = self.plan.insertion.container if self.plan.insertion else None
        if container is not None and container.tag == qn("w:tc"):
            properties = container.find(qn("w:tcPr"))
            cell_width = None if properties is None else properties.find(qn("w:tcW"))
            if cell_width is not None and cell_width.get(qn("w:type"), "dxa") == "dxa":
                usable = min(usable, int(Twips(int(cell_width.get(qn("w:w"))))) - 2 * int(Twips(108)))
        return max(usable, 1)

    def finish(self) -> None:
        document, plan = self.document, self.plan
        body = document.element.body
        insertion = plan.insertion
        known = {id(child) for child in self._old}
        new = [child for child in body if id(child) not in known]
        if insertion.position != "append":
            reference = insertion.reference
            if insertion.position == "before":
                for element in new:
                    reference.addprevious(element)
            else:
                node = reference
                for element in new:
                    node.addnext(element)
                    node = element
        for element in insertion.remove:
            if element.tag == qn("w:p") and has_section_break(element):
                for child in [c for c in element if c.tag != qn("w:pPr")]:
                    element.remove(child)
                self.warnings.append("uma quebra de seção do modelo ficou entre os blocos substituídos e foi mantida")
            else:
                element.getparent().remove(element)
        container = insertion.container
        if container.tag == qn("w:tc") and container.find(qn("w:p")) is None:
            container.append(_empty_paragraph())
        trimmed = trim_trailing_empty_paragraphs(body)
        if trimmed:
            self.warnings.append(
                f"{trimmed} parágrafo(s) vazio(s) no fim do modelo foram retirados, para o fim das questões não "
                "deixar uma página em branco"
            )
        if self.columns is not None and new:
            if container is body:
                apply_range_columns(body, new[0], new[-1], self.columns)
            else:
                self.warnings.append(
                    "as colunas pedidas só valem em nível superior do corpo: dentro de uma tabela a "
                    "célula manda, e o pedido foi ignorado"
                )

    def result(self) -> ModelResult:
        return ModelResult(
            self.plan.status, self.plan.mode, list(self.plan.removed),
            [*self.plan.warnings, *self.warnings], self.style.describe(),
            dict(self.report.filled), list(self.report.without_value),
        )
