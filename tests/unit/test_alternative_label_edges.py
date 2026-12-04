"""Rótulos de alternativa que o leitor não enxergava: depois de um objeto no começo da linha, com espaço não separável, e o "a)" no meio da linha.

- ``￼d)``: uma imagem ou fórmula abre o parágrafo e o "d)" vem logo depois; o ``^`` dos padrões não via o rótulo. O objeto fica no fim da linha de cima e o
  rótulo abre a sua (idem "Questão N" depois de um objeto).
- ``a)`` + espaço não separável (U+00A0, que o Word e o LibreOffice põem): conta como espaço junto do rótulo.
- ``... é igual a a) 90`` (sem pontuação antes) seguido de parágrafos que abrem com ``b)`` e ``c)``: a sequência A, B, C fecha, e o ``a)`` conta.
"""

from exercise_formatter.domain.document import ImageRun, RawParagraph, RawRun, RichRawDocument
from exercise_formatter.parsing.docx_parser import parse_docx_document


def _paragraph(*parts):
    return RawParagraph(runs=[RawRun(text=p) if isinstance(p, str) else p for p in parts], page=1)


def _read(*paragraphs):
    exercises, _ = parse_docx_document(RichRawDocument(source_path="x.docx", paragraphs=list(paragraphs)))
    return exercises


def _labels(*paragraphs):
    return ["".join(a.label for a in e.alternatives) for e in _read(*paragraphs)]


def test_a_label_right_after_an_object_opens_its_own_line():
    paragraphs = [
        _paragraph("1. Qual é o gráfico?"), _paragraph("a) ", ImageRun()), _paragraph("b) ", ImageRun()), _paragraph("c) ", ImageRun()),
        _paragraph(ImageRun(), "d) "), _paragraph("e) ", ImageRun()),
    ]
    assert _labels(*paragraphs) == ["ABCDE"]


def test_the_object_that_came_before_the_label_stays_with_the_alternative_above():
    paragraphs = [_paragraph("1. Qual é o gráfico?"), _paragraph("a) x"), _paragraph("b) y"), _paragraph("c) z"),
                  _paragraph(ImageRun(), "d) w")]
    exercise = _read(*paragraphs)[0]
    assert [a.label for a in exercise.alternatives] == ["A", "B", "C", "D"]
    assert "￼" not in exercise.alternatives[3].blocks[0].text


def test_a_question_marker_right_after_an_object_is_read():
    exercises = _read(_paragraph(ImageRun(), "Questão 1 Quanto é 2 + 2?"), _paragraph("a) 3"), _paragraph("b) 4"),
                      _paragraph(ImageRun(), "Questão 2 Quanto é 3 + 3?"), _paragraph("a) 5"), _paragraph("b) 6"))
    assert [e.identifier for e in exercises] == ["1", "2"]


def test_an_object_before_ordinary_text_does_not_split_the_paragraph():
    exercises = _read(_paragraph("1. Veja a figura"), _paragraph(ImageRun(), "e a legenda abaixo."), _paragraph("a) x"), _paragraph("b) y"))
    assert [len(e.alternatives) for e in exercises] == [2]
    assert "￼\ne a legenda" not in exercises[0].raw_text and "e a legenda abaixo." in exercises[0].raw_text


def test_a_label_followed_by_a_non_breaking_space_is_an_alternative():
    nb = "\xa0"
    assert _labels(_paragraph("1. Quanto é 2 + 2?"), _paragraph(f"a){nb}3"), _paragraph(f"b){nb}4"), _paragraph(f"c){nb}5")) == ["ABC"]


def test_the_first_label_at_the_end_of_a_line_without_punctuation_counts_when_b_and_c_follow():
    assert _labels(_paragraph("1. A soma é igual a a) 90"), _paragraph("b) 60"), _paragraph("c) 45"), _paragraph("d) 30")) == ["ABCD"]


def test_the_first_label_without_punctuation_does_not_count_when_the_sequence_does_not_close():
    assert _labels(_paragraph("1. Vale a resposta a) sim"), _paragraph("talvez")) == [""]
    assert _labels(_paragraph("1. Vale a resposta a) sim"), _paragraph("b) não")) == ["B"]
