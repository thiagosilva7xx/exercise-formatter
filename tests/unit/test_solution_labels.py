"""Rótulos de solução: "Resposta da questão N:" abre a solução da questão N em qualquer lugar do documento, e
"GABARITO N" só em sequência (3 ou mais). A linha "Gabarito" logo antes do primeiro rótulo vira o título do gabarito:
sai do fim do último enunciado e, depois dela, um bloco "Questão N" que repete o número de um enunciado ainda sem
resposta é solução; a numeração que recomeça depois do gabarito volta a ser enunciado. DOCX e PDF sintéticos."""

from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

LETTERS = "ABCDE"


def _numbered(document, count=3, start=1, what="soma"):
    for n in range(start, start + count):
        document.add_paragraph(f"{n}. (Enem 2020) Quanto vale a {what} de {n} com {n + 1}?")
        for letter, value in zip("abcde", range(n, n + 5)):
            document.add_paragraph(f"{letter}) {value}")


def _answers(document, count=3, extra=None):
    for n in range(1, count + 1):
        document.add_paragraph(f"Resposta da questão {n}:\n [{LETTERS[n]}]")
        document.add_paragraph(f"Basta somar {n} com {n + 1}.")
        if extra and n in extra:
            document.add_paragraph(extra[n])


def _bold(document, text):
    document.add_paragraph().add_run(text).bold = True


def _read(tmp_path, document):
    path = tmp_path / "lista.docx"
    document.save(path)
    return run_file(path)


def _kinds(result):
    return [(e.identifier, e.kind.value) for e in result.exercises]


def test_each_answer_label_opens_a_solution_and_the_key_title_leaves_the_last_statement(tmp_path):
    document = docx.Document()
    _numbered(document)
    _bold(document, "Gabarito:")
    _answers(document)

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "statement") for n in (1, 2, 3)] + [(str(n), "solution") for n in (1, 2, 3)]
    assert [len(e.alternatives) for e in result.exercises] == [5, 5, 5, 0, 0, 0]
    assert "Gabarito" not in result.exercises[2].raw_text and "Resposta" not in result.exercises[2].raw_text
    assert [(s.title, s.kind.value) for s in result.sections] == [("Gabarito:", "solution")]
    assert "Basta somar 1 com 2." in result.exercises[3].raw_text
    assert all(e.confidence.value == "high" for e in result.exercises)


def test_a_single_answer_label_is_enough(tmp_path):
    document = docx.Document()
    _numbered(document, count=1)
    _bold(document, "Gabarito:")
    _answers(document, count=1)

    assert _kinds(_read(tmp_path, document)) == [("1", "statement"), ("1", "solution")]


def test_a_document_of_answer_labels_only_has_no_exercises(tmp_path):
    document = docx.Document()
    _bold(document, "GABARITO ÁREAS DE FIGURAS PLANAS")
    _answers(document)

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "solution") for n in (1, 2, 3)]
    assert [s.title for s in result.sections] == ["GABARITO ÁREAS DE FIGURAS PLANAS"]
    assert result.preamble is None


def test_a_number_that_opens_a_line_inside_a_solution_is_not_an_exercise(tmp_path):
    document = docx.Document()
    _numbered(document)
    _bold(document, "Gabarito:")
    _answers(document, extra={1: "362880.", 2: "3. Ou seja, o total é 12."})

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "statement") for n in (1, 2, 3)] + [(str(n), "solution") for n in (1, 2, 3)]
    assert "362880." in result.exercises[3].raw_text and "3. Ou seja, o total é 12." in result.exercises[4].raw_text


def test_the_list_of_the_next_chapter_is_read_as_statements_again(tmp_path):
    document = docx.Document()
    _numbered(document)
    _bold(document, "Gabarito:")
    _answers(document)
    _numbered(document, what="diferença")
    _bold(document, "Gabarito:")
    _answers(document)

    result = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(result)] == ["statement"] * 3 + ["solution"] * 3 + ["statement"] * 3 + ["solution"] * 3
    assert [len(e.alternatives) for e in result.exercises] == [5, 5, 5, 0, 0, 0, 5, 5, 5, 0, 0, 0]


def test_a_sentence_about_the_answer_inside_a_solution_is_not_a_section(tmp_path):
    document = docx.Document()
    _numbered(document)
    _bold(document, "Gabarito:")
    for n in range(1, 4):
        document.add_paragraph(f"Resposta da questão {n}:\n [{LETTERS[n]}]")
        _bold(document, "Portanto, a resposta é dada por")
    _bold(document, "Resposta correta A")

    result = _read(tmp_path, document)

    assert [s.title for s in result.sections] == ["Gabarito:"]
    assert "Resposta correta A" in result.exercises[-1].raw_text


def _labelled_questions(document, numbers):
    for n in numbers:
        document.add_paragraph(f"QUESTÃO {n}")
        document.add_paragraph(f"Determine a soma de {n} com {n + 1} e justifique.")


def test_after_the_key_title_a_repeated_question_number_is_its_solution(tmp_path):
    document = docx.Document()
    _labelled_questions(document, range(1, 6))
    _bold(document, "GABARITO DAS QUESTÕES OBJETIVAS")
    table = document.add_table(rows=1, cols=2)
    for n, cell in enumerate(table.rows[0].cells, start=1):
        cell.text = f"QUESTÃO {n:02d}:"
        cell.add_paragraph(LETTERS[n])
    _bold(document, "GABARITO DAS QUESTÕES ABERTAS")
    for n in (3, 5):
        document.add_paragraph(f"QUESTÃO {n}")
        document.add_paragraph(f"A soma é {2 * n + 1}: basta somar os dois números.")

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "statement") for n in range(1, 6)] + [
        ("01", "solution"), ("02", "solution"), ("3", "solution"), ("5", "solution")]
    assert [s.title for s in result.sections] == ["GABARITO DAS QUESTÕES OBJETIVAS", "GABARITO DAS QUESTÕES ABERTAS"]


def test_after_the_key_a_number_already_answered_or_beyond_the_statements_is_a_new_exercise(tmp_path):
    document = docx.Document()
    _labelled_questions(document, range(1, 4))
    _bold(document, "Gabarito")
    for n in range(1, 4):
        document.add_paragraph(f"Questão {n}: {LETTERS[n]}")
    _labelled_questions(document, (1, 2))
    again = _read(tmp_path, document)

    document = docx.Document()
    _labelled_questions(document, range(1, 4))
    _bold(document, "Gabarito")
    for n in range(1, 4):
        document.add_paragraph(f"Questão {n}: {LETTERS[n]}")
    _labelled_questions(document, (4, 5))
    beyond = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(again)] == ["statement"] * 3 + ["solution"] * 3 + ["statement"] * 2
    assert [kind for _, kind in _kinds(beyond)] == ["statement"] * 3 + ["solution"] * 3 + ["statement"] * 2


def test_numbered_key_labels_in_sequence_are_solutions(tmp_path):
    document = docx.Document()
    _labelled_questions(document, range(1, 4))
    for n in range(1, 4):
        _bold(document, f"GABARITO {n} (ENEM 2012 #19970{n})")
        document.add_paragraph("Resposta")
        document.add_paragraph(LETTERS[n])
        document.add_paragraph("Resolução")
        document.add_paragraph(f"A soma é {2 * n + 1}.")

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "statement") for n in (1, 2, 3)] + [(str(n), "solution") for n in (1, 2, 3)]
    assert not result.sections


def test_a_title_with_a_number_after_the_word_is_not_a_solution_label(tmp_path):
    document = docx.Document()
    _bold(document, "Gabarito 3 ano")
    _labelled_questions(document, range(1, 4))

    result = _read(tmp_path, document)

    assert _kinds(result) == [(str(n), "statement") for n in (1, 2, 3)]


def test_the_same_answer_labels_are_solutions_in_a_pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for n in range(1, 4):
        page.insert_text((56, y), f"{n}. (Enem 2020) Quanto vale a soma de {n} com {n + 1}?", fontsize=11, fontname="helv"); y += 18
        for letter, value in zip("abcde", range(n, n + 5)):
            page.insert_text((56, y), f"{letter}) {value}", fontsize=11, fontname="helv"); y += 16
        y += 8
    page.insert_text((56, y), "Gabarito:", fontsize=11, fontname="hebo"); y += 24
    for n in range(1, 4):
        page.insert_text((56, y), f"Resposta da questao {n}: [{LETTERS[n]}]", fontsize=11, fontname="hebo"); y += 18
        page.insert_text((56, y), f"Basta somar {n} com {n + 1} para obter o resultado.", fontsize=11, fontname="helv"); y += 16
        if n == 2:
            page.insert_text((56, y), "5040.", fontsize=11, fontname="helv"); y += 16
        y += 8
    path = tmp_path / "lista.pdf"
    doc.save(path)

    result = run_file(str(path))

    assert _kinds(result) == [(str(n), "statement") for n in (1, 2, 3)] + [(str(n), "solution") for n in (1, 2, 3)]
    assert [len(e.alternatives) for e in result.exercises] == [5, 5, 5, 0, 0, 0]
    assert "Gabarito" not in result.exercises[2].raw_text
