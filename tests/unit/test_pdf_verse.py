"""Versos de poema (``pdf_verse``): a quebra de linha de um verso não vira espaço.

No PDF de validação do 6º ano do SAS, um poema posto no meio da coluna vinha num bloco de linhas curtas, e a remontagem de
parágrafo o unia numa linha só. Os PDFs daqui são mínimos e gerados por código.
"""

from __future__ import annotations

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.extraction.pdf_verse import verse_blocks  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402

POEM = ["Dorme, dorme,", "A palmeira,", "Dorme, dorme,", "A noite inteira."]
PROSE = (
    "O texto desta questao continua por varias linhas porque o paragrafo e longo e se estende ate a borda direita da "
    "coluna, onde a quebra de linha e so o fim do espaco disponivel para as palavras seguintes do enunciado."
)


def _page_with_poem(doc):
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 90), "1. Leia o poema e responda a pergunta abaixo com atencao.", fontsize=11, fontname="helv")
    page.insert_text((260, 120), "\n".join(POEM), fontsize=11, fontname="helv")
    page.insert_textbox(pymupdf.Rect(56, 200, 540, 300), PROSE, fontsize=11, fontname="helv", align=pymupdf.TEXT_ALIGN_JUSTIFY)
    return page


def _save(tmp_path):
    doc = pymupdf.open()
    _page_with_poem(doc)
    path = tmp_path / "poema.pdf"
    doc.save(path)
    return path


def _poem_paragraphs(tmp_path):
    rich = PdfExtractor(_save(tmp_path)).extract()
    return ["".join(getattr(run, "text", "") for run in p.runs) for p in rich.paragraphs]


def test_the_verses_of_a_short_block_keep_their_line_breaks(tmp_path):
    texts = _poem_paragraphs(tmp_path)
    stanza = next(t for t in texts if t.startswith("Dorme"))
    assert stanza.split("\n") == POEM


def test_a_justified_paragraph_next_to_the_poem_is_still_joined_with_spaces(tmp_path):
    texts = _poem_paragraphs(tmp_path)
    prose = next(t for t in texts if t.startswith("O texto desta questao"))
    assert "\n" not in prose and "  " not in prose


def test_the_stanza_stays_in_the_statement_of_the_exercise(tmp_path):
    exercises, _preamble, _sections = parse_docx_document_full(PdfExtractor(_save(tmp_path)).extract())
    assert "Dorme, dorme,\nA palmeira,\nDorme, dorme,\nA noite inteira." in exercises[0].raw_text


def test_the_block_rules():
    def line(x0, x1, y):
        return {"bbox": (x0, y, x1, y + 12), "spans": [{"text": "verso"}]}

    def block(*lines):
        return {"type": 0, "bbox": (0, 0, 0, 0), "lines": list(lines)}

    wide = block(line(56, 540, 100))
    narrow = block(line(250, 330, 120), line(250, 300, 133), line(250, 320, 146))
    centered = block(line(150, 450, 200), line(190, 410, 213), line(170, 430, 226))
    justified = block(line(56, 540, 300), line(56, 540, 313), line(56, 300, 326))
    assert verse_blocks([wide, narrow, centered, justified]) == {1, 2}
    assert verse_blocks([wide, block(line(250, 330, 120))]) == set()
    assert verse_blocks([wide, block(line(250, 330, 120), line(250, 300, 133))]) == set()
    ragged = block(line(250, 330, 120), line(262, 300, 133), line(250, 320, 146))
    assert verse_blocks([wide, ragged]) == set()


def test_the_word_export_has_a_line_break_between_the_verses(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import ExamItem, write_exam
    from exercise_formatter.pipeline.pipeline import run_file

    document = run_file(_save(tmp_path))
    target = tmp_path / "prova.docx"
    write_exam([ExamItem(document, exercise) for exercise in document.exercises], target)

    paragraph = next(p for p in docx.Document(str(target)).paragraphs if "Dorme, dorme," in p.text)
    assert paragraph.text.split("\n") == POEM
    assert paragraph._p.xml.count("<w:br/>") == len(POEM) - 1
