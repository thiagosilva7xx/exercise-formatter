"""Sobrescrito e subscrito (``w:vertAlign``), da extração ao Word gerado.

O mesmo caminho do tachado, com uma diferença de modelo: no domínio é um
campo só, ``vertical_align``, porque um trecho é sobrescrito **ou**
subscrito, nunca os dois. O pedido de remoção, por outro lado, tem um nome
para cada um (``is_superscript``/``is_subscript``): um item pode ter os dois
em trechos diferentes ("Ca²⁺ e H₂O"), e tirar um não obriga a tirar o outro.

A origem é ``test_chemistry.docx``: fórmulas químicas escritas como texto
comum, que já eram extraídas e pesquisáveis — o que se perdia era a marcação
vertical ("H2O" em vez de "H₂O").
"""

import base64
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402

from exercise_formatter.domain.document import RawRun  # noqa: E402
from exercise_formatter.domain.models import (  # noqa: E402
    ExerciseDocument,
    Preamble,
    SourcePosition,
    TextBlock,
    VerticalAlign,
)
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import to_json  # noqa: E402
from exercise_formatter.pipeline.pipeline import run, run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
CHEMISTRY = FIXTURES / "docx" / "test_chemistry.docx"
MIXED = FIXTURES / "docx" / "test_mixed_styles.docx"

BASE, SUP, SUB = VerticalAlign.BASELINE, VerticalAlign.SUPERSCRIPT, VerticalAlign.SUBSCRIPT

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def _salvar(tmp_path, montar) -> Path:
    document = docx.Document()
    montar(document)
    path = tmp_path / "entrada.docx"
    document.save(path)
    return path


def _runs(path: Path) -> list:
    return [r for p in DocxExtractor(path).extract().paragraphs for r in p.runs]


def _vertical(blocks) -> list[tuple[str, VerticalAlign]]:
    return [(b.text, b.vertical_align) for b in blocks]


def _gerados(path: Path) -> list[tuple[str, str]]:

    resultado = []
    for paragraph in docx.Document(str(path)).paragraphs:
        for run in paragraph.runs:
            if run.font.superscript:
                resultado.append((run.text, "sup"))
            elif run.font.subscript:
                resultado.append((run.text, "sub"))
    return resultado




def test_a_text_block_is_on_the_baseline_by_default():
    assert TextBlock(text="x").vertical_align is BASE
    assert RawRun(text="x").vertical_align is BASE


def test_the_values_are_the_ones_word_writes():

    assert [v.value for v in VerticalAlign] == ["baseline", "superscript", "subscript"]




def test_superscript_and_subscript_runs_are_extracted(tmp_path):
    def montar(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("H")
        paragraph.add_run("2").font.subscript = True
        paragraph.add_run("O e Ca")
        paragraph.add_run("2+").font.superscript = True

    runs = _runs(_salvar(tmp_path, montar))

    assert [(r.text, r.vertical_align) for r in runs] == [
        ("H", BASE), ("2", SUB), ("O e Ca", BASE), ("2+", SUP),
    ]


def test_vertical_align_is_independent_of_the_other_formatting(tmp_path):
    def montar(document):
        run = document.add_paragraph().add_run("3")
        run.bold = True
        run.italic = True
        run.font.strike = True
        run.font.subscript = True

    (run,) = _runs(_salvar(tmp_path, montar))

    assert (run.is_bold, run.is_italic, run.is_strikethrough, run.vertical_align) == (
        True, True, True, SUB,
    )


@pytest.mark.parametrize("campo,esperado", [("superscript", SUP), ("subscript", SUB)])
def test_vertical_align_survives_in_a_run_that_also_holds_an_image(tmp_path, campo, esperado):

    from io import BytesIO

    def montar(document):
        run = document.add_paragraph().add_run("figura 1")
        setattr(run.font, campo, True)
        run.add_picture(BytesIO(PNG))

    texto = [r for r in _runs(_salvar(tmp_path, montar)) if isinstance(r, RawRun)]

    assert [(r.text, r.vertical_align) for r in texto] == [("figura 1", esperado)]


def test_an_explicit_baseline_is_on_the_baseline(tmp_path):

    def montar(document):
        run = document.add_paragraph().add_run("normal")
        run._r.get_or_add_rPr().append(parse_xml(f'<w:vertAlign {nsdecls("w")} w:val="baseline"/>'))

    (run,) = _runs(_salvar(tmp_path, montar))

    assert run.vertical_align is BASE


def test_vertical_align_inherited_from_a_character_style_is_not_read(tmp_path):

    def montar(document):
        from docx.enum.style import WD_STYLE_TYPE

        estilo = document.styles.add_style("Expoente", WD_STYLE_TYPE.CHARACTER)
        estilo.font.superscript = True
        document.add_paragraph().add_run("2", style="Expoente")

    (run,) = _runs(_salvar(tmp_path, montar))

    assert run.vertical_align is BASE


def test_slightly_raised_text_of_the_same_size_is_not_superscript(tmp_path):

    def montar(document):
        run = document.add_paragraph().add_run("2")
        run._r.get_or_add_rPr().append(parse_xml(f'<w:position {nsdecls("w")} w:val="2"/>'))

    (run,) = _runs(_salvar(tmp_path, montar))

    assert (run.vertical_align, run.vertical_align_inferred) == (BASE, False)




def test_the_generator_reproduces_the_committed_fixture(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_chemistry_document().save(regenerated)

    assert (
        DocxExtractor(regenerated).extract().paragraphs
        == DocxExtractor(CHEMISTRY).extract().paragraphs
    )


def test_superscript_and_subscript_mixed_in_one_statement():

    (primeiro, _) = run_docx(CHEMISTRY).exercises

    assert _vertical(primeiro.statement.blocks) == [
        ("A cal virgem (CaO) reage com a água: CaO + H", BASE),
        ("2", SUB),
        ("O → Ca(OH)", BASE),
        ("2", SUB),
        (", que se dissocia em Ca", BASE),
        ("2+", SUP),
        (" e 2 OH", BASE),
        ("-", SUP),
        (". Qual é o número de oxidação do cálcio no íon formado?", BASE),
    ]


def test_the_plain_alternatives_stay_on_the_baseline():
    (primeiro, segundo) = run_docx(CHEMISTRY).exercises

    for alternativa in (*primeiro.alternatives, segundo.alternatives[3]):
        assert {b.vertical_align for b in alternativa.blocks} == {BASE}, alternativa.label


def test_bold_and_vertical_align_arrive_together():

    carbonato = run_docx(CHEMISTRY).exercises[1].alternatives[1]

    assert [(b.text, b.is_bold, b.vertical_align) for b in carbonato.blocks] == [
        ("CO", True, BASE), ("3", True, SUB), ("2-", True, SUP),
    ]


def test_the_text_itself_is_not_changed():

    carbonato = run_docx(CHEMISTRY).exercises[1].alternatives[1]

    assert "".join(b.text for b in carbonato.blocks) == "CO32-"


def test_json_exposes_the_vertical_align_value():
    payload = json.loads(to_json(run_docx(CHEMISTRY)))
    blocos = payload["exercises"][1]["alternatives"][1]["blocks"]

    assert [(b["text"], b["vertical_align"]) for b in blocos] == [
        ("CO", "baseline"), ("3", "subscript"), ("2-", "superscript"),
    ]


def test_txt_never_leaves_the_baseline():
    document = run(FIXTURES / "txt" / "prova_completa_dot.txt")

    blocos = [
        b
        for e in document.exercises
        for part in (e.statement, *e.alternatives)
        for b in part.blocks
    ]
    assert blocos and {b.vertical_align for b in blocos} == {BASE}




TODOS = [
    ("2", "sub"), ("2", "sub"), ("2+", "sup"), ("-", "sup"),
    ("3", "sub"), ("2+", "sup"),
    ("2", "sub"),
    ("3", "sub"), ("2-", "sup"),
    ("2", "sub"), ("3", "sub"),
]


def test_the_generated_word_keeps_superscript_and_subscript(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(CHEMISTRY), path)

    assert _gerados(path) == TODOS


@pytest.mark.parametrize("colunas", [1, 2])
def test_the_round_trip_brings_the_marks_back(tmp_path, colunas):

    original = run_docx(CHEMISTRY)
    path = tmp_path / "gerado.docx"

    write_docx(original, path, ExamLayout(columns=colunas))
    relido = run_docx(path)

    def forma(document):
        return [
            [(b.text, b.is_bold, b.vertical_align) for b in part.blocks]
            for e in document.exercises
            for part in (e.statement, *e.alternatives)
        ]

    assert forma(relido) == forma(original)


def test_a_superscript_newline_is_not_taken_for_a_paragraph_break(tmp_path):

    documento = ExerciseDocument(
        source_path="x.docx",
        source_format="docx",
        exercises=[],
        preamble=Preamble(
            blocks=[
                TextBlock(text="antes"),
                TextBlock(text="\n", vertical_align=SUP),
                TextBlock(text="depois"),
            ],
            position=SourcePosition(0, 0, 1, 1),
        ),
    )
    path = tmp_path / "quebra.docx"

    write_docx(documento, path)

    assert len(docx.Document(str(path)).paragraphs) == 1


def test_a_document_without_them_gets_no_vert_align(tmp_path):

    path = tmp_path / "gerado.docx"

    write_docx(run_docx(MIXED), path)

    assert docx.Document(str(path)).element.body.findall(".//" + qn("w:vertAlign")) == []




def test_removing_superscript_keeps_the_subscript_of_the_same_item(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(CHEMISTRY), path, strip_formatting={(0, None): {"is_superscript"}})

    assert _gerados(path) == TODOS[:2] + TODOS[4:]


def test_removing_subscript_keeps_the_superscript_of_the_same_item(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(CHEMISTRY), path, strip_formatting={(1, 1): {"is_subscript"}})

    carbonato = run_docx(path).exercises[1].alternatives[1]
    assert [(b.text, b.is_bold, b.vertical_align) for b in carbonato.blocks] == [
        ("CO", True, BASE), ("3", True, BASE), ("2-", True, SUP),
    ]


def test_removing_bold_keeps_the_vertical_align(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(CHEMISTRY), path, strip_formatting={(1, 1): {"is_bold"}})

    carbonato = run_docx(path).exercises[1].alternatives[1]
    assert [(b.text, b.is_bold, b.vertical_align) for b in carbonato.blocks] == [
        ("CO", False, BASE), ("3", False, SUB), ("2-", False, SUP),
    ]


def test_removing_what_the_item_does_not_have_changes_nothing(tmp_path):

    sem, com = tmp_path / "sem.docx", tmp_path / "com.docx"

    write_docx(run_docx(CHEMISTRY), sem)
    write_docx(
        run_docx(CHEMISTRY), com, strip_formatting={(0, 0): {"is_superscript", "is_subscript"}}
    )

    assert docx.Document(str(com)).element.body.xml == docx.Document(str(sem)).element.body.xml


def test_an_unknown_name_is_still_an_error(tmp_path):
    with pytest.raises(ValueError, match="is_superscript, is_subscript"):
        write_docx(
            run_docx(CHEMISTRY), tmp_path / "x.docx", strip_formatting={(0, None): {"is_exponent"}}
        )
    assert not (tmp_path / "x.docx").exists()
