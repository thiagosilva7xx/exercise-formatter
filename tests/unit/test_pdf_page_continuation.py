"""Uma linha só de número ("1.") no topo de uma página, logo depois de uma frase que ficou **sem terminar** no fim da
página anterior, é o fim da frase ("...do Encontro" / "1."), e não o marcador de um exercício. Antes, ela virava um exercício
(de identificador duplicado, confiança baixa) e o Word a **renumerava** pela posição: a frase saía "do Encontro" e, no
parágrafo seguinte, "8." no lugar do "1." — o dígito original sumia e aparecia outro."""

import pytest

pytest.importorskip("pymupdf")

from exercise_formatter.domain.document import RawRun, RichRawDocument  # noqa: E402
from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402


def _line(text, y):
    return {"bbox": (72, y, 400, y + 12), "spans": [{"text": text, "font": "Helvetica", "size": 10.0, "origin": (72, y + 10), "bbox": (72, y, 400, y + 12)}]}


def _page(*lines):
    block = {"type": 0, "number": 0, "bbox": (72, 50, 400, 50 + 20 * len(lines)), "lines": [_line(t, 50 + 20 * i) for i, t in enumerate(lines)]}
    return (800, [block], {})


def _texts(paragraphs):
    return ["".join(r.text for r in p.runs if isinstance(r, RawRun)) for p in paragraphs]


def _extract(*pages):
    paragraphs, _, _ = _extract_paragraphs(list(pages), _ImageCollector())
    return paragraphs


def test_a_bare_number_at_the_top_of_the_page_finishes_the_sentence_of_the_previous_page():
    paragraphs = _extract(
        _page("1. Teoria", "Veja os Exercícios 2 e 4 do Encontro"),
        _page("1.", "Dica 3 truque do mdc"),
    )
    texts = _texts(paragraphs)
    assert any(t.endswith("4 do Encontro 1.") for t in texts)
    assert "1." not in texts and "Dica 3 truque do mdc" in texts


def test_it_no_longer_creates_a_bogus_exercise_or_loses_the_digit():
    paragraphs = _extract(
        _page("1. Teoria", "Veja os Exercícios 2 e 4 do Encontro"),
        _page("1.", "Dica 3 truque do mdc"),
    )
    exercises, _, _ = parse_docx_document_full(RichRawDocument(source_path="x.pdf", paragraphs=paragraphs))
    assert [e.identifier for e in exercises] == ["1"]
    assert "do Encontro 1." in exercises[0].raw_text and "Dica 3" in exercises[0].raw_text


@pytest.mark.parametrize(
    "previous",
    ["Veja o Exercício 3 do Encontro 2.", "Quanto vale x?", "d) 4", "Considere:", "Resposta (certa)"],
)
def test_a_previous_line_that_is_finished_or_is_an_alternative_keeps_the_number_as_a_marker(previous):
    paragraphs = _extract(_page("1. Teoria", previous), _page("2.", "Segundo exercício"))
    assert "2." in _texts(paragraphs)


def test_a_bare_number_in_the_middle_of_a_page_is_untouched():
    paragraphs = _extract(_page("1. Teoria", "mais um trecho sem ponto final", "2.", "Segundo"))
    texts = _texts(paragraphs)
    assert any(t.strip() == "2." or t.startswith("2.") for t in texts) and not any("sem ponto final 2." in t for t in texts)


def test_a_top_line_that_is_not_a_bare_number_is_not_merged():
    texts = _texts(_extract(_page("1. Teoria", "Veja o Encontro"), _page("Resumo", "texto")))
    assert not any(t.endswith("Encontro Resumo") for t in texts) and "Resumo" in "".join(texts)


def test_a_bare_number_after_an_image_or_a_title_is_not_merged():
    from exercise_formatter.domain.document import ImageRun, RawParagraph

    paragraphs = [RawParagraph(runs=[RawRun(text="1. Teoria")]), RawParagraph(runs=[ImageRun()]), RawParagraph(runs=[RawRun(text="2.")])]
    from exercise_formatter.extraction.pdf import _join_page_continuations

    _join_page_continuations(paragraphs, [0, 2])
    assert len(paragraphs) == 3
