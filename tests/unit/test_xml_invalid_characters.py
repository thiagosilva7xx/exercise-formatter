"""Caracteres que o XML 1.0 do Word não admite.

Três PDFs reais de validação derrubavam a exportação para o Word: fontes sem
mapa ``ToUnicode`` faziam o PyMuPDF devolver o próprio código, um caractere
de controle (``experiments/pdf_controle``). A leitura de PDF agora troca cada
um por U+FFFD, registra a posição, e o parser avisa no exercício; o gerador
de Word troca o que chegar de qualquer origem (um ``\\f`` de TXT, por
exemplo), como rede de segurança.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import (
    Alternative,
    Confidence,
    Exercise,
    ExerciseDocument,
    ExerciseType,
    SourcePosition,
    Statement,
    TextBlock,
)
from exercise_formatter.domain.xml_text import REPLACEMENT_CHARACTER, XML_INVALID, replace_xml_invalid
from exercise_formatter.gui_model import summarize_issues
from exercise_formatter.parsing.docx_parser import parse_docx_document, unmapped_characters_issue

FIXTURES = Path(__file__).parent.parent / "fixtures"
PDF_FIXTURE = FIXTURES / "pdf" / "test_control_characters.pdf"
TXT_FIXTURE = FIXTURES / "txt" / "caracteres_de_controle.txt"
TXT_CONTENT = (
    "Lista de revisão\x0c\n"
    "1. Quanto é 2 + 2?\x0bResponda com um número.\n"
    "a) 3\n"
    "b) 4\n"
    "\x0c\n"
    "2. Qual é a cor do céu num dia limpo?\n"
    "a) azul\n"
    "b) verde\n"
)




@pytest.mark.parametrize(
    "char,invalid",
    [
        ("\x00", True), ("\x08", True), ("\x09", False), ("\x0a", False), ("\x0b", True), ("\x0c", True),
        ("\x0d", False), ("\x0e", True), ("\x1f", True), ("\x20", False),
        ("\x7f", False), ("\x80", False), ("\x85", False), ("\x9f", False),
        ("퟿", False), ("\ud800", True), ("\udfff", True), ("", False),
        ("\ufffd", False), ("\ufffe", True), ("\uffff", True), ("\U00010000", False), ("\U0010ffff", False),
    ],
)
def test_the_xml_1_0_boundaries(char, invalid):
    assert bool(XML_INVALID.search(char)) is invalid, hex(ord(char))


def test_replacement_is_one_for_one_and_reports_the_positions():
    text, offsets = replace_xml_invalid("a\x1fb\x00\x00c\t")

    assert text == "a\ufffdb\ufffd\ufffdc\t"
    assert offsets == (1, 3, 4)
    assert replace_xml_invalid("sem nada") == ("sem nada", ())




def _document(*texts: str) -> ExerciseDocument:
    position = SourcePosition(0, 1, 1, 1)
    exercise = Exercise(
        identifier="1",
        exercise_type=ExerciseType.MULTIPLE_CHOICE,
        statement=Statement(blocks=[TextBlock(text=texts[0])], position=position),
        alternatives=[Alternative(label="A", blocks=[TextBlock(text=t)], position=position) for t in texts[1:]],
        raw_text="",
        position=position,
    )
    return ExerciseDocument(source_path="x.txt", source_format="txt", exercises=[exercise])


def test_the_writer_replaces_what_xml_forbids_instead_of_failing(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx

    forbidden = "".join(chr(c) for c in (*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20))) + "\ufffe\uffff\ud800"
    target = tmp_path / "prova.docx"
    write_docx(_document(f"antes[{forbidden}]depois", "C1 fica: [\x7f\x85\x9f]"), target)

    texts = [p.text for p in docx.Document(str(target)).paragraphs]
    assert texts[0] == f"1. antes[{REPLACEMENT_CHARACTER * len(forbidden)}]depois"
    assert texts[1] == "a) C1 fica: [\x7f\x85\x9f]"


def test_the_txt_fixture_has_the_control_characters():

    assert TXT_FIXTURE.read_bytes() == TXT_CONTENT.encode("utf-8")


def test_a_txt_with_form_feed_and_vertical_tab_exports_to_word(tmp_path):
    pytest.importorskip("docx")
    from exercise_formatter.extraction.docx import DocxExtractor
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    document = run_file(TXT_FIXTURE)
    assert [e.identifier for e in document.exercises] == ["1", "2"]
    target = tmp_path / "prova.docx"
    write_docx(document, target)

    text = "\n".join("".join(r.text for r in p.runs) for p in DocxExtractor(target).extract().paragraphs)
    assert "Quanto é 2 + 2?\ufffdResponda com um número." in text
    assert text.startswith("Lista de revisão\n")
    assert text.count(REPLACEMENT_CHARACTER) == 1
    assert not XML_INVALID.search(text)




def _generator():
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    return generate_pdf_fixture


def test_the_pdf_fixture_matches_the_generator(tmp_path):
    pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import PdfExtractor

    regenerated = tmp_path / "regerado.pdf"
    _generator().build_control_characters_document().save(regenerated)
    assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(PDF_FIXTURE).extract().paragraphs


def test_pymupdf_gives_control_characters_for_the_fonts_without_a_map():

    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open(PDF_FIXTURE) as doc:
        spans = [s for b in doc[0].get_text("dict")["blocks"] for line in b["lines"] for s in line["spans"]]
    raw = {(s["font"], s["text"]) for s in spans if XML_INVALID.search(s["text"])}
    assert raw == {("SymbolMT", "\x1f"), ("CMEX10", "\x12"), ("CMEX10", "\x13")}


def test_the_pdf_reading_replaces_and_records_each_position():
    pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import PdfExtractor

    runs = [r for p in PdfExtractor(PDF_FIXTURE).extract().paragraphs for r in p.runs]
    replaced = [(r.text, r.unmapped_offsets, r.is_math_font) for r in runs if r.unmapped_offsets]

    assert replaced == [("\ufffd", (0,), False)] * 2 + [("\ufffd", (0,), True)] * 2
    assert not any(XML_INVALID.search(r.text) for r in runs)
    assert all(r.unmapped_offsets == () for r in runs if REPLACEMENT_CHARACTER not in r.text)


def test_one_issue_per_affected_exercise_with_the_count_and_medium_confidence():
    pytest.importorskip("pymupdf")
    from exercise_formatter.pipeline.pipeline import run_file

    first, second = run_file(PDF_FIXTURE).exercises

    assert unmapped_characters_issue(4) in first.issues
    assert sum("não mapeado" in i for i in first.issues) == 1
    assert sum("trecho(s) em fonte matemática" in i for i in first.issues) == 1
    assert first.confidence == Confidence.MEDIUM
    assert second.issues == [] and second.confidence == Confidence.HIGH


def test_the_pdf_with_control_characters_exports_to_word(tmp_path):
    pytest.importorskip("pymupdf")
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx
    from exercise_formatter.pipeline.pipeline import run_file

    target = tmp_path / "prova.docx"
    write_docx(run_file(PDF_FIXTURE), target)

    text = "\n".join(p.text for p in docx.Document(str(target)).paragraphs)
    assert text.count(REPLACEMENT_CHARACTER) == 4


def _parse(*paragraphs: list[RawRun]):
    document = RichRawDocument(source_path="x.pdf", paragraphs=[RawParagraph(runs=list(p)) for p in paragraphs])
    return parse_docx_document(document)


def _unmapped(text: str) -> RawRun:
    replaced, offsets = replace_xml_invalid(text)
    return RawRun(text=replaced, unmapped_offsets=offsets)


def test_the_count_covers_statement_and_alternatives_and_only_this_exercise():
    exercises, preamble = _parse(
        [_unmapped("Apostila \x1f\x1f")],
        [RawRun("1. Calcule "), _unmapped("\x12x\x13")],
        [RawRun("a) "), _unmapped("\x1f um")],
        [RawRun("b) dois")],
        [RawRun("2. Sem nada")],
        [RawRun("a) sim")],
        [RawRun("b) não")],
    )

    assert preamble is not None
    assert exercises[0].issues == [unmapped_characters_issue(3)]
    assert exercises[0].confidence == Confidence.MEDIUM
    assert exercises[1].issues == [] and exercises[1].confidence == Confidence.HIGH


def test_a_replacement_character_that_was_already_in_the_text_is_not_counted():

    exercises, _ = _parse(
        [RawRun("1. Texto com \ufffd original "), _unmapped("e \x1f trocado")],
        [RawRun("a) um")],
        [RawRun("b) dois")],
    )
    assert exercises[0].issues == [unmapped_characters_issue(1)]


def test_the_gui_summary_keeps_the_single_message_of_the_exercise():
    formula = 'trecho em fonte matemática — extração de PDF não garante ordem nem correção de fórmulas: "x"'
    issues = (formula, formula, formula, unmapped_characters_issue(37))

    assert summarize_issues(issues) == [
        "3 trechos em fonte matemática (revisar as fórmulas)",
        "37 caractere(s) não mapeado(s) pela fonte, substituído(s) por \ufffd",
    ]


def test_what_is_discarded_as_a_page_element_keeps_the_original_text():

    pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import _extract_paragraphs, _ImageCollector

    def block(y, *spans):
        return {"type": 0, "lines": [{"bbox": (72, y, 400, y + 12), "spans": [{"text": t, "font": f} for t, f in spans]}]}

    pages = [
        (800, [block(20, ("\x1f", "SymbolMT"), (" Apostila", "Helvetica")), block(400, (f"{n}. Item \x1f", "Helvetica"))], {})
        for n in range(1, 5)
    ]
    paragraphs, discarded, _ = _extract_paragraphs(pages, _ImageCollector())

    assert [e.example for e in discarded] == ["\x1f Apostila"]
    assert [r.text for p in paragraphs for r in p.runs] == [f"{n}. Item \ufffd" for n in range(1, 5)]
