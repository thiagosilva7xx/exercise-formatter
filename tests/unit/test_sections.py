"""Título de seção fora do texto dos exercícios.

O título que abre uma seção ("PIC 2026 ... Exercícios – Soluções") e o texto de
abertura dela ficavam no fim do último exercício que vinha antes. Agora são uma
``Section`` (título, página, o tipo que ele abre e o texto de abertura), e o
exercício termina onde o título começa. Nada se perde: está no JSON.
"""

import sys
from collections import Counter
from pathlib import Path

import pytest

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import ExerciseDocument, ExerciseKind
from exercise_formatter.parsing.docx_parser import parse_docx_document, parse_docx_document_full

FIXTURES = Path(__file__).parent.parent / "fixtures"
FIXTURE = FIXTURES / "pdf" / "test_section_titles.pdf"
S, SOL = ExerciseKind.STATEMENT, ExerciseKind.SOLUTION


def _doc(*paragraphs):

    built = []
    for item in paragraphs:
        text, options = (item, {}) if isinstance(item, str) else item
        built.append(RawParagraph(
            runs=[RawRun(text=text)], page=1,
            is_title=options.get("title", False) or options.get("large", False), title_large=options.get("large", False),
        ))
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def _text(blocks):
    return "".join(b.text for b in blocks)




def test_a_keyword_title_ends_the_previous_exercise_and_opens_a_section():
    exercises, preamble, sections = parse_docx_document_full(_doc(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        ("Exercícios – Soluções", {"title": True}),
        "Texto de abertura.",
        "1. Resolução: 4",
    ))
    assert [e.raw_text for e in exercises] == ["1. Quanto é 2 + 2?\na) 3\nb) 4\n", "1. Resolução: 4"]
    [section] = sections
    assert (section.title, section.kind, section.page) == ("Exercícios – Soluções", SOL, 1)
    assert _text(section.blocks) == "Texto de abertura."


def test_a_large_title_without_a_keyword_also_opens_a_section_with_no_kind():
    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        ("Apêndice", {"large": True}), "Texto do apêndice.",
    ))
    assert exercises[0].raw_text == "1. Quanto é 2 + 2?\na) 3\nb) 4\n"
    assert [(s.title, s.kind) for s in sections] == [("Apêndice", None)]


def test_a_title_followed_by_alternatives_is_a_highlighted_line_of_the_exercise():

    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Leia o texto", ("Observe com atenção o gráfico", {"large": True}), "a) 3", "b) 4",
    ))
    assert sections == []
    assert "Observe com atenção o gráfico" in exercises[0].raw_text


def test_a_small_bold_line_without_a_keyword_stays_in_the_exercise():

    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Discuta a afirmação", ("Explique com suas palavras", {"title": True}), "e justifique.",
    ))
    assert sections == [] and "Explique com suas palavras" in exercises[0].raw_text


def test_a_bold_marker_is_not_a_title():

    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Primeiro", "a) x", "b) y", ("Exercício 2.", {"large": True}), "Resolva livremente.",
    ))
    assert sections == [] and [e.identifier for e in exercises] == ["1", "2"]


def test_a_keyword_title_in_the_preamble_is_cut_even_with_alternatives_in_its_lead():

    _, preamble, sections = parse_docx_document_full(_doc(
        "Prova", ("Exercícios – Enunciados", {"title": True}), "a) Leia tudo", "b) Responda a lápis",
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
    ))
    assert _text(preamble.blocks) == "Prova"
    assert _text(sections[0].blocks) == "a) Leia tudo\nb) Responda a lápis"


def test_the_exam_title_stays_in_the_preamble_unless_it_has_a_keyword():

    _, preamble, sections = parse_docx_document_full(_doc(
        ("Prova de Física", {"large": True}), "Escola Modelo",
        ("Exercícios – Enunciados", {"title": True}), "Leia com atenção.",
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
    ))
    assert _text(preamble.blocks) == "Prova de Física\nEscola Modelo"
    assert [(s.title, s.kind) for s in sections] == [("Exercícios – Enunciados", S)]
    assert _text(sections[0].blocks) == "Leia com atenção."


def test_a_title_at_the_end_of_the_document_is_cut_with_an_empty_lead():
    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Primeiro", "a) x", "b) y", ("Gabarito", {"title": True}),
    ))
    assert exercises[0].raw_text == "1. Primeiro\na) x\nb) y\n"
    assert [(s.title, s.blocks) for s in sections] == [("Gabarito", [])]


def test_several_titles_in_a_row_are_several_sections_each_with_its_own_lead():
    _, _, sections = parse_docx_document_full(_doc(
        "1. Primeiro", "a) x", "b) y",
        ("Roteiro de Estudos", {"large": True}), "Teoria.",
        ("Exercícios – Enunciados", {"large": True}), "Leia.",
        "1. Novo", "a) x", "b) y",
    ))
    assert [(s.title, _text(s.blocks)) for s in sections] == [
        ("Roteiro de Estudos", "Teoria."), ("Exercícios – Enunciados", "Leia."),
    ]


def test_a_document_without_titles_has_no_sections_and_the_same_exercises():
    paragraphs = [RawParagraph(runs=[RawRun(text=t)]) for t in ("Cabeçalho", "1. a", "a) x", "b) y", "2. b", "a) x", "b) y")]
    document = RichRawDocument(source_path="x.docx", paragraphs=paragraphs)
    exercises, preamble, sections = parse_docx_document_full(document)

    assert sections == [] and parse_docx_document(document)[0] == exercises
    assert [e.identifier for e in exercises] == ["1", "2"] and _text(preamble.blocks) == "Cabeçalho"


def test_the_kinds_are_the_same_with_the_title_cut_out():
    exercises, _, _ = parse_docx_document_full(_doc(
        "1. Primeiro", "a) x", "b) y", ("Soluções", {"title": True}), "1. Resolução",
    ))
    assert [e.kind for e in exercises] == [S, SOL]



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def test_the_fixture_matches_the_generator(tmp_path):
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    regenerated = tmp_path / "regerado.pdf"
    generate_pdf_fixture.build_section_titles_document().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(FIXTURE).extract()
    assert new.paragraphs == old.paragraphs


def test_the_fixture_sections():
    document = run_file(FIXTURE)

    assert [(s.title, s.page, s.kind, _text(s.blocks)) for s in document.sections] == [
        ("Lista de Exercicios", 1, S, "Resolva com atencao as questoes abaixo."),
        ("Gabarito", 2, SOL, "Confira antes de usar."),
        ("Apendice", 2, None, "Texto final do apendice."),
    ]
    assert document.preamble is None


def test_no_exercise_ends_with_title_text_or_carries_a_section():
    document = run_file(FIXTURE)
    forbidden = [s.title for s in document.sections] + [_text(s.blocks) for s in document.sections]

    assert [e.raw_text for e in document.exercises] == [
        "1. Quanto e 2 + 2?\na) 3\nb) 4\n",
        "2. Discuta a afirmacao dada em aula.\nExplique com suas palavras\ne justifique cada passo.\n",
        "1. Resposta: letra b.\n",
        "2. Resposta: ver o texto.\n",
    ]
    for exercise in document.exercises:
        assert not any(text in exercise.raw_text for text in forbidden)
        assert exercise.raw_text.rstrip().splitlines()[-1] not in forbidden


def test_the_highlighted_line_inside_the_discursive_exercise_stays():
    document = run_file(FIXTURE)
    assert "Explique com suas palavras" in _text(document.exercises[1].statement.blocks)


def test_the_json_has_the_sections_with_every_title_and_lead():
    payload = document_to_dict(run_file(FIXTURE))

    assert [(s["title"], s["page"], s["kind"]) for s in payload["sections"]] == [
        ("Lista de Exercicios", 1, "statement"), ("Gabarito", 2, "solution"), ("Apendice", 2, None),
    ]
    assert payload["sections"][1]["blocks"][0]["text"] == "Confira antes de usar."
    assert {"title", "page", "kind", "blocks", "position", "issues"} == set(payload["sections"][0])
    assert payload["preamble"] is None


def test_the_whole_text_is_in_the_json_titles_included():

    document = run_file(FIXTURE)
    rich = PdfExtractor(FIXTURE).extract()
    from exercise_formatter.parsing.docx_parser import INLINE_OBJECT_PLACEHOLDER, document_text

    whole = "".join(document_text(rich).replace(INLINE_OBJECT_PLACEHOLDER, "").split())
    kept = "".join(e.raw_text for e in document.exercises)
    kept += "".join(s.title + _text(s.blocks) for s in document.sections)
    assert Counter("".join(kept.split())) == Counter(whole)


def test_a_docx_and_a_txt_have_no_sections():
    assert run_file(FIXTURES / "txt" / "prova_completa_dot.txt").sections == []
    docx = pytest.importorskip("docx")  # noqa: F841
    assert run_file(FIXTURES / "docx" / "test_exam.docx").sections == []
    assert document_to_dict(run_file(FIXTURES / "txt" / "prova_completa_dot.txt"))["sections"] == []


def test_the_solutions_fixture_loses_its_titles_from_the_exercises():

    document = run_file(FIXTURES / "pdf" / "test_solutions.pdf")
    assert [s.title for s in document.sections] == ["Exercicios - Enunciados", "Exercicios - Solucoes"]
    assert not any("Solucoes" in e.raw_text or "Enunciados" in e.raw_text for e in document.exercises)


def test_a_bold_alternative_label_is_not_a_title_either():

    exercises, _, sections = parse_docx_document_full(_doc(
        "1. Escolha uma opção", ("a) Primeira opção", {"large": True}), "Fim.",
    ))
    assert sections == [] and "a) Primeira opção" in exercises[0].raw_text
