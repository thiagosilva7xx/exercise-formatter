"""A posição vertical inferida compara o tamanho do trecho deslocado com o do texto em volta: o vizinho **não
deslocado mais próximo que declara o tamanho**. Um vizinho sem ``w:sz`` (herda do estilo) não encerra a busca."""

import pytest

docx = pytest.importorskip("docx")

from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402
from docx.shared import Pt  # noqa: E402

from exercise_formatter.domain.document import RawRun  # noqa: E402
from exercise_formatter.domain.models import VerticalAlign  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402


def _runs(tmp_path, parts):

    document = docx.Document()
    paragraph = document.add_paragraph()
    for text, size, shift in parts:
        run = paragraph.add_run(text)
        if size is not None:
            run.font.size = Pt(size)
        if shift is not None:
            run._r.get_or_add_rPr().append(parse_xml(f'<w:position {nsdecls("w")} w:val="{shift}"/>'))
    path = tmp_path / "tamanho.docx"
    document.save(str(path))
    return [r for r in DocxExtractor(path).extract().paragraphs[0].runs if isinstance(r, RawRun)]


def test_a_neighbour_without_a_size_does_not_stop_the_search(tmp_path):

    h, two, o = _runs(tmp_path, [("H", None, None), ("2", 8, -2), ("O", 12, None)])
    assert two.vertical_align == VerticalAlign.SUBSCRIPT and two.vertical_align_inferred
    assert h.vertical_align == o.vertical_align == VerticalAlign.BASELINE


def test_the_nearest_neighbour_that_declares_a_size_is_the_reference(tmp_path):
    _, _, two, _ = _runs(tmp_path, [("H", None, None), ("Ca", 7, None), ("2", 8, -2), ("O", 12, None)])
    assert two.vertical_align == VerticalAlign.BASELINE and not two.vertical_align_inferred


def test_the_immediate_neighbour_wins_over_a_farther_one(tmp_path):
    _, two, _ = _runs(tmp_path, [("Ca", 8, None), ("2", 8, -2), ("O", 12, None)])
    assert two.vertical_align == VerticalAlign.BASELINE


def test_no_neighbour_with_a_size_means_no_size_condition(tmp_path):
    _, two, _ = _runs(tmp_path, [("H", None, None), ("2", 8, -2), ("O", None, None)])
    assert two.vertical_align == VerticalAlign.BASELINE


def test_a_neighbour_that_is_itself_shifted_is_not_a_reference(tmp_path):
    runs = _runs(tmp_path, [("a", 12, None), ("2", 8, -2), ("3", 12, -2)])
    assert runs[1].vertical_align == VerticalAlign.SUBSCRIPT
