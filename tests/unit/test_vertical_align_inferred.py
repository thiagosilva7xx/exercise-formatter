"""Sobrescrito/subscrito **inferido** de texto deslocado, sem ``w:vertAlign``."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402

from exercise_formatter.domain.document import RawRun  # noqa: E402
from exercise_formatter.domain.models import Confidence, VerticalAlign  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.gui_model import (  # noqa: E402
    CHECKED_MARK,
    UNAVAILABLE_MARK,
    FormattingChoices,
    build_view,
)
from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
SHIFTED = FIXTURES / "docx" / "test_shifted_marks.docx"
CHEMISTRY = FIXTURES / "docx" / "test_chemistry.docx"

sys.path.insert(0, str(FIXTURES))
try:
    import generate_docx_fixture  # noqa: E402
finally:
    sys.path.pop(0)

BASE, SUP, SUB = VerticalAlign.BASELINE, VerticalAlign.SUPERSCRIPT, VerticalAlign.SUBSCRIPT


def _paragrafo(tmp_path, *trechos) -> list[RawRun]:

    document = docx.Document()
    paragraph = document.add_paragraph()
    for texto, deslocamento, tamanho in trechos:
        generate_docx_fixture.add_shifted(paragraph, texto, deslocamento, tamanho)
    path = tmp_path / "paragrafo.docx"
    document.save(path)
    (extraido,) = DocxExtractor(path).extract().paragraphs
    return [r for r in extraido.runs if isinstance(r, RawRun)]


def _marcas(runs) -> list[tuple[str, VerticalAlign, bool]]:
    return [(r.text, r.vertical_align, r.vertical_align_inferred) for r in runs]




def test_the_generator_reproduces_the_committed_fixture(tmp_path):
    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_shifted_marks_document().save(regenerated)

    assert (
        DocxExtractor(regenerated).extract().paragraphs
        == DocxExtractor(SHIFTED).extract().paragraphs
    )


def test_the_fixture_has_no_vert_align_at_all():

    import zipfile

    assert b"w:vertAlign" not in zipfile.ZipFile(SHIFTED).read("word/document.xml")


def test_indices_and_charges_become_subscript_and_superscript():

    enunciado = run_docx(SHIFTED).exercises[0].statement.blocks
    reacao = [(b.text, b.vertical_align) for b in enunciado[2:9]]

    assert reacao == [
        ("I. CaO(s) + H", BASE),
        ("2", SUB),
        ("O(ℓ) ⇌ Ca", BASE),
        ("2+", SUP),
        ("(aq) + 2OH", BASE),
        ("−", SUP),
        (" (aq)", BASE),
    ]


def test_the_source_credit_is_not_touched():

    enunciado = run_docx(SHIFTED).exercises[0].statement.blocks
    credito = [(b.text, b.vertical_align) for b in enunciado[10:15]]

    assert credito == [
        ("“", BASE),
        ("Boletim Escolar Imaginário, 2001-02”. ", BASE),
        ("In: ", BASE),
        ("Arquivo de Exemplos", BASE),
        (".", BASE),
    ]


def test_an_alternative_gets_both_marks():
    (a, b) = run_docx(SHIFTED).exercises[0].alternatives

    assert [(x.text, x.vertical_align) for x in a.blocks] == [
        ("o SO", BASE), ("4", SUB), ("2−", SUP),
    ]
    assert [(x.text, x.vertical_align) for x in b.blocks] == [("nenhum", BASE)]




def test_the_minus_of_oh_is_caught_by_the_large_shift():

    (_, reacao, *_) = DocxExtractor(SHIFTED).extract().paragraphs
    (menos,) = [r for r in reacao.runs if r.text == "−"]

    assert (menos.vertical_align, menos.vertical_align_inferred) == (SUP, True)
    origem = docx.Document(str(SHIFTED)).paragraphs[1].runs
    assert (origem[5].text, origem[5].font.size) == ("−", origem[4].font.size)


@pytest.mark.parametrize(
    "deslocamento,esperado",
    [(9, (SUP, True)), (6, (SUP, True)), (5, (BASE, False)), (-6, (SUB, True)), (-5, (BASE, False))],
)
def test_a_large_shift_is_enough_without_a_smaller_font(tmp_path, deslocamento, esperado):

    (_, sinal, _) = _paragrafo(
        tmp_path, ("2OH", None, 28), ("−", deslocamento, 28), (" (aq)", None, 28)
    )

    assert (sinal.vertical_align, sinal.vertical_align_inferred) == esperado


@pytest.mark.parametrize(
    "tamanho,esperado",
    [(16, (SUB, True)), (22, (SUB, True)), (23, (BASE, False)), (28, (BASE, False)), (None, (BASE, False))],
)
def test_a_small_shift_needs_a_visibly_smaller_font(tmp_path, tamanho, esperado):

    (_, indice, _) = _paragrafo(tmp_path, ("H", None, 28), ("2", -1, tamanho), ("O", None, 28))

    assert (indice.vertical_align, indice.vertical_align_inferred) == esperado


@pytest.mark.parametrize("texto,esperado", [("2+", SUP), ("2+ ", SUP), ("abc", SUP), ("abcd", BASE)])
def test_only_a_short_span_is_inferred(tmp_path, texto, esperado):

    (_, trecho, _) = _paragrafo(tmp_path, ("Ca", None, 28), (texto, 5, 16), (" x", None, 28))

    assert trecho.vertical_align is esperado


def test_a_whitespace_span_is_not_inferred(tmp_path):
    (_, espaco, _) = _paragrafo(tmp_path, ("a", None, 28), ("\xa0", 9, 16), ("b", None, 28))

    assert (espaco.vertical_align, espaco.vertical_align_inferred) == (BASE, False)


def test_the_reference_is_the_nearest_text_that_is_not_shifted(tmp_path):

    runs = _paragrafo(
        tmp_path,
        ("In: ", -1, 16),
        ("Arquivo de Exemplos", -2, 24),
        (".", -1, 16),
    )

    assert _marcas(runs) == [
        ("In: ", BASE, False),
        ("Arquivo de Exemplos", BASE, False),
        (".", BASE, False),
    ]


def test_the_reference_skips_blank_runs_and_can_come_after(tmp_path):

    runs = _paragrafo(
        tmp_path,
        ("2", -1, 16),
        (" ", None, None),
        ("O", None, 28),
    )

    assert _marcas(runs)[0] == ("2", SUB, True)


def test_an_explicit_vert_align_wins_and_is_not_inferred(tmp_path):
    document = docx.Document()
    paragraph = document.add_paragraph()
    generate_docx_fixture.add_shifted(paragraph, "Ca", None, 28)
    run = generate_docx_fixture.add_shifted(paragraph, "2", 5, 16)
    run.font.subscript = True
    path = tmp_path / "explicito.docx"
    document.save(path)

    (_, indice) = [r for r in DocxExtractor(path).extract().paragraphs[0].runs]

    assert (indice.vertical_align, indice.vertical_align_inferred) == (SUB, False)


def test_a_run_that_also_holds_an_image_is_inferred_too(tmp_path):

    from io import BytesIO

    document = docx.Document()
    paragraph = document.add_paragraph()
    generate_docx_fixture.add_shifted(paragraph, "Ca", None, 28)
    run = generate_docx_fixture.add_shifted(paragraph, "2+", 5, 16)
    run.add_picture(BytesIO(generate_docx_fixture.PNG_1X1))
    path = tmp_path / "imagem.docx"
    document.save(path)

    texto = [r for r in DocxExtractor(path).extract().paragraphs[0].runs if isinstance(r, RawRun)]

    assert _marcas(texto) == [("Ca", BASE, False), ("2+", SUP, True)]


def test_a_document_without_shifts_is_unchanged():

    runs = [
        r
        for p in DocxExtractor(CHEMISTRY).extract().paragraphs
        for r in p.runs
        if isinstance(r, RawRun)
    ]
    assert not any(r.vertical_align_inferred for r in runs)




def test_each_inferred_mark_is_one_issue():
    primeiro = run_docx(SHIFTED).exercises[0]

    assert primeiro.issues == [
        'marcação de subscrito inferida por heurística, não explícita no documento: '
        '"2" em ". CaO(s) + H[2]O(ℓ) ⇌"',
        'marcação de sobrescrito inferida por heurística, não explícita no documento: '
        '"2+" em "H2O(ℓ) ⇌ Ca[2+](aq) +"',
        'marcação de sobrescrito inferida por heurística, não explícita no documento: '
        '"−" em "2+(aq) + 2OH[−] (aq)"',
        'marcação de subscrito inferida por heurística, não explícita no documento: '
        '"4" em "A) o SO[4]2−"',
        'marcação de sobrescrito inferida por heurística, não explícita no documento: '
        '"2−" em "A) o SO4[2−]"',
    ]


def test_inferred_marks_do_not_lower_the_confidence():

    primeiro, segundo = run_docx(SHIFTED).exercises

    assert primeiro.confidence is Confidence.HIGH
    assert (segundo.confidence, segundo.issues) == (Confidence.HIGH, [])


def test_an_explicit_vert_align_raises_no_issue():
    assert all(e.issues == [] for e in run_docx(CHEMISTRY).exercises)




def test_the_generated_word_writes_them_as_explicit_marks(tmp_path):

    path = tmp_path / "gerado.docx"
    original = run_docx(SHIFTED)

    write_docx(original, path)
    relido = run_docx(path)

    def forma(document):
        return [
            [(b.text, b.vertical_align) for b in part.blocks]
            for e in document.exercises
            for part in (e.statement, *e.alternatives)
        ]

    assert forma(relido) == forma(original)
    assert all(e.issues == [] for e in relido.exercises)


def test_the_screen_controls_work_for_inferred_marks(tmp_path):

    view = build_view(document_to_dict(run_docx(SHIFTED)))
    escolhas = FormattingChoices(view.rows)

    assert escolhas.mark((0, None), "is_superscript") == CHECKED_MARK
    assert escolhas.mark((0, None), "is_subscript") == CHECKED_MARK
    assert escolhas.mark((0, 1), "is_superscript") == UNAVAILABLE_MARK
    assert escolhas.mark((1, None), "is_subscript") == UNAVAILABLE_MARK

    escolhas.toggle((0, None), "is_superscript")
    path = tmp_path / "sem_sobrescrito.docx"
    write_docx(run_docx(SHIFTED), path, strip_formatting=escolhas.strip_formatting())

    fora_da_linha = [
        (r.text, "sup" if r.font.superscript else "sub")
        for p in docx.Document(str(path)).paragraphs
        for r in p.runs
        if r.font.superscript or r.font.subscript
    ]
    assert fora_da_linha == [("2", "sub"), ("4", "sub"), ("2−", "sup")]


def test_the_json_carries_the_inferred_value_and_the_issue():
    payload = json.loads(json.dumps(document_to_dict(run_docx(SHIFTED))))
    primeiro = payload["exercises"][0]

    assert [b["vertical_align"] for b in primeiro["alternatives"][0]["blocks"]] == [
        "baseline", "subscript", "superscript",
    ]
    assert len(primeiro["issues"]) == 5
