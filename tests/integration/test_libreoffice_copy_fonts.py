"""A cópia do LibreOffice do projeto usa as fontes que traz.

O LibreOffice no Windows só registra, ao iniciar, as fontes de
``share/fonts/truetype`` (e a OpenSymbol de ``program/resource/common``); a
extração do instalador as deixa em ``Fonts/``, onde nada as lê, e
``packaging/libreoffice.py`` as move (``relocate_fonts``). Antes disso, uma
fonte que só existe na cópia saía no PDF como Times New Roman.

Só roda onde há a cópia do projeto (``build/libreoffice``, que é a que vai
para o onedir): a conversão é a de verdade, pela mesma função da exportação.
"""

from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
docx = pytest.importorskip("docx")

from exercise_formatter.output.pdf_writer import convert_docx_to_pdf  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
COPIES = [ROOT / "build" / "libreoffice"]
AVAILABLE = [c for c in COPIES if (c / "program" / "soffice.exe").is_file()]
pytestmark = pytest.mark.skipif(not AVAILABLE, reason="cópia do LibreOffice do projeto não encontrada")

ONLY_IN_THE_COPY = ("Rubik", "Caladea", "Carlito", "Liberation Serif", "DejaVu Sans")


def _embedded_fonts(pdf: Path) -> set[str]:
    with pymupdf.open(pdf) as doc:
        return {base.split("+")[-1] for page in doc for _, _, _, base, *_ in page.get_fonts(full=True)}


@pytest.mark.parametrize("copy", AVAILABLE, ids=lambda c: c.parent.name)
def test_a_font_that_only_exists_in_the_copy_reaches_the_pdf(tmp_path, copy):
    source = tmp_path / "fontes.docx"
    document = docx.Document()
    for family in ONLY_IN_THE_COPY:
        document.add_paragraph().add_run(f"Texto em {family}.").font.name = family
    document.save(str(source))
    pdf = tmp_path / "fontes.pdf"

    convert_docx_to_pdf(source, pdf, soffice=copy / "program" / "soffice.exe", timeout=180)

    fonts = {name.replace("-", "").lower() for name in _embedded_fonts(pdf)}
    for family in ONLY_IN_THE_COPY:
        assert any(name.startswith(family.replace(" ", "").lower()) for name in fonts), (family, fonts)
    assert not any("timesnewroman" in name for name in fonts), fonts


@pytest.mark.parametrize("copy", AVAILABLE, ids=lambda c: c.parent.name)
def test_the_fonts_are_where_libreoffice_registers_them(copy):
    assert not (copy / "Fonts").exists()
    truetype = copy / "share" / "fonts" / "truetype"
    assert {"Caladea-Regular.ttf", "Carlito-Regular.ttf", "LiberationSerif-Regular.ttf", "Rubik-Regular.ttf"} <= {
        p.name for p in truetype.iterdir()
    }
