"""Controles de formatação por item: a lógica pura, sem janela.

Cada parte de um exercício (enunciado, alternativa) tem um controle para
negrito, itálico e tachado. O que se decide aqui — se o controle é clicável,
o que ele mostra, a cascata do exercício para as partes e o que vai para o
gerador de Word — fica em ``gui_model``, e é testado sem Tkinter. A tela
(``test_gui.py``) só confere que desenha e repassa isso.
"""

from pathlib import Path

import pytest

from exercise_formatter.gui_model import (
    CHECKED_MARK,
    FORMATTING_FIELDS,
    FORMATTING_LABELS,
    UNAVAILABLE_MARK,
    UNCHECKED_MARK,
    FormattingChoices,
    build_view,
    formatting_in,
)
from exercise_formatter.pipeline.json_export import document_to_dict
from exercise_formatter.pipeline.pipeline import run_file

FIXTURES = Path(__file__).parent.parent / "fixtures"

NEGRITO, ITALICO, TACHADO, SOBRESCRITO, SUBSCRITO = FORMATTING_FIELDS




def _texto(text, bold=False, italic=False, strike=False, vertical="baseline") -> dict:
    return {
        "type": "text",
        "text": text,
        "is_bold": bold,
        "is_italic": italic,
        "is_strikethrough": strike,
        "vertical_align": vertical,
    }


def _exercicio(identifier, statement, alternatives) -> dict:
    return {
        "identifier": identifier,
        "exercise_type": "multiple_choice",
        "confidence": "high",
        "issues": [],
        "statement": {"blocks": statement},
        "alternatives": [
            {"label": label, "blocks": blocks} for label, blocks in alternatives
        ],
    }


def _payload(*exercises) -> dict:
    return {
        "source_path": "prova.docx",
        "source_format": "docx",
        "exercise_count": len(exercises),
        "exercises": list(exercises),
        "preamble": None,
        "images": {},
    }


def _escolhas() -> FormattingChoices:

    view = build_view(
        _payload(
            _exercicio(
                "1",
                [_texto("Leia o "), _texto("texto", bold=True), _texto(" com "), _texto("calma", italic=True)],
                [
                    ("A", [_texto("certa", bold=True)]),
                    ("B", [_texto("errada")]),
                    ("C", [_texto("riscada", strike=True)]),
                    (
                        "D",
                        [
                            _texto("Ca"),
                            _texto("2+", vertical="superscript"),
                            _texto(" e H"),
                            _texto("2", vertical="subscript"),
                            _texto("O"),
                        ],
                    ),
                ],
            ),
            _exercicio(
                "2",
                [_texto("Outro", bold=True)],
                [("A", [_texto("sim", bold=True)]), ("B", [_texto("não")])],
            ),
        )
    )
    return FormattingChoices(view.rows)


ENUNCIADO = (0, None)
ALT_A, ALT_B, ALT_C, ALT_D = (0, 0), (0, 1), (0, 2), (0, 3)




def test_the_fields_are_the_ones_the_word_generator_accepts():

    pytest.importorskip("docx")
    from exercise_formatter.output import docx_writer

    assert FORMATTING_FIELDS == docx_writer.FORMATTING_FIELDS


def test_each_field_has_a_label():
    assert [FORMATTING_LABELS[f] for f in FORMATTING_FIELDS] == [
        "Negrito", "Itálico", "Tachado", "Sobrescrito", "Subscrito",
    ]


def test_the_three_marks_are_different():
    assert len({CHECKED_MARK, UNCHECKED_MARK, UNAVAILABLE_MARK}) == 3




def test_formatting_in_finds_each_kind():
    blocos = [
        _texto("a", bold=True),
        _texto("b", italic=True),
        _texto("c", strike=True),
        _texto("d", vertical="superscript"),
        _texto("e", vertical="subscript"),
    ]

    assert formatting_in(blocos) == frozenset(FORMATTING_FIELDS)


@pytest.mark.parametrize(
    "vertical,esperado",
    [("superscript", {SOBRESCRITO}), ("subscript", {SUBSCRITO}), ("baseline", set())],
)
def test_one_vertical_align_field_becomes_one_control(vertical, esperado):

    assert formatting_in([_texto("2", vertical=vertical)]) == esperado


def test_superscript_and_subscript_in_the_same_part_are_two_controls():

    blocos = [
        _texto("Ca"), _texto("2+", vertical="superscript"),
        _texto(" e H"), _texto("2", vertical="subscript"), _texto("O"),
    ]

    assert formatting_in(blocos) == {SOBRESCRITO, SUBSCRITO}



def test_formatting_in_is_empty_for_plain_text():
    assert formatting_in([_texto("nada")]) == frozenset()


def test_equations_and_images_do_not_count():
    blocos = [
        {"type": "equation", "xml": "<m:oMath/>", "is_display": True},
        {"type": "image", "image": "x.png"},
    ]

    assert formatting_in(blocos) == frozenset()


def test_the_view_carries_the_formatting_of_each_part():
    row = build_view(
        _payload(_exercicio("1", [_texto("t", bold=True)], [("A", [_texto("a", strike=True)])]))
    ).rows[0]

    assert row.statement.formatting == {NEGRITO}
    assert row.alternatives[0].formatting == {TACHADO}




@pytest.mark.parametrize(
    "key,name,esperado",
    [
        (ENUNCIADO, NEGRITO, True),
        (ENUNCIADO, ITALICO, True),
        (ENUNCIADO, TACHADO, False),
        (ALT_A, NEGRITO, True),
        (ALT_A, ITALICO, False),
        (ALT_B, NEGRITO, False),
        (ALT_B, ITALICO, False),
        (ALT_B, TACHADO, False),
        (ALT_C, TACHADO, True),
    ],
)
def test_a_control_is_available_only_where_the_formatting_exists(key, name, esperado):
    assert _escolhas().is_available(key, name) is esperado


def test_the_exercise_control_is_available_if_any_part_has_it():
    escolhas = _escolhas()

    assert escolhas.exercise_available(0) == frozenset(FORMATTING_FIELDS)
    assert escolhas.exercise_available(1) == {NEGRITO}


def test_an_unavailable_control_shows_the_unavailable_mark():

    escolhas = _escolhas()

    assert escolhas.mark(ALT_B, NEGRITO) == UNAVAILABLE_MARK
    assert escolhas.exercise_mark(1, TACHADO) == UNAVAILABLE_MARK


def test_a_txt_document_has_every_control_unavailable():
    view = build_view(document_to_dict(run_file(FIXTURES / "txt" / "prova_completa_dot.txt")))
    escolhas = FormattingChoices(view.rows)

    for exercise, row in enumerate(view.rows):
        assert escolhas.exercise_available(exercise) == frozenset()
        for position in range(1 + len(row.alternatives)):
            key = escolhas.part_key(exercise, position)
            assert all(escolhas.mark(key, n) == UNAVAILABLE_MARK for n in FORMATTING_FIELDS)




def test_available_controls_start_checked():
    escolhas = _escolhas()

    assert escolhas.mark(ENUNCIADO, NEGRITO) == CHECKED_MARK
    assert escolhas.mark(ALT_C, TACHADO) == CHECKED_MARK
    assert escolhas.exercise_mark(0, ITALICO) == CHECKED_MARK


def test_without_any_change_nothing_is_stripped():

    assert _escolhas().strip_formatting() == {}




def test_unchecking_a_part_strips_that_formatting_from_it():
    escolhas = _escolhas()

    assert escolhas.toggle(ALT_A, NEGRITO) is True

    assert escolhas.mark(ALT_A, NEGRITO) == UNCHECKED_MARK
    assert escolhas.strip_formatting() == {ALT_A: {NEGRITO}}


def test_checking_again_restores_it():
    escolhas = _escolhas()

    escolhas.toggle(ALT_A, NEGRITO)
    escolhas.toggle(ALT_A, NEGRITO)

    assert escolhas.mark(ALT_A, NEGRITO) == CHECKED_MARK
    assert escolhas.strip_formatting() == {}


def test_an_unavailable_control_does_not_change():
    escolhas = _escolhas()

    assert escolhas.toggle(ALT_B, NEGRITO) is False

    assert escolhas.mark(ALT_B, NEGRITO) == UNAVAILABLE_MARK
    assert escolhas.strip_formatting() == {}


def test_formats_of_the_same_part_are_independent():
    escolhas = _escolhas()

    escolhas.toggle(ENUNCIADO, ITALICO)

    assert escolhas.mark(ENUNCIADO, NEGRITO) == CHECKED_MARK
    assert escolhas.strip_formatting() == {ENUNCIADO: {ITALICO}}




def test_the_exercise_click_applies_to_every_available_part():
    escolhas = _escolhas()

    assert escolhas.toggle_exercise(0, NEGRITO) is True

    assert escolhas.exercise_mark(0, NEGRITO) == UNCHECKED_MARK
    assert escolhas.mark(ENUNCIADO, NEGRITO) == UNCHECKED_MARK
    assert escolhas.mark(ALT_A, NEGRITO) == UNCHECKED_MARK
    assert escolhas.strip_formatting() == {ENUNCIADO: {NEGRITO}, ALT_A: {NEGRITO}}


def test_the_cascade_leaves_unavailable_parts_alone():
    escolhas = _escolhas()

    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.mark(ALT_B, NEGRITO) == UNAVAILABLE_MARK
    assert escolhas.mark(ALT_C, NEGRITO) == UNAVAILABLE_MARK


def test_the_cascade_touches_only_the_clicked_format():
    escolhas = _escolhas()

    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.mark(ENUNCIADO, ITALICO) == CHECKED_MARK
    assert escolhas.mark(ALT_C, TACHADO) == CHECKED_MARK


def test_the_cascade_stays_inside_its_exercise():
    escolhas = _escolhas()

    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.exercise_mark(1, NEGRITO) == CHECKED_MARK
    assert escolhas.mark((1, None), NEGRITO) == CHECKED_MARK
    assert escolhas.mark((1, 0), NEGRITO) == CHECKED_MARK


def test_an_individual_override_survives_until_the_next_exercise_click():

    escolhas = _escolhas()

    escolhas.toggle_exercise(0, NEGRITO)
    escolhas.toggle(ALT_A, NEGRITO)

    assert escolhas.mark(ALT_A, NEGRITO) == CHECKED_MARK
    assert escolhas.mark(ENUNCIADO, NEGRITO) == UNCHECKED_MARK
    assert escolhas.strip_formatting() == {ENUNCIADO: {NEGRITO}}

    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.mark(ALT_A, NEGRITO) == CHECKED_MARK
    assert escolhas.mark(ENUNCIADO, NEGRITO) == CHECKED_MARK
    assert escolhas.strip_formatting() == {}


def test_the_next_exercise_click_overwrites_a_divergent_override():

    escolhas = _escolhas()

    escolhas.toggle(ENUNCIADO, NEGRITO)
    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.mark(ENUNCIADO, NEGRITO) == UNCHECKED_MARK
    assert escolhas.mark(ALT_A, NEGRITO) == UNCHECKED_MARK

    escolhas.toggle_exercise(0, NEGRITO)

    assert escolhas.mark(ENUNCIADO, NEGRITO) == CHECKED_MARK
    assert escolhas.mark(ALT_A, NEGRITO) == CHECKED_MARK


def test_the_exercise_control_shows_its_own_last_click_not_a_mixed_state():

    escolhas = _escolhas()

    escolhas.toggle(ENUNCIADO, NEGRITO)
    escolhas.toggle(ALT_A, NEGRITO)

    assert escolhas.exercise_mark(0, NEGRITO) == CHECKED_MARK


def test_an_unavailable_exercise_control_does_not_change():
    escolhas = _escolhas()

    assert escolhas.toggle_exercise(1, TACHADO) is False
    assert escolhas.strip_formatting() == {}




@pytest.mark.parametrize(
    "position,esperado", [(0, (3, None)), (1, (3, 0)), (2, (3, 1)), (5, (3, 4))]
)
def test_the_tree_position_maps_to_the_generator_key(position, esperado):

    assert FormattingChoices.part_key(3, position) == esperado




def test_the_mixed_styles_fixture():

    pytest.importorskip("docx")
    view = build_view(document_to_dict(run_file(FIXTURES / "docx" / "test_mixed_styles.docx")))
    escolhas = FormattingChoices(view.rows)

    assert escolhas.exercise_available(0) == {NEGRITO, ITALICO}
    assert escolhas.exercise_available(1) == {TACHADO}
    assert escolhas.exercise_available(2) == frozenset()
    assert escolhas.is_available((0, None), NEGRITO)
    assert escolhas.is_available((0, 1), ITALICO)
    assert escolhas.is_available((1, 1), TACHADO)




def _choices():
    from exercise_formatter.gui_model import FormattingChoices, build_view
    from exercise_formatter.pipeline.json_export import document_to_dict
    from exercise_formatter.pipeline.pipeline import run_file
    from pathlib import Path

    path = Path(__file__).parent.parent / "fixtures" / "docx" / "test_mixed_styles.docx"
    view = build_view(document_to_dict(run_file(path)))
    return FormattingChoices(view.rows)


def test_set_part_puts_a_control_in_a_state_instead_of_inverting_it():
    choices = _choices()
    key = choices.part_key(0, 0)
    assert choices.set_part(key, "is_bold", False) is True and not choices.keeps(key, "is_bold")
    assert choices.set_part(key, "is_bold", False) is False
    assert choices.set_part(key, "is_bold", True) is True and choices.keeps(key, "is_bold")
    assert choices.set_part(key, "is_italic", False) is False
    assert not choices.keeps(key, "is_italic")


def test_parts_of_lists_the_statement_and_the_alternatives_in_order():
    choices = _choices()
    assert choices.parts_of(0) == (choices.part_key(0, 0), choices.part_key(0, 1), choices.part_key(0, 2))
    assert choices.part_key(0, 0) == (0, None) and choices.part_key(0, 2) == (0, 1)


def test_the_short_marks_cover_every_formatting_control():
    from exercise_formatter.gui_model import FORMATTING_FIELDS, FORMATTING_LABELS, FORMATTING_SHORT

    assert set(FORMATTING_SHORT) == set(FORMATTING_FIELDS) == set(FORMATTING_LABELS)
    assert len(set(FORMATTING_SHORT.values())) == len(FORMATTING_SHORT)
