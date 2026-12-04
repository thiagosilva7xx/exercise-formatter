"""Ligaturas, aspas e travessoes de fontes TeX T1 sem ToUnicode (extraction/pdf.py).

Um LaTeX com fontes de bitmap (Type3 do dvips) deixa o PyMuPDF sem como traduzir os
codigos abaixo de 0x20. Se a fonte mostra que e T1 (usa as letras acentuadas prontas),
a tabela T1 restaura o texto, com aviso e confianca media; sem essa evidencia, o U+FFFD
continua.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence
from exercise_formatter.parsing.docx_parser import parse_docx_document_full, restored_characters_issue

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction import pdf as pdf_module  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_font_codes.pdf"
UNKNOWN = FIXTURES / "pdf" / "test_font_codes_unknown.pdf"




def test_the_t1_table_is_pinned():
    assert pdf_module.T1_CODES == {
        0x10: "“", 0x11: "”", 0x12: "„", 0x13: "«", 0x14: "»",
        0x15: "–", 0x16: "—",
        0x1B: "ff", 0x1C: "fi", 0x1D: "fl", 0x1E: "ffi", 0x1F: "ffl",
    }


def test_ligatures_expand_to_letters_never_to_the_unicode_ligature():
    for code in range(0x1B, 0x20):
        assert pdf_module.T1_CODES[code].isascii() and pdf_module.T1_CODES[code].isalpha()


def test_expand_t1_restores_in_order_and_reports_what_it_did():
    assert pdf_module._expand_t1("a\x1cb\x10c\x11") == ("afib“c”", ("fi", "“", "”"))
    assert pdf_module._expand_t1("sem codigo") == ("sem codigo", ())
    assert pdf_module._expand_t1("\x05\x1a\x0f") == ("\x05\x1a\x0f", ())




class _Doc:
    """Um documento com fontes {xref: (tipo, nome, {chave: (tipo, valor)})} e objetos por xref."""

    def __init__(self, fonts, objects=None):
        self.fonts, self.objects = fonts, objects or {}

    def __iter__(self):
        yield self

    def get_fonts(self):
        return [
            (xref, "n/a", entry[0], entry[3] if len(entry) > 3 else entry[1], entry[1], "")
            for xref, entry in self.fonts.items()
        ]

    def xref_get_key(self, xref, key):
        return self.fonts[xref][2].get(key, ("null", "null"))

    def xref_object(self, xref):
        return self.objects[xref]


def _type3(differences, name="F1", to_unicode=False, encoding_kind="xref"):
    keys = {"Encoding": (encoding_kind, "9 0 R" if encoding_kind == "xref" else differences)}
    if to_unicode:
        keys["ToUnicode"] = ("xref", "8 0 R")
    objects = {9: differences} if encoding_kind == "xref" else {}
    return (name, keys), objects


def _doc(*specs):
    fonts, objects = {}, {}
    for index, ((name, keys), extra) in enumerate(specs, start=1):
        fonts[index] = ("Type3", name, keys)
        objects.update(extra)
    return _Doc(fonts, objects)


ACCENTED = "<</Type/Encoding/Differences[16 /a16 /a17 233 /a233]>>"


def test_a_dvips_font_with_a_ready_accent_makes_the_document_t1():
    assert pdf_module._t1_type3_fonts(_doc(_type3(ACCENTED))) == frozenset({"F1"})


def test_every_dvips_font_of_a_t1_document_is_restored_even_one_with_no_accent():
    plain = "<</Type/Encoding/Differences[22 /a22 65 /a65]>>"
    doc = _Doc(
        {1: ("Type3", "F42", {"Encoding": ("xref", "9 0 R")}), 2: ("Type3", "F44", {"Encoding": ("xref", "10 0 R")})},
        {9: ACCENTED, 10: plain},
    )
    assert pdf_module._t1_type3_fonts(doc) == frozenset({"F42", "F44"})


def test_the_accent_threshold_is_0xc0():
    below = "<</Type/Encoding/Differences[16 /a16 191 /a191]>>"
    at = "<</Type/Encoding/Differences[16 /a16 192 /a192]>>"
    assert pdf_module._t1_type3_fonts(_doc(_type3(below))) == frozenset()
    assert pdf_module._t1_type3_fonts(_doc(_type3(at))) == frozenset({"F1"})


def test_a_font_with_only_ascii_and_control_codes_is_not_known_to_be_t1():
    ot1_like = "<</Type/Encoding/Differences[11 /a11 12 /a12 65 /a65 90 /a90]>>"
    assert pdf_module._t1_type3_fonts(_doc(_type3(ot1_like))) == frozenset()


def test_notdef_advances_the_code_without_defining_it():
    notdef = "<</Type/Encoding/Differences[190 /.notdef /a191 /.notdef]>>"
    assert pdf_module._type3_codes(_doc(_type3(notdef)), 1) == {191}
    assert pdf_module._t1_type3_fonts(_doc(_type3(notdef))) == frozenset()
    skipped = "<</Type/Encoding/Differences[191 /.notdef /a192]>>"
    assert pdf_module._type3_codes(_doc(_type3(skipped)), 1) == {192}


def test_what_is_not_a_dvips_type3_font_is_never_restored():
    assert pdf_module._type3_codes(_doc(_type3(ACCENTED, to_unicode=True)), 1) is None
    named = "<</Type/Encoding/Differences[233 /eacute]>>"
    assert pdf_module._type3_codes(_doc(_type3(named)), 1) is None
    for glyph in ("/a", "/a233x", "/b233", "/233"):
        odd = f"<</Type/Encoding/Differences[233 {glyph}]>>"
        assert pdf_module._type3_codes(_doc(_type3(odd)), 1) is None, glyph
    assert pdf_module._type3_codes(_doc(_type3("<</Type/Encoding>>")), 1) is None
    assert pdf_module._type3_codes(_doc(_type3("/WinAnsiEncoding", encoding_kind="name")), 1) is None
    inline = _doc(_type3(ACCENTED, encoding_kind="dict"))
    assert pdf_module._type3_codes(inline, 1) == {16, 17, 233}


def test_the_font_is_known_by_its_name_and_then_by_its_basefont():
    keys = {"Encoding": ("xref", "9 0 R")}
    named = _Doc({1: ("Type3", "F9", keys, "Outro")}, {9: ACCENTED})
    assert pdf_module._t1_type3_fonts(named) == frozenset({"F9"})
    unnamed = _Doc({1: ("Type3", "", keys, "F8")}, {9: ACCENTED})
    assert pdf_module._t1_type3_fonts(unnamed) == frozenset({"F8"})


def test_a_font_that_is_not_type3_does_not_count():
    doc = _Doc({1: ("Type1", "CMR10", {"Encoding": ("xref", "9 0 R")})}, {9: ACCENTED})
    assert pdf_module._t1_type3_fonts(doc) == frozenset()




def _page(*spans):
    line = {"bbox": (72.0, 20.0, 300.0, 32.0), "spans": list(spans)}
    return (800.0, [{"type": 0, "lines": [line]}, {"type": 1, "bbox": (0, 0, 1, 1)}], {}, [], 600.0)


def _span(text, font="F42"):
    return {"text": text, "font": font, "size": 11.0}


def test_restoration_changes_only_the_spans_of_the_listed_fonts_and_keeps_the_original():
    pages = [_page(_span("a\x1cb"), _span("c\x1cd", "CMR10"), _span("sem"))]
    restored = pdf_module._restore_font_codes(pages, frozenset({"F42"}))
    first, second, third = restored[0][1][0]["lines"][0]["spans"]

    assert (first["text"], first["raw_text"], first["restored"]) == ("afib", "a\x1cb", ("fi",))
    assert second["text"] == "c\x1cd" and "restored" not in second
    assert third == _span("sem")
    assert restored[0][1][1] == {"type": 1, "bbox": (0, 0, 1, 1)}
    assert pages[0][1][0]["lines"][0]["spans"][0]["text"] == "a\x1cb"


def test_with_no_font_the_pages_are_the_same_object():
    pages = [_page(_span("a\x1cb"))]
    assert pdf_module._restore_font_codes(pages, frozenset()) is pages


def test_a_discarded_line_keeps_the_raw_text_of_the_file():
    block = _page(_span("a\x1cb"))[1][0]
    restored = pdf_module._restore_font_codes([(800.0, [block])], frozenset({"F42"}))[0][1][0]
    assert pdf_module._raw_line_text(restored, 0) == "a\x1cb"
    assert pdf_module._raw_line_text(block, 0) == "a\x1cb"


def test_the_repeated_elements_use_the_raw_text_too():

    pages = [_page(_span("ba\x1fe")) if n == 3 else _page(_span("baffle")) for n in range(4)]
    restored = pdf_module._restore_font_codes(pages, frozenset({"F42"}))
    repeated, _ = pdf_module._repeated_elements(restored)

    assert repeated == pdf_module._repeated_elements(pages)[0]
    assert repeated and {page for page, _, _ in repeated} <= {0, 1, 2}


def test_the_span_carries_what_was_restored():
    span = {**_span("afib"), "raw_text": "a\x1cb", "restored": ("fi",)}
    assert pdf_module._pdf_span(span).restored == ("fi",)
    assert pdf_module._pdf_span(_span("abc")).restored == ()




def test_the_issue_counts_each_restored_character():
    assert restored_characters_issue(["fi", "fi", "“"]) == (
        "3 caractere(s) restaurado(s) por tabela de fonte (T1): fi x2, “ x1"
    )


def _run(text, restored=()):
    return RawRun(text=text, restored=tuple(restored))


def _document(*paragraphs):
    return RichRawDocument(source_path="x.pdf", paragraphs=[RawParagraph(runs=list(p), page=1) for p in paragraphs])


def test_the_parser_flags_restored_characters_and_lowers_the_confidence():
    exercises, _, _ = parse_docx_document_full(_document(
        [_run("1. Veri"), _run("fi", ["fi"]), _run("ca"), _run("—", ["—"])], [_run("2. Outro")],
    ))
    assert exercises[0].issues == [restored_characters_issue(["fi", "—"])]
    assert exercises[0].confidence is Confidence.MEDIUM
    assert exercises[1].issues == [] and exercises[1].confidence is Confidence.HIGH


def test_restored_characters_in_the_preamble_and_in_an_alternative_are_counted():
    _, preamble, _ = parse_docx_document_full(_document([_run("Prova de "), _run("fi", ["fi"])], [_run("1. a")]))
    assert preamble.issues == [restored_characters_issue(["fi"])]
    exercises, _, _ = parse_docx_document_full(_document(
        [_run("1. Qual?")], [_run("a) x"), _run("fl", ["fl"])], [_run("b) y")],
    ))
    assert exercises[0].issues == [restored_characters_issue(["fl"])]



from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

UNMAPPED_ISSUE = "{} caractere(s) não mapeado(s) pela fonte, substituído(s) por �"


def test_the_fixtures_match_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    for t1, path in ((True, FIXTURE), (False, UNKNOWN)):
        regenerated = tmp_path / f"regerado_{t1}.pdf"
        generate_pdf_fixture.build_font_codes_document(t1=t1).save(regenerated)
        assert PdfExtractor(regenerated).extract().paragraphs == PdfExtractor(path).extract().paragraphs


def test_the_t1_fixture_restores_what_the_table_covers():
    first, second, third = run_file(FIXTURE).exercises

    assert first.raw_text == "1. Verificação: “aspas” e — fim.\n"
    assert second.raw_text == "2. Intervalo 3–5; offer, flor, office, baffle.\n"
    assert first.issues == [restored_characters_issue(["fi", "“", "”", "—"])]
    assert second.issues == [restored_characters_issue(["–", "ff", "fl", "ffi", "ffl"])]
    assert first.confidence is second.confidence is Confidence.MEDIUM


def test_a_code_outside_the_table_keeps_the_replacement_character_and_its_warning():
    third = run_file(FIXTURE).exercises[2]
    assert third.raw_text == "3. Acento � solto."
    assert third.issues == [UNMAPPED_ISSUE.format(1)]


def test_no_ufffd_is_left_for_the_restored_characters_and_no_unicode_ligature_appears():
    text = "".join(e.raw_text for e in run_file(FIXTURE).exercises)
    assert text.count("�") == 1
    assert not any(char in text for char in "ﬀﬁﬂﬃﬄ")


def test_without_the_evidence_of_t1_the_replacement_character_stays():
    first, second, third = run_file(UNKNOWN).exercises
    assert first.raw_text == "1. Veri�cacao: �aspas� e � fim.\n"
    assert second.raw_text.count("�") == 5
    assert first.issues == [UNMAPPED_ISSUE.format(4)]
    assert not any("restaurado" in issue for e in (first, second, third) for issue in e.issues)


def test_the_json_and_the_word_file_carry_the_restored_text(tmp_path):
    document = run_file(FIXTURE)
    payload = document_to_dict(document)
    assert "offer, flor, office, baffle" in payload["exercises"][1]["raw_text"]
    assert any("restaurado" in issue for issue in payload["exercises"][0]["issues"])

    docx = pytest.importorskip("docx")
    target = tmp_path / "prova.docx"
    write_docx(document, target, ExamLayout(columns=1))
    text = "\n".join(p.text for p in docx.Document(str(target)).paragraphs)
    assert "Verificação: “aspas”" in text and "baffle" in text
