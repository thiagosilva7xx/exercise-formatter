"""Blocos de resposta: um rótulo "Questão N" seguido só da letra da resposta ("QUESTÃO 01: A", "Questão 1:" e
"[D]" na linha de baixo, a célula de uma tabela de gabarito) é a solução da questão N, não um exercício novo. Com uma
"Resolução:" logo depois da letra, a resposta e a resolução ficam num bloco só. DOCX sintéticos mínimos."""

from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

LETTERS = "ABCDE"


def _questions(document, count=3):
    for n in range(1, count + 1):
        document.add_paragraph(f"Questão {n}")
        document.add_paragraph(f"Quanto vale a soma de {n} com {n + 1}?")
        for letter, value in zip("abcd", range(n, n + 4)):
            document.add_paragraph(f"{letter}) {value}")


def _read(tmp_path, document):
    path = tmp_path / "prova.docx"
    document.save(path)
    return run_file(path)


def _kinds(result):
    return [(e.identifier, e.kind.value) for e in result.exercises]


def test_the_cells_of_an_answer_table_are_solutions_not_exercises(tmp_path):
    document = docx.Document()
    _questions(document)
    table = document.add_table(rows=1, cols=3)
    for n, cell in enumerate(table.rows[0].cells, start=1):
        cell.text = f"QUESTÃO {n:02d}:"
        cell.add_paragraph(LETTERS[n])

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "statement"), ("2", "statement"), ("3", "statement"),
                              ("01", "solution"), ("02", "solution"), ("03", "solution")]
    assert [e.statement.blocks[0].text for e in result.exercises[3:]] == ["B", "C", "D"]
    assert [len(e.alternatives) for e in result.exercises] == [4, 4, 4, 0, 0, 0]


@pytest.mark.parametrize("line", ["QUESTÃO {n}: {x}", "Questão {n}- {x}", "Questão {n}: [{x}]", "Questão {n}: ({x})", "Exercício {n}: {x}"])
def test_a_label_and_a_letter_on_one_line_is_a_solution(tmp_path, line):
    document = docx.Document()
    _questions(document)
    for n in range(1, 4):
        document.add_paragraph(line.format(n=n, x=LETTERS[n]))

    result = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(result)] == ["statement"] * 3 + ["solution"] * 3


def test_the_answer_and_its_resolution_stay_in_one_solution(tmp_path):
    document = docx.Document()
    _questions(document)
    for n in range(1, 4):
        document.add_paragraph(f"Questão {n}:")
        document.add_paragraph(f"[{LETTERS[n]}]")
        document.add_paragraph("Resolução:")
        document.add_paragraph(f"Basta somar: o resultado é {2 * n + 1}.")

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "statement"), ("2", "statement"), ("3", "statement"),
                              ("1", "solution"), ("2", "solution"), ("3", "solution")]
    assert "Basta somar: o resultado é 3." in result.exercises[3].raw_text
    assert all(e.confidence.value == "high" for e in result.exercises)


def test_a_statement_that_begins_with_a_letter_line_is_still_an_exercise(tmp_path):
    document = docx.Document()
    document.add_paragraph("Questão 1")
    document.add_paragraph("A")
    document.add_paragraph("figura mostra um quadrado de lado 2. Qual é a área?")
    document.add_paragraph("Questão 2")
    document.add_paragraph("A soma de dois números é 10. Quais são eles?")
    document.add_paragraph("Questão 3")
    document.add_paragraph("E agora, quanto é 2 + 2?")

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "statement"), ("2", "statement"), ("3", "statement")]


def test_a_numbered_item_with_a_letter_is_not_an_answer_block(tmp_path):
    document = docx.Document()
    for n in range(1, 4):
        document.add_paragraph(f"{n}. {LETTERS[n]}")

    result = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(result)] == ["statement"] * 3


def _solutions_with_steps(document, count=3):
    for n in range(1, count + 1):
        document.add_paragraph(f"Questão {n}:")
        document.add_paragraph(f"[{LETTERS[n]}]")
        document.add_paragraph("Resolução:")
        document.add_paragraph("Vamos calcular passo a passo:")
        for step in range(1, 6):
            document.add_paragraph(f"{step}. Calcular o termo {step} da soma.")


def test_numbered_steps_inside_a_resolution_are_not_exercises(tmp_path):
    document = docx.Document()
    _questions(document)
    _solutions_with_steps(document)

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "statement"), ("2", "statement"), ("3", "statement"),
                              ("1", "solution"), ("2", "solution"), ("3", "solution")]
    assert all("5. Calcular o termo 5 da soma." in e.raw_text for e in result.exercises[3:])
    assert [len(e.alternatives) for e in result.exercises] == [4, 4, 4, 0, 0, 0]


def test_a_numbered_list_after_the_answers_of_a_numbered_list_is_still_read(tmp_path):
    document = docx.Document()
    for n in range(1, 4):
        document.add_paragraph(f"{n}. Quanto vale a soma de {n} com {n + 1}?")
    for n in range(1, 4):
        document.add_paragraph(f"Questão {n}: {LETTERS[n]}")
    for n in range(1, 4):
        document.add_paragraph(f"{n}. Quanto vale o produto de {n} por {n + 1}?")

    result = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(result)] == ["statement"] * 3 + ["solution"] * 3 + ["statement"] * 3


def test_the_propositions_of_a_sum_question_stay_in_the_statement(tmp_path):
    document = docx.Document()
    document.add_paragraph("1. Quanto é 2 + 2?")
    document.add_paragraph("2. Sobre os planos da tabela, assinale o que for correto.")
    for label, text in (("01", "O plano A custa menos."), ("02", "O plano B custa mais."), ("04", "O plano C é o maior."), ("08", "Nenhum deles serve.")):
        document.add_paragraph(f"{label}) {text}")
    document.add_paragraph("3. Quanto é 3 + 3?")

    result = _read(tmp_path, document)

    assert [e.identifier for e in result.exercises] == ["1", "2", "3"]
    assert "08) Nenhum deles serve." in result.exercises[1].raw_text
    assert any("somatória" in issue for issue in result.exercises[1].issues)
    assert result.exercises[1].confidence.value == "high"


def test_a_zero_padded_list_that_is_not_a_sum_is_still_a_list_of_exercises(tmp_path):
    document = docx.Document()
    for n in range(1, 6):
        document.add_paragraph(f"{n:02d}) Quanto vale a soma de {n} com {n + 1}?")

    result = _read(tmp_path, document)

    assert [e.identifier for e in result.exercises] == ["01", "02", "03", "04", "05"]


def _answer_sheet(document, source="(ENEM 2018)", count=3):
    for n in range(1, count + 1):
        document.add_paragraph(f"QUESTÃO {n} {source}".rstrip())
        document.add_paragraph("Resposta")
        document.add_paragraph(LETTERS[n])
        document.add_paragraph("Resolução")
        document.add_paragraph(f"Somando os termos, o resultado é {n + 10}.")


@pytest.mark.parametrize("source", ["(ENEM 2018)", "(ENCCEJA(PPL))", ""])
def test_a_document_of_answers_only_has_solutions_and_no_exercises(tmp_path, source):
    document = docx.Document()
    _answer_sheet(document, source)

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "solution"), ("2", "solution"), ("3", "solution")]
    assert "Somando os termos, o resultado é 11." in result.exercises[0].raw_text


def test_an_answer_line_with_the_letter_after_the_word_is_a_solution(tmp_path):
    document = docx.Document()
    _questions(document)
    for n in range(1, 4):
        document.add_paragraph(f"Questão {n}")
        document.add_paragraph(f"Resposta: {LETTERS[n]}")
        document.add_paragraph(f"Basta somar {n} com {n + 1}.")

    result = _read(tmp_path, document)

    assert [kind for _, kind in _kinds(result)] == ["statement"] * 3 + ["solution"] * 3


def test_a_statement_that_talks_about_the_answer_is_still_an_exercise(tmp_path):
    document = docx.Document()
    document.add_paragraph("Questão 1")
    document.add_paragraph("Resposta pessoal: escreva um texto sobre a soma de frações.")
    document.add_paragraph("Questão 2")
    document.add_paragraph("(ENEM 2018) Quanto é 2 + 2?")
    document.add_paragraph("Questão 3")
    document.add_paragraph("(ENEM 2019)")
    document.add_paragraph("Quanto é 3 + 3?")

    result = _read(tmp_path, document)

    assert _kinds(result) == [("1", "statement"), ("2", "statement"), ("3", "statement")]
