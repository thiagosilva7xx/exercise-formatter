"""Eixos da confiança (``experiments/arbitro_llm/structure_axis.py``): leitura e estrutura, só informação. Nada muda em ``Exercise.confidence`` nem em quem o árbitro consulta."""

from __future__ import annotations

from exercise_formatter.parsing.exercise_parser import parse_exercises
from exercise_formatter.parsing.exercise_segmenter import segment_exercises
from arbitro_llm.structure_axis import STRUCTURAL_PREFIXES, axes_of, marker_style

QUESTIONS = "".join(f"Questão {n}\nQual é o valor da expressão {n}?\nA) um\nB) dois\nC) três\nD) quatro\n" for n in range(1, 7))


def _read(text: str):
    return parse_exercises(text, segment_exercises(text))


def _axes(text: str):
    exercises = _read(text)
    return exercises, axes_of(exercises)


def test_numbered_steps_before_a_long_run_of_another_style_are_flagged_and_the_questions_are_not():
    text = "1. Descarte os carbonos de dupla.\n2. Compare os quatro grupos.\n" + QUESTIONS
    exercises, axes = _axes(text)
    steps, questions = exercises[:2], exercises[2:]

    for step in steps:
        flagged = axes[step.position.start_offset]
        assert set(flagged.sinais) >= {"estilo_minoritario", "sem_alternativas", "texto_de_instrucao"} and flagged.estrutura == "baixa"
    new_signals = {"estilo_minoritario", "sem_alternativas", "texto_de_instrucao"}
    assert all(not new_signals & set(axes[q.position.start_offset].sinais) for q in questions)


def test_a_document_with_one_style_flags_nothing():
    exercises, axes = _axes("".join(f"{n}. Calcule o valor da expressão {n}.\nA) um\nB) dois\n" for n in range(1, 7)))

    assert all(a.estrutura == "alta" and not a.sinais for a in axes.values()) and len(axes) == len(exercises)


def test_a_problem_verb_is_not_an_instruction():
    text = "1. Calcule o valor de x.\n2. Determine o valor de y.\n" + QUESTIONS
    exercises, axes = _axes(text)

    assert "texto_de_instrucao" not in axes[exercises[0].position.start_offset].sinais
    assert "texto_de_instrucao" not in axes[exercises[1].position.start_offset].sinais


def test_an_exercise_without_alternatives_is_flagged_only_when_the_others_have_them():
    with_alt = "".join(f"{n}. Qual o valor {n}?\nA) um\nB) dois\n" for n in range(1, 5)) + "5. Qual o valor cinco?\n"
    exercises, axes = _axes(with_alt)
    assert "sem_alternativas" in axes[exercises[4].position.start_offset].sinais
    none = "".join(f"{n}. Qual o valor {n}?\n" for n in range(1, 6))
    assert all("sem_alternativas" not in a.sinais for a in _axes(none)[1].values())


def test_reading_and_structure_are_separate_axes():
    exercises = _read("1. Qual o valor um?\nA) a\nB) b\n2. Qual o valor dois?\nA) a\nB) b\n2. Qual o valor dois de novo?\nA) a\nB) b\n")
    duplicated = [e for e in exercises if e.identifier == "2"]
    duplicated[0].issues.append("posição de subscrito/sobrescrito inferida pela geometria (PDF) em 1 trecho(s): revisar")
    axes = axes_of(exercises)

    first, second = (axes[e.position.start_offset] for e in duplicated)
    assert "numeracao" in first.sinais and first.leitura == "media" and first.avisos_de_leitura == 1
    assert "numeracao" in second.sinais and second.leitura == "alta"
    assert axes[exercises[0].position.start_offset].leitura == "alta"
    assert any(issue.startswith(STRUCTURAL_PREFIXES) for issue in duplicated[0].issues)


def test_computing_the_axes_changes_nothing_in_the_exercises():
    exercises = _read("1. Descarte o que sobrou.\n" + QUESTIONS)
    before = [(e.confidence, tuple(e.issues), e.raw_text) for e in exercises]

    axes_of(exercises)

    assert [(e.confidence, tuple(e.issues), e.raw_text) for e in exercises] == before


def test_marker_style_is_the_index_of_the_pattern():
    assert marker_style("1. texto") == 0 and marker_style("1) texto") == 1 and marker_style("Questão 3") == 3 and marker_style("Exercício 4") == 4
    assert marker_style("Q1. texto") is None and marker_style("texto") is None
