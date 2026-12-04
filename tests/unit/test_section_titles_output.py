"""Os títulos de seção de um PDF ("Matemática – Questões de 11 a 20") no Word e no PDF de saída.

Cada título sai como uma linha em negrito, sem numeração, logo antes da primeira questão que ele precede; se essa questão
não está na prova, o título não sai; sem modelo ele sai, e com modelo só com o texto introdutório. Os PDFs daqui são
mínimos e gerados por código.
"""

from __future__ import annotations

from pathlib import Path

import pytest

docx = pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")
pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.output.docx_writer import ExamItem, write_exam  # noqa: E402
from exercise_formatter.output.pdf_writer import find_soffice, write_exam_pdf  # noqa: E402
from exercise_formatter.pipeline.model import ModelSource  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

TITLES = ["Portugues - Questoes de 01 a 02", "Matematica - Questoes de 03 a 03", "Ciencias - Questoes de 04 a 04"]
SOFFICE = find_soffice(frozen=False)


def _pdf(tmp_path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 70), "PROVA DE CONHECIMENTOS GERAIS", fontsize=11, fontname="hebo")
    page.insert_text((56, 90), "Leia com atencao as instrucoes antes de comecar a prova.", fontsize=11, fontname="helv")
    y = 130
    plan = [(TITLES[0], [1, 2]), (TITLES[1], [3]), (TITLES[2], [4])]
    for title, numbers in plan:
        page.draw_rect(pymupdf.Rect(40, y - 18, 400, y + 6), fill=(0.8, 0.8, 0.8), color=None)
        page.insert_text((56, y), title, fontsize=15, fontname="hebo")
        y += 34
        for number in numbers:
            page.insert_text((56, y), f"{number}. Calcule o valor da expressao numero {number} agora.", fontsize=11, fontname="helv")
            page.insert_text((56, y + 18), "a) um   b) dois   c) tres   d) quatro", fontsize=11, fontname="helv")
            y += 56
    path = tmp_path / "secoes.pdf"
    doc.save(path)
    return path


@pytest.fixture
def document(tmp_path):
    return run_file(_pdf(tmp_path))


def _texts(path):
    return [(p.text, any(r.bold for r in p.runs if r.text.strip())) for p in docx.Document(str(path)).paragraphs]


def _write(document, tmp_path, items=None, model=None):
    out = tmp_path / "saida.docx"
    write_exam(items or [ExamItem(document, e) for e in document.exercises], out, model=model)
    return out


def _model(tmp_path, include_preamble):
    template = docx.Document()
    template.add_paragraph("PROVA")
    template.add_paragraph("Questão 01")
    template.add_paragraph("")
    path = tmp_path / "modelo.docx"
    template.save(str(path))
    return ModelSource(path, include_preamble=include_preamble)


def test_the_parser_finds_the_three_titles_and_the_first_one_leaves_the_preamble(document):
    assert [s.title for s in document.sections] == TITLES
    assert not any(TITLES[0] in getattr(b, "text", "") for b in document.preamble.blocks)


def test_each_title_is_a_bold_line_right_before_its_first_question_without_a_number(tmp_path, document):
    texts = _texts(_write(document, tmp_path))
    flat = [t for t, _bold in texts]
    for title, question in zip(TITLES, ("1. ", "3. ", "4. ")):
        at = flat.index(title)
        assert texts[at][1]
        following = next(t for t in flat[at + 1 :] if t.strip())
        assert following.startswith(question.strip()[0])
    assert sum(TITLES[0] in t for t in flat) == 1


def test_a_title_whose_first_question_is_not_in_the_exam_does_not_come_out(tmp_path, document):
    items = [ExamItem(document, e) for e in document.exercises if e.identifier != "3"]
    flat = [t for t, _bold in _texts(_write(document, tmp_path, items))]
    assert TITLES[1] not in flat and TITLES[0] in flat and TITLES[2] in flat


def test_with_a_model_the_titles_follow_the_introductory_text_option(tmp_path, document):
    without = [t for t, _bold in _texts(_write(document, tmp_path, model=_model(tmp_path, include_preamble=False)))]
    with_it = [t for t, _bold in _texts(_write(document, tmp_path, model=_model(tmp_path, include_preamble=True)))]
    assert not any(title in without for title in TITLES)
    assert all(title in with_it for title in TITLES)


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não encontrado")
def test_the_pdf_has_the_titles_too(tmp_path, document):
    target = tmp_path / "saida.pdf"
    write_exam_pdf([ExamItem(document, e) for e in document.exercises], target, soffice=SOFFICE)
    with pymupdf.open(target) as pdf:
        text = "".join(page.get_text() for page in pdf)
    assert all(title in text for title in TITLES)


NUMBERED = ["1. Plano cartesiano e ponto", "2. Distancia entre dois pontos"]
EXPLANATION = "Teoria da secao: dois eixos perpendiculares se cruzam na origem do plano cartesiano."


def _explained_pdf(tmp_path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 70), "PROVA DE CONHECIMENTOS GERAIS", fontsize=11, fontname="hebo")
    page.insert_text((56, 90), "Leia com atencao as instrucoes antes de comecar a prova.", fontsize=11, fontname="helv")
    y = 130
    for title, numbers in ((NUMBERED[0], [1, 2]), (NUMBERED[1], [3])):
        page.insert_text((56, y), title, fontsize=15, fontname="hebo")
        page.insert_text((56, y + 22), EXPLANATION, fontsize=11, fontname="helv")
        y += 56
        for number in numbers:
            page.insert_text((56, y), f"{number}. Calcule o valor da expressao numero {number} agora.", fontsize=11, fontname="helv")
            page.insert_text((56, y + 18), "a) um   b) dois   c) tres   d) quatro", fontsize=11, fontname="helv")
            y += 56
    path = tmp_path / "explicada.pdf"
    doc.save(path)
    return path


def test_the_explanation_of_a_section_comes_out_under_its_title(tmp_path):
    document = run_file(_explained_pdf(tmp_path))
    flat = [t for t, _bold in _texts(_write(document, tmp_path))]

    at = flat.index(NUMBERED[0])
    assert EXPLANATION in flat[at + 1 : at + 3]
    assert flat.count(EXPLANATION) == 2


def test_the_explanation_follows_the_title_rules(tmp_path):
    document = run_file(_explained_pdf(tmp_path))
    without_first = [ExamItem(document, e) for e in document.exercises if e.identifier != "3"]
    flat = [t for t, _bold in _texts(_write(document, tmp_path, without_first))]
    assert flat.count(EXPLANATION) == 1 and NUMBERED[1] not in flat

    with_model = [t for t, _bold in _texts(_write(document, tmp_path, model=_model(tmp_path, include_preamble=False)))]
    assert EXPLANATION not in with_model
