"""O mesmo conteúdo por produtores diferentes: o PDF que o Word e o que o
LibreOffice gravam a partir do mesmo ``.docx`` (gerado por código, em
``tests/fixtures/docx/``), comparados com a leitura do próprio ``.docx``.

Os do LibreOffice são versionados, só com fontes livres
(``generate_pdf_fixture.py --libreoffice``); os do Word não (o Word embute
as fontes da Microsoft): saem na hora, pela fixture ``word_pdfs`` de
``conftest.py``, e os testes que os pedem são pulados sem o Word. Fixam o
que **bate** entre as três leituras e, como limitação conhecida, o que
**não** bate.
"""

from pathlib import Path

import pytest

pytest.importorskip("pymupdf")
pytest.importorskip("docx")

from exercise_formatter.domain.models import Confidence, ImageBlock
from exercise_formatter.pipeline.pipeline import run_file

FIXTURES = Path(__file__).parent.parent / "fixtures"
PRODUCERS = ("word", "libreoffice")
SOURCES = ("test_exam", "test_mixed_styles")


def _docx(source):
    return run_file(FIXTURES / "docx" / f"{source}.docx")


@pytest.fixture
def read_pdf(request):

    def read(source, producer):
        if producer == "word":
            return run_file(request.getfixturevalue("word_pdfs")[source])
        return run_file(FIXTURES / "pdf" / f"{source}_{producer}.pdf")

    return read


def _text(blocks) -> str:
    return " ".join("".join(getattr(b, "text", "") for b in blocks).split())


def _math_issues(exercise):
    return [i for i in exercise.issues if "trecho(s) em fonte matemática" in i]


@pytest.mark.parametrize("producer", PRODUCERS)
@pytest.mark.parametrize("source", SOURCES)
def test_same_exercises_and_alternatives_as_the_docx(read_pdf, source, producer):
    expected, read = _docx(source), read_pdf(source, producer)

    assert [e.identifier for e in read.exercises] == [e.identifier for e in expected.exercises]
    for pdf_exercise, docx_exercise in zip(read.exercises, expected.exercises):
        assert [a.label for a in pdf_exercise.alternatives] == [a.label for a in docx_exercise.alternatives]
    assert read.discarded == []


@pytest.mark.parametrize("producer", PRODUCERS)
def test_plain_text_exercises_read_the_same_as_the_docx(read_pdf, producer):

    pairs = list(zip(read_pdf("test_exam", producer).exercises, _docx("test_exam").exercises))
    pairs.append((read_pdf("test_mixed_styles", producer).exercises[0], _docx("test_mixed_styles").exercises[0]))
    for read, expected in pairs:
        assert _text(read.statement.blocks) == _text(expected.statement.blocks)
        assert [_text(a.blocks) for a in read.alternatives] == [_text(a.blocks) for a in expected.alternatives]

    first = read_pdf("test_exam", producer).exercises[0]
    blocks = [*first.statement.blocks, *(b for a in first.alternatives for b in a.blocks)]
    assert any(getattr(b, "is_bold", False) for b in blocks)
    assert any(getattr(b, "is_italic", False) for b in blocks)


@pytest.mark.parametrize("producer", PRODUCERS)
def test_the_two_images_reach_the_exercise(read_pdf, producer):
    exercise = read_pdf("test_mixed_styles", producer).exercises[2]
    blocks = [*exercise.statement.blocks, *(b for a in exercise.alternatives for b in a.blocks)]

    assert sum(isinstance(b, ImageBlock) for b in blocks) == 2
    assert exercise.confidence == Confidence.MEDIUM




def test_the_word_equation_is_in_a_math_font_and_is_flagged(read_pdf):

    word = read_pdf("test_mixed_styles", "word").exercises[1]

    assert _math_issues(word) and word.confidence == Confidence.MEDIUM
    assert "𝑥" in _text(word.statement.blocks)


def test_the_libreoffice_equation_is_in_an_ordinary_font_and_is_not_flagged(read_pdf):

    libreoffice = read_pdf("test_mixed_styles", "libreoffice").exercises[1]

    assert _math_issues(libreoffice) == []
    assert _text(libreoffice.statement.blocks) == "Calcule x 2 para x = 3."


@pytest.mark.parametrize("producer", PRODUCERS)
def test_strikethrough_does_not_survive_the_pdf(read_pdf, producer):

    def struck(exercise):
        return [b for a in exercise.alternatives for b in a.blocks if getattr(b, "is_strikethrough", False)]

    assert struck(_docx("test_mixed_styles").exercises[1])
    assert struck(read_pdf("test_mixed_styles", producer).exercises[1]) == []


def _images_per_part(exercise):
    def images(blocks):
        return sum(isinstance(b, ImageBlock) for b in blocks)

    return [images(exercise.statement.blocks), *(images(a.blocks) for a in exercise.alternatives)]


def test_word_draws_inline_images_after_the_text_of_the_page(read_pdf):

    assert _images_per_part(read_pdf("test_mixed_styles", "word").exercises[2]) == [0, 2, 0]


def test_libreoffice_keeps_inline_images_where_they_were(read_pdf):

    assert _images_per_part(read_pdf("test_mixed_styles", "libreoffice").exercises[2]) == [1, 1, 0]
