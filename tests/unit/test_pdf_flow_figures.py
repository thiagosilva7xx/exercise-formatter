"""Fluxogramas e rótulos pequenos (a página 6 de um guia de isomeria, na auditoria visual das figuras).

- um fluxograma de caixas com texto ligadas por linhas e setas saía em pedaços: as caixas (molduras de texto) ficavam
  fora, e só as setas e o ramo menor viravam "figura". Agora as caixas ligadas por conectores que **encostam** nelas são
  uma figura só;
- um rótulo com a seta dele (o "sim" de 24 x 15 pt) ou uma caixa de resposta de 22 x 17 pt não é um desenho: é descartado,
  e o texto dentro dele fica marcado ("possivelmente de uma figura vetorial não reconhecida"), não em silêncio.
"""

import pytest

pymupdf = pytest.importorskip("pymupdf")

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from exercise_formatter.parsing.docx_parser import figure_text_issue, parse_docx_document_full  # noqa: E402

SIZE = 10.0


def _page(doc):
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 90), "1. Observe o diagrama e responda com atencao ao que se pede.", fontsize=SIZE, fontname="helv")
    return page


def _box(page, x, y, w, h, text):
    page.draw_rect(pymupdf.Rect(x, y, x + w, y + h), color=(0.2, 0.2, 0.2), fill=(0.9, 0.95, 0.9), width=0.8)
    page.insert_text((x + 6, y + h / 2 + 3), text, fontsize=8, fontname="helv")


def _arrow(page, a, b):
    page.draw_line(a, b, width=0.8)
    x, y = b
    direction = 1 if b[0] > a[0] else -1
    page.draw_polyline([(x, y), (x - 4 * direction, y - 2), (x - 4 * direction, y + 2), (x, y)], fill=(0, 0, 0), color=(0, 0, 0))


def _extract(path):
    rich = PdfExtractor(path).extract()
    return rich, parse_docx_document_full(rich)[0]


def _figures(rich):
    return [r for r in rich.regions.values() if r.kind.value == "figure"]


def test_four_boxes_linked_by_lines_are_one_flowchart_figure(tmp_path):
    doc = pymupdf.open()
    page = _page(doc)
    texts = ["Inicio do processo", "Primeira etapa", "Segunda etapa", "Resultado final"]
    for index, text in enumerate(texts):
        _box(page, 56 + 130 * index, 150, 90, 34, text)
    for index in range(3):
        _arrow(page, (146 + 130 * index, 167), (186 + 130 * index, 167))
    page.insert_text((56, 260), "2. Outra questao, sem diagrama.", fontsize=SIZE, fontname="helv")
    path = tmp_path / "fluxo.pdf"
    doc.save(path)
    rich, exercises = _extract(path)
    [figure] = _figures(rich)
    assert figure.bbox[0] <= 57 and figure.bbox[2] >= 56 + 130 * 3 + 85
    assert all(text.split()[0] in figure.text for text in texts)


def test_boxes_that_touch_each_other_are_a_table_and_not_a_flowchart():
    from exercise_formatter.extraction.pdf_regions import Drawing, _flow_diagrams

    def cell(x):
        return Drawing((x, 150, x + 90, 184), True, True, 2, 2, True)

    rule = Drawing((56, 200, 130, 200), False, True, 1, 0)
    drawings = [cell(56), cell(146), rule]
    assert _flow_diagrams(drawings, {0, 1}, [2]) == []
    near = [cell(56), cell(160), Drawing((146, 167, 160, 167), False, True, 1, 0)]
    assert _flow_diagrams(near, {0, 1}, [2]) == [[0, 1, 2]]
    touching = [cell(56), cell(146), Drawing((146, 167, 150, 167), False, True, 1, 0)]
    assert _flow_diagrams(touching, {0, 1}, [2]) == []


def test_a_diagram_taller_than_seventy_percent_of_the_page_is_not_joined_and_flags_the_text(tmp_path):
    doc = pymupdf.open()
    page = _page(doc)
    for index in range(8):
        _box(page, 200, 120 + 90 * index, 90, 40, f"Etapa {index}")
        if index:
            _arrow(page, (245, 120 + 90 * index - 50 + 40 if False else 120 + 90 * (index - 1) + 40), (245, 120 + 90 * index))
    path = tmp_path / "grande.pdf"
    doc.save(path)
    rich, exercises = _extract(path)
    assert not [f for f in _figures(rich) if f.bbox[3] - f.bbox[1] > 0.7 * 842]
    assert any(figure_text_issue(1)[:40] in issue for exercise in exercises for issue in exercise.issues)


def test_a_label_with_its_arrow_is_discarded_with_an_issue_and_a_small_real_figure_is_kept(tmp_path):
    doc = pymupdf.open()
    page = _page(doc)
    page.draw_line((200, 150), (214, 150), width=0.8)
    page.draw_polyline([(214, 150), (210, 148), (210, 152), (214, 150)], fill=(0, 0, 0), color=(0, 0, 0))
    page.insert_text((199, 146), "sim", fontsize=8, fontname="helv")
    page.insert_text((199, 160), "nao", fontsize=8, fontname="helv")
    for a, b in (((300, 400), (337, 400)), ((337, 400), (337, 427)), ((337, 427), (300, 427)), ((300, 427), (300, 400)), ((300, 400), (337, 427))):
        page.draw_line(a, b, width=0.8)
    page.insert_text((56, 500), "2. Outra questao.", fontsize=SIZE, fontname="helv")
    path = tmp_path / "pequenos.pdf"
    doc.save(path)
    rich, exercises = _extract(path)
    boxes = [tuple(round(v) for v in f.bbox) for f in _figures(rich)]
    assert not [b for b in boxes if b[2] - b[0] < 30 and b[3] - b[1] < 20]
    assert [b for b in boxes if b[0] <= 301 and b[2] >= 336]
    assert any("figura vetorial" in issue for exercise in exercises for issue in exercise.issues)


def test_the_named_thresholds_are_the_documented_ones():
    from exercise_formatter.extraction import pdf_regions as R

    assert (R.FIGURE_MIN_WIDTH, R.FIGURE_MIN_HEIGHT) == (30.0, 20.0)
    assert R.FLOW_TOUCH == 4.0 and R.FLOW_MAX_HEIGHT_SHARE == 0.7 and R.FLOW_CONNECTOR_MAX_LENGTH == 90.0
