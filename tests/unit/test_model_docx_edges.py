"""Casos de borda do modelo de prova: limites da faixa automática, estados que dependem de um
detalhe, campos em cópias de reserva e em cabeçalhos repetidos, numeração de página nas seções
das colunas, largura das imagens e avisos. Complementa ``test_model_docx.py``."""

import copy
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

from exercise_formatter.domain.document import RawParagraph, RawRun, RichRawDocument  # noqa: E402
from exercise_formatter.output import model_docx as md  # noqa: E402
from exercise_formatter.output.docx_writer import write_docx  # noqa: E402
from exercise_formatter.pipeline import model as pipeline_model  # noqa: E402
from exercise_formatter.pipeline.model import ManualMark, ModelSource, plan_model, scan_examples  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

TXT = FIXTURES / "txt" / "prova_completa_dot.txt"


@pytest.fixture(scope="module")
def exam():
    return run_file(TXT)


def _save(document, tmp_path, name="modelo.docx") -> Path:
    path = tmp_path / name
    document.save(str(path))
    return path


def _questions(document, count=2):
    for number in range(1, count + 1):
        document.add_paragraph(f"{number}. Quanto vale {number}?")
        document.add_paragraph("a) um")
        document.add_paragraph("b) dois")




def test_a_non_empty_paragraph_after_the_range_with_a_section_break_is_a_clear_limit(tmp_path):
    document = docx.Document()
    _questions(document)
    follower = document.add_paragraph("Texto do mesmo estilo")
    follower._p.get_or_add_pPr().append(parse_xml(f"<w:sectPr {nsdecls('w')}/>"))
    plan = plan_model(_save(document, tmp_path))
    assert plan.status == md.STATUS_AUTO_DETECTED and [b.path for b in plan.removed] == [str(i) for i in range(6)]


def test_a_body_that_is_only_a_content_control_without_questions_needs_the_marker(tmp_path):
    document = docx.Document()
    sdt = parse_xml(f'<w:sdt {nsdecls("w")}><w:sdtContent><w:p><w:r><w:t>Conteúdo</w:t></w:r></w:p></w:sdtContent></w:sdt>')
    document.element.body.insert(0, sdt)
    plan = plan_model(_save(document, tmp_path))
    assert plan.status == md.STATUS_NEEDS_EXPLICIT_MARKER and plan.message == md.MESSAGE_NEEDS_EXPLICIT_MARKER


def test_a_text_box_with_questions_beside_a_clear_range_is_ambiguous(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph()._p.append(parse_xml(mb.TEXT_BOX))
    document.add_paragraph("")
    _questions(document)
    document.add_paragraph("")
    document.add_paragraph("Fim")
    plan = plan_model(_save(document, tmp_path))
    assert plan.status == md.STATUS_NEEDS_USER_MARK
    assert any("caixa de texto ou controle de conteúdo além das do corpo" in reason for reason in plan.warnings)


def test_a_body_of_only_empty_paragraphs_is_empty_and_gets_the_questions_at_the_end(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("")
    document.add_paragraph("")
    model = _save(document, tmp_path)
    plan = plan_model(model)
    assert plan.status == md.STATUS_AUTO_DETECTED and plan.mode == md.MODE_APPEND
    source = ModelSource(model)
    write_docx(exam, tmp_path / "saida.docx", model=source)
    out = docx.Document(str(tmp_path / "saida.docx"))
    assert out.paragraphs[0].text == "" and out.paragraphs[1].text == ""
    assert out.paragraphs[2].text != ""
    with pytest.raises(md.ModelError):
        plan_model(model, ManualMark("9"))


def test_a_range_of_a_single_block_can_be_replaced_through_itself(tmp_path):
    model = mb.build_model_f(tmp_path / "f.docx")
    plan = plan_model(model, ManualMark("1", "replace", "1"))
    assert [block.path for block in plan.removed] == ["1"] and plan.ready


def test_a_cell_paragraph_outside_the_range_is_checked(tmp_path):
    model = mb.build_model_c(tmp_path / "c.docx")
    with pytest.raises(md.ModelError, match="a célula 1/0/0 tem 3 parágrafo"):
        plan_model(model, ManualMark("1/0/0/3"))
    assert plan_model(model, ManualMark("1/0/0/2")).ready


def test_the_scan_gives_up_when_the_extractor_and_the_body_disagree(tmp_path, monkeypatch):
    model = mb.build_model_b(tmp_path / "b.docx")
    assert len(scan_examples(model, md.open_model(model)).exercises) == 3

    class Stub:
        def __init__(self, path, **kwargs):
            pass

        def extract(self):
            return RichRawDocument(source_path="x", paragraphs=[RawParagraph(runs=[RawRun(text="1. A")])])

    monkeypatch.setattr(pipeline_model, "DocxExtractor", Stub)
    assert scan_examples(model, md.open_model(model)).exercises == ()


def test_an_extractor_error_is_a_friendly_model_error(tmp_path, monkeypatch):
    from exercise_formatter.extraction.docx import DocxReadError

    model = mb.build_model_b(tmp_path / "b.docx")

    class Broken:
        def __init__(self, path, **kwargs):
            pass

        def extract(self):
            raise DocxReadError("não foi possível ler")

    monkeypatch.setattr(pipeline_model, "DocxExtractor", Broken)
    with pytest.raises(md.ModelError, match="não foi possível ler o modelo b.docx"):
        scan_examples(model, md.open_model(model))


def test_the_scan_maps_paragraph_offsets_to_body_blocks_even_with_a_table_before(tmp_path):
    document = docx.Document()
    document.add_table(1, 1).cell(0, 0).text = "CABEÇALHO"
    _questions(document, 2)
    scan = scan_examples(_save(document, tmp_path), document)
    assert [(e.marker_block, e.alternative_blocks) for e in scan.exercises] == [(1, (2, 3)), (4, (5, 6))]




def test_auto_is_only_the_date_not_any_field():
    assert md.normalize_field_values({"docente": "auto"}) == {"docente": "auto"}


def test_a_fallback_copy_of_a_text_box_is_not_counted_twice_but_both_copies_are_replaced():
    document = docx.Document()
    xml = (
        f'<w:r {nsdecls("w")} xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        "<mc:AlternateContent><mc:Choice><w:txbxContent><w:p><w:r><w:t>Prof. {docente}</w:t></w:r></w:p></w:txbxContent></mc:Choice>"
        "<mc:Fallback><w:txbxContent><w:p><w:r><w:t>Prof. {docente}</w:t></w:r></w:p></w:txbxContent></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )
    document.add_paragraph()._p.append(parse_xml(xml))
    assert md.find_tokens(document) == {"corpo": ["{docente}"]}
    md.fill_fields(document, {"docente": "Ana"})
    assert [t.text for t in document.element.body.iter(qn("w:t"))] == ["Prof. Ana", "Prof. Ana"]


def test_a_header_shared_by_two_sections_is_read_once():
    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "Prof. {docente}"
    document.add_section()
    first, second = document.sections
    reference = first._sectPr.find(qn("w:headerReference"))
    second._sectPr.insert(0, copy.deepcopy(reference))
    assert not second.header.is_linked_to_previous
    assert md.find_tokens(document) == {"cabeçalho da seção 1": ["{docente}"]}




def _example_model(tmp_path, numbered=False, explicit_plain_marker=False, sized=False):
    document = docx.Document()
    for number in (1, 2):
        paragraph = document.add_paragraph()
        marker = paragraph.add_run(f"{number}. ")
        if explicit_plain_marker:
            marker.bold = False
        else:
            marker.bold = True
        text = paragraph.add_run("Texto")
        if sized:
            text.font.size = Pt(13)
        if numbered:
            paragraph._p.get_or_add_pPr().append(
                parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>')
            )
        document.add_paragraph("a) um")
    document.add_paragraph("")
    document.add_paragraph("Fim")
    return _save(document, tmp_path)


def test_the_automatic_numbering_of_an_example_is_not_copied(tmp_path, exam):
    model = _example_model(tmp_path, numbered=True, sized=True)
    write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model))
    out = docx.Document(str(tmp_path / "saida.docx"))
    assert not list(out.element.body.iter(qn("w:numPr")))


def test_a_marker_with_bold_explicitly_off_is_not_bold(tmp_path, exam):
    model = _example_model(tmp_path, explicit_plain_marker=True, sized=True)
    write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model))
    out = docx.Document(str(tmp_path / "saida.docx"))
    first = next(p for p in out.paragraphs if p.text.startswith("1. Qual"))
    assert first.runs[0].bold is not True
    bold = _example_model(tmp_path / ".." / tmp_path.name, sized=True)
    write_docx(exam, tmp_path / "saida2.docx", model=ModelSource(bold))
    again = docx.Document(str(tmp_path / "saida2.docx"))
    assert next(p for p in again.paragraphs if p.text.startswith("1. Qual")).runs[0].bold is True


def test_the_example_font_does_not_overwrite_what_a_run_already_has():
    document = docx.Document()
    paragraph = document.add_paragraph()
    run = paragraph.add_run("texto")
    run.font.size = Pt(9)
    style = md.QuestionStyle(
        statement=md.RoleStyle("examples", rpr=[parse_xml(f'<w:sz {nsdecls("w")} w:val="26"/>')])
    )
    style.finish(paragraph, "statement")
    assert run.font.size == Pt(9) and len(run._r.rPr.findall(qn("w:sz"))) == 1
    other = document.add_paragraph().add_run("outro")
    style.finish(other._parent, "statement")
    assert other.font.size == Pt(13)




def test_the_page_number_restart_stays_only_on_the_first_piece(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("ANTES")
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("DEPOIS")
    document.sections[0]._sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="5"/>'))
    model = _save(document, tmp_path)
    write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model, columns=2))
    sects = list(docx.Document(str(tmp_path / "saida.docx")).element.body.iter(qn("w:sectPr")))

    starts = [None if s.find(qn("w:pgNumType")) is None else s.find(qn("w:pgNumType")).get(qn("w:start")) for s in sects]
    assert starts == ["5", None, None]


def test_the_previous_paragraph_carries_the_break_and_the_last_question_closes_the_range(tmp_path, exam):
    model = mb.build_model_a(tmp_path / "a.docx")
    write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model, columns=2))
    body = docx.Document(str(tmp_path / "saida.docx")).element.body
    blocks = [child for child in body if child.tag == qn("w:p")]
    breaks = [i for i, p in enumerate(blocks) if md.has_section_break(p)]

    assert len(breaks) == 2
    assert md.paragraph_text(blocks[breaks[0]]).startswith("Série:")
    assert md.paragraph_text(blocks[breaks[1]]).startswith("e) ")
    assert md.paragraph_text(blocks[breaks[1] + 1]) == "Boa prova!"


def test_a_range_right_after_a_section_break_does_not_create_another_one(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("PÁGINA 1")
    document.add_section()
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Fim")
    model = _save(document, tmp_path)
    write_docx(exam, tmp_path / "saida.docx", model=ModelSource(model, columns=2))
    out = docx.Document(str(tmp_path / "saida.docx"))
    sects = list(out.element.body.iter(qn("w:sectPr")))
    assert len(sects) == 3
    cols = [None if s.find(qn("w:cols")) is None else s.find(qn("w:cols")).get(qn("w:num")) for s in sects]
    assert cols[1] == "2" and cols[0] in (None, "1") and cols[2] in (None, "1")


def test_replacing_with_no_exercises_still_leaves_a_cell_with_a_paragraph(tmp_path, exam):
    document = docx.Document()
    document.add_table(1, 1).cell(0, 0).text = "AQUI"
    model = _save(document, tmp_path)
    empty = replace(exam, exercises=[], preamble=None)
    write_docx(empty, tmp_path / "saida.docx", model=ModelSource(model, mark=ManualMark("0/0/0/0", "replace")))
    cell = docx.Document(str(tmp_path / "saida.docx")).tables[0].cell(0, 0)
    assert cell._tc.find(qn("w:p")) is not None and cell.text == ""




def test_the_usable_width_follows_the_requested_columns_and_the_cell(tmp_path):
    model = mb.build_model_a(tmp_path / "a.docx")
    one = ModelSource(model).prepare().max_width()
    two = ModelSource(model, columns=2).prepare().max_width()
    section = docx.Document(str(model)).sections[0]
    page = int(section.page_width) - int(section.left_margin) - int(section.right_margin)
    assert one == page
    assert two == (page - int(docx.shared.Twips(md.COLUMN_SPACE_TWIPS))) // 2

    document = docx.Document()
    cell = document.add_table(1, 1).cell(0, 0)
    cell.width = Cm(4)
    cell.text = "AQUI"
    cell_model = _save(document, tmp_path, "celula.docx")
    narrow = ModelSource(cell_model, mark=ManualMark("0/0/0/0", "replace")).prepare().max_width()
    assert narrow == int(docx.shared.Twips(round(Cm(4) / 635))) - 2 * int(docx.shared.Twips(108))


def test_a_model_with_two_columns_limits_the_width_to_one_column(tmp_path):
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}")
    cols = document.sections[0]._sectPr.find(qn("w:cols"))
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "720")
    model = _save(document, tmp_path)
    section = docx.Document(str(model)).sections[0]
    page = int(section.page_width) - int(section.left_margin) - int(section.right_margin)
    assert ModelSource(model).prepare().max_width() == (page - int(docx.shared.Twips(720))) // 2




def test_macros_in_the_package_are_a_warning_in_the_result(tmp_path, exam):
    model = mb.build_model_a(tmp_path / "a.docx")
    with zipfile.ZipFile(model, "a") as package:
        package.writestr("word/vbaProject.bin", b"x")
    source = ModelSource(model)
    write_docx(exam, tmp_path / "saida.docx", model=source)
    assert "o modelo tem macros, que não são preservadas na saída" in source.last_result.warnings


def test_a_font_without_equivalent_is_a_warning_in_the_result(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}").runs[0].font.name = "Comic Sans MS"
    document.paragraphs[0].add_run("").font.name = "Comic Sans MS"
    model = _save(document, tmp_path)
    source = ModelSource(model)
    write_docx(exam, tmp_path / "saida.docx", model=source)
    assert any("'Comic Sans MS'" in warning for warning in source.last_result.warnings)




def test_a_numbered_list_of_instructions_in_a_table_is_not_a_question(tmp_path, exam):

    document = docx.Document()
    cell = document.add_table(1, 1).cell(0, 0)
    cell.text = "INSTRUÇÕES"
    for line in ("1- Leia com atenção.", "2 - Use caneta azul ou preta.", "3. Não é permitido consultar."):
        cell.add_paragraph(line)
    document.add_paragraph("")
    _questions(document, 2)
    document.add_paragraph("")
    document.add_paragraph("Fim")
    model = _save(document, tmp_path)

    assert md.question_paragraphs_in_cells(md.open_model(model)) == []
    plan = plan_model(model)
    assert plan.status == md.STATUS_AUTO_DETECTED and plan.mode == md.MODE_AUTO and len(plan.removed) == 6


def test_a_keyword_question_in_a_table_counts_without_alternatives(tmp_path):
    document = docx.Document()
    document.add_table(1, 1).cell(0, 0).text = "Questão 1 (2 pontos) Explique."
    model = _save(document, tmp_path)
    plan = plan_model(model)
    assert plan.status == md.STATUS_NEEDS_USER_MARK and [b.path for b in plan.candidates] == ["0/0/0/0"]
    other = docx.Document()
    other.add_table(1, 1).cell(0, 0).text = "Exercício 4: resolva"
    assert len(md.question_paragraphs_in_cells(md.open_model(_save(other, tmp_path, "outro.docx")))) == 1


def test_numeric_markers_in_a_table_cell_count_only_with_alternatives_in_the_same_cell(tmp_path):
    document = docx.Document()
    table = document.add_table(1, 2)
    table.cell(0, 0).text = "1. Quanto vale 1?"
    table.cell(0, 1).text = "2. Quanto vale 2?"
    table.cell(0, 1).add_paragraph("a) um")
    found = md.question_paragraphs_in_cells(md.open_model(_save(document, tmp_path)))
    assert [md.paragraph_text(p) for p in found] == ["2. Quanto vale 2?"]


def test_the_same_rule_applies_to_a_text_box_and_a_content_control(tmp_path):
    document = docx.Document()
    box = mb.TEXT_BOX.replace("<w:p><w:r><w:t>a) um</w:t></w:r></w:p><w:p><w:r><w:t>b) dois</w:t></w:r></w:p>", "")
    document.add_paragraph()._p.append(parse_xml(box))
    assert md.question_paragraphs_hidden(document) == []
    document.add_paragraph()._p.append(parse_xml(mb.TEXT_BOX))
    assert len(md.question_paragraphs_hidden(document)) == 1
    sdt = parse_xml(
        f'<w:sdt {nsdecls("w")}><w:sdtContent><w:p><w:r><w:t>Questão 2 texto</w:t></w:r></w:p></w:sdtContent></w:sdt>'
    )
    document.element.body.insert(0, sdt)
    assert len(md.question_paragraphs_hidden(document)) == 2


def test_a_style_without_a_name_does_not_break_the_listing(tmp_path):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.styles.element.append(parse_xml(f'<w:style {nsdecls("w")} w:type="paragraph" w:styleId="SemNome"/>'))
    paragraph = document.add_paragraph("Texto")
    paragraph._p.get_or_add_pPr().append(parse_xml(f'<w:pStyle {nsdecls("w")} w:val="SemNome"/>'))
    blocks = md.list_blocks(md.open_model(_save(document, tmp_path)))
    assert [b.style for b in blocks] == ["Normal", "SemNome"] and all(isinstance(b.style, str) for b in blocks)


def test_a_table_inside_a_text_box_counts_as_hidden_not_as_a_table_cell(tmp_path):
    document = docx.Document()
    cell = document.add_table(1, 1).cell(0, 0)
    inner = (
        f'<w:r {nsdecls("w")} xmlns:v="urn:schemas-microsoft-com:vml"><w:pict><v:shape id="c"><v:textbox><w:txbxContent>'
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>1. Quanto vale 1?</w:t></w:r></w:p><w:p><w:r><w:t>a) um</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
        "<w:p/></w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
    )
    cell.paragraphs[0]._p.append(parse_xml(inner))
    model = md.open_model(_save(document, tmp_path))
    assert md.question_paragraphs_in_cells(model) == []



PREAMBLE_LINE = "COLÉGIO ESTADUAL MONTEIRO LOBATO"


def _all_text(document) -> str:
    return "\n".join(t.text or "" for t in document.element.body.iter(qn("w:t")))


def test_with_a_model_the_source_preamble_is_left_out_by_default(tmp_path, exam):
    assert exam.preamble is not None and PREAMBLE_LINE in "".join(
        b.text for b in exam.preamble.blocks if hasattr(b, "text")
    )
    model = mb.build_model_a(tmp_path / "a.docx")
    write_docx(exam, tmp_path / "sem.docx", model=ModelSource(model))
    without = docx.Document(str(tmp_path / "sem.docx"))
    assert PREAMBLE_LINE not in _all_text(without) and "Qual é o maior bioma" in _all_text(without)

    write_docx(exam, tmp_path / "com.docx", model=ModelSource(model, include_preamble=True))
    with_preamble = _all_text(docx.Document(str(tmp_path / "com.docx")))
    assert PREAMBLE_LINE in with_preamble
    assert with_preamble.index(PREAMBLE_LINE) < with_preamble.index("Qual é o maior bioma")


def test_without_a_model_the_preamble_is_still_written(tmp_path, exam):
    write_docx(exam, tmp_path / "plain.docx")
    assert PREAMBLE_LINE in _all_text(docx.Document(str(tmp_path / "plain.docx")))


def test_the_json_keeps_the_preamble_even_with_a_model(tmp_path):
    from exercise_formatter.pipeline.json_export import document_to_dict

    assert document_to_dict(run_file(TXT))["preamble"] is not None


def test_the_preamble_option_is_in_the_cli(tmp_path, capsys):
    from exercise_formatter.cli import EXIT_OK, main

    model = str(mb.build_model_a(tmp_path / "a.docx"))
    assert main([str(TXT), "--model", model, "--output-docx", str(tmp_path / "s.docx")]) == EXIT_OK
    assert PREAMBLE_LINE not in _all_text(docx.Document(str(tmp_path / "s.docx")))
    assert main([str(TXT), "--model", model, "--preamble", "--output-docx", str(tmp_path / "p.docx")]) == EXIT_OK
    assert PREAMBLE_LINE in _all_text(docx.Document(str(tmp_path / "p.docx")))
    capsys.readouterr()
    with pytest.raises(SystemExit) as exit_info:
        main([str(TXT), "--preamble", "--output-docx", str(tmp_path / "x.docx")])
    assert exit_info.value.code == 2 and "--preamble só tem efeito com --model" in capsys.readouterr().err




def _body_with(*paragraphs):
    document = docx.Document()
    for text in paragraphs:
        document.add_paragraph(text)
    return document, document.element.body


def _tags(body):
    return [("t" if el.tag == qn("w:tbl") else "p" if el.tag == qn("w:p") else "s") + ("" if el.tag != qn("w:p") or "".join(el.itertext()).strip() else "0") for el in body]


def test_trailing_empty_paragraphs_are_trimmed_but_the_middle_ones_stay():
    document, body = _body_with("a", "", "b", "", "")
    assert md.trim_trailing_empty_paragraphs(body) == 2
    assert _tags(body) == ["p", "p0", "p", "s"]


def test_trimming_stops_at_text_a_table_and_a_section_break():
    document, body = _body_with("a")
    table = document.add_table(1, 1)
    document.add_paragraph("")
    document.add_paragraph("")
    assert md.trim_trailing_empty_paragraphs(body) == 1
    assert _tags(body) == ["p", "t", "p0", "s"]

    document, body = _body_with("a", "")
    last = document.add_paragraph("")
    last._p.get_or_add_pPr().append(parse_xml(f"<w:sectPr {nsdecls('w')}/>"))
    document.add_paragraph("")
    assert md.trim_trailing_empty_paragraphs(body) == 1
    assert _tags(body)[-3:] == ["p0", "p0", "s"] or len(_tags(body)) == 5


def test_a_body_of_one_empty_paragraph_keeps_it():
    document, body = _body_with("")
    assert md.trim_trailing_empty_paragraphs(body) == 0 and len(_tags(body)) == 2


def test_the_empty_paragraphs_a_model_leaves_after_the_questions_are_trimmed_and_reported(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("PROVA")
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Boa prova!")
    document.add_paragraph("")
    document.add_paragraph("")
    model = _save(document, tmp_path)
    source = ModelSource(model)
    write_docx(exam, tmp_path / "saida.docx", model=source)

    out = docx.Document(str(tmp_path / "saida.docx"))
    assert out.paragraphs[-1].text == "Boa prova!"
    assert any("2 parágrafo(s) vazio(s) no fim do modelo foram retirados" in w for w in source.last_result.warnings)


def test_a_model_without_trailing_empty_paragraphs_is_untouched_and_has_no_warning(tmp_path, exam):
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}")
    document.add_paragraph("Boa prova!")
    model = _save(document, tmp_path)
    source = ModelSource(model)
    write_docx(exam, tmp_path / "saida.docx", model=source)
    assert not any("vazio(s) no fim" in w for w in source.last_result.warnings)


def test_a_trailing_empty_paragraph_that_would_overflow_does_not_add_a_blank_page(tmp_path, exam):

    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.output.pdf_writer import find_soffice, write_pdf

    soffice = find_soffice(frozen=False) or next(iter([p for p in (Path(__file__).parent.parent.parent / "build" / "libreoffice" / "program" / "soffice.exe",) if p.is_file()]), None)
    if soffice is None:
        pytest.skip("LibreOffice não encontrado")
    document = docx.Document()
    document.add_paragraph("{{QUESTOES}}")
    for _ in range(2):
        paragraph = document.add_paragraph("")
        paragraph.paragraph_format.space_before = Pt(700)
    model = _save(document, tmp_path)
    write_pdf(exam, tmp_path / "saida.pdf", model=ModelSource(model), soffice=soffice)
    pages = pymupdf.open(tmp_path / "saida.pdf")
    assert all(page.get_text().strip() for page in pages)
