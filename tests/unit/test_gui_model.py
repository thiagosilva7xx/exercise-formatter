"""Lógica pura da interface gráfica (``gui_model``): roda sem janela.

Os dados vêm de ``document_to_dict`` sobre os fixtures reais, o mesmo
caminho que a GUI percorre ao processar um arquivo.
"""

import re
from pathlib import Path

import pytest

from exercise_formatter.gui_model import (
    COLUMN_CHOICES,
    CONFIDENCE_STYLES,
    DISPLAY_EQUATION_PLACEHOLDER,
    EQUATION_PLACEHOLDER,
    PREVIEW_LIMIT,
    blocks_text,
    block_text,
    build_view,
    columns_from_choice,
    confidence_label,
    count_equations,
    default_export_name,
    default_word_name,
    exercise_type_label,
    preview,
    summary_text,
)
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.pipeline import run_file

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
DOCX_FIXTURES = Path(__file__).parent.parent / "fixtures" / "docx"
ALL_TXT = sorted(p.name for p in FIXTURES.glob("*.txt"))


def _view(path):
    return build_view(document_to_dict(run_file(path)))


def _rgb(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))


def _luminance(color: str) -> float:
    def channel(value: int) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)




def test_each_confidence_has_a_distinct_color():
    backgrounds = {level: CONFIDENCE_STYLES[level].background for level in ("high", "medium", "low")}

    assert len(set(backgrounds.values())) == 3


def test_colors_are_valid_hex_values():
    for style in CONFIDENCE_STYLES.values():
        assert re.fullmatch(r"#[0-9a-f]{6}", style.background)
        assert re.fullmatch(r"#[0-9a-f]{6}", style.foreground)


def test_high_is_green_medium_is_yellow_low_is_red():
    high_r, high_g, high_b = _rgb(CONFIDENCE_STYLES["high"].background)
    medium_r, medium_g, medium_b = _rgb(CONFIDENCE_STYLES["medium"].background)
    low_r, low_g, low_b = _rgb(CONFIDENCE_STYLES["low"].background)

    assert high_g > high_r and high_g > high_b
    assert medium_r > medium_b and medium_g > medium_b and abs(medium_r - medium_g) < 40
    assert low_r > low_g and low_r > low_b


@pytest.mark.parametrize("level", ["high", "medium", "low"])
def test_text_stays_readable_on_each_color(level):

    style = CONFIDENCE_STYLES[level]

    assert _contrast(style.background, style.foreground) >= 4.5


def test_the_styles_cover_exactly_the_three_confidence_levels():
    assert set(CONFIDENCE_STYLES) == {"high", "medium", "low"}


def test_labels_are_in_portuguese_and_unknown_values_pass_through():
    assert [confidence_label(c) for c in ("high", "medium", "low")] == ["alta", "média", "baixa"]
    assert confidence_label("novo") == "novo"
    assert exercise_type_label("multiple_choice") == "múltipla escolha"
    assert exercise_type_label("open") == "discursiva"
    assert exercise_type_label("verdadeiro_falso") == "verdadeiro_falso"




def test_text_block_shows_its_text():
    assert block_text({"type": "text", "text": "Olá", "is_bold": True, "is_italic": False}) == "Olá"


def test_equation_block_is_a_text_placeholder_not_xml():
    block = {"type": "equation", "xml": "<m:oMath/>", "is_display": False}

    assert block_text(block) == EQUATION_PLACEHOLDER == "[equação]"
    assert "<m:" not in block_text(block)


def test_display_equation_is_told_apart():
    block = {"type": "equation", "xml": "<m:oMathPara/>", "is_display": True}

    assert block_text(block) == DISPLAY_EQUATION_PLACEHOLDER


def test_unknown_block_type_is_shown_instead_of_dropped():
    assert "desconhecido" in block_text({"type": "imagem"})
    assert "imagem" in block_text({"type": "imagem"})


def test_blocks_are_joined_in_order():
    blocks = [
        {"type": "text", "text": "Calcule "},
        {"type": "equation", "xml": "<m:oMath/>", "is_display": False},
        {"type": "text", "text": " agora."},
    ]

    assert blocks_text(blocks) == "Calcule [equação] agora."




def test_preview_collapses_line_breaks_and_repeated_spaces():
    assert preview("linha um\n\nlinha   dois\tfim") == "linha um linha dois fim"


def test_preview_of_a_short_text_is_unchanged():
    assert preview("Texto curto.") == "Texto curto."


def test_preview_truncates_with_an_ellipsis_within_the_limit():
    result = preview("palavra " * 40)

    assert len(result) <= PREVIEW_LIMIT
    assert result.endswith("…")


def test_preview_of_an_empty_text_is_empty():
    assert preview("") == ""
    assert preview("  \n ") == ""




def test_one_row_per_exercise_with_identifier_and_type():
    view = _view(FIXTURES / "prova_completa_dot.txt")

    assert [r.identifier for r in view.rows] == ["1", "2", "3"]
    assert all(r.type_label == "múltipla escolha" for r in view.rows)
    assert all(r.confidence == "high" and r.confidence_label == "alta" for r in view.rows)


def test_open_exercises_are_labeled_as_such():
    view = _view(FIXTURES / "prova_discursiva.txt")

    assert all(r.type_label == "discursiva" for r in view.rows)
    assert all(r.alternatives == () for r in view.rows)


def test_each_exercise_shows_its_statement_and_alternatives():
    row = _view(FIXTURES / "prova_completa_dot.txt").rows[0]

    assert row.statement.label == "Enunciado"
    assert row.statement.full_text == "Qual é o maior bioma brasileiro em extensão territorial?"
    assert [a.label for a in row.alternatives] == ["A)", "B)", "C)", "D)", "E)"]
    assert row.alternatives[1].full_text == "Amazônia"


def test_issues_are_visible_on_the_row_and_in_the_detail():
    row = _view(FIXTURES / "alternativa_duplicada.txt").rows[0]

    assert row.confidence == "low"
    assert "rótulos de alternativa duplicados" in row.issues_text
    assert len(row.issues) == 2
    assert "Problemas identificados:" in row.detail
    for issue in row.issues:
        assert f"• {issue}" in row.detail


def test_an_exercise_without_issues_has_no_problems_section():
    row = _view(FIXTURES / "prova_completa_dot.txt").rows[0]

    assert row.issues == ()
    assert row.issues_text == ""
    assert "Problemas" not in row.detail


def test_confidence_drives_the_row_color():
    rows = _view(FIXTURES / "alternativa_duplicada.txt").rows

    assert rows[0].confidence == "low" and CONFIDENCE_STYLES[rows[0].confidence].background == CONFIDENCE_STYLES["low"].background
    assert rows[1].confidence == "high" and CONFIDENCE_STYLES[rows[1].confidence].background == CONFIDENCE_STYLES["high"].background


def test_preamble_is_exposed_separately_from_the_exercises():
    view = _view(FIXTURES / "prova_completa_dot.txt")

    assert view.preamble_text.startswith("COLÉGIO ESTADUAL MONTEIRO LOBATO")
    assert "Não é permitido o uso de calculadora." in view.preamble_text
    assert "COLÉGIO" not in view.rows[0].detail


def test_document_without_preamble_has_none():
    assert _view(FIXTURES / "numeracao_paren_tres.txt").preamble_text is None


def test_document_without_exercises_shows_all_its_text_in_the_preamble():
    view = _view(FIXTURES / "sem_exercicios.txt")

    assert view.rows == ()
    assert "AVISO IMPORTANTE AOS ALUNOS" in view.preamble_text
    assert view.summary == "Nenhum exercício identificado."


def test_summary_counts_exercises_by_confidence():
    view = _view(FIXTURES / "alternativa_duplicada.txt")

    assert view.summary == "2 exercício(s): 1 alta, 0 média, 1 baixa (confiança)"
    assert summary_text(()) == "Nenhum exercício identificado."


def test_a_txt_never_asks_for_the_numbering_hint():

    assert _view(FIXTURES / "sem_exercicios.txt").show_numbering_hint is False
    assert _view(FIXTURES / "prova_completa_dot.txt").show_numbering_hint is False


def test_source_information_is_carried():
    view = _view(FIXTURES / "numbered_dot.txt")

    assert view.source_format == "txt"
    assert view.source_path.endswith("numbered_dot.txt")




@pytest.mark.parametrize("filename", ALL_TXT)
def test_the_view_keeps_every_exercise_and_all_of_its_text(filename):

    payload = document_to_dict(run_file(FIXTURES / filename))
    view = build_view(payload)

    assert len(view.rows) == payload["exercise_count"]
    for row, exercise in zip(view.rows, payload["exercises"]):
        assert row.statement.full_text == blocks_text(exercise["statement"]["blocks"])
        assert [a.full_text for a in row.alternatives] == [
            blocks_text(a["blocks"]) for a in exercise["alternatives"]
        ]
        assert list(row.issues) == exercise["issues"]
        assert row.statement.full_text in row.detail
    if payload["preamble"]:
        assert view.preamble_text == blocks_text(payload["preamble"]["blocks"])


def test_the_preview_is_shortened_but_the_full_text_is_not():
    long_text = "Este é um enunciado muito longo. " * 12
    payload = {
        "source_path": "x.txt",
        "source_format": "txt",
        "exercise_count": 1,
        "preamble": None,
        "exercises": [
            {
                "identifier": "1",
                "exercise_type": "open",
                "confidence": "high",
                "issues": [],
                "statement": {"blocks": [{"type": "text", "text": long_text}]},
                "alternatives": [],
            }
        ],
    }

    row = build_view(payload).rows[0]

    assert row.statement.preview.endswith("…")
    assert len(row.statement.preview) <= PREVIEW_LIMIT
    assert row.statement.full_text == long_text
    assert long_text in row.detail




def test_equations_appear_as_placeholders_in_the_view():
    pytest.importorskip("docx")

    view = _view(DOCX_FIXTURES / "test_math.docx")
    first, second = view.rows

    assert first.statement.full_text == "Qual é o valor de [equação] quando x = 3?"
    assert [a.full_text for a in first.alternatives] == ["[equação]", "[equação] do total"]
    assert second.statement.full_text == "Resolva a equação:\n[equação em destaque]"
    assert view.preamble_text == "PROVA DE MATEMÁTICA\nUse a fórmula [equação] quando necessário."


def test_no_equation_xml_leaks_into_the_view():
    pytest.importorskip("docx")

    view = _view(DOCX_FIXTURES / "test_math.docx")
    everything = [view.preamble_text or ""]
    for row in view.rows:
        everything += [row.detail, row.statement.preview, row.statement.full_text, row.issues_text]
        for alternative in row.alternatives:
            everything += [alternative.preview, alternative.full_text]

    assert not any("<m:" in text or "xmlns" in text for text in everything)


def test_count_equations_covers_preamble_statements_and_alternatives():
    pytest.importorskip("docx")

    payload = document_to_dict(run_file(DOCX_FIXTURES / "test_math.docx"))

    assert count_equations(payload) == 5


def test_count_equations_is_zero_for_a_txt():
    assert count_equations(document_to_dict(run_file(FIXTURES / "prova_completa_dot.txt"))) == 0




def test_docx_without_exercises_asks_for_the_numbering_hint():
    pytest.importorskip("docx")

    view = _view(DOCX_FIXTURES / "test_formatting.docx")

    assert view.rows == ()
    assert view.show_numbering_hint is True


def test_docx_with_exercises_does_not_ask_for_the_hint():
    pytest.importorskip("docx")

    assert _view(DOCX_FIXTURES / "test_exam.docx").show_numbering_hint is False




@pytest.mark.parametrize(
    "source,expected",
    [
        ("prova.txt", "prova.json"),
        ("prova.docx", "prova.json"),
        ("C:\\Users\\prof\\Documentos\\Prova de Física.docx", "Prova de Física.json"),
        ("/home/prof/prova.v2.docx", "prova.v2.json"),
    ],
)
def test_default_export_name_swaps_the_extension(source, expected):
    assert default_export_name(source) == expected


@pytest.mark.parametrize(
    "source,expected",
    [
        ("prova.txt", "prova_formatado.docx"),
        ("C:\\Users\\prof\\Documentos\\Prova de Física.docx", "Prova de Física_formatado.docx"),
        ("/home/prof/prova.v2.docx", "prova.v2_formatado.docx"),
    ],
)
def test_default_word_name_adds_a_suffix(source, expected):
    assert default_word_name(source) == expected


def test_the_suggested_word_name_is_never_the_source_itself():

    source = "prova.docx"

    assert default_word_name(source) != source




def test_the_column_choices_are_one_and_two():
    assert COLUMN_CHOICES == ("1 coluna", "2 colunas")


@pytest.mark.parametrize("choice,expected", [("1 coluna", 1), ("2 colunas", 2)])
def test_columns_from_choice_reads_the_label(choice, expected):
    assert columns_from_choice(choice) == expected


def test_the_default_choice_is_one_column():
    assert columns_from_choice(COLUMN_CHOICES[0]) == 1


@pytest.mark.parametrize("choice", ["", "3 colunas", "1", "uma coluna", None])
def test_an_unknown_column_choice_is_an_error(choice):

    with pytest.raises(ValueError, match="colunas desconhecida"):
        columns_from_choice(choice)
