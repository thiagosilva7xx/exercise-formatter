"""Enunciado, solução ou indefinido: a separação das listas de um roteiro.

Um roteiro de LaTeX traz a lista de enunciados e, depois, a das soluções, com a
numeração recomeçando em 1 e o mesmo formato "Exercício N.". Os exercícios das
duas entravam na mesma lista. Agora cada exercício tem ``kind``: a seção de
um título (uma linha curta, isolada e em destaque, cuja palavra final diz
"Soluções", "Gabarito"...) decide; sem título, a numeração que recomeça numa
página nova dá ``undefined``, com aviso. Nada é descartado.
"""

import sys
from pathlib import Path

import pytest

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.domain.models import Confidence, ExerciseKind, Region, RegionKind, RegionMode
from exercise_formatter.parsing.docx_parser import (
    UNDEFINED_KIND_ISSUE,
    _title_mode,
    assign_region_kinds,
    parse_docx_document,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"
SOLUTIONS = FIXTURES / "pdf" / "test_solutions.pdf"
UNDEFINED = FIXTURES / "pdf" / "test_undefined_lists.pdf"
S, SOL, U = ExerciseKind.STATEMENT, ExerciseKind.SOLUTION, ExerciseKind.UNDEFINED




@pytest.mark.parametrize(
    "title,mode",
    [
        ("Exercícios – Soluções", SOL),
        ("PIC 2026 G3 – CICLO 7 – ENCONTRO 1 Exercícios – Soluções", SOL),
        ("Exercícios – Enunciados", S),
        ("Gabarito", SOL),
        ("GABARITO COMENTADO: RESPOSTAS", SOL),
        ("Resolução", SOL),
        ("Resoluções", SOL),
        ("Respostas", SOL),
        ("Lista de Exercícios", S),
        ("Soluções dos Exercícios", SOL),
        ("Exercícios resolvidos", None),
        ("PIC 2026 G3 – CICLO 7 – ENCONTRO 2", None),
        ("Recorrências Lineares de Primeira Ordem", None),
        ("Exercício 5.", None),
        ("1. Resolução", None),
        ("a) Solução", None),
        ("", None),
    ],
)
def test_the_final_word_of_a_title_decides(title, mode):
    assert _title_mode(title) is mode




def _document(*paragraphs, title_flags=()):
    built = []
    for index, text in enumerate(paragraphs):
        built.append(RawParagraph(runs=[RawRun(text=text)], page=1, is_title=index in title_flags))
    return RichRawDocument(source_path="x.pdf", paragraphs=built)


def test_a_sentence_with_the_word_solution_does_not_open_a_section():

    exercises, _ = parse_docx_document(_document(
        "1. Quanto é 2 + 2? Determine uma solução",
        "Determine uma solução",
        "a) 3", "b) 4",
        "2. Resolva e dê a solução",
        "a) 1", "b) 2",
    ))
    assert [e.kind for e in exercises] == [S, S]


def test_the_same_text_as_a_title_does_open_the_section():
    exercises, _ = parse_docx_document(_document(
        "1. Quanto é 2 + 2?", "a) 3", "b) 4",
        "Exercícios – Soluções",
        "1. Resolução: 4", "2. Resolução: 5",
        title_flags={3},
    ))
    assert [e.kind for e in exercises] == [S, SOL, SOL]


def test_a_statements_title_after_the_solutions_goes_back_to_statements():
    exercises, _ = parse_docx_document(_document(
        "Soluções", "1. Resolução: 4", "Enunciados", "1. Novo enunciado", "a) x", "b) y",
        title_flags={0, 2},
    ))
    assert [e.kind for e in exercises] == [SOL, S]


def test_a_document_without_pages_never_gets_an_undefined_kind():

    paragraphs = [RawParagraph(runs=[RawRun(text=t)]) for t in ("1. a", "2. b", "3. c", "1. d", "2. e")]
    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.docx", paragraphs=paragraphs))
    assert {e.kind for e in exercises} == {S}


def test_a_restart_in_the_middle_of_a_page_is_not_a_hint():

    def paragraph(text, page):
        return RawParagraph(runs=[RawRun(text=text)], page=page)

    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=[
        paragraph("1. a", 1), paragraph("2. b", 1), paragraph("3. c", 1),
        paragraph("Texto de apoio", 2), paragraph("1. d", 2),
    ]))
    assert [e.kind for e in exercises] == [S, S, S, S]



pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402


def _generator():
    sys.path.insert(0, str(FIXTURES))
    import generate_pdf_fixture

    return generate_pdf_fixture


@pytest.mark.parametrize("name,build", [("SOLUTIONS", "build_solutions_document"),
                                         ("UNDEFINED", "build_undefined_lists_document")])
def test_the_fixtures_match_the_generator(tmp_path, name, build):
    path = {"SOLUTIONS": SOLUTIONS, "UNDEFINED": UNDEFINED}[name]
    regenerated = tmp_path / "regerado.pdf"
    getattr(_generator(), build)().save(regenerated)
    new, old = PdfExtractor(regenerated).extract(), PdfExtractor(path).extract()
    assert new.paragraphs == old.paragraphs


def test_the_extractor_marks_titles_and_pages():
    document = PdfExtractor(SOLUTIONS).extract()
    titles = [(p.page, "".join(r.text for r in p.runs)) for p in document.paragraphs if p.is_title]

    assert titles == [(1, "Exercicios - Enunciados"), (2, "Exercicios - Solucoes")]
    assert all(p.page in (1, 2) for p in document.paragraphs)


def test_the_solutions_fixture_separates_the_two_lists():
    document = run_file(SOLUTIONS)
    assert [(e.identifier, e.kind) for e in document.exercises] == [
        ("1", S), ("2", S), ("3", S), ("1", SOL), ("2", SOL), ("3", SOL),
    ]


def test_nothing_in_the_statements_opens_a_section():

    document = PdfExtractor(SOLUTIONS).extract()
    assert [p.is_title for p in document.paragraphs if "Resposta:" in "".join(getattr(r, "text", "") for r in p.runs)] == [False]
    assert [e.kind for e in run_file(SOLUTIONS).exercises[:3]] == [S, S, S]


def test_a_solution_by_title_needs_no_warning_and_keeps_its_text():
    document = run_file(SOLUTIONS)
    solution = document.exercises[3]

    assert not any("tipo indefinido" in i for i in solution.issues)
    assert "Resolucao: 2 + 2 = 4" in "".join(b.text for b in solution.statement.blocks)


def test_a_restart_without_a_title_is_undefined_with_an_issue_and_medium_confidence_at_most():
    document = run_file(UNDEFINED)

    assert [e.kind for e in document.exercises] == [S, S, S, U, U]
    for exercise in document.exercises[3:]:
        assert UNDEFINED_KIND_ISSUE in exercise.issues
        assert exercise.confidence != Confidence.HIGH
    assert not any(UNDEFINED_KIND_ISSUE in e.issues for e in document.exercises[:3])




def test_the_json_carries_the_kind_of_every_exercise():
    payload = document_to_dict(run_file(SOLUTIONS))
    assert [e["kind"] for e in payload["exercises"]] == ["statement"] * 3 + ["solution"] * 3
    assert payload["exercise_count"] == 6


def test_a_txt_and_a_docx_are_always_statements():
    txt = run_file(FIXTURES / "txt" / "prova_completa_dot.txt")
    docx = pytest.importorskip("docx")  # noqa: F841
    word = run_file(FIXTURES / "docx" / "test_exam.docx")
    assert {e.kind for e in txt.exercises} == {S} and {e.kind for e in word.exercises} == {S}
    assert {e["kind"] for e in document_to_dict(txt)["exercises"]} == {"statement"}


def test_a_region_inherits_the_kind_of_the_exercise_it_belongs_to():
    def region(name):
        return Region(RegionKind.FORMULA, RegionMode.DISPLAY, 1, (0, 0, 10, 10), "x", "x", name)

    def with_region(text, name):
        return RawParagraph(runs=[RawRun(text=text), ImageRun(image=name, region=name)], page=1)

    document = RichRawDocument(
        source_path="x.pdf",
        paragraphs=[
            RawParagraph(runs=[RawRun(text="Prefácio")], page=1),
            with_region("1. Enunciado ", "r1"),
            RawParagraph(runs=[RawRun(text="Soluções")], page=2, is_title=True),
            with_region("1. Resolução ", "r2"),
        ],
        regions={"r1": region("r1"), "r2": region("r2"), "r3": region("r3")},
    )
    exercises, _ = parse_docx_document(document)
    kinds = {key: value.exercise_kind for key, value in assign_region_kinds(exercises, document.regions).items()}

    assert kinds == {"r1": S, "r2": SOL, "r3": None}


def test_the_json_of_a_region_has_the_kind_of_its_exercise():
    from dataclasses import replace

    document = run_file(SOLUTIONS)
    region = Region(RegionKind.FIGURE, RegionMode.DISPLAY, 2, (0, 0, 5, 5), "r1", "r1", None, exercise_kind=SOL)
    payload = document_to_dict(replace(document, regions={"region1": region}))
    assert payload["regions"]["region1"]["exercise_kind"] == "solution"

    orphan = replace(region, exercise_kind=None)
    assert document_to_dict(replace(document, regions={"r": orphan}))["regions"]["r"]["exercise_kind"] is None




def test_the_gui_leaves_solutions_unchecked_and_shows_the_kind():
    from exercise_formatter.gui_model import ExamAssembly, build_view

    view = build_view(document_to_dict(run_file(SOLUTIONS)))
    assert [row.kind for row in view.rows] == ["statement"] * 3 + ["solution"] * 3
    assert [row.type_label for row in view.rows[:3]] == ["múltipla escolha"] * 3
    assert [row.type_label for row in view.rows[3:]] == ["discursiva (solução)"] * 3

    assembly = ExamAssembly()
    document = assembly.add(view)
    assert [assembly.is_included((document, i)) for i in range(6)] == [True] * 3 + [False] * 3
    assembly.toggle_included((document, 3))
    assert assembly.is_included((document, 3)) and len(assembly.export_order()) == 4


def test_the_gui_includes_an_undefined_exercise_and_marks_it():
    from exercise_formatter.gui_model import ExamAssembly, build_view

    view = build_view(document_to_dict(run_file(UNDEFINED)))
    assert [r.type_label for r in view.rows[3:]] == ["múltipla escolha (indefinido)"] * 2 or all(
        "(indefinido)" in r.type_label for r in view.rows[3:]
    )
    assembly = ExamAssembly()
    document = assembly.add(view)
    assert all(assembly.is_included((document, i)) for i in range(len(view.rows)))


def test_the_type_cell_shows_the_kind_mark_of_a_solution_and_of_an_undefined():
    from exercise_formatter.gui_model import EXERCISE_KIND_LABELS, EXERCISE_TYPE_LABELS, exercise_type_cell

    for type_name, type_label in EXERCISE_TYPE_LABELS.items():
        assert exercise_type_cell(type_name) == type_label
        for kind_name, kind_label in EXERCISE_KIND_LABELS.items():
            assert exercise_type_cell(type_name, kind_name) == f"{type_label} ({kind_label})"


def test_the_cli_leaves_the_solutions_out_of_the_word_unless_asked(tmp_path, capsys):
    docx = pytest.importorskip("docx")
    from exercise_formatter.cli import main

    default = tmp_path / "padrao.docx"
    assert main([str(SOLUTIONS), "--output-docx", str(default)]) == 0
    assert "3 exercício(s) de solução ficaram de fora" in capsys.readouterr().err
    assert "Resolucao" not in "\n".join(p.text for p in docx.Document(str(default)).paragraphs)

    full = tmp_path / "completo.docx"
    assert main([str(SOLUTIONS), "--output-docx", str(full), "--solutions"]) == 0
    assert "de fora" not in capsys.readouterr().err
    assert "Resolucao: 2 + 2 = 4" in "\n".join(p.text for p in docx.Document(str(full)).paragraphs)


def test_the_cli_json_always_has_every_exercise(tmp_path):
    import json

    from exercise_formatter.cli import main

    target = tmp_path / "r.json"
    assert main([str(SOLUTIONS), "--output", str(target)]) == 0
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert [e["kind"] for e in payload["exercises"]] == ["statement"] * 3 + ["solution"] * 3


def test_the_cli_refuses_solutions_without_a_document_output(capsys):
    from exercise_formatter.cli import main

    with pytest.raises(SystemExit) as raised:
        main([str(SOLUTIONS), "--solutions"])
    assert raised.value.code == 2
    assert "--solutions só tem efeito com --output-docx ou --output-pdf" in capsys.readouterr().err


def test_a_title_without_a_section_word_does_not_hide_the_restart():

    def paragraph(text, page, title=False):
        return RawParagraph(runs=[RawRun(text=text)], page=page, is_title=title)

    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.pdf", paragraphs=[
        paragraph("1. a", 1), paragraph("2. b", 1), paragraph("3. c", 1),
        paragraph("Material complementar", 2, title=True), paragraph("1. d", 2),
    ]))
    assert [e.kind for e in exercises] == [S, S, S, U]


def _block(*spans):
    return {"lines": [{"spans": [{"text": t, "font": f, "size": z} for t, f, z in spans]}]}


@pytest.mark.parametrize(
    "block,is_title",
    [
        (_block(("Exercícios – Soluções", "URWPalladioL-Bold", 14.3)), True),
        (_block(("Soluções:", "URWPalladioL-Bold", 14.3)), True),
        (_block(("Gabarito", "URWPalladioL-Bold", 10.9)), True),
        (_block(("Resposta:", "URWPalladioL-Bold", 10.9)), False),
        (_block(("Gabarito", "URWPalladioL-Roma", 14.3)), True),
        (_block(("Gabarito", "URWPalladioL-Roma", 10.9)), False),
        (_block(("Gabarito.", "URWPalladioL-Roma", 14.3)), False),
        (_block(("Gabarito ", "URWPalladioL-Bold", 14.3), ("final", "URWPalladioL-Roma", 14.3)), False),
        (_block(("Gabarito " * 40, "URWPalladioL-Bold", 14.3)), False),
        (_block((" ", "URWPalladioL-Bold", 14.3)), False),
    ],
)
def test_what_makes_a_block_a_title(block, is_title):
    from exercise_formatter.extraction.pdf import _is_title_block

    assert _is_title_block(block, 10.9) is is_title
    assert _is_title_block(block, 0.0) is False


def test_the_cli_keeps_the_undefined_exercises_in_the_word(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.cli import main

    target = tmp_path / "indefinido.docx"
    assert main([str(UNDEFINED), "--output-docx", str(target)]) == 0
    assert len([p for p in docx.Document(str(target)).paragraphs if p.text.startswith(tuple("12345678"))]) == 5
