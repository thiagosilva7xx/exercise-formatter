"""Extrator DOCX: leitura da estrutura física, com formatação.

O fixture é gerado por ``tests/fixtures/generate_docx_fixture.py``. Os
testes abaixo verificam que cada parágrafo e cada run do documento
gerado chegam ao modelo intermediário com o texto intacto e as flags de
formatação exatamente como foram aplicadas.

Esta camada não faz parsing: não há nada aqui sobre enunciado,
alternativa ou exercício.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from lxml import etree  # noqa: E402

from exercise_formatter.domain.document import (  # noqa: E402
    MathRun,
    RawParagraph,
    RawRun,
    RichRawDocument,
)
from exercise_formatter.extraction.docx import DocxExtractor, DocxReadError  # noqa: E402

FIXTURE = Path(__file__).parent.parent / "fixtures" / "docx" / "test_formatting.docx"
GENERATOR = Path(__file__).parent.parent / "fixtures" / "generate_docx_fixture.py"


@pytest.fixture(scope="module")
def document() -> RichRawDocument:
    assert FIXTURE.exists(), f"fixture ausente; gere com: python {GENERATOR}"
    return DocxExtractor(FIXTURE).extract()




def test_raw_run_defaults_to_no_formatting():
    run = RawRun(text="olá")

    assert run.text == "olá"
    assert run.is_bold is False
    assert run.is_italic is False


def test_raw_paragraph_defaults_to_no_runs():
    assert RawParagraph().runs == []


def test_rich_raw_document_defaults_to_no_paragraphs():
    assert RichRawDocument(source_path="x.docx").paragraphs == []




def test_extractor_returns_a_rich_raw_document(document):
    assert isinstance(document, RichRawDocument)
    assert document.source_path.endswith("test_formatting.docx")


def test_all_paragraphs_are_read_in_order(document):
    assert len(document.paragraphs) == 5
    assert all(isinstance(p, RawParagraph) for p in document.paragraphs)

    first_texts = ["".join(r.text for r in p.runs) for p in document.paragraphs]
    assert first_texts[0] == "Leia o texto abaixo com atenção antes de responder."
    assert first_texts[1] == "Assinale a alternativa correta sobre o tema."
    assert first_texts[2] == "O termo fotossíntese vem do grego."
    assert first_texts[3] == "Atenção: todas as questões valem nota."


def test_paragraph_is_split_into_its_runs(document):
    assert [len(p.runs) for p in document.paragraphs] == [1, 3, 3, 3, 0]


def test_empty_paragraph_is_kept_with_no_runs(document):

    assert document.paragraphs[-1].runs == []


def test_run_text_is_preserved_exactly(document):

    runs = document.paragraphs[1].runs

    assert [r.text for r in runs] == [
        "Assinale a alternativa ",
        "correta",
        " sobre o tema.",
    ]




def test_plain_paragraph_has_no_formatting_flags(document):
    run = document.paragraphs[0].runs[0]

    assert run.is_bold is False
    assert run.is_italic is False


def test_bold_flag_marks_only_the_bold_run(document):
    runs = document.paragraphs[1].runs

    assert [r.is_bold for r in runs] == [False, True, False]
    assert [r.is_italic for r in runs] == [False, False, False]
    assert runs[1].text == "correta"


def test_italic_flag_marks_only_the_italic_run(document):
    runs = document.paragraphs[2].runs

    assert [r.is_italic for r in runs] == [False, True, False]
    assert [r.is_bold for r in runs] == [False, False, False]
    assert runs[1].text == "fotossíntese"


def test_bold_and_italic_are_independent_flags(document):

    run = document.paragraphs[3].runs[1]

    assert run.text == "todas as questões"
    assert run.is_bold is True
    assert run.is_italic is True


def test_flags_are_booleans_never_none(document):

    for paragraph in document.paragraphs:
        for run in paragraph.runs:
            assert isinstance(run.is_bold, bool)
            assert isinstance(run.is_italic, bool)


def test_full_extraction_matches_the_generated_document(document):

    assert document.paragraphs == [
        RawParagraph(runs=[RawRun(text="Leia o texto abaixo com atenção antes de responder.")]),
        RawParagraph(
            runs=[
                RawRun(text="Assinale a alternativa "),
                RawRun(text="correta", is_bold=True),
                RawRun(text=" sobre o tema."),
            ]
        ),
        RawParagraph(
            runs=[
                RawRun(text="O termo "),
                RawRun(text="fotossíntese", is_italic=True),
                RawRun(text=" vem do grego."),
            ]
        ),
        RawParagraph(
            runs=[
                RawRun(text="Atenção: "),
                RawRun(text="todas as questões", is_bold=True, is_italic=True),
                RawRun(text=" valem nota."),
            ]
        ),
        RawParagraph(runs=[]),
    ]




def test_generator_script_reproduces_the_committed_fixture(tmp_path, document):

    sys.path.insert(0, str(GENERATOR.parent))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_document().save(regenerated)

    assert DocxExtractor(regenerated).extract().paragraphs == document.paragraphs



HYPERLINK_FIXTURE = Path(__file__).parent.parent / "fixtures" / "docx" / "test_hyperlinks.docx"


@pytest.fixture(scope="module")
def links() -> RichRawDocument:
    assert HYPERLINK_FIXTURE.exists(), f"fixture ausente; gere com: python {GENERATOR}"
    return DocxExtractor(HYPERLINK_FIXTURE).extract()


def _text(paragraph: RawParagraph) -> str:

    return "".join(
        "<equação>" if isinstance(run, MathRun) else run.text for run in paragraph.runs
    )


def _canonical(xml: str) -> bytes:

    return etree.tostring(etree.fromstring(xml), method="c14n", exclusive=True)


def test_hyperlink_text_is_not_lost(links):

    assert _text(links.paragraphs[0]) == "Disponível em: www.exemplo.com.br. Acesso em: 10 jan. 2025."


def test_hyperlink_runs_keep_the_document_order(links):
    assert [r.text for r in links.paragraphs[0].runs] == [
        "Disponível em: ",
        "www.exemplo.com.br",
        ". Acesso em: 10 jan. 2025.",
    ]


def test_paragraph_can_start_with_a_hyperlink_and_have_several(links):
    assert [r.text for r in links.paragraphs[2].runs] == ["primeiro", " e ", "segundo"]


def test_paragraph_made_only_of_a_hyperlink(links):
    assert links.paragraphs[3].runs == [RawRun(text="somente link")]


def test_formatting_inside_a_hyperlink_is_carried(links):
    runs = links.paragraphs[1].runs

    assert [r.text for r in runs] == ["Leia ", "o texto em negrito", " e responda."]
    assert [r.is_bold for r in runs] == [False, True, False]
    assert [r.is_italic for r in runs] == [False, False, False]

    italic_link = links.paragraphs[2].runs[2]
    assert (italic_link.is_bold, italic_link.is_italic) == (False, True)


def test_link_color_and_underline_are_not_mistaken_for_bold_or_italic(links):

    link = links.paragraphs[0].runs[1]

    assert link.text == "www.exemplo.com.br"
    assert link.is_bold is False
    assert link.is_italic is False


def test_equation_next_to_a_hyperlink_is_preserved_in_document_order(links):

    runs = links.paragraphs[4].runs

    assert [type(r).__name__ for r in runs] == ["RawRun", "MathRun", "RawRun", "RawRun", "RawRun"]
    assert [r.text for r in runs if isinstance(r, RawRun)] == ["Calcule ", " depois ", "aqui", " fim."]
    assert _text(links.paragraphs[4]) == "Calcule <equação> depois aqui fim."

    equation = runs[1]
    assert equation.is_display is False
    assert _canonical(equation.xml) == _canonical(
        '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
        "<m:r><m:t>x2</m:t></m:r></m:oMath>"
    )


def test_every_hyperlink_of_the_fixture_is_extracted(links):
    text = "\n".join(_text(p) for p in links.paragraphs)

    for link_text in ("www.exemplo.com.br", "o texto em negrito", "primeiro", "segundo", "somente link", "aqui"):
        assert link_text in text


def test_hyperlink_generator_reproduces_the_committed_fixture(tmp_path, links):
    sys.path.insert(0, str(GENERATOR.parent))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_hyperlink_document().save(regenerated)

    assert DocxExtractor(regenerated).extract().paragraphs == links.paragraphs




@pytest.mark.parametrize(
    "container",
    [
        '<w:ins {w} w:id="1" w:author="a"><w:r><w:t>DENTRO</w:t></w:r></w:ins>',
        '<w:smartTag {w} w:uri="u" w:element="e"><w:r><w:t>DENTRO</w:t></w:r></w:smartTag>',
        '<w:fldSimple {w} w:instr="PAGE"><w:r><w:t>DENTRO</w:t></w:r></w:fldSimple>',
        "<w:sdt {w}><w:sdtContent><w:r><w:t>DENTRO</w:t></w:r></w:sdtContent></w:sdt>",
    ],
    ids=["revisao_rastreada", "smart_tag", "campo_simples", "controle_de_conteudo"],
)
def test_text_inside_other_inline_containers_is_extracted(tmp_path, container):

    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("ANTES ")
    paragraph._p.append(parse_xml(container.format(w=nsdecls("w"))))
    paragraph.add_run(" DEPOIS")
    path = tmp_path / "conteiner.docx"
    document.save(path)

    extracted = DocxExtractor(path).extract()

    assert _text(extracted.paragraphs[0]) == "ANTES DENTRO DEPOIS"




def _rewrite_part(source: Path, destination: Path, part: str, new_content: bytes) -> Path:

    import zipfile

    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(destination, "w") as zout:
        for item in zin.infolist():
            data = new_content if item.filename == part else zin.read(item.filename)
            zout.writestr(item, data)
    return destination


def _invalid_docx(kind: str, tmp_path: Path) -> Path:
    import zipfile

    path = tmp_path / f"{kind}.docx"
    if kind == "inexistente":
        return path
    if kind == "texto_renomeado":
        path.write_text("isto não é um docx", encoding="utf-8")
    elif kind == "vazio":
        path.write_bytes(b"")
    elif kind == "truncado":
        data = FIXTURE.read_bytes()
        path.write_bytes(data[: len(data) // 2])
    elif kind == "zip_sem_partes":
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("a.txt", "x")
    elif kind == "xml_com_lixo":
        _rewrite_part(FIXTURE, path, "word/document.xml", b"isto nao e xml")
    elif kind == "xml_sem_documento":
        _rewrite_part(FIXTURE, path, "word/document.xml", b"<a/>")
    return path


@pytest.mark.parametrize(
    "kind",
    [
        "inexistente",
        "texto_renomeado",
        "vazio",
        "truncado",
        "zip_sem_partes",
        "xml_com_lixo",
        "xml_sem_documento",
    ],
)
def test_invalid_docx_raises_a_project_error_with_the_original_cause(tmp_path, kind):

    path = _invalid_docx(kind, tmp_path)

    with pytest.raises(DocxReadError) as error:
        DocxExtractor(path).extract()

    assert str(path) in str(error.value)
    assert "DOCX" in str(error.value)
    assert error.value.__cause__ is not None


def test_a_valid_docx_still_extracts_after_the_error_handling(document):
    assert len(document.paragraphs) == 5



EXAM_FIXTURE = Path(__file__).parent.parent / "fixtures" / "docx" / "test_exam.docx"


def test_exam_generator_reproduces_the_committed_fixture(tmp_path):
    sys.path.insert(0, str(GENERATOR.parent))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_exam_document().save(regenerated)

    assert DocxExtractor(regenerated).extract().paragraphs == DocxExtractor(EXAM_FIXTURE).extract().paragraphs


def test_exam_fixture_has_the_documented_text():
    extracted = DocxExtractor(EXAM_FIXTURE).extract()

    assert "\n".join(_text(p) for p in extracted.paragraphs) == (
        "PROVA DE HISTÓRIA\n"
        "Fonte: www.exemplo.com.br\n"
        "\n"
        "1. Qual foi a causa principal da Revolução Francesa?\n"
        "a) A crise financeira\n"
        "b) A invasão estrangeira\n"
        "\n"
        "2. Leia o texto (disponível em: www.exemplo.com/texto) e explique."
    )



MATH_FIXTURE = Path(__file__).parent.parent / "fixtures" / "docx" / "test_math.docx"


def _generator():
    sys.path.insert(0, str(GENERATOR.parent))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)
    return generate_docx_fixture


def _kinds(paragraph: RawParagraph) -> list:

    return [
        ("eq-display" if run.is_display else "eq") if isinstance(run, MathRun) else run.text
        for run in paragraph.runs
    ]


@pytest.fixture(scope="module")
def math_doc() -> RichRawDocument:
    assert MATH_FIXTURE.exists(), f"fixture ausente; gere com: python {GENERATOR}"
    return DocxExtractor(MATH_FIXTURE).extract()


def _paragraph_with_equations(tmp_path, build) -> RawParagraph:

    from docx import Document

    document = Document()
    build(document.add_paragraph())
    path = tmp_path / "um_paragrafo.docx"
    document.save(path)
    return DocxExtractor(path).extract().paragraphs[0]


def test_equations_are_extracted_in_their_place_among_the_runs(math_doc):
    assert [_kinds(p) for p in math_doc.paragraphs] == [
        ["PROVA DE MATEMÁTICA"],
        ["Use a fórmula ", "eq", " quando necessário."],
        [],
        ["1. Qual é o valor de ", "eq", " quando x = 3?"],
        ["a) ", "eq"],
        ["b) ", "eq", " do total"],
        [],
        ["2. Resolva a equação:"],
        ["eq-display"],
        ["a) x = 2"],
        ["b) x = 3"],
    ]


def test_display_equation_is_told_apart_from_inline(math_doc):
    inline = math_doc.paragraphs[3].runs[1]
    display = math_doc.paragraphs[8].runs[0]

    assert isinstance(inline, MathRun) and inline.is_display is False
    assert isinstance(display, MathRun) and display.is_display is True
    assert etree.QName(etree.fromstring(inline.xml)).localname == "oMath"
    assert etree.QName(etree.fromstring(display.xml)).localname == "oMathPara"


def test_equation_xml_matches_the_omml_it_was_generated_from(math_doc):

    generator = _generator()
    expected = {
        (1, 1): generator.OMML_E_MC2,
        (3, 1): generator.OMML_X_SQUARED,
        (4, 1): generator.OMML_ONE_HALF,
        (5, 1): generator.OMML_THREE_QUARTERS,
        (8, 0): generator.OMML_QUADRATIC_FORMULA,
    }

    for (paragraph, run), omml in expected.items():
        assert _canonical(math_doc.paragraphs[paragraph].runs[run].xml) == _canonical(omml)


def test_equation_xml_is_a_self_contained_and_compact_fragment(math_doc):
    for paragraph in math_doc.paragraphs:
        for run in paragraph.runs:
            if isinstance(run, MathRun):
                root = etree.fromstring(run.xml)
                assert etree.QName(root).namespace.endswith("/math")
                assert run.xml.count("xmlns:") <= 2


def test_equation_paragraph_alone_has_a_single_run(math_doc):

    assert len(math_doc.paragraphs[8].runs) == 1


def test_math_generator_reproduces_the_committed_fixture(tmp_path, math_doc):
    regenerated = tmp_path / "regerado.docx"
    _generator().build_math_document().save(regenerated)

    assert DocxExtractor(regenerated).extract().paragraphs == math_doc.paragraphs


def test_equation_inside_a_hyperlink_is_extracted_in_order(tmp_path):
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    generator = _generator()

    def build(paragraph):
        paragraph.add_run("antes ")
        link = parse_xml(
            f'<w:hyperlink {nsdecls("w", "m")} w:anchor="x">'
            "<w:r><w:t>texto do link </w:t></w:r></w:hyperlink>"
        )
        link.append(parse_xml(generator.OMML_X_SQUARED))
        paragraph._p.append(link)
        paragraph.add_run(" depois")

    assert _kinds(_paragraph_with_equations(tmp_path, build)) == [
        "antes ",
        "texto do link ",
        "eq",
        " depois",
    ]


def test_adjacent_equations_are_extracted_in_order(tmp_path):
    generator = _generator()

    def build(paragraph):
        generator.add_omml(paragraph, generator.OMML_ONE_HALF)
        generator.add_omml(paragraph, generator.OMML_THREE_QUARTERS)
        paragraph.add_run(" fim")

    extracted = _paragraph_with_equations(tmp_path, build)

    assert _kinds(extracted) == ["eq", "eq", " fim"]
    assert [_canonical(r.xml) for r in extracted.runs[:2]] == [
        _canonical(generator.OMML_ONE_HALF),
        _canonical(generator.OMML_THREE_QUARTERS),
    ]


def test_only_the_office_math_namespace_counts_as_an_equation(tmp_path):

    from docx.oxml import parse_xml

    def build(paragraph):
        paragraph.add_run("a ")
        paragraph._p.append(parse_xml('<x:oMath xmlns:x="urn:outro"><x:t>nao sou</x:t></x:oMath>'))
        paragraph.add_run(" b")

    assert _kinds(_paragraph_with_equations(tmp_path, build)) == ["a ", " b"]


def test_equation_extraction_does_not_disturb_paragraphs_without_equations(math_doc):

    for index in (0, 7, 9, 10):
        assert all(isinstance(r, RawRun) for r in math_doc.paragraphs[index].runs)
