"""A coluna "Problemas" da árvore resume a repetição; o resto não muda.

Um exercício de química pode ter 20 marcas de sobrescrito/subscrito
inferidas, uma mensagem cada. Na célula da árvore isso é ruído: a coluna
mostra "20 marcas de sobrescrito/subscrito inferidas". Mas ``issues`` — no
domínio e no JSON — continua com uma entrada por marca, e o painel de detalhe
do item lista as 20 mensagens completas. Só a **exibição na árvore** resume.
"""

import json
import sys
from pathlib import Path

import pytest

from exercise_formatter.gui_model import (
    build_view,
    summarize_issues,
)
from exercise_formatter.pipeline.json_export import document_to_dict

FIXTURES = Path(__file__).parent.parent / "fixtures"

MARCA = (
    'marcação de {tipo} inferida por heurística, não explícita no documento: '
    '"2" em "H[2]O"'
)
SUMARIO_20 = "20 marcas de sobrescrito/subscrito inferidas"


def _marcas(quantas: int, tipo: str = "subscrito") -> tuple[str, ...]:
    return tuple(MARCA.format(tipo=tipo) for _ in range(quantas))




def test_twenty_repeated_messages_become_one_summary():
    assert summarize_issues(_marcas(20)) == [SUMARIO_20]


def test_superscript_and_subscript_count_together():

    mistas = _marcas(12, "subscrito") + _marcas(8, "sobrescrito")

    assert summarize_issues(mistas) == [SUMARIO_20]


def test_the_count_is_the_number_of_messages():
    assert summarize_issues(_marcas(7)) == ["7 marcas de sobrescrito/subscrito inferidas"]


@pytest.mark.parametrize("quantas", [1, 2])
def test_below_the_threshold_nothing_is_summarized(quantas):

    poucas = _marcas(quantas)

    assert summarize_issues(poucas) == list(poucas)


def test_at_the_threshold_it_summarizes():
    assert summarize_issues(_marcas(3)) == ["3 marcas de sobrescrito/subscrito inferidas"]


def test_varied_issues_are_not_collapsed_into_one_line():

    variados = (
        "contém 2 imagens: o conteúdo das figuras não é lido como texto",
        *_marcas(5),
        "rótulos de alternativa duplicados: A",
    )

    assert summarize_issues(variados) == [
        "contém 2 imagens: o conteúdo das figuras não é lido como texto",
        "5 marcas de sobrescrito/subscrito inferidas",
        "rótulos de alternativa duplicados: A",
    ]


def test_marks_interleaved_with_other_issues_give_one_summary():
    intercalados = (_marcas(1) + ("outra coisa",) + _marcas(2) + ("mais uma",) + _marcas(1))

    assert summarize_issues(intercalados) == [
        "4 marcas de sobrescrito/subscrito inferidas",
        "outra coisa",
        "mais uma",
    ]


def test_many_different_issues_are_never_grouped():

    diferentes = tuple(f"problema número {n}" for n in range(20))

    assert summarize_issues(diferentes) == list(diferentes)


def test_repeated_messages_of_another_type_are_left_alone():

    outras = ("contém imagem: o conteúdo da figura não é lido como texto",) * 5

    assert summarize_issues(outras) == list(outras)


def test_no_issues_is_an_empty_list():
    assert summarize_issues(()) == []


def test_the_input_is_not_changed():
    issues = _marcas(20)

    summarize_issues(issues)

    assert len(issues) == 20




def test_it_recognizes_what_the_parser_really_writes():

    pytest.importorskip("docx")
    from exercise_formatter.pipeline.pipeline import run_docx

    documento = run_docx(FIXTURES / "docx" / "test_shifted_marks.docx")
    (primeiro, segundo) = documento.exercises

    assert len(primeiro.issues) == 5
    assert summarize_issues(tuple(primeiro.issues)) == [
        "5 marcas de sobrescrito/subscrito inferidas"
    ]
    assert segundo.issues == []


def test_the_view_summarizes_only_the_display_not_the_issues():
    pytest.importorskip("docx")
    from exercise_formatter.pipeline.pipeline import run_docx

    documento = run_docx(FIXTURES / "docx" / "test_shifted_marks.docx")
    payload = json.loads(json.dumps(document_to_dict(documento)))

    linha = build_view(payload).rows[0]

    assert linha.issues_text == "5 marcas de sobrescrito/subscrito inferidas"
    assert len(linha.issues) == 5
    assert len(payload["exercises"][0]["issues"]) == 5
    assert "inferida por heurística" in linha.detail
    assert linha.detail.count("• marcação de") == 5



def _prova_com_muitas_marcas(tmp_path) -> Path:

    pytest.importorskip("docx")
    import docx

    sys.path.insert(0, str(FIXTURES))
    try:
        import generate_docx_fixture
    finally:
        sys.path.pop(0)

    document = docx.Document()

    def formula(paragraph, prefixo, indices):
        generate_docx_fixture.add_shifted(paragraph, prefixo, size=28)
        for _ in range(indices):
            generate_docx_fixture.add_shifted(paragraph, "2", position=-1, size=16)
            generate_docx_fixture.add_shifted(paragraph, " H", size=28)

    formula(document.add_paragraph(), "1. Reações com H", 20)
    document.add_paragraph("A) sim")
    document.add_paragraph("B) não")
    formula(document.add_paragraph(), "2. Só com H", 3)
    document.add_paragraph("A) única")
    document.add_paragraph("3. Sem fórmula.")
    document.add_paragraph("A) sim")
    document.add_paragraph("B) não")
    path = tmp_path / "quimica.docx"
    document.save(path)
    return path


def test_the_table_shows_the_summary_and_the_detail_shows_all_twenty(gui_app, tmp_path):
    app = gui_app
    app.open_path(str(_prova_com_muitas_marcas(tmp_path)))
    app.root.update()

    (primeiro, segundo, terceiro) = [app.table.get_children()[i] for i in range(3)]

    assert app.table.set(primeiro, "aviso") == SUMARIO_20
    assert len(app.table.set(primeiro, "aviso")) < 60

    app.table.selection_set(primeiro)
    app.root.update()
    detalhe = app.detail_text.get("1.0", "end-1c")
    assert detalhe.count("• marcação de subscrito inferida por heurística") == 20
    assert SUMARIO_20 not in detalhe

    assert app.table.set(segundo, "aviso") == (
        "poucas alternativas detectadas; 3 marcas de sobrescrito/subscrito inferidas"
    )

    assert app.table.set(terceiro, "aviso") == ""


def test_the_other_columns_and_the_confidence_are_untouched(gui_app, tmp_path):
    app = gui_app
    app.open_path(str(_prova_com_muitas_marcas(tmp_path)))
    primeiro = app.table.get_children()[0]

    assert app.table.set(primeiro, "confianca") == "alta"
    assert app.table.set(primeiro, "tipo") == "múltipla escolha"



FORMULA = (
    "trecho em fonte matemática — extração de PDF não garante ordem nem correção "
    'de fórmulas, revisar manualmente: "vale [𝑥]."'
)


def test_repeated_math_font_messages_become_one_summary():

    assert summarize_issues((FORMULA,) * 96) == ["96 trechos em fonte matemática (revisar as fórmulas)"]


@pytest.mark.parametrize("quantas", [1, 2])
def test_below_the_threshold_math_font_messages_stay(quantas):
    assert summarize_issues((FORMULA,) * quantas) == [FORMULA] * quantas


def test_the_two_kinds_are_summarized_separately_in_place():
    issues = ("identificador duplicado no documento: 1", *(FORMULA,) * 4, *_marcas(3), "contém imagem")

    assert summarize_issues(issues) == [
        "identificador duplicado no documento: 1",
        "4 trechos em fonte matemática (revisar as fórmulas)",
        "3 marcas de sobrescrito/subscrito inferidas",
        "contém imagem",
    ]


def test_the_math_font_prefix_matches_what_the_parser_writes():

    pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import _text_block_lines
    from exercise_formatter.extraction.pdf_reflow import reflow_lines
    from exercise_formatter.domain.document import RichRawDocument
    from exercise_formatter.parsing.docx_parser import parse_docx_document
    from exercise_formatter.pipeline.pipeline import run_file

    from_font = run_file(FIXTURES / "pdf" / "test_image_and_math.pdf").exercises[1].issues
    block = {"lines": [{"spans": [{"text": "1. Vale ", "font": "DejaVuSerif"}, {"text": "𝑐𝑚𝑠", "font": "DejaVuSerif"}]}]}
    [exercise], _ = parse_docx_document(RichRawDocument("x.pdf", reflow_lines(_text_block_lines(block))))

    for issues in (from_font, exercise.issues):
        math = [i for i in issues if "fonte matemática" in i]
        assert math and summarize_issues(tuple(math) * 3)[0].startswith("3 trechos em fonte matemática")
