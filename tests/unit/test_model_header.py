"""O cabeçalho da questão do modelo: um parágrafo com o número, parênteses e a habilidade (com bordas e fonte próprias),
e o enunciado no parágrafo de baixo, com o formato do enunciado do exemplo. O defeito: o enunciado saía com a formatação
do cabeçalho (fonte menor, bordas em cima e embaixo). Os modelos aqui são sintéticos; nenhum texto de modelo real."""

import sys
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402

from exercise_formatter.output import model_docx as md  # noqa: E402
from exercise_formatter.output.docx_writer import ExamItem, write_exam  # noqa: E402
from exercise_formatter.pipeline.model import ManualMark, ModelSource, inspect_model  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
TXT = FIXTURES / "txt" / "prova_completa_dot.txt"
HEADER = "Questão {n:02d} (2 pts)        H: EF06CI14 EF06CI12"


def _header(document, number):

    paragraph = document.add_paragraph()
    pr = paragraph._p.get_or_add_pPr()
    pr.append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:top w:val="single" w:sz="4" w:space="1"/><w:bottom w:val="single" w:sz="4" w:space="1"/></w:pBdr>'
    ))
    pr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="both"/>'))
    run = paragraph.add_run(HEADER.format(n=number))
    run.bold = True
    run.font.size = docx.shared.Pt(10)
    return paragraph


def _example(document, number, answer_lines=2):
    _header(document, number)
    statement = document.add_paragraph()
    pr = statement._p.get_or_add_pPr()
    pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:fill="FFFFFF"/>'))
    pr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="240"/>'))
    pr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="both"/>'))
    for _ in range(answer_lines):
        document.add_paragraph("")


def _model(tmp_path, examples=2, **kwargs) -> Path:
    document = docx.Document()
    document.add_paragraph("PROVA")
    for number in range(1, examples + 1):
        _example(document, number, **kwargs)
    document.add_paragraph("Boa prova!")
    path = tmp_path / "modelo_cabecalho.docx"
    document.save(str(path))
    return path


@pytest.fixture(scope="module")
def exam():
    return run_file(TXT)


def _generate(model: Path, exam, tmp_path, skills=None, mark=None):
    source = ModelSource(model, mark=mark)
    items = [ExamItem(exam, e, (skills or {}).get(i, "")) for i, e in enumerate(exam.exercises)]
    out = tmp_path / "saida.docx"
    write_exam(items, out, model=source)
    return docx.Document(str(out)), source


def _has(paragraph, tag):
    pr = paragraph._p.find(qn("w:pPr"))
    return pr is not None and pr.find(qn(tag)) is not None




@pytest.mark.parametrize(
    "text, expected",
    [
        ("Questão 01 (2 pts) H: EF06CI14", True),
        ("Questão 12", True),
        ("Questão 03 (    ) H:", True),
        ("1. Quanto vale 1 + 1?", False),
        ("Questão 04: Qual é a capital do Brasil e por que ela foi escolhida?", False),
        ("3) Calcule o valor de x quando y vale zero", False),
        ("PROVA", False),
    ],
)
def test_a_header_has_the_marker_and_at_most_parentheses_and_codes(text, expected):
    assert md.is_header_text(text) is expected


def test_the_header_text_keeps_the_shape_renumbers_and_blanks_what_the_teacher_fills():
    header = md.HeaderStyle(None, None, HEADER.format(n=1))
    assert header.text(7) == "Questão 07 (      )        H:"
    assert header.text(12) == "Questão 12 (      )        H:"
    assert header.text(3, "EF06MA02") == "Questão 03 (      )        H: EF06MA02"
    assert "pts" not in header.text(1) and "EF06" not in header.text(1)


def test_a_header_without_a_zero_pad_and_wide_parentheses():
    assert md.HeaderStyle(None, None, "Questão 1 (valor: 2 pontos)").text(5) == "Questão 5 (" + " " * len("valor: 2 pontos") + ")"
    assert md.HeaderStyle(None, None, "Questão 1 (2)").text(5) == "Questão 5 (      )"


def test_the_skill_goes_into_the_last_parentheses_when_there_is_no_label():
    filled = md.HeaderStyle(None, None, "Questão 01 (2 pts) (H)").text(2, "EF05")
    assert filled.startswith("Questão 02 (      ) (") and "EF05" in filled
    assert "EF05" not in md.HeaderStyle(None, None, "Questão 01").text(2, "EF05")




def test_each_question_has_the_header_then_the_statement_with_their_own_formats(tmp_path, exam):
    out, _ = _generate(_model(tmp_path), exam, tmp_path)
    paragraphs = out.paragraphs
    first = next(i for i, p in enumerate(paragraphs) if p.text.startswith("Questão 01"))

    header, statement = paragraphs[first], paragraphs[first + 1]
    assert "(      )" in header.text and header.text.rstrip().endswith("H:")
    assert _has(header, "w:pBdr") and header.runs[0].bold and header.runs[0].font.size.pt == 10
    assert not _has(statement, "w:pBdr") and _has(statement, "w:shd") and _has(statement, "w:jc")
    assert not statement.text.startswith("1.") and statement.runs and not statement.runs[0].font.size
    assert statement.text.startswith("Qual é o maior bioma")
    assert paragraphs[first + 2].text.startswith("a)")


def test_the_numbers_follow_the_questions_and_nothing_of_the_example_leaks(tmp_path, exam):
    out, _ = _generate(_model(tmp_path), exam, tmp_path)
    headers = [p.text for p in out.paragraphs if p.text.startswith("Questão")]
    assert [h.split()[1] for h in headers] == ["01", "02", "03"]
    text = "\n".join(p.text for p in out.paragraphs)
    assert "EF06" not in text and "pts" not in text


def test_the_answer_lines_of_the_example_are_not_generated_and_the_user_is_told(tmp_path, exam):
    out, source = _generate(_model(tmp_path, answer_lines=3), exam, tmp_path)
    assert any("3 parágrafo(s) vazio(s) de linhas de resposta" in w for w in source.last_result.warnings)
    first = next(i for i, p in enumerate(out.paragraphs) if p.text.startswith("Questão 01"))
    assert out.paragraphs[first + 1].text


def test_the_skill_of_the_exercise_goes_into_the_header_slot(tmp_path, exam):
    out, _ = _generate(_model(tmp_path), exam, tmp_path, skills={0: "EF06MA02", 2: "EF06MA05"})
    headers = [p.text for p in out.paragraphs if p.text.startswith("Questão")]
    assert headers[0].rstrip().endswith("H: EF06MA02") and headers[1].rstrip().endswith("H:") and headers[2].rstrip().endswith("H: EF06MA05")


def test_the_inspection_reports_the_header_and_the_sources_of_each_role(tmp_path):
    inspection = inspect_model(_model(tmp_path))
    assert inspection.question_style["header"] == "cabeçalho da questão no formato do exemplo do modelo"
    assert "formato das questões de exemplo" in inspection.question_style["statement"]




def test_a_model_whose_example_asks_the_question_in_the_marker_paragraph_is_unchanged(tmp_path, exam):
    sys.path.insert(0, str(FIXTURES))
    import model_builders as mb

    model = mb.build_model_b(tmp_path / "b.docx")
    assert "header" not in inspect_model(model).question_style
    out, source = _generate(model, exam, tmp_path)
    assert any(p.text.startswith("1. ") for p in out.paragraphs)
    assert not any("ambígua" in w for w in source.last_result.warnings)


def test_a_single_example_question_is_ambiguous_and_keeps_the_current_behavior_with_a_warning(tmp_path, exam):
    out, source = _generate(_model(tmp_path, examples=1), exam, tmp_path)
    assert any("ambígua (há uma questão de exemplo só)" in w for w in source.last_result.warnings)
    assert any(p.text.startswith("1. ") for p in out.paragraphs)
    assert "header" not in source.last_result.question_style


def test_an_alternative_right_below_the_header_is_ambiguous(tmp_path, exam):
    document = docx.Document()
    for number in (1, 2):
        _header(document, number)
        document.add_paragraph("a) x")
        document.add_paragraph("b) y")
    model = tmp_path / "sem_enunciado.docx"
    document.save(str(model))
    _, source = _generate(model, exam, tmp_path)
    assert any("o parágrafo seguinte ao cabeçalho já é uma alternativa" in w for w in source.last_result.warnings)
    assert "header" not in source.last_result.question_style


def test_a_table_between_the_header_and_the_next_question_is_ambiguous(tmp_path, exam):
    document = docx.Document()
    for number in (1, 2):
        _header(document, number)
        document.add_table(1, 1)
        document.add_paragraph("")
    model = tmp_path / "com_tabela.docx"
    document.save(str(model))
    _, source = _generate(model, exam, tmp_path, mark=ManualMark("0", "before"))
    assert any("uma tabela ou outro bloco" in w for w in source.last_result.warnings)
