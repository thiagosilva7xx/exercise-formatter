"""Nenhum fixture versionado carrega fonte que não seja livre (README,
"Fontes nos fixtures")."""

import re
import zipfile
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from conftest import pdf_fixture_generator  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
VERSIONED_PDFS = sorted(p for p in (FIXTURES / "pdf").glob("*.pdf") if not p.name.endswith("_word.pdf"))
STANDARD_14 = {
    "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique",
    "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
    "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
    "Symbol", "ZapfDingbats",
}


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def fonts_of(path: Path) -> set[tuple[str, bool]]:

    generator = pdf_fixture_generator()
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            doc.authenticate(generator.ENCRYPTED_FIXTURE_PASSWORD)
        return {
            (basefont.split("+")[-1], ext != "n/a")
            for page in doc
            for _, ext, _, basefont, *_ in page.get_fonts(full=True)
        }


def not_free(fonts: set[tuple[str, bool]]) -> list[str]:

    free = tuple(_key(family) for family in pdf_fixture_generator().FREE_FONTS)
    return sorted(
        name
        for name, embedded in fonts
        if (not _key(name).startswith(free) if embedded else name not in STANDARD_14)
    )


def test_there_are_versioned_pdfs_with_embedded_fonts():
    names = {p.name for p in VERSIONED_PDFS}
    assert {"test_exam_libreoffice.pdf", "test_mixed_styles_libreoffice.pdf", "test_basic.pdf"} <= names
    assert any(embedded for _, embedded in fonts_of(FIXTURES / "pdf" / "test_exam_libreoffice.pdf"))


CITED_ON_PURPOSE = {
    "test_control_characters.pdf": {"SymbolMT", "CMEX10"},
    "test_formula_regions.pdf": {"CMMI10", "CMR10"},
    "test_math_symbols.pdf": {"CMMI10", "CMR10", "CMSY10", "MSBM10", "MSAM10"},
    "test_inline_fallback.pdf": {"CMMI10", "CMR10", "CMEX10"},
    "test_formula_frames.pdf": {"CMMI10", "CMR10"},
    "test_font_codes.pdf": {"F42"},
    "test_font_codes_unknown.pdf": {"F42"},
}


@pytest.mark.parametrize("path", VERSIONED_PDFS, ids=lambda p: p.name)
def test_versioned_pdfs_carry_only_free_fonts(path):
    fonts = fonts_of(path)
    on_purpose = CITED_ON_PURPOSE.get(path.name, set())
    assert {(name, False) for name in on_purpose} <= fonts
    assert set(not_free(fonts)) == on_purpose


def test_the_policy_rejects_the_fonts_of_the_microsoft_office():

    fonts = {
        ("Cambria", True), ("CambriaMath", True), ("TimesNewRomanPSMT", True), ("Calibri", True),
        ("Caladea-Bold", True), ("Carlito-Regular", True), ("LiberationSerif-Italic", True),
        ("DejaVuMathTeXGyre-Regular", True), ("Helvetica", False), ("Symbol", False), ("Arial", False),
    }
    assert not_free(fonts) == ["Arial", "Calibri", "Cambria", "CambriaMath", "TimesNewRomanPSMT"]


@pytest.mark.parametrize("path", sorted((FIXTURES / "docx").glob("*.docx")), ids=lambda p: p.name)
def test_versioned_docx_embed_no_font(path):
    with zipfile.ZipFile(path) as docx:
        assert not [n for n in docx.namelist() if n.startswith("word/fonts/") or n.endswith(".odttf")]


def test_the_libreoffice_fixtures_match_the_generator(tmp_path):
    generator = pdf_fixture_generator()
    if not generator.PROJECT_SOFFICE.is_file():
        pytest.skip("cópia do LibreOffice do projeto não encontrada (build/libreoffice)")
    from exercise_formatter.extraction.pdf import PdfExtractor

    sources = [generator.DOCX_DIR / f"{name}.docx" for name in generator.PRODUCER_SOURCES]
    for regenerated in generator.libreoffice_to_pdf(sources, tmp_path, generator.PROJECT_SOFFICE):
        versioned = FIXTURES / "pdf" / regenerated.name
        assert fonts_of(regenerated) == fonts_of(versioned)
        assert not_free(fonts_of(regenerated)) == []
        new, old = PdfExtractor(regenerated).extract(), PdfExtractor(versioned).extract()
        def images(document):
            return {key: image for key, image in document.images.items() if "_crop" not in key}

        def crops(document):
            return sorted(key for key in document.images if "_crop" in key)

        assert (new.paragraphs, images(new), new.discarded) == (old.paragraphs, images(old), old.discarded)
        assert len(crops(new)) == len(crops(old))
