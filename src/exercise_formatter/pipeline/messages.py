from __future__ import annotations

from pathlib import Path

from exercise_formatter.domain.models import DiscardedElement, DiscardedKind
from exercise_formatter.extraction.docx import DocxReadError
from exercise_formatter.extraction.pdf import EncryptedPdfError, PdfReadError, ScannedPdfError
from exercise_formatter.pipeline.pipeline import UnsupportedFormatError

WORD_NUMBERING_HINT = (
    "Dica: Se você utilizou a numeração automática do Word, a ferramenta "
    "não consegue identificá-la. Experimente digitar os números "
    'manualmente (ex: "1)").'
)

EXPECTED_ERRORS = (
    UnsupportedFormatError,
    ImportError,
    DocxReadError,
    PdfReadError,
    ScannedPdfError,
    EncryptedPdfError,
    UnicodeDecodeError,
    OSError,
)


_DISCARDED_LABELS = {
    DiscardedKind.HEADER_FOOTER: "cabeçalho/rodapé",
    DiscardedKind.PAGE_NUMBER: "número de página",
    DiscardedKind.DECORATIVE_IMAGE: "imagem decorativa",
    DiscardedKind.PAGE_BACKGROUND: "imagem de fundo de página",
    DiscardedKind.CARD_FRAME: "moldura de cartão",
    DiscardedKind.DUPLICATE_TEXT: "texto duplicado",
    DiscardedKind.DOCX_PART: "parte do DOCX não lida",
}

_DECOR_LABELS = {
    DiscardedKind.PAGE_BACKGROUND: ("imagem de fundo de página ignorada", "imagens de fundo de página ignoradas"),
    DiscardedKind.CARD_FRAME: ("moldura de cartão ignorada", "molduras de cartão ignoradas"),
}


def _page_ranges(pages) -> str:
    numbers = sorted(set(pages))
    parts: list[str] = []
    start = previous = numbers[0]
    for number in numbers[1:] + [None]:
        if number is not None and number == previous + 1:
            previous = number
            continue
        parts.append(str(start) if start == previous else f"{start}-{previous}")
        if number is not None:
            start = previous = number
    return "p." + ", ".join(parts)


def _decor_message(discarded: list[DiscardedElement]) -> list[str]:
    parts = []
    copies = [element for element in discarded if element.kind == DiscardedKind.DUPLICATE_TEXT]
    if copies:
        pages = [page for element in copies for page in element.pages]
        sample = next((e.example.strip() for e in copies if e.example and e.example.strip()), None)
        example = f'; ex.: "{sample}"' if sample else ""
        parts.append(f"texto duplicado removido: {len(pages)} ({_page_ranges(pages)}{example})")
    for kind, (singular, plural) in _DECOR_LABELS.items():
        pages = [page for element in discarded if element.kind == kind for page in element.pages]
        if pages:
            parts.append(f"{len(pages)} {singular if len(pages) == 1 else plural}: {_page_ranges(pages)}")
    return parts


def discarded_message(discarded: list[DiscardedElement]) -> str | None:
    if not discarded:
        return None
    decor = _decor_message(discarded)
    discarded = [e for e in discarded if e.kind not in _DECOR_LABELS and e.kind != DiscardedKind.DUPLICATE_TEXT]
    if not discarded:
        return "; ".join(decor) + ', registrado(s) no JSON em "discarded_page_elements"'
    parts_of_docx = [e for e in discarded if e.kind == DiscardedKind.DOCX_PART]
    if parts_of_docx:
        names = ", ".join(e.normalized for e in parts_of_docx)
        return (
            f"{len(parts_of_docx)} parte(s) do DOCX com texto não foi(ram) lida(s) ({names}): cabeçalho, rodapé "
            'e notas não entram nos exercícios; registrado(s) no JSON em "discarded_page_elements"'
        )
    counts = {kind: 0 for kind in _DISCARDED_LABELS if kind not in _DECOR_LABELS and kind != DiscardedKind.DUPLICATE_TEXT}
    for element in discarded:
        counts[element.kind] += len(element.pages)
    parts = ", ".join(f"{_DISCARDED_LABELS[k]}: {n}" for k, n in counts.items() if n)
    sample = next((e.example.strip() for e in discarded if e.example and e.example.strip()), None)
    example = f'; ex.: "{sample}"' if sample else ""
    message = (
        f"{sum(counts.values())} elemento(s) repetido(s) de página retirado(s) do texto "
        f'({parts}), registrado(s) no JSON em "discarded_page_elements"{example}'
    )
    return "; ".join([message, *decor]) if decor else message


def friendly_message(error: BaseException, path: str | Path) -> str:
    if isinstance(
        error,
        (
            UnsupportedFormatError,
            ImportError,
            DocxReadError,
            PdfReadError,
            ScannedPdfError,
            EncryptedPdfError,
        ),
    ):
        return str(error)
    if isinstance(error, UnicodeDecodeError):
        return (
            f"não foi possível ler {path} como UTF-8 (byte inválido na "
            f"posição {error.start}); salve o arquivo em UTF-8 e tente novamente"
        )
    if isinstance(error, FileNotFoundError):
        return f"arquivo não encontrado: {path}"
    if isinstance(error, OSError):
        return f"não foi possível ler {path}: {error.strerror or error}"
    return f"erro inesperado ao processar {path}: {type(error).__name__}: {error}"


def write_failure_message(error: BaseException, path: str | Path) -> str:
    if isinstance(error, ImportError):
        return str(error)
    if isinstance(error, OSError):
        return f"não foi possível gravar {path}: {error.strerror or error}"
    return f"erro inesperado ao gravar {path}: {type(error).__name__}: {error}"
