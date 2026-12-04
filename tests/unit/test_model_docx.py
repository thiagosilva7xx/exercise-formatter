"""Modelo de prova por documento (``output/model_docx.py``, ``pipeline/model.py``).

O .docx do professor é a base da saída: o texto dos exercícios entra no lugar certo, sem mudar, e
o resto do modelo (cabeçalho, rodapé, estilos, margens, bordas de página) fica como estava. Os
modelos de teste são gerados por código (``tests/fixtures/model_builders.py``).
"""

import re
import sys
import zipfile
from datetime import date
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

from exercise_formatter.output import model_docx as md  # noqa: E402
from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline.model import (  # noqa: E402
    ManualMark,
    ModelError,
    ModelNeedsInput,
    ModelSource,
    inspect_model,
    list_model_blocks,
    plan_model,
)
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

TXT = FIXTURES / "txt" / "prova_completa_dot.txt"


@pytest.fixture(scope="module")
def exam():
    return run_file(TXT)


def _model(tmp_path, name: str, **kwargs) -> Path:
    return getattr(mb, f"build_model_{name}")(tmp_path / f"modelo_{name}.docx", **kwargs)


def _write(model: Path, out: Path, exam, **options):
    source = ModelSource(model, **options)
    write_docx(exam, out, model=source)
    return docx.Document(str(out)), source


def _all_paragraphs(document) -> list[str]:

    return [Paragraph(p, document._body).text for p in document.element.body.iter(qn("w:p"))]


def _squash(text: str) -> str:
    return " ".join(text.split())


def _exercise_texts(exam) -> list[str]:

    texts = []
    for exercise in exam.exercises:
        texts.append(_squash("".join(b.text for b in exercise.statement.blocks if hasattr(b, "text"))))
        texts.extend(_squash("".join(b.text for b in a.blocks if hasattr(b, "text"))) for a in exercise.alternatives)
    return [t for t in texts if t]


def _assert_questions_kept(exam, document) -> None:

    whole = _squash(" ".join(_all_paragraphs(document)))
    position = 0
    for text in _exercise_texts(exam):
        found = whole.find(text, position)
        assert found >= 0, text
        position = found + len(text)


def _index_of(document, text: str) -> int:
    return next(i for i, line in enumerate(_all_paragraphs(document)) if text in line)




def test_the_marker_wins_and_the_questions_take_its_place(tmp_path, exam):
    out, source = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam)
    lines = _all_paragraphs(out)

    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER and source.last_result.mode == md.MODE_MARKER
    assert not any("{{" in line for line in lines)
    assert _index_of(out, "Estudante: ______") < _index_of(out, "1. Qual é o maior bioma") < _index_of(out, "Boa prova!")
    _assert_questions_kept(exam, out)


@pytest.mark.parametrize("text", ["{{QUESTÕES}}", "{{questoes}}", "{{ExercÍcios}}", "{{EXERCICIOS}}", " {{ QUESTOES }} "])
def test_the_marker_accepts_its_spellings_without_case_or_accent(text):
    assert md.is_marker_text(text)


@pytest.mark.parametrize("text", ["{QUESTOES}}", "{{QUESTOES}} aqui", "Aqui {{QUESTOES}}", "{{PROVA}}", "QUESTOES", "{{QUESTOES}}{{QUESTOES}}"])
def test_what_is_not_exactly_the_marker_is_not_a_marker(text):
    assert not md.is_marker_text(text)


def test_a_marker_split_into_several_runs_is_found(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("PROVA")
    paragraph = document.add_paragraph()
    for piece in ("{{QUES", "TOES", "}}"):
        paragraph.add_run(piece)
    document.add_paragraph("Fim.")
    model = tmp_path / "dividido.docx"
    document.save(str(model))

    out, source = _write(model, tmp_path / "saida.docx", exam)
    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER
    assert _index_of(out, "PROVA") < _index_of(out, "1. Qual é o maior bioma") < _index_of(out, "Fim.")


def test_a_marker_inside_a_table_cell_takes_the_cell(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("PROVA")
    table = document.add_table(1, 2)
    table.cell(0, 0).text = "Lado esquerdo"
    table.cell(0, 1).text = "{{QUESTOES}}"
    model = tmp_path / "celula.docx"
    document.save(str(model))

    out, source = _write(model, tmp_path / "saida.docx", exam)
    cell = docx.Document(str(tmp_path / "saida.docx")).tables[0].cell(0, 1)
    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER
    assert "1. Qual é o maior bioma" in cell.text and "{{" not in cell.text
    assert out.tables[0].cell(0, 0).text == "Lado esquerdo"
    _assert_questions_kept(exam, out)


def test_the_marker_beats_example_questions_and_they_stay(tmp_path, exam):

    out, source = _write(_model(tmp_path, "e"), tmp_path / "saida.docx", exam)
    lines = _all_paragraphs(out)

    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER and source.last_result.removed == []
    assert "Quanto vale 1 + 1?" in "\n".join(lines) and "Quanto vale 2 + 2?" in "\n".join(lines)
    assert _index_of(out, "1. Qual é o maior bioma") < _index_of(out, "Quanto vale 1 + 1?")
    _assert_questions_kept(exam, out)


def test_extra_markers_are_removed_with_a_warning_and_the_first_wins(tmp_path, exam):
    document = docx.Document()
    for text in ("{{QUESTOES}}", "Meio.", "{{QUESTOES}}"):
        document.add_paragraph(text)
    model = tmp_path / "dois.docx"
    document.save(str(model))

    out, source = _write(model, tmp_path / "saida.docx", exam)
    assert "{{" not in "".join(_all_paragraphs(out))
    assert any("1 marcador(es) a mais" in w for w in source.last_result.warnings)
    assert _index_of(out, "1. Qual é o maior bioma") < _index_of(out, "Meio.")


def test_the_marker_beats_a_manual_mark_with_a_warning(tmp_path, exam):
    model = _model(tmp_path, "a")
    plan = plan_model(model, ManualMark("0", "after"))
    assert plan.status == md.STATUS_EXPLICIT_MARKER and plan.mode == md.MODE_MARKER and not plan.resolved_by_mark
    assert any("tem prioridade" in warning for warning in plan.warnings)


def test_a_marker_in_a_text_box_does_not_count(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph()._p.append(parse_xml(mb.TEXT_BOX.replace("1. Quanto vale 1 + 1?", "{{QUESTOES}}")))
    model = tmp_path / "caixa.docx"
    document.save(str(model))
    assert md.find_markers(docx.Document(str(model))) == []




def test_example_questions_in_a_clear_range_are_replaced(tmp_path, exam):

    out, source = _write(_model(tmp_path, "b"), tmp_path / "saida.docx", exam)
    result, lines = source.last_result, _all_paragraphs(out)

    assert result.status == md.STATUS_AUTO_DETECTED and result.mode == md.MODE_AUTO
    assert [block.path for block in result.removed] == [str(i) for i in range(3, 12)]
    assert all(len(block.text) <= md.EXCERPT_LIMIT for block in result.removed)
    assert result.removed[0].text == "1. Quanto vale 1 + 1?" and result.removed[1].text == "a) um"
    assert any("9 bloco(s) de questões de exemplo" in warning for warning in result.warnings)
    assert not any("Quanto vale" in line for line in lines)
    assert lines[0] == "PROVA DE MATEMÁTICA" and "Responda com atenção." in lines
    assert _index_of(out, "1. Qual é o maior bioma") < _index_of(out, "Boa prova!")
    _assert_questions_kept(exam, out)


def test_the_removed_blocks_are_summarised_in_at_most_60_characters():
    assert md.excerpt("a" * 100) == "a" * 59 + "…" and len(md.excerpt("a" * 100)) == 60
    assert md.excerpt("a" * 60) == "a" * 60 and md.excerpt("  duas   palavras ") == "duas palavras"


def test_a_range_followed_by_text_of_the_same_style_is_not_clear(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    for line in ("1. Quanto vale 1?", "a) um", "b) dois", "Continuação do último item ou outro texto?"):
        document.add_paragraph(line)
    model = tmp_path / "limite.docx"
    document.save(str(model))

    plan = plan_model(model)
    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("não dá para saber onde a questão termina" in reason for reason in plan.warnings)


def test_a_range_followed_by_a_paragraph_of_another_style_or_a_table_is_clear(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    for line in ("1. Quanto vale 1?", "a) um", "b) dois"):
        document.add_paragraph(line)
    document.add_paragraph("Rodapé do corpo", style="Heading 2")
    model = tmp_path / "estilo.docx"
    document.save(str(model))
    assert plan_model(model).status == md.STATUS_AUTO_DETECTED

    document = docx.Document()
    for line in ("1. Quanto vale 1?", "a) um", "b) dois"):
        document.add_paragraph(line)
    document.add_table(1, 1)
    model = tmp_path / "tabela.docx"
    document.save(str(model))
    plan = plan_model(model)
    assert plan.status == md.STATUS_AUTO_DETECTED and [b.path for b in plan.removed] == ["0", "1", "2"]


def test_a_section_break_or_end_of_body_after_the_range_is_clear(tmp_path):
    document = docx.Document()
    for line in ("1. Quanto vale 1?", "a) um", "b) dois"):
        document.add_paragraph(line)
    model = tmp_path / "fim.docx"
    document.save(str(model))
    assert plan_model(model).status == md.STATUS_AUTO_DETECTED


def test_a_heading_or_text_between_questions_makes_the_range_ambiguous(tmp_path):
    document = docx.Document()
    for line in ("1. Quanto vale 1?", "a) um", "b) dois"):
        document.add_paragraph(line)
    document.add_paragraph("PARTE II", style="Heading 1")
    for line in ("2. Quanto vale 2?", "a) um", "b) dois"):
        document.add_paragraph(line)
    model = tmp_path / "titulo.docx"
    document.save(str(model))
    plan = plan_model(model)
    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("título no meio" in r for r in plan.warnings) and any("texto entre as questões" in r for r in plan.warnings)


def test_only_empty_paragraphs_between_questions_are_allowed(tmp_path):
    document = docx.Document()
    document.add_paragraph("1. Quanto vale 1?")
    document.add_paragraph("a) um")
    document.add_paragraph("")
    document.add_paragraph("2. Quanto vale 2?")
    document.add_paragraph("a) um")
    document.add_paragraph("")
    document.add_paragraph("Fim")
    model = tmp_path / "vazios.docx"
    document.save(str(model))
    plan = plan_model(model)
    assert plan.status == md.STATUS_AUTO_DETECTED and [b.path for b in plan.removed] == ["0", "1", "2", "3", "4"]




def test_questions_in_a_table_need_the_user_and_the_cell_is_a_candidate(tmp_path, exam):

    model = _model(tmp_path, "c")
    before = model.read_bytes()
    plan = plan_model(model)

    assert plan.status == md.STATUS_NEEDS_USER_MARK and not plan.ready and plan.mode is None
    assert "1/0/0/0" in [block.path for block in plan.candidates]
    assert plan.message == md.MESSAGE_NEEDS_USER_MARK
    with pytest.raises(ModelNeedsInput) as needs:
        write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model))
    assert needs.value.plan.status == md.STATUS_NEEDS_USER_MARK
    assert not (tmp_path / "saida.docx").exists() and model.read_bytes() == before


def test_two_discontinuous_groups_need_the_user_and_nothing_changes(tmp_path, exam):

    model = _model(tmp_path, "f")
    before = model.read_bytes()
    plan = plan_model(model)

    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("uma tabela no meio das questões" in reason for reason in plan.warnings)
    assert [block.path for block in plan.candidates] == ["1", "4", "8", "11"]
    with pytest.raises(ModelNeedsInput):
        write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model))
    assert not (tmp_path / "saida.docx").exists() and model.read_bytes() == before


def test_a_body_with_text_but_no_questions_nor_marker_needs_the_user(tmp_path):
    plan = plan_model(_model(tmp_path, "no_questions"))
    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("não tem questões de exemplo nem marcador" in reason for reason in plan.warnings)
    assert plan.candidates and all(block.suggested for block in plan.candidates)


def test_questions_in_a_table_and_in_the_body_are_ambiguous(tmp_path):
    document = docx.Document()
    for line in ("1. Quanto vale 1?", "a) um", "b) dois"):
        document.add_paragraph(line)
    document.add_paragraph("")
    table = document.add_table(1, 1)
    table.cell(0, 0).text = "2. Quanto vale 2?"
    table.cell(0, 0).add_paragraph("a) um")
    model = tmp_path / "ambos.docx"
    document.save(str(model))
    plan = plan_model(model)
    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("dentro de tabela além das do corpo" in reason for reason in plan.warnings)




def test_questions_only_in_a_text_box_need_the_explicit_marker(tmp_path, exam):

    model = _model(tmp_path, "g")
    plan = plan_model(model)

    assert plan.status == md.STATUS_NEEDS_EXPLICIT_MARKER and not plan.ready
    assert plan.message == md.MESSAGE_NEEDS_EXPLICIT_MARKER
    assert md.MESSAGE_NEEDS_EXPLICIT_MARKER == (
        "Não consegui identificar onde ficam as questões neste modelo. Abra o modelo no Word e "
        "escreva {{QUESTOES}} sozinho em um parágrafo, no lugar onde as questões devem entrar. "
        "Depois tente de novo."
    )
    with pytest.raises(ModelNeedsInput):
        write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model))
    assert not (tmp_path / "saida.docx").exists()


def test_a_manual_mark_does_not_help_when_only_the_marker_works(tmp_path):
    plan = plan_model(_model(tmp_path, "g"), ManualMark("0"))
    assert plan.status == md.STATUS_NEEDS_EXPLICIT_MARKER and not plan.ready


def test_a_body_that_is_only_a_content_control_has_no_editable_body(tmp_path):
    document = docx.Document()
    sdt = parse_xml(
        f'<w:sdt {nsdecls("w")}><w:sdtContent><w:p><w:r><w:t>1. Quanto vale 1?</w:t></w:r></w:p></w:sdtContent></w:sdt>'
    )
    document.element.body.insert(0, sdt)
    model = tmp_path / "sdt.docx"
    document.save(str(model))
    plan = plan_model(model)
    assert plan.status == md.STATUS_NEEDS_EXPLICIT_MARKER


def test_a_text_box_with_questions_beside_a_normal_body_with_no_questions_needs_the_marker(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph()._p.append(parse_xml(mb.TEXT_BOX))
    document.add_paragraph("Instruções")
    model = tmp_path / "misto.docx"
    document.save(str(model))
    assert plan_model(model).status == md.STATUS_NEEDS_EXPLICIT_MARKER




def _marked(tmp_path, exam, name, mark):
    out, source = _write(_model(tmp_path, name), tmp_path / "saida.docx", exam, mark=mark)
    return out, source


@pytest.mark.parametrize(
    "mode, expected",
    [("before", ["PROVA", "QUESTOES", "Instruções gerais."]),
     ("after", ["PROVA", "Instruções gerais.", "QUESTOES"]),
     ("replace", ["PROVA", "QUESTOES"])],
)
def test_manual_modes_at_the_top_level(tmp_path, exam, mode, expected):
    out, source = _marked(tmp_path, exam, "no_questions", ManualMark("1", mode))
    lines = _all_paragraphs(out)
    first = _index_of(out, "1. Qual é o maior bioma")
    marks = {"PROVA": _index_of(out, "PROVA")}
    if "Instruções gerais." in expected:
        marks["Instruções gerais."] = _index_of(out, "Instruções gerais.")
    marks["QUESTOES"] = first
    assert [name for name, _ in sorted(marks.items(), key=lambda item: item[1])] == expected
    assert source.last_result.mode == mode
    assert (mode == "replace") == (not any(line == "Instruções gerais." for line in lines))
    _assert_questions_kept(exam, out)


def test_manual_replace_through_replaces_a_range_at_the_top_level(tmp_path, exam):

    out, source = _marked(tmp_path, exam, "f", ManualMark("1", "replace", "6"))
    lines = _all_paragraphs(out)

    assert [block.path for block in source.last_result.removed] == [str(i) for i in range(1, 7)]
    assert lines[0] == "PROVA" and not any("Quanto vale 1?" in line or "Quanto vale 2?" in line for line in lines)
    assert any("Quanto vale 3?" in line for line in lines)
    assert out.tables[0].cell(0, 0).text == "PARTE II"
    _assert_questions_kept(exam, out)


def test_a_manual_mark_resolves_needs_user_mark_for_a_cell(tmp_path, exam):

    for mode, kept in (("replace", False), ("before", True), ("after", True)):
        out, source = _write(_model(tmp_path, "c"), tmp_path / f"saida_{mode}.docx", exam, mark=ManualMark("1/0/0/0", mode))
        cell = out.tables[0].cell(0, 0)
        assert source.last_result.status == md.STATUS_NEEDS_USER_MARK and source.last_result.mode == mode
        assert ("Quanto vale 1 + 1?" in cell.text) is kept
        assert "1. Qual é o maior bioma" in cell.text
        _assert_questions_kept(exam, out)
    out, _ = _write(_model(tmp_path, "c"), tmp_path / "depois.docx", exam, mark=ManualMark("1/0/0/2", "after"))
    texts = [p.text for p in out.tables[0].cell(0, 0).paragraphs]
    assert texts.index("b) dois") < next(i for i, t in enumerate(texts) if t.startswith("1. Qual"))


def test_replacing_the_only_paragraph_of_a_cell_leaves_the_cell_with_the_questions(tmp_path, exam):
    document = docx.Document()
    document.add_table(1, 1).cell(0, 0).text = "AQUI"
    model = tmp_path / "unica.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam, mark=ManualMark("0/0/0/0", "replace"))
    cell = out.tables[0].cell(0, 0)
    assert "AQUI" not in cell.text and "1. Qual é o maior bioma" in cell.text
    assert cell._tc.findall(qn("w:p"))[-1] is not None


def test_a_manual_mark_in_a_cell_is_listed_as_a_cell_block(tmp_path):
    infos = {info.path: info for info in md.list_blocks(md.open_model(_model(tmp_path, "c")))}
    assert infos["1"].kind == "table" and infos["1/0/0/0"].kind == "cell" and infos["1/0/0/2"].text == "b) dois"
    assert infos["0"].kind == "paragraph" and infos["0"].style == "Normal" and infos["0"].text == "PROVA"


@pytest.mark.parametrize(
    "mark, fragment",
    [
        (ManualMark("abc"), "caminho de bloco inválido"),
        (ManualMark("-1"), "caminho de bloco inválido"),
        (ManualMark("1/2"), "caminho de bloco inválido"),
        (ManualMark("1/0/0"), "caminho de bloco inválido"),
        (ManualMark("99"), "o bloco 99 não existe no modelo: o corpo tem"),
        (ManualMark("0/0/0/0"), "o bloco 0 não é uma tabela"),
        (ManualMark("1/5/0/0"), "a tabela 1 tem 1 linha(s); a linha 5 não existe"),
        (ManualMark("1/0/5/0"), "a linha 0 da tabela 1 tem 1 célula(s); a coluna 5 não existe"),
        (ManualMark("1/0/0/9"), "a célula 1/0/0 tem 3 parágrafo(s); o parágrafo 9 não existe"),
        (ManualMark("0", "troca"), "modo de inserção desconhecido"),
        (ManualMark("0", "before", "2"), "só vale com o modo replace"),
        (ManualMark("2", "replace", "0"), "o bloco final (0) vem antes do inicial (2)"),
        (ManualMark("1", "replace", "1/0/0/0"), "só vale em nível superior"),
        (ManualMark("1/0/0/0", "replace", "2"), "só vale em nível superior"),
    ],
)
def test_an_invalid_mark_is_a_friendly_portuguese_error(tmp_path, mark, fragment):
    model = _model(tmp_path, "c")
    with pytest.raises(ModelError) as error:
        plan_model(model, mark)
    assert fragment in str(error.value)


def test_an_empty_body_has_no_block_to_mark(tmp_path):
    with pytest.raises(ModelError, match="o corpo do modelo está vazio"):
        plan_model(_model(tmp_path, "empty"), ManualMark("0"))


def test_a_replaced_paragraph_that_holds_a_section_break_keeps_the_break(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph("EXEMPLO")
    document.add_section()
    document.add_paragraph("Depois da quebra")
    model = tmp_path / "quebra.docx"
    document.save(str(model))
    breaks = [i for i, b in enumerate(md.body_blocks(docx.Document(str(model)))) if md.has_section_break(b)]
    assert breaks == [2]

    out, source = _write(model, tmp_path / "saida.docx", exam, mark=ManualMark("1", "replace", "2"))
    assert len(out.sections) == 2
    assert any("quebra de seção do modelo" in warning for warning in source.last_result.warnings)
    assert "EXEMPLO" not in "".join(_all_paragraphs(out)) and "Depois da quebra" in "".join(_all_paragraphs(out))




def test_an_empty_body_receives_the_questions_at_the_end_with_a_warning(tmp_path, exam):
    out, source = _write(_model(tmp_path, "empty"), tmp_path / "saida.docx", exam)
    assert source.last_result.status == md.STATUS_AUTO_DETECTED and source.last_result.mode == md.MODE_APPEND
    assert any("o corpo está vazio" in warning for warning in source.last_result.warnings)
    _assert_questions_kept(exam, out)
    assert out.sections[0].header.paragraphs[0].text == "Prof. "




VALUES = {"docente": "Ana Paula", "disciplina": "Matemática", "serie": "9º ano", "turma": "A", "cidade": "Recife", "data": "auto"}


def test_fields_are_replaced_in_the_body_headers_and_footers_of_all_variants(tmp_path, exam):
    out, source = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam, fields=VALUES, today=date(2026, 3, 9))
    section = out.sections[0]

    assert section.header.paragraphs[0].text == "Colégio Modelo — Prova de Matemática — Prof. Ana Paula"
    assert section.first_page_header.paragraphs[0].text == "PRIMEIRA PÁGINA — Turma A"
    assert section.first_page_footer.paragraphs[0].text == "Rodapé da primeira página — Recife, 09/03/2026"
    assert "Série: 9º ano" in _all_paragraphs(out)[1]
    assert source.last_result.fields_filled == {
        "docente": 1, "disciplina": 1, "serie": 1, "turma": 1, "cidade": 1, "data": 1,
    }
    assert source.last_result.fields_without_value == []


def test_the_date_auto_is_today_in_dd_mm_aaaa(tmp_path):
    assert md.normalize_field_values({"data": "auto"}, date(2026, 12, 1)) == {"data": "01/12/2026"}
    assert md.normalize_field_values({"Data": " AUTO "}, date(2026, 1, 31)) == {"data": "31/01/2026"}
    assert md.normalize_field_values({"data": "10/10/2026"}) == {"data": "10/10/2026"}
    assert md.normalize_field_values({"data": "auto"})["data"] == date.today().strftime("%d/%m/%Y")


def test_field_names_accept_case_and_accent_and_unknown_ones_are_an_error():
    assert md.normalize_field_values({"Série": "9", "DOCENTE": "Ana"}) == {"serie": "9", "docente": "Ana"}
    with pytest.raises(ModelError, match="campo desconhecido: 'professor'"):
        md.normalize_field_values({"professor": "Ana"})
    with pytest.raises(ModelError):
        ModelSource(Path("x.docx"), fields={"professor": "Ana"})


def test_fields_split_into_several_runs_keep_the_format_of_the_first(tmp_path, exam):

    out, source = _write(
        _model(tmp_path, "d"), tmp_path / "saida.docx", exam,
        fields={"docente": "Ana", "turma": "9A", "serie": "9º", "cidade": "Rio", "estudante": "Beto", "data": "01/02/2026", "disciplina": "Física"},
    )
    section = out.sections[0]
    header = section.header.paragraphs[0]
    assert header.text == "Prof. Ana - Turma: 9A"
    assert header.runs[0].text == "Prof. Ana" and header.runs[0].bold is True
    assert section.footer.paragraphs[0].text == "Série: 9º / Rio"
    lines = _all_paragraphs(out)
    assert lines[0] == "Estudante: Beto"
    body = out.paragraphs[0]
    assert body.runs[0].italic is True and body.runs[0].text == "Estudante: Beto"
    assert lines[1] == "Data: 01/02/2026   Disciplina: Física   Outro: {foo}"
    assert source.last_result.fields_without_value == []


def test_a_field_without_a_value_is_left_empty_and_listed(tmp_path, exam):
    out, source = _write(_model(tmp_path, "d"), tmp_path / "saida.docx", exam, fields={"docente": "Ana"})
    result = source.last_result

    assert out.sections[0].header.paragraphs[0].text == "Prof. Ana - Turma: "
    assert result.fields_without_value == ["disciplina", "serie", "turma", "estudante", "cidade", "data"]
    assert any(w.startswith("campos sem valor") and "{turma}" in w and "{cidade}" in w for w in result.warnings)
    _, other = _write(_model(tmp_path, "d"), tmp_path / "saida2.docx", exam, fields={"docente": "Ana", "turma": ""})
    assert "turma" in other.last_result.fields_without_value


def test_text_that_is_not_a_field_is_not_touched(tmp_path, exam):
    out, _ = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam, fields=VALUES)
    assert "Estudante: ______" in _all_paragraphs(out)[1]
    assert out.sections[0].header.tables[0].cell(0, 0).text == "Estudante: ______"


def test_find_tokens_lists_them_by_part_of_the_document(tmp_path):
    tokens = md.find_tokens(md.open_model(_model(tmp_path, "a")))
    assert tokens == {
        "corpo": ["{serie}"],
        "cabeçalho da seção 1": ["{disciplina}", "{docente}"],
        "cabeçalho da seção 1 (primeira página)": ["{turma}"],
        "rodapé da seção 1 (primeira página)": ["{cidade}", "{data}"],
    }
    assert md.find_tokens(md.open_model(_model(tmp_path, "d")))["cabeçalho da seção 1"] == ["{docente}", "{turma}"]


def test_a_token_inside_a_text_box_is_replaced_and_counted_once():
    document = docx.Document()
    box = mb.TEXT_BOX.replace("1. Quanto vale 1 + 1?", "Prof. {docente}")
    document.add_paragraph()._p.append(parse_xml(box))
    assert md.find_tokens(document) == {"corpo": ["{docente}"]}
    report = md.fill_fields(document, {"docente": "Ana"})
    assert report.filled == {"docente": 1} and "Prof. Ana" in "".join(t.text for t in document.element.body.iter(qn("w:t")))


@pytest.mark.parametrize(
    "pieces, expected",
    [
        (["{doc", "ente}"], ["Ana", ""]),
        (["a {", "docente", "} b"], ["a Ana", "", " b"]),
        (["{docente}"], ["Ana"]),
        (["x{docente}y{turma}z"], ["xAnayAz"]),
        (["{", "d", "o", "c", "e", "n", "t", "e", "}"], ["Ana", "", "", "", "", "", "", "", ""]),
    ],
)
def test_the_token_replacement_across_runs(pieces, expected):
    document = docx.Document()
    paragraph = document.add_paragraph()
    for piece in pieces:
        paragraph.add_run(piece)
    md.fill_fields(document, {"docente": "Ana", "turma": "A"})
    assert [t.text for t in document.element.body.iter(qn("w:t"))] == expected




def _style_names(document, run_parent_style: str) -> list[str]:
    return [p.style.name for p in document.paragraphs if p.text.startswith(run_parent_style)]


def test_named_styles_of_the_model_have_priority(tmp_path, exam):
    out, source = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam)
    styles = {p.text[:2]: p.style.name for p in out.paragraphs if p.text[:2] in ("1.", "a)", "b)")}

    assert styles == {"1.": "Questão", "a)": "Alternativa", "b)": "Alternativa"}
    assert source.last_result.question_style == {
        "statement": "estilo do modelo 'Questão'", "alternative": "estilo do modelo 'Alternativa'",
    }
    assert all(r.bold for r in next(p for p in out.paragraphs if p.text.startswith("1. ")).runs[:1])


@pytest.mark.parametrize(
    "statement, alternative", [("QUESTÃO", "alternativa"), ("questao", "Alternativas"), ("Enunciado", "ALTERNATIVA"), ("Exercício", "Alternativa"), ("Exercícios", "alternativas")]
)
def test_the_style_names_are_matched_without_case_accent_or_plural(tmp_path, exam, statement, alternative):
    document = docx.Document()
    for name in (statement, alternative):
        document.styles.add_style(name, docx.enum.style.WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("{{QUESTOES}}")
    model = tmp_path / "estilos.docx"
    document.save(str(model))
    assert md.find_named_style(md.open_model(model), md.STATEMENT_STYLE_NAMES) == statement
    assert md.find_named_style(md.open_model(model), md.ALTERNATIVE_STYLE_NAMES) == alternative


def test_a_character_style_with_a_matching_name_is_not_used(tmp_path):
    document = docx.Document()
    document.styles.add_style("Questão", docx.enum.style.WD_STYLE_TYPE.CHARACTER)
    document.add_paragraph("{{QUESTOES}}")
    model = tmp_path / "caractere.docx"
    document.save(str(model))
    assert md.find_named_style(md.open_model(model), md.STATEMENT_STYLE_NAMES) is None


def test_without_named_styles_the_format_of_the_example_questions_is_used(tmp_path, exam):

    out, source = _write(_model(tmp_path, "b"), tmp_path / "saida.docx", exam)
    statement = next(p for p in out.paragraphs if p.text.startswith("1. Qual"))
    alternative = next(p for p in out.paragraphs if p.text.startswith("a) Cerrado"))

    assert source.last_result.question_style["statement"] == "formato das questões de exemplo do modelo"
    assert statement.runs[0].bold is True and statement.runs[0].font.name == "Arial" and statement.runs[0].font.size.pt == 12
    assert statement.paragraph_format.space_after.pt == 4
    assert alternative.paragraph_format.left_indent.cm == pytest.approx(1, abs=0.01)
    assert alternative.runs[0].font.size.pt == 11 and alternative.runs[0].font.name == "Arial"
    assert alternative.runs[0].bold is not True


def test_the_example_marker_without_bold_makes_the_numbers_plain(tmp_path, exam):
    document = docx.Document()
    for number in (1, 2):
        paragraph = document.add_paragraph()
        paragraph.add_run(f"{number}. ")
        paragraph.add_run("Texto").font.size = docx.shared.Pt(13)
        document.add_paragraph("a) um")
        document.add_paragraph("b) dois")
    document.add_paragraph("")
    document.add_paragraph("Fim")
    model = tmp_path / "semnegrito.docx"
    document.save(str(model))
    out, source = _write(model, tmp_path / "saida.docx", exam)
    first = next(p for p in out.paragraphs if p.text.startswith("1. Qual"))
    assert source.last_result.question_style["statement"] == "formato das questões de exemplo do modelo"
    assert first.runs[0].bold is not True and first.runs[0].font.size.pt == 13


def test_examples_without_any_own_format_fall_back_to_the_default(tmp_path, exam):
    document = docx.Document()
    for line in ("1. Quanto?", "a) um", "b) dois", "", "Fim"):
        document.add_paragraph(line)
    model = tmp_path / "simples.docx"
    document.save(str(model))
    _, source = _write(model, tmp_path / "saida.docx", exam)
    assert source.last_result.question_style == {
        "statement": "estilo Normal do modelo com os padrões do gerador",
        "alternative": "estilo Normal do modelo com os padrões do gerador",
    }


def test_a_model_without_examples_or_styles_uses_the_default_and_keeps_bold_numbers(tmp_path, exam):
    out, source = _write(_model(tmp_path, "d"), tmp_path / "saida.docx", exam)
    first = next(p for p in out.paragraphs if p.text.startswith("1. Qual"))
    assert first.runs[0].bold is True and first.style.name == "Normal"
    assert source.last_result.question_style["statement"].startswith("estilo Normal")


def test_numbering_of_the_questions_and_labels_stay_as_text(tmp_path, exam):
    out, _ = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam)
    numbers = [p.text[:2] for p in out.paragraphs if p.text[:1].isdigit()]
    assert numbers == ["1.", "2.", "3."]
    assert {p.text[:2] for p in out.paragraphs if p.text[1:2] == ")"} == {"a)", "b)", "c)", "d)", "e)"}




def _sect_prs(document):
    return list(document.element.body.iter(qn("w:sectPr")))


def _cols(sect) -> tuple[str | None, str | None]:
    cols = sect.find(qn("w:cols"))
    return (None, None) if cols is None else (cols.get(qn("w:num")), cols.get(qn("w:space")))


def test_by_default_the_model_columns_are_inherited_and_sections_untouched(tmp_path, exam):
    out, _ = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam)
    assert len(_sect_prs(out)) == 1 and _cols(_sect_prs(out)[0])[0] in (None, "1")


def test_a_model_with_two_columns_keeps_them_by_default(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}")
    sect = document.sections[0]._sectPr
    cols = sect.find(qn("w:cols"))
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "500")
    model = tmp_path / "duas.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam)
    assert len(_sect_prs(out)) == 1 and _cols(_sect_prs(out)[0]) == ("2", "500")


def test_columns_apply_only_to_the_range_with_continuous_section_breaks(tmp_path, exam):
    out, _ = _write(_model(tmp_path, "a"), tmp_path / "saida.docx", exam, columns=2)
    sects = _sect_prs(out)

    assert len(sects) == 3
    body = out.element.body
    kinds = [(child.tag.endswith("}p"), md.has_section_break(child)) for child in body if child.tag.endswith("}p")]
    before, range_sect, final = sects[0], sects[1], sects[2]
    assert _cols(before)[0] in (None, "1") and _cols(range_sect) == ("2", "708") and _cols(final)[0] in (None, "1")
    assert range_sect.find(qn("w:type")).get(qn("w:val")) == "continuous"
    assert final.find(qn("w:type")).get(qn("w:val")) == "continuous"
    assert before.find(qn("w:type")) is None or before.find(qn("w:type")).get(qn("w:val")) != "continuous"
    for sect in sects:
        assert sect.find(qn("w:pgBorders")) is not None
        assert sect.find(qn("w:pgMar")).get(qn("w:left")) == sects[0].find(qn("w:pgMar")).get(qn("w:left"))
    assert before.find(qn("w:titlePg")) is not None
    assert range_sect.find(qn("w:titlePg")) is None and final.find(qn("w:titlePg")) is None
    assert before.findall(qn("w:headerReference")) and range_sect.findall(qn("w:headerReference"))
    assert len(kinds) > 3
    paragraphs = list(body.iter(qn("w:p")))
    texts = [Paragraph(p, out._body).text for p in paragraphs]
    last_break = max(i for i, p in enumerate(paragraphs) if md.has_section_break(p))
    assert texts.index("Boa prova!") > last_break or md.has_section_break(paragraphs[texts.index("Boa prova!")]) is False


def test_columns_one_also_applies_to_the_range(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("ANTES")
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("DEPOIS")
    sect = document.sections[0]._sectPr
    sect.find(qn("w:cols")).set(qn("w:num"), "2")
    sect.find(qn("w:cols")).set(qn("w:space"), "500")
    model = tmp_path / "duas.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam, columns=1)
    sects = _sect_prs(out)
    assert [_cols(s)[0] for s in sects] == ["2", "1", "2"]


def test_the_range_at_the_very_start_of_the_body_keeps_the_first_page_header(tmp_path, exam):
    document = docx.Document()
    document.sections[0].different_first_page_header_footer = True
    document.sections[0].first_page_header.paragraphs[0].text = "PRIMEIRA"
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Fim")
    model = tmp_path / "inicio.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam, columns=2)
    sects = _sect_prs(out)
    assert len(sects) == 2
    assert sects[0].find(qn("w:titlePg")) is not None and sects[1].find(qn("w:titlePg")) is None
    assert out.sections[0].first_page_header.paragraphs[0].text == "PRIMEIRA"


def test_the_range_at_the_end_of_the_body_leaves_a_paragraph_for_the_original_section(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("ANTES")
    document.add_paragraph("{{QUESTOES}}")
    model = tmp_path / "fim.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam, columns=2)
    body = list(out.element.body)
    assert body[-1].tag == qn("w:sectPr") and body[-2].tag == qn("w:p") and md.paragraph_text(body[-2]) == ""
    assert not md.has_section_break(body[-2])


def test_columns_after_a_table_use_a_separator_paragraph(tmp_path, exam):
    document = docx.Document()
    document.add_table(1, 1).cell(0, 0).text = "TABELA"
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("DEPOIS")
    model = tmp_path / "tabela.docx"
    document.save(str(model))
    out, _ = _write(model, tmp_path / "saida.docx", exam, columns=2)
    assert len(_sect_prs(out)) == 3
    separator = out.element.body[1]
    assert separator.tag == qn("w:p") and md.has_section_break(separator) and md.paragraph_text(separator) == ""


def test_columns_inside_a_table_cell_are_ignored_with_a_warning(tmp_path, exam):
    out, source = _write(_model(tmp_path, "c"), tmp_path / "saida.docx", exam, mark=ManualMark("1/0/0/0", "replace"), columns=2)
    assert len(_sect_prs(out)) == 1
    assert any("só valem em nível superior do corpo" in warning for warning in source.last_result.warnings)


def test_invalid_columns_are_an_error():
    with pytest.raises(ModelError, match="colunas deve ser 1 ou 2"):
        ModelSource(Path("x.docx"), columns=3)




def _parts(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as package:
        return {name: package.read(name) for name in package.namelist()}


def _resaved(model: Path, tmp_path: Path) -> Path:

    target = tmp_path / "regravado.docx"
    docx.Document(str(model)).save(str(target))
    return target


def test_headers_footers_styles_theme_and_settings_stay_identical(tmp_path, exam):
    model = _model(tmp_path, "a", tokens=False)
    out, _ = _write(model, tmp_path / "saida.docx", exam)
    before, after = _parts(_resaved(model, tmp_path)), _parts(tmp_path / "saida.docx")

    kept = [name for name in before if name.startswith(("word/header", "word/footer", "word/media/"))]
    assert kept and any(name.startswith("word/header") for name in kept) and any(name.startswith("word/footer") for name in kept)
    for name in [*kept, "word/styles.xml", "word/settings.xml", "word/theme/theme1.xml", "word/numbering.xml", "word/fontTable.xml"]:
        if name in before:
            assert after[name] == before[name], name
    assert sorted(before) == sorted(after)
    assert any(name.startswith("word/media/") for name in after)


def test_page_borders_margins_first_page_and_the_header_logo_survive(tmp_path, exam):
    model = _model(tmp_path, "a")
    out, _ = _write(model, tmp_path / "saida.docx", exam)
    sect = out.sections[0]._sectPr
    original = docx.Document(str(model)).sections[0]

    assert sect.find(qn("w:pgBorders")) is not None and len(sect.find(qn("w:pgBorders"))) == 4
    assert sect.find(qn("w:pgBorders")).get(qn("w:offsetFrom")) == "page"
    assert out.sections[0].left_margin == original.left_margin and abs(original.left_margin - docx.shared.Cm(2.5)) < 500
    assert out.sections[0].top_margin == original.top_margin and abs(original.top_margin - docx.shared.Cm(2.0)) < 500
    assert out.sections[0].different_first_page_header_footer is True
    header = out.sections[0].header
    assert header.tables[0].cell(0, 1)._tc.xpath(".//w:drawing") and header.tables[0].cell(0, 1)._tc.xpath(".//a:blip")
    footer_xml = out.sections[0].footer._element.xml
    assert "PAGE" in footer_xml and "NUMPAGES" in footer_xml


def test_the_output_reopens_in_python_docx_and_is_a_valid_package(tmp_path, exam):
    for name in "abde":
        out, _ = _write(_model(tmp_path, name), tmp_path / f"saida_{name}.docx", exam)
        assert len(out.paragraphs) > 10
        with zipfile.ZipFile(tmp_path / f"saida_{name}.docx") as package:
            assert package.testzip() is None
            assert "word/document.xml" in package.namelist()


def test_the_model_file_itself_is_never_modified(tmp_path, exam):
    model = _model(tmp_path, "b")
    before = model.read_bytes()
    _write(model, tmp_path / "saida.docx", exam, fields=VALUES)
    plan_model(model)
    inspect_model(model)
    list_model_blocks(model)
    assert model.read_bytes() == before


def test_the_output_is_written_as_a_document_even_from_a_dotx(tmp_path, exam):
    model = _model(tmp_path, "a")
    template = tmp_path / "modelo.dotx"
    with zipfile.ZipFile(model) as source, zipfile.ZipFile(template, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(md._DOCUMENT_TYPE.encode(), md._TEMPLATE_TYPE.encode())
            target.writestr(item, data)
    with pytest.raises(Exception):
        docx.Document(str(template))
    out, source = _write(template, tmp_path / "saida.docx", exam)
    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER
    with zipfile.ZipFile(tmp_path / "saida.docx") as package:
        assert md._DOCUMENT_TYPE in package.read("[Content_Types].xml").decode()
    _assert_questions_kept(exam, out)
    assert plan_model(template).status == md.STATUS_EXPLICIT_MARKER




def test_unsupported_missing_and_broken_files_are_friendly_errors(tmp_path):
    good = _model(tmp_path, "a")
    cases = {
        "nao_existe.docx": ("modelo não encontrado", None),
        "modelo.doc": ("o formato .doc (Word 97-2003) não é aceito", b"qualquer coisa"),
        "modelo.docm": ("modelo com macros (.docm) não é aceito", good.read_bytes()),
        "modelo.odt": ("formato de modelo não suportado (.odt)", b"x"),
        "modelo": ("formato de modelo não suportado (sem extensão)", b"x"),
        "estragado.docx": ("está corrompido ou não é um documento Word válido", b"isto nao e um zip"),
        "senha.docx": ("protegido por senha", md._OLE_MAGIC + b"\x00" * 64),
    }
    for name, (fragment, content) in cases.items():
        path = tmp_path / name
        if content is not None:
            path.write_bytes(content)
        with pytest.raises(ModelError, match=re.escape(fragment)):
            md.open_model(path)
    assert "salve uma cópia como .docx" in str(pytest.raises(ModelError, md.open_model, tmp_path / "modelo.docm").value)
    with pytest.raises(ModelError, match="não é um arquivo"):
        md.open_model(tmp_path)


def test_a_docx_with_the_macro_content_type_is_refused(tmp_path):
    source = _model(tmp_path, "a")
    target = tmp_path / "disfarcado.docx"
    with zipfile.ZipFile(source) as package, zipfile.ZipFile(target, "w") as out:
        for item in package.infolist():
            data = package.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(md._DOCUMENT_TYPE.encode(), b"application/vnd.ms-word.document.macroEnabled.main+xml")
            out.writestr(item, data)
    with pytest.raises(ModelError, match="macros"):
        md.open_model(target)


def test_a_zip_that_is_not_a_word_package_is_corrupted(tmp_path):
    path = tmp_path / "zip.docx"
    with zipfile.ZipFile(path, "w") as package:
        package.writestr("qualquer.txt", "x")
    with pytest.raises(ModelError, match="corrompido"):
        md.open_model(path)
    path2 = tmp_path / "zip2.docx"
    with zipfile.ZipFile(path2, "w") as package:
        package.writestr("[Content_Types].xml", "<Types/>")
    with pytest.raises(ModelError, match="fora do padrão|corrompido"):
        md.open_model(path2)


def test_macros_in_the_package_are_detected(tmp_path):
    model = _model(tmp_path, "a")
    assert not md.has_macros(model)
    with zipfile.ZipFile(model, "a") as package:
        package.writestr("word/vbaProject.bin", b"x")
    assert md.has_macros(model) and not md.has_macros(tmp_path / "nada.docx")


def test_the_fonts_of_the_model_include_styles_runs_headers_and_the_theme(tmp_path):
    document = docx.Document()
    document.styles["Normal"].font.name = "Calibri"
    document.add_paragraph().add_run("x").font.name = "Comic Sans MS"
    document.sections[0].header.paragraphs[0].add_run("h").font.name = "Courier New"
    document.sections[0].footer.paragraphs[0].add_run("f").font.name = "Wingdings"
    model = tmp_path / "fontes.docx"
    document.save(str(model))
    fonts = md.model_fonts(md.open_model(model))
    assert {"Calibri", "Comic Sans MS", "Courier New", "Wingdings"} <= set(fonts)
    assert fonts == sorted(fonts, key=str.casefold)
    warnings = md.font_warnings(fonts)
    assert any("'Comic Sans MS'" in w for w in warnings) and any("'Wingdings'" in w for w in warnings)
    assert not any("Calibri" in w or "Courier New" in w for w in warnings)
    assert all("o PDF vai usar uma fonte substituta" in w and "o Word mantém o nome original" in w for w in warnings)


def test_theme_fonts_are_resolved(tmp_path):
    document = docx.Document()
    run = document.add_paragraph().add_run("x")
    rfonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:asciiTheme="majorHAnsi" w:hAnsiTheme="minorHAnsi"/>')
    run._r.get_or_add_rPr().append(rfonts)
    theme = md._theme_fonts(document)
    assert set(theme) == {"major", "minor"}
    assert {theme["major"], theme["minor"]} <= set(md.model_fonts(document))


@pytest.mark.parametrize(
    "name, equivalent",
    [
        ("Calibri", "Carlito"), ("calibri", "Carlito"), ("Cambria", "Caladea"), ("Arial", "Liberation Sans"),
        ("Times New Roman", "Liberation Serif"), ("Courier New", "Liberation Mono"),
        ("Liberation Serif", "Liberation Serif"), ("DejaVu Sans", "DejaVu Sans"), ("Carlito", "Carlito"),
        ("Comic Sans MS", None), ("Garamond", None), ("Wingdings", None),
    ],
)
def test_the_free_equivalents_of_office_fonts(name, equivalent):
    assert md.font_equivalent(name) == equivalent


def test_the_bundled_font_list_matches_the_libreoffice_copy():
    fonts = Path(__file__).parent.parent.parent / "build" / "libreoffice" / "share" / "fonts" / "truetype"
    if not fonts.is_dir():
        pytest.skip("a cópia do LibreOffice não está em build/")
    stems = {path.stem.split("-")[0] for path in fonts.glob("*.ttf")}
    for family in ("Caladea", "Carlito", "LiberationSans", "LiberationSerif", "LiberationMono", "LiberationSansNarrow"):
        assert family in stems
    assert len(list(fonts.glob("*.ttf"))) == 69




def test_the_inspection_of_model_a(tmp_path):
    inspection = inspect_model(_model(tmp_path, "a"))
    data = inspection.to_dict()

    assert inspection.plan.status == md.STATUS_EXPLICIT_MARKER and not inspection.errors
    assert inspection.question_style == {
        "statement": "estilo do modelo 'Questão'", "alternative": "estilo do modelo 'Alternativa'",
    }
    assert inspection.sections == [{"number": 1, "columns": 1, "page_borders": True, "different_first_page": True}]
    assert inspection.even_odd_headers is False and inspection.macros is False
    assert dict(inspection.fonts)["Arial"] == "Liberation Sans"
    assert data["plan"]["status"] == "explicit_marker" and data["tokens"]["corpo"] == ["{serie}"]
    assert data["fonts"][0].keys() == {"name", "equivalent"}


def test_the_inspection_reports_an_open_error_without_raising(tmp_path):
    inspection = inspect_model(tmp_path / "nao_existe.docx")
    assert inspection.plan is None and "modelo não encontrado" in inspection.errors[0]
    assert inspection.to_dict()["plan"] is None


def test_even_and_odd_headers_are_reported(tmp_path):
    document = docx.Document()
    document.settings.odd_and_even_pages_header_footer = True
    document.add_paragraph("{{QUESTOES}}")
    model = tmp_path / "pares.docx"
    document.save(str(model))
    assert inspect_model(model).even_odd_headers is True


def test_list_model_blocks_marks_the_suggested_candidates(tmp_path):
    blocks = {b.path: b for b in list_model_blocks(_model(tmp_path, "f"))}
    assert [path for path, b in blocks.items() if b.suggested] == ["1", "4", "8", "11"]
    assert blocks["7"].kind == "table" and blocks["7/0/0/0"].text == "PARTE II" and blocks["7/0/0/0"].kind == "cell"
    marked = {b.path for b in list_model_blocks(_model(tmp_path, "b")) if b.suggested}
    assert marked == {str(i) for i in range(3, 12)}
    assert {b.path for b in list_model_blocks(_model(tmp_path, "a")) if b.suggested} == {"2"}


def test_plan_to_dict_is_the_structure_the_gui_will_reuse(tmp_path):
    data = plan_model(_model(tmp_path, "f")).to_dict()
    assert set(data) == {"status", "mode", "ready", "resolved_by_mark", "message", "candidates", "removed", "warnings"}
    assert data["status"] == "needs_user_mark" and data["ready"] is False and data["candidates"][0]["path"] == "1"
    assert set(data["candidates"][0]) == {"path", "kind", "style", "text", "suggested"}
    auto = plan_model(_model(tmp_path, "b")).to_dict()
    assert auto["status"] == "auto_detected" and auto["mode"] == "auto" and len(auto["removed"]) == 9 and auto["ready"]




def test_the_pdf_is_made_from_the_word_built_on_the_model(tmp_path, exam):
    from exercise_formatter.output import pdf_writer

    try:
        pdf_writer.require_soffice()
    except ImportError:
        pytest.skip("o LibreOffice não está disponível")
    pymupdf = pytest.importorskip("pymupdf")
    target = tmp_path / "saida.pdf"
    source = ModelSource(_model(tmp_path, "a"), fields=VALUES)
    pdf_writer.write_pdf(exam, target, model=source)
    with pymupdf.open(target) as pdf:
        text = pdf[0].get_text()
    assert "PRIMEIRA PÁGINA — Turma A" in text and "Recife" in text and "Qual é o maior bioma" in text
    assert source.last_result.status == md.STATUS_EXPLICIT_MARKER


def test_a_missing_python_docx_is_reported(monkeypatch):
    monkeypatch.setattr(md, "docx", None)
    with pytest.raises(ImportError, match="python-docx"):
        md.require_docx()
