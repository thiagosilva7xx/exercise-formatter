"""Tachado (``w:strike``), da extração ao Word gerado.

O campo segue exatamente o caminho de ``is_bold`` e ``is_italic``: o
extrator lê o run, a ponte leva ao bloco, o JSON o expõe e o gerador o
reescreve. Os testes de cada camada estão juntos porque são a mesma mudança,
como os das imagens.
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402

from exercise_formatter.domain.document import RawRun  # noqa: E402
from exercise_formatter.domain.models import TextBlock  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline.json_export import to_json  # noqa: E402
from exercise_formatter.pipeline.pipeline import run, run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
MIXED = FIXTURES / "docx" / "test_mixed_styles.docx"


def _salvar(tmp_path, montar) -> Path:
    document = docx.Document()
    montar(document)
    path = tmp_path / "entrada.docx"
    document.save(path)
    return path


def _runs(path: Path) -> list:
    return [r for p in DocxExtractor(path).extract().paragraphs for r in p.runs]




def test_a_struck_run_is_extracted_as_strikethrough(tmp_path):
    def montar(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("antes ")
        paragraph.add_run("riscado").font.strike = True
        paragraph.add_run(" depois")

    runs = _runs(_salvar(tmp_path, montar))

    assert [(r.text, r.is_strikethrough) for r in runs] == [
        ("antes ", False),
        ("riscado", True),
        (" depois", False),
    ]


def test_strikethrough_is_independent_of_bold_and_italic(tmp_path):
    def montar(document):
        run = document.add_paragraph().add_run("tudo")
        run.bold = True
        run.italic = True
        run.font.strike = True

    (run,) = _runs(_salvar(tmp_path, montar))

    assert (run.is_bold, run.is_italic, run.is_strikethrough) == (True, True, True)


def test_strikethrough_survives_in_a_run_that_also_holds_an_image(tmp_path):

    import base64
    from io import BytesIO

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )

    def montar(document):
        run = document.add_paragraph().add_run("figura ")
        run.font.strike = True
        run.add_picture(BytesIO(png))

    texto = [r for r in _runs(_salvar(tmp_path, montar)) if isinstance(r, RawRun)]

    assert [(r.text, r.is_strikethrough) for r in texto] == [("figura ", True)]


def test_an_explicit_off_is_not_strikethrough(tmp_path):

    def montar(document):
        document.add_paragraph().add_run("normal").font.strike = False

    (run,) = _runs(_salvar(tmp_path, montar))

    assert run.is_strikethrough is False


def test_double_strikethrough_is_not_read(tmp_path):

    def montar(document):
        document.add_paragraph().add_run("duplo").font.double_strike = True

    (run,) = _runs(_salvar(tmp_path, montar))

    assert run.is_strikethrough is False


def test_strike_inherited_from_a_character_style_is_not_read(tmp_path):

    def montar(document):
        from docx.enum.style import WD_STYLE_TYPE

        estilo = document.styles.add_style("Riscado", WD_STYLE_TYPE.CHARACTER)
        estilo.font.strike = True
        document.add_paragraph().add_run("pelo estilo", style="Riscado")

    (run,) = _runs(_salvar(tmp_path, montar))

    assert run.is_strikethrough is False




def test_the_fixture_alternative_arrives_struck_in_the_domain():

    exercise = run_docx(MIXED).exercises[1]
    (bloco,) = exercise.alternatives[1].blocks

    assert (bloco.text, bloco.is_strikethrough) == ("9", True)


def test_only_the_struck_block_is_marked_in_the_fixture():
    document = run_docx(MIXED)
    blocos = [
        b
        for e in document.exercises
        for bs in [e.statement.blocks, *(a.blocks for a in e.alternatives)]
        for b in bs
        if isinstance(b, TextBlock) and b.is_strikethrough
    ]

    assert [b.text for b in blocos] == ["9"]


def test_json_exposes_strikethrough_next_to_bold_and_italic():
    payload = json.loads(to_json(run_docx(MIXED)))
    (bloco,) = payload["exercises"][1]["alternatives"][1]["blocks"]

    assert bloco == {
        "type": "text",
        "text": "9",
        "is_bold": False,
        "is_italic": False,
        "is_strikethrough": True,
        "vertical_align": "baseline",
    }


def test_txt_never_produces_strikethrough():
    document = run(FIXTURES / "txt" / "prova_completa_dot.txt")
    blocos = [b for e in document.exercises for b in e.statement.blocks]

    assert blocos and not any(b.is_strikethrough for b in blocos)




def test_the_generated_word_keeps_the_strikethrough(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(MIXED), path)

    riscados = [
        r.text for p in docx.Document(str(path)).paragraphs for r in p.runs if r.font.strike
    ]
    assert riscados == ["9"]


def test_the_round_trip_brings_the_strikethrough_back(tmp_path):
    path = tmp_path / "gerado.docx"

    write_docx(run_docx(MIXED), path)

    (bloco,) = run_docx(path).exercises[1].alternatives[1].blocks
    assert (bloco.text, bloco.is_strikethrough) == ("9", True)


def test_a_struck_newline_is_not_taken_for_a_paragraph_break(tmp_path):

    from exercise_formatter.domain.models import (
        ExerciseDocument,
        Preamble,
        SourcePosition,
    )

    posicao = SourcePosition(0, 0, 1, 1)
    documento = ExerciseDocument(
        source_path="x.docx",
        source_format="docx",
        exercises=[],
        preamble=Preamble(
            blocks=[
                TextBlock(text="antes"),
                TextBlock(text="\n", is_strikethrough=True),
                TextBlock(text="depois"),
            ],
            position=posicao,
        ),
    )
    path = tmp_path / "quebra.docx"

    write_docx(documento, path)

    assert len(docx.Document(str(path)).paragraphs) == 1


def test_the_writer_does_not_write_an_explicit_off(tmp_path):

    path = tmp_path / "gerado.docx"

    write_docx(run_docx(MIXED), path)

    xml = docx.Document(str(path)).element.xml
    assert xml.count("w:strike") == 1

