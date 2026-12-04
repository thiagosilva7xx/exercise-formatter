"""Um caractere que o XML 1.0 não admite, vindo de um TXT (ou de um DOCX), é avisado **na leitura**: o exercício diz
quantos serão trocados por U+FFFD, com confiança média — como já acontecia com o PDF. Antes, o TXT passava com
confiança alta e sem aviso, e a troca só ocorria, em silêncio, na exportação."""

import pytest

from exercise_formatter.domain.models import Confidence
from exercise_formatter.domain.xml_text import REPLACEMENT_CHARACTER
from exercise_formatter.parsing.docx_parser import unmapped_characters_issue
from exercise_formatter.pipeline.pipeline import run

TEXT = "1) Calcule: 2x \x02 4 = 0\na) 1\nb) 2\n\n2) Quanto vale 2 + 2?\na) 4\nb) 5\n"


def _write(tmp_path, text=TEXT):
    path = tmp_path / "prova.txt"
    path.write_text(text, encoding="utf-8")
    return path


def test_an_invalid_xml_character_in_a_txt_is_flagged_at_extraction(tmp_path):
    first, second = run(_write(tmp_path)).exercises
    assert first.issues == [unmapped_characters_issue(1)]
    assert first.confidence == Confidence.MEDIUM
    assert second.issues == [] and second.confidence == Confidence.HIGH


def test_the_count_is_per_exercise_and_covers_the_alternatives(tmp_path):
    text = "1) Quanto?\na) um\x01\nb) dois\x03\x04\n\n2) Outra?\na) x\nb) y\n"
    first, second = run(_write(tmp_path, text)).exercises
    assert first.issues == [unmapped_characters_issue(3)]
    assert second.issues == []


def test_a_vertical_tab_inside_the_statement_is_invalid_too(tmp_path):
    first, _ = run(_write(tmp_path, "1) Quanto\v vale\v1?\na) um\nb) dois\n\n2) Outra?\na) x\nb) y\n")).exercises
    assert first.issues == [unmapped_characters_issue(2)]


def test_the_preamble_is_flagged_too(tmp_path):
    document = run(_write(tmp_path, "Lista \x02 de revisão\n\n1) Quanto?\na) um\nb) dois\n"))
    assert document.preamble.issues == [unmapped_characters_issue(1)]


def test_the_exported_word_has_the_replacement_character(tmp_path):
    docx = pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx

    path = tmp_path / "saida.docx"
    write_docx(run(_write(tmp_path)), path)
    text = "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    assert REPLACEMENT_CHARACTER in text and "\x02" not in text


def test_a_form_feed_between_exercises_is_whitespace_and_raises_no_issue(tmp_path):

    first, second = run(_write(tmp_path, "1) Quanto?\na) um\nb) dois\n\f\n2) Outra?\na) x\nb) y\n")).exercises
    assert not first.issues and not second.issues


def test_a_clean_txt_has_no_new_issue(tmp_path):
    assert all(not e.issues for e in run(_write(tmp_path, "1) Quanto?\na) um\nb) dois\n\n2) Outra?\na) x\nb) y\n")).exercises)


def test_an_invalid_character_in_a_docx_run_is_flagged_too(tmp_path, monkeypatch):

    docx = pytest.importorskip("docx")
    from docx.text.run import Run

    from exercise_formatter.pipeline.pipeline import run_docx

    document = docx.Document()
    document.add_paragraph("1. Calcule x MARCA y?")
    document.add_paragraph("a) um")
    document.add_paragraph("b) dois")
    path = tmp_path / "entrada.docx"
    document.save(str(path))
    original = Run.text.fget
    monkeypatch.setattr(Run, "text", property(lambda self: original(self).replace("MARCA", "\x02")))

    (exercise,) = run_docx(path).exercises
    assert exercise.issues == [unmapped_characters_issue(1)] and exercise.confidence == Confidence.MEDIUM
