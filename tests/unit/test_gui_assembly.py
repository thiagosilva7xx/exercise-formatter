"""Prova montada com vários arquivos: a lógica pura, sem janela.

A sessão guarda os arquivos processados, o "Incluir" de cada exercício e de
cada preâmbulo, e a ordem de exportação — que o usuário reordena e que é a
ordem da prova. Tudo isso fica em ``gui_model.ExamAssembly``; a tela só
desenha e repassa.
"""

from pathlib import Path

import pytest

from exercise_formatter.gui_model import (
    CHECKED_MARK,
    UNAVAILABLE_MARK,
    UNCHECKED_MARK,
    ExamAssembly,
    build_view,
    default_combined_word_name,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _texto(text, bold=False) -> dict:
    return {
        "type": "text",
        "text": text,
        "is_bold": bold,
        "is_italic": False,
        "is_strikethrough": False,
    }


def _prova(path, identifiers, preamble="Cabeçalho", bold_statement=False):

    return build_view(
        {
            "source_path": path,
            "source_format": "docx",
            "exercise_count": len(identifiers),
            "exercises": [
                {
                    "identifier": identifier,
                    "exercise_type": "multiple_choice",
                    "confidence": "high",
                    "issues": [],
                    "statement": {
                        "blocks": [_texto(f"Enunciado {identifier} de {path}", bold=bold_statement)]
                    },
                    "alternatives": [
                        {"label": "A", "blocks": [_texto("sim", bold=True)]},
                        {"label": "B", "blocks": [_texto("não")]},
                    ],
                }
                for identifier in identifiers
            ],
            "preamble": {"blocks": [_texto(preamble)]} if preamble else None,
            "images": {},
        }
    )


def _sessao():

    sessao = ExamAssembly()
    a = sessao.add(_prova("C:/provas/a.docx", ["1", "2", "3"]))
    b = sessao.add(_prova("C:/provas/b.docx", ["1", "2"]))
    return sessao, a, b




def test_each_file_gets_its_own_number():
    sessao, a, b = _sessao()

    assert a != b
    assert sessao.documents() == [a, b]


def test_equal_identifiers_in_different_files_are_different_exercises():
    sessao, a, b = _sessao()

    assert (a, 0) in sessao.export_order() and (b, 0) in sessao.export_order()
    assert sessao.view(a).rows[0].identifier == sessao.view(b).rows[0].identifier == "1"


def test_a_new_file_enters_with_everything_included_at_the_end():
    sessao, a, b = _sessao()

    assert sessao.export_order() == [(a, 0), (a, 1), (a, 2), (b, 0), (b, 1)]


def test_removing_a_file_takes_its_exercises_out():
    sessao, a, b = _sessao()

    sessao.remove(a)

    assert sessao.documents() == [b]
    assert sessao.export_order() == [(b, 0), (b, 1)]


def test_numbers_are_not_reused_after_a_removal():

    sessao, a, b = _sessao()
    sessao.remove(a)

    c = sessao.add(_prova("C:/provas/c.docx", ["1"]))

    assert c not in (a, b)
    assert sessao.export_order() == [(b, 0), (b, 1), (c, 0)]


def test_processing_the_same_file_again_replaces_it_in_place():
    sessao, a, b = _sessao()
    sessao.toggle_included((a, 1))

    de_novo = sessao.add(_prova("C:/provas/a.docx", ["1", "2"]))

    assert de_novo == a
    assert sessao.documents() == [a, b]
    assert sessao.export_order() == [(b, 0), (b, 1), (a, 0), (a, 1)]
    assert len(sessao.view(a).rows) == 2


def test_the_same_file_is_recognized_regardless_of_how_the_path_is_written():
    sessao = ExamAssembly()
    a = sessao.add(_prova("C:/Provas/A.docx", ["1"]))

    assert sessao.find("c:\\provas\\a.docx") == a




def test_exercises_start_included():
    sessao, a, _ = _sessao()

    assert sessao.is_included((a, 0))
    assert sessao.include_mark((a, 0)) == CHECKED_MARK


def test_excluding_takes_the_exercise_out_of_the_order():
    sessao, a, b = _sessao()

    sessao.toggle_included((a, 1))

    assert sessao.include_mark((a, 1)) == UNCHECKED_MARK
    assert sessao.export_order() == [(a, 0), (a, 2), (b, 0), (b, 1)]


def test_including_again_returns_the_exercise_to_its_place():

    sessao, a, b = _sessao()
    sessao.move_up((b, 0))
    ordem = sessao.export_order()

    sessao.toggle_included((a, 1))
    sessao.toggle_included((a, 1))

    assert sessao.export_order() == ordem




def test_moving_up_swaps_with_the_previous_exercise():
    sessao, a, b = _sessao()

    assert sessao.move_up((b, 0)) is True

    assert sessao.export_order() == [(a, 0), (a, 1), (b, 0), (a, 2), (b, 1)]


def test_moving_down_swaps_with_the_next_exercise():
    sessao, a, b = _sessao()

    assert sessao.move_down((a, 0)) is True

    assert sessao.export_order() == [(a, 1), (a, 0), (a, 2), (b, 0), (b, 1)]


def test_the_first_cannot_go_up_and_the_last_cannot_go_down():
    sessao, a, b = _sessao()

    assert sessao.move_up((a, 0)) is False
    assert sessao.move_down((b, 1)) is False
    assert sessao.export_order() == [(a, 0), (a, 1), (a, 2), (b, 0), (b, 1)]


def test_moving_skips_over_excluded_exercises():

    sessao, a, b = _sessao()
    sessao.toggle_included((a, 2))

    sessao.move_up((b, 0))

    assert sessao.export_order() == [(a, 0), (b, 0), (a, 1), (b, 1)]


def test_an_excluded_exercise_cannot_be_moved():
    sessao, a, _ = _sessao()
    sessao.toggle_included((a, 1))

    assert sessao.move_up((a, 1)) is False


def test_the_order_label_shows_the_final_number_and_the_source_file():
    sessao, a, b = _sessao()
    sessao.move_up((b, 0))
    sessao.move_up((b, 0))
    sessao.move_up((b, 0))

    ordem = sessao.export_order()

    assert sessao.order_label(0, ordem[0]) == "1.  Exercício 1 — b.docx"
    assert sessao.order_label(1, ordem[1]) == "2.  Exercício 1 — a.docx"




def test_preambles_start_included_in_navigation_order():
    sessao, a, b = _sessao()

    assert sessao.included_preambles() == [a, b]
    assert sessao.preamble_mark(a) == CHECKED_MARK


def test_a_preamble_can_be_left_out():
    sessao, a, b = _sessao()

    assert sessao.toggle_preamble(a) is True

    assert sessao.included_preambles() == [b]
    assert sessao.preamble_mark(a) == UNCHECKED_MARK


def test_a_file_without_preamble_has_nothing_to_include():
    sessao = ExamAssembly()
    sem = sessao.add(_prova("C:/provas/sem.docx", ["1"], preamble=None))

    assert sessao.toggle_preamble(sem) is False
    assert sessao.preamble_mark(sem) == UNAVAILABLE_MARK
    assert sessao.included_preambles() == []


def test_moving_exercises_does_not_move_the_preambles():
    sessao, a, b = _sessao()

    sessao.move_up((b, 0))
    sessao.move_up((b, 0))
    sessao.move_up((b, 0))

    assert sessao.included_preambles() == [a, b]




def test_there_is_content_while_anything_is_included():
    sessao = ExamAssembly()
    assert sessao.has_content() is False

    a = sessao.add(_prova("C:/provas/a.docx", ["1"]))
    assert sessao.has_content() is True

    sessao.toggle_included((a, 0))
    assert sessao.has_content() is True

    sessao.toggle_preamble(a)
    assert sessao.has_content() is False




def test_formatting_choices_follow_the_exercise_to_its_final_position():

    sessao = ExamAssembly()
    a = sessao.add(_prova("C:/provas/a.docx", ["1", "2"], bold_statement=True))
    b = sessao.add(_prova("C:/provas/b.docx", ["1"], bold_statement=True))

    sessao.choices(b).toggle((0, None), "is_bold")
    sessao.move_up((b, 0))
    sessao.move_up((b, 0))

    assert sessao.strip_formatting() == {(0, None): {"is_bold"}}


def test_equal_identifiers_do_not_share_formatting_choices():
    sessao = ExamAssembly()
    a = sessao.add(_prova("C:/provas/a.docx", ["1"], bold_statement=True))
    b = sessao.add(_prova("C:/provas/b.docx", ["1"], bold_statement=True))

    sessao.choices(a).toggle((0, 0), "is_bold")

    assert sessao.strip_formatting() == {(0, 0): {"is_bold"}}
    assert sessao.choices(b).strip_formatting() == {}


def test_excluded_exercises_do_not_send_formatting_choices():
    sessao, a, b = _sessao()
    sessao.choices(a).toggle((0, 0), "is_bold")

    sessao.toggle_included((a, 0))

    assert sessao.strip_formatting() == {}




def test_one_file_keeps_the_usual_suggested_name():
    assert default_combined_word_name(["C:/provas/a.docx"]) == "a_formatado.docx"


def test_several_files_suggest_a_combined_name():
    nome = default_combined_word_name(["C:/provas/a.docx", "C:/provas/b.docx"])

    assert nome == "prova_montada.docx"
    assert nome not in ("a.docx", "b.docx")


@pytest.mark.parametrize("fixture", ["txt/prova_completa_dot.txt"])
def test_a_real_processed_file(fixture):

    from exercise_formatter.pipeline.json_export import document_to_dict
    from exercise_formatter.pipeline.pipeline import run_file

    sessao = ExamAssembly()
    a = sessao.add(build_view(document_to_dict(run_file(FIXTURES / fixture))))

    assert sessao.export_order() == [(a, 0), (a, 1), (a, 2)]
    assert sessao.included_preambles() == [a]
