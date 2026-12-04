"""Geração de um Word novo a partir da representação intermediária.

Estes testes exercitam o gerador **sozinho**: a entrada é um
``ExerciseDocument`` montado à mão, e o arquivo gerado é conferido com o
``python-docx`` direto, sem passar pelo extrator do projeto. Assim uma
falha aponta para o gerador, e não para a extração.

A ida e volta completa (extrair -> gerar -> reextrair) está em
``tests/integration/test_output_docx.py``.
"""

import base64
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from lxml import etree  # noqa: E402

from exercise_formatter.domain.models import (  # noqa: E402
    Alternative,
    Block,
    DocumentImage,
    EquationBlock,
    Exercise,
    ExerciseDocument,
    ExerciseType,
    ImageBlock,
    Preamble,
    SourcePosition,
    Statement,
    TextBlock,
    VerticalAlign,
)
from exercise_formatter.output.docx_writer import (  # noqa: E402
    FORMATTING_FIELDS,
    MISSING_IMAGE_PLACEHOLDER,
    ExamLayout,
    alternative_label,
    fit_to_width,
    usable_width_emu,
    write_docx,
)


def _png_declarando(largura_px: int, altura_px: int) -> bytes:

    import struct
    import zlib

    def chunk(tipo: bytes, dados: bytes) -> bytes:
        return (
            struct.pack(">I", len(dados))
            + tipo
            + dados
            + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", largura_px, altura_px, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"\x00" * 10))
        + chunk(b"IEND", b"")
    )

FIXTURES = Path(__file__).parent.parent / "fixtures"

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)

OMML = (
    '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
    "<m:r><m:t>x</m:t></m:r></m:oMath>"
)

_M_NS = {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}




def _position() -> SourcePosition:

    return SourcePosition(0, 0, 1, 1)


def _exercise(identifier: str, statement: list[Block], alternatives=()) -> Exercise:
    return Exercise(
        identifier=identifier,
        statement=Statement(blocks=list(statement), position=_position()),
        alternatives=[
            Alternative(label=label, blocks=list(blocks), position=_position())
            for label, blocks in alternatives
        ],
        exercise_type=(
            ExerciseType.MULTIPLE_CHOICE if alternatives else ExerciseType.OPEN
        ),
        position=_position(),
        raw_text="",
    )


def _document(exercises, preamble: list[Block] | None = None, images=None) -> ExerciseDocument:
    return ExerciseDocument(
        source_path="origem.docx",
        source_format="docx",
        exercises=list(exercises),
        preamble=(
            Preamble(blocks=list(preamble), position=_position())
            if preamble is not None
            else None
        ),
        images=dict(images or {}),
    )


def _text_document() -> ExerciseDocument:

    return _document(
        [
            _exercise(
                "3",
                [TextBlock(text="Qual é a capital do Brasil?")],
                [("A", [TextBlock(text="Brasília")]), ("B", [TextBlock(text="Recife")])],
            ),
            _exercise(
                "7",
                [TextBlock(text="Quanto é 2 + 2?")],
                [
                    ("B", [TextBlock(text="3")]),
                    ("C", [TextBlock(text="4")]),
                    ("D", [TextBlock(text="5")]),
                ],
            ),
        ]
    )




def _paragraphs(path: Path) -> list[str]:

    return [paragraph.text for paragraph in docx.Document(str(path)).paragraphs]


def _equations(path: Path) -> list[bytes]:
    body = docx.Document(str(path)).element.body
    return [
        etree.tostring(node, method="c14n", exclusive=True)
        for node in body.findall(".//m:oMath", _M_NS)
    ]


def _media(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as package:
        return {
            name: package.read(name)
            for name in package.namelist()
            if name.startswith("word/media/")
        }


def _cols(path: Path):
    section_properties = docx.Document(str(path)).sections[0]._sectPr
    return section_properties.find(qn("w:cols"))




def test_the_label_comes_from_the_position():
    assert [alternative_label(i) for i in range(5)] == ["a)", "b)", "c)", "d)", "e)"]


def test_the_label_ignores_what_the_original_said():

    assert alternative_label(0) == "a)"
    assert alternative_label(25) == "z)"


@pytest.mark.parametrize(
    "index,label",
    [(25, "z)"), (26, "aa)"), (27, "ab)"), (51, "az)"), (52, "ba)"), (675, "yz)"), (701, "zz)"), (702, "aaa)")],
)
def test_after_z_the_label_continues_like_spreadsheet_columns(index, label):
    assert alternative_label(index) == label


def test_the_labels_never_repeat():
    labels = [alternative_label(i) for i in range(800)]
    assert len(set(labels)) == len(labels)


@pytest.mark.parametrize("index", [-1, -27])
def test_a_negative_position_is_an_error(index):

    with pytest.raises(ValueError, match="rótulo"):
        alternative_label(index)


@pytest.mark.parametrize("columns", [1, 2])
def test_thirty_alternatives_without_a_source_label_are_written_with_labels_from_the_position(tmp_path, columns):

    alternatives = [("", [TextBlock(text=f"item {n}")]) for n in range(1, 31)]
    document = _document([_exercise("4", [TextBlock(text="Liste:")], alternatives)])
    path = tmp_path / "trinta.docx"

    write_docx(document, path, ExamLayout(columns=columns))

    written = [p.text for p in docx.Document(str(path)).paragraphs]
    expected = [f"{alternative_label(i)} item {i + 1}" for i in range(30)]
    assert written == ["1. Liste:", *expected]
    assert expected[25:28] == ["z) item 26", "aa) item 27", "ab) item 28"]
    assert document.exercises[0].alternatives[27].label == ""




def test_one_column_is_the_default():
    assert ExamLayout().columns == 1


@pytest.mark.parametrize("columns", [0, 3, -1])
def test_an_unsupported_column_count_is_refused(columns):

    with pytest.raises(ValueError, match="1 ou 2"):
        ExamLayout(columns=columns)


def test_two_columns_write_the_cols_element(tmp_path):
    path = tmp_path / "duas.docx"

    write_docx(_text_document(), path, ExamLayout(columns=2))

    columns = _cols(path)
    assert columns is not None
    assert columns.get(qn("w:num")) == "2"
    assert columns.get(qn("w:space")) == "708"


def test_one_column_does_not_write_a_two_column_section(tmp_path):
    path = tmp_path / "uma.docx"

    write_docx(_text_document(), path, ExamLayout(columns=1))

    columns = _cols(path)
    assert columns is None or columns.get(qn("w:num")) == "1"


def test_the_default_layout_is_one_column(tmp_path):
    path = tmp_path / "padrao.docx"

    write_docx(_text_document(), path)

    columns = _cols(path)
    assert columns is None or columns.get(qn("w:num")) == "1"


def test_the_column_count_does_not_change_the_content(tmp_path):
    uma, duas = tmp_path / "uma.docx", tmp_path / "duas.docx"

    write_docx(_text_document(), uma, ExamLayout(columns=1))
    write_docx(_text_document(), duas, ExamLayout(columns=2))

    assert _paragraphs(uma) == _paragraphs(duas)




def test_the_exercises_come_out_numbered_from_one(tmp_path):

    path = tmp_path / "renumerado.docx"

    write_docx(_text_document(), path)

    texts = _paragraphs(path)
    assert any(t.startswith("1. Qual é a capital") for t in texts), texts
    assert any(t.startswith("2. Quanto é 2 + 2") for t in texts), texts
    assert not any(t.startswith("3. ") or t.startswith("7. ") for t in texts), texts


def test_renumbering_does_not_touch_the_original_identifiers(tmp_path):

    document = _text_document()

    write_docx(document, tmp_path / "saida.docx")

    assert [e.identifier for e in document.exercises] == ["3", "7"]


def test_a_repeated_identifier_still_gets_distinct_numbers(tmp_path):

    path = tmp_path / "repetido.docx"
    document = _document(
        [
            _exercise("1", [TextBlock(text="Primeira.")]),
            _exercise("1", [TextBlock(text="Segunda.")]),
        ]
    )

    write_docx(document, path)

    texts = _paragraphs(path)
    assert "1. Primeira." in texts
    assert "2. Segunda." in texts




def test_the_alternatives_come_out_in_a_single_style(tmp_path):

    path = tmp_path / "padronizado.docx"

    write_docx(_text_document(), path)

    texts = _paragraphs(path)
    assert ["a) Brasília", "b) Recife"] == texts[texts.index("a) Brasília") :][:2]
    assert "b) 3" in texts and "c) 4" in texts and "d) 5" in texts
    assert "a) 3" not in texts


def test_standardizing_does_not_touch_the_original_labels(tmp_path):
    document = _text_document()

    write_docx(document, tmp_path / "saida.docx")

    assert [a.label for a in document.exercises[1].alternatives] == ["B", "C", "D"]


def test_a_gap_in_the_original_labels_is_kept_not_renumbered(tmp_path):

    path = tmp_path / "salto.docx"
    document = _document(
        [
            _exercise(
                "1",
                [TextBlock(text="Enunciado.")],
                [
                    ("A", [TextBlock(text="um")]),
                    ("B", [TextBlock(text="dois")]),
                    ("D", [TextBlock(text="quatro")]),
                ],
            )
        ]
    )

    write_docx(document, path)

    texts = _paragraphs(path)
    assert "a) um" in texts and "b) dois" in texts and "d) quatro" in texts
    assert "c) quatro" not in texts


def test_an_exercise_without_alternatives_writes_only_the_statement(tmp_path):
    path = tmp_path / "aberta.docx"
    document = _document([_exercise("1", [TextBlock(text="Disserte sobre o tema.")])])

    write_docx(document, path)

    assert [t for t in _paragraphs(path) if t] == ["1. Disserte sobre o tema."]




def test_bold_and_italic_survive(tmp_path):

    path = tmp_path / "formatado.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="Leia o "),
                    TextBlock(text="texto", is_bold=True),
                    TextBlock(text=" com "),
                    TextBlock(text="atenção", is_italic=True),
                    TextBlock(text="."),
                ],
            )
        ]
    )

    write_docx(document, path)

    runs = docx.Document(str(path)).paragraphs[0].runs
    assert [(r.text, bool(r.bold), bool(r.italic)) for r in runs] == [
        ("1. ", True, False),
        ("Leia o ", False, False),
        ("texto", True, False),
        (" com ", False, False),
        ("atenção", False, True),
        (".", False, False),
    ]


def test_the_marker_and_the_labels_come_out_in_bold(tmp_path):

    path = tmp_path / "marcadores.docx"

    write_docx(_text_document(), path)

    runs = [r for p in docx.Document(str(path)).paragraphs for r in p.runs]
    marcadores = [r for r in runs if r.text in ("1. ", "2. ", "a) ", "b) ", "c) ", "d) ")]
    assert len(marcadores) == 7
    assert all(r.bold for r in marcadores), [(r.text, r.bold) for r in marcadores]


def test_the_content_next_to_a_bold_marker_is_not_bold(tmp_path):

    path = tmp_path / "vazamento.docx"

    write_docx(_text_document(), path)

    primeiro = docx.Document(str(path)).paragraphs[0]
    assert [(r.text, bool(r.bold)) for r in primeiro.runs] == [
        ("1. ", True),
        ("Qual é a capital do Brasil?", False),
    ]


def test_a_separator_block_starts_a_new_paragraph(tmp_path):

    path = tmp_path / "dois_paragrafos.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="Observe a figura"),
                    TextBlock(text="\n"),
                    TextBlock(text="e responda:"),
                ],
            )
        ]
    )

    write_docx(document, path)

    assert [t for t in _paragraphs(path) if t] == ["1. Observe a figura", "e responda:"]


def test_a_manual_line_break_stays_inside_the_paragraph(tmp_path):

    path = tmp_path / "quebra_manual.docx"
    document = _document(
        [],
        preamble=[TextBlock(text="Aluno(a): ____\nTurma: ____\nProfessor(a): ____")],
    )

    write_docx(document, path)

    paragraphs = docx.Document(str(path)).paragraphs
    assert len(paragraphs) == 1
    assert paragraphs[0].text == "Aluno(a): ____\nTurma: ____\nProfessor(a): ____"
    assert len(paragraphs[0]._p.findall(".//" + qn("w:br"))) == 2


def test_a_formatted_block_of_newlines_is_not_treated_as_a_separator(tmp_path):

    path = tmp_path / "quebra_formatada.docx"
    document = _document(
        [],
        preamble=[
            TextBlock(text="antes"),
            TextBlock(text="\n", is_bold=True),
            TextBlock(text="depois"),
        ],
    )

    write_docx(document, path)

    assert len(docx.Document(str(path)).paragraphs) == 1


def test_two_separators_in_a_row_leave_an_empty_paragraph(tmp_path):

    path = tmp_path / "linha_vazia.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="Primeira parte."),
                    TextBlock(text="\n\n"),
                    TextBlock(text="Segunda parte."),
                ],
            )
        ]
    )

    write_docx(document, path)

    assert _paragraphs(path) == ["1. Primeira parte.", "", "Segunda parte."]


def test_the_equation_xml_is_reinjected_as_is(tmp_path):
    path = tmp_path / "equacao.docx"
    document = _document(
        [
            _exercise(
                "1",
                [TextBlock(text="Calcule "), EquationBlock(xml=OMML)],
                [("A", [EquationBlock(xml=OMML)])],
            )
        ]
    )

    write_docx(document, path)

    canonical = etree.tostring(etree.fromstring(OMML), method="c14n", exclusive=True)
    assert _equations(path) == [canonical, canonical]


def test_the_equation_keeps_its_place_between_the_text(tmp_path):

    path = tmp_path / "ordem.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="antes "),
                    EquationBlock(xml=OMML),
                    TextBlock(text=" depois"),
                ],
            )
        ]
    )

    write_docx(document, path)

    paragraph = docx.Document(str(path)).paragraphs[0]._p
    tags = [etree.QName(child).localname for child in paragraph]
    assert tags == ["r", "r", "oMath", "r"]


def test_the_image_bytes_come_out_identical(tmp_path):
    path = tmp_path / "imagem.docx"
    document = _document(
        [
            _exercise(
                "1",
                [TextBlock(text="Observe "), ImageBlock(image="word/media/image9.png")],
            )
        ],
        images={
            "word/media/image9.png": DocumentImage(
                part_name="word/media/image9.png",
                content_type="image/png",
                data=PNG_1X1,
            )
        },
    )

    write_docx(document, path)

    assert list(_media(path).values()) == [PNG_1X1]


def test_the_display_size_is_reapplied(tmp_path):

    path = tmp_path / "tamanho.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    ImageBlock(
                        image="fig.png", width_emu=190500, height_emu=469900
                    )
                ],
            )
        ],
        images={
            "fig.png": DocumentImage(
                part_name="fig.png", content_type="image/png", data=PNG_1X1
            )
        },
    )

    write_docx(document, path)

    shape = docx.Document(str(path)).inline_shapes[0]
    assert (shape.width, shape.height) == (190500, 469900)



PAGINA_UTIL_EMU = 5486400
COLUNA_UTIL_EMU = 2518410
A4_PAGINA_UTIL_EMU = 6120130
A4_COLUNA_UTIL_EMU = 2835275

FORMULA_REAL = (3695700, 438150)
TABELA_REAL = (3743960, 990600)


def _com_imagem(width_emu, height_emu) -> ExerciseDocument:
    return _document(
        [
            _exercise(
                "1",
                [TextBlock(text="Observe:")],
                [
                    (
                        "A",
                        [
                            ImageBlock(
                                image="fig.png",
                                content_type="image/png",
                                width_emu=width_emu,
                                height_emu=height_emu,
                            )
                        ],
                    )
                ],
            )
        ],
        images={
            "fig.png": DocumentImage(
                part_name="fig.png", content_type="image/png", data=PNG_1X1
            )
        },
    )


def _forma(path: Path) -> tuple[int, int]:
    shape = docx.Document(str(path)).inline_shapes[0]
    return int(shape.width), int(shape.height)


def test_usable_width_is_the_page_minus_the_margins():
    assert usable_width_emu(7772400, 1143000, 1143000, 1) == PAGINA_UTIL_EMU


def test_usable_width_of_two_columns_discounts_the_space_between_them():
    assert usable_width_emu(7772400, 1143000, 1143000, 2) == COLUNA_UTIL_EMU


def test_without_a_known_page_size_there_is_no_limit():
    assert usable_width_emu(None, 1143000, 1143000, 1) is None
    assert usable_width_emu(7772400, None, 1143000, 2) is None


@pytest.mark.parametrize(
    "width,height,max_width,expected",
    [
        (3695700, 438150, COLUNA_UTIL_EMU, (COLUNA_UTIL_EMU, 298574)),
        (100, 50, 1000, (100, 50)),
        (1000, 500, 1000, (1000, 500)),
        (1000, 500, None, (1000, 500)),
        (None, None, 1000, (None, None)),
        (1000, None, 500, (500, None)),
        (1000, 3, 500, (500, 2)),
    ],
)
def test_fit_to_width(width, height, max_width, expected):
    assert fit_to_width(width, height, max_width) == expected


def test_a_wide_image_is_shrunk_to_fit_a_two_column_layout(tmp_path):

    path = tmp_path / "duas.docx"

    write_docx(_com_imagem(*FORMULA_REAL), path, ExamLayout(columns=2))

    largura, altura = _forma(path)
    assert largura == A4_COLUNA_UTIL_EMU
    assert altura < FORMULA_REAL[1]


def test_shrinking_keeps_the_proportions(tmp_path):

    path = tmp_path / "proporcao.docx"

    write_docx(_com_imagem(*TABELA_REAL), path, ExamLayout(columns=2))

    largura, altura = _forma(path)
    original = TABELA_REAL[0] / TABELA_REAL[1]
    assert abs(largura / altura - original) < 0.01


def test_the_same_image_is_untouched_in_a_single_column(tmp_path):

    path = tmp_path / "uma.docx"

    write_docx(_com_imagem(*FORMULA_REAL), path, ExamLayout(columns=1))

    assert _forma(path) == FORMULA_REAL


def test_an_image_wider_than_the_page_is_shrunk_even_in_one_column(tmp_path):

    path = tmp_path / "gigante.docx"

    write_docx(_com_imagem(7000000, 1000000), path, ExamLayout(columns=1))

    largura, _ = _forma(path)
    assert largura == A4_PAGINA_UTIL_EMU


def test_a_small_image_is_never_enlarged(tmp_path):

    path = tmp_path / "pequena.docx"
    pequena = (142875, 352425)

    write_docx(_com_imagem(*pequena), path, ExamLayout(columns=2))

    assert _forma(path) == pequena


def test_an_image_without_a_display_size_is_limited_by_its_native_size(tmp_path):

    path = tmp_path / "sem_extent.docx"
    document = _document(
        [_exercise("1", [ImageBlock(image="grande.png")])],
        images={
            "grande.png": DocumentImage(
                part_name="grande.png",
                content_type="image/png",
                data=_png_declarando(2000, 1000),
            )
        },
    )

    write_docx(document, path, ExamLayout(columns=1))

    largura, altura = _forma(path)
    assert largura == A4_PAGINA_UTIL_EMU
    assert abs(largura / altura - 2.0) < 0.01


def test_the_same_image_in_several_blocks_is_one_file_in_the_package(tmp_path):

    path = tmp_path / "repetida.docx"
    block = ImageBlock(image="fig.png")
    document = _document(
        [
            _exercise(
                "1",
                [TextBlock(text="Veja:")],
                [
                    ("A", [ImageBlock(image="fig.png")]),
                    ("B", [ImageBlock(image="fig.png")]),
                    ("C", [ImageBlock(image="fig.png")]),
                ],
            )
        ],
        images={
            "fig.png": DocumentImage(
                part_name="fig.png", content_type="image/png", data=PNG_1X1
            )
        },
    )

    write_docx(document, path)

    assert len(_media(path)) == 1


def test_an_image_block_without_bytes_marks_the_place(tmp_path):

    path = tmp_path / "sem_bytes.docx"
    document = _document([_exercise("1", [TextBlock(text="Veja "), ImageBlock()])])

    write_docx(document, path)

    assert _paragraphs(path)[0] == f"1. Veja {MISSING_IMAGE_PLACEHOLDER}"
    assert _media(path) == {}


def test_an_image_block_pointing_nowhere_is_an_error(tmp_path):

    document = _document([_exercise("1", [ImageBlock(image="sumida.png")])])

    with pytest.raises(ValueError, match="sumida.png"):
        write_docx(document, tmp_path / "quebrado.docx")




def _formatado() -> ExerciseDocument:

    def itens():
        return (
            [
                TextBlock(text="Leia o "),
                TextBlock(text="texto", is_bold=True),
                TextBlock(text=" com "),
                TextBlock(text="calma", is_bold=True, is_italic=True),
                TextBlock(text=" e "),
                TextBlock(text="risque", is_strikethrough=True),
                TextBlock(text="."),
            ],
            [
                ("A", [TextBlock(text="certa", is_italic=True)]),
                ("B", [TextBlock(text="errada", is_strikethrough=True)]),
            ],
        )

    return _document([_exercise("1", *itens()), _exercise("1", *itens())])


def _formatacao(path: Path) -> list[list[tuple[str, bool, bool, bool]]]:

    return [
        [(r.text, bool(r.bold), bool(r.italic), bool(r.font.strike)) for r in p.runs]
        for p in docx.Document(str(path)).paragraphs
    ]


def _paragrafo(path: Path, texto_inicial: str, ocorrencia: int = 0):

    achados = [p for p in _formatacao(path) if p and p[0][0] == texto_inicial]
    return achados[ocorrencia]


def test_formatting_fields_are_the_textblock_vocabulary():

    campos = set(TextBlock.__dataclass_fields__)
    assert FORMATTING_FIELDS == (
        "is_bold", "is_italic", "is_strikethrough", "is_superscript", "is_subscript",
    )
    assert set(FORMATTING_FIELDS[:3]) <= campos
    assert {f"is_{valor.value}" for valor in VerticalAlign if valor != VerticalAlign.BASELINE} == set(
        FORMATTING_FIELDS[3:]
    )


def test_without_overrides_the_document_is_exactly_as_before(tmp_path):

    sem, nenhum, vazio = tmp_path / "sem.docx", tmp_path / "none.docx", tmp_path / "vazio.docx"

    write_docx(_formatado(), sem)
    write_docx(_formatado(), nenhum, strip_formatting=None)
    write_docx(_formatado(), vazio, strip_formatting={})

    corpo = [docx.Document(str(p)).element.body.xml for p in (sem, nenhum, vazio)]
    assert corpo[0] == corpo[1] == corpo[2]


def test_removing_bold_from_a_statement_keeps_italic_and_strike(tmp_path):
    path = tmp_path / "sem_negrito.docx"

    write_docx(_formatado(), path, strip_formatting={(0, None): {"is_bold"}})

    assert _paragrafo(path, "1. ") == [
        ("1. ", True, False, False),
        ("Leia o ", False, False, False),
        ("texto", False, False, False),
        (" com ", False, False, False),
        ("calma", False, True, False),
        (" e ", False, False, False),
        ("risque", False, False, True),
        (".", False, False, False),
    ]


def test_each_format_can_be_removed_alone(tmp_path):
    for campo, esperado in [
        ("is_italic", ("calma", True, False, False)),
        ("is_strikethrough", ("risque", False, False, False)),
    ]:
        path = tmp_path / f"{campo}.docx"

        write_docx(_formatado(), path, strip_formatting={(0, None): {campo}})

        runs = {r[0]: r for r in _paragrafo(path, "1. ")}
        assert runs[esperado[0]] == esperado, campo


def test_removing_all_three_leaves_plain_text(tmp_path):
    path = tmp_path / "limpo.docx"

    write_docx(_formatado(), path, strip_formatting={(0, None): set(FORMATTING_FIELDS)})

    conteudo = _paragrafo(path, "1. ")[1:]
    assert all(not negrito and not italico and not tachado for _, negrito, italico, tachado in conteudo)


def test_an_override_touches_only_its_own_item(tmp_path):

    path = tmp_path / "so_um.docx"

    write_docx(_formatado(), path, strip_formatting={(0, 0): {"is_italic"}})

    assert _paragrafo(path, "a) ", 0) == [("a) ", True, False, False), ("certa", False, False, False)]
    assert _paragrafo(path, "a) ", 1) == [("a) ", True, False, False), ("certa", False, True, False)]
    assert _paragrafo(path, "b) ", 0) == [("b) ", True, False, False), ("errada", False, False, True)]
    assert ("calma", True, True, False) in _paragrafo(path, "1. ")


def test_repeated_identifiers_are_told_apart_by_position(tmp_path):

    path = tmp_path / "repetido.docx"

    write_docx(_formatado(), path, strip_formatting={(1, None): {"is_bold"}})

    assert ("texto", True, False, False) in _paragrafo(path, "1. ")
    assert ("texto", False, False, False) in _paragrafo(path, "2. ")


def test_removal_never_adds_formatting(tmp_path):

    path = tmp_path / "inocuo.docx"
    base = tmp_path / "base.docx"

    write_docx(_formatado(), base)
    write_docx(_formatado(), path, strip_formatting={(0, 0): {"is_bold", "is_strikethrough"}})

    assert _formatacao(path) == _formatacao(base)


def test_the_marker_and_label_stay_bold_when_the_item_loses_bold(tmp_path):

    path = tmp_path / "marcador.docx"

    write_docx(
        _formatado(),
        path,
        strip_formatting={(0, None): {"is_bold"}, (0, 0): {"is_bold"}},
    )

    assert _paragrafo(path, "1. ")[0] == ("1. ", True, False, False)
    assert _paragrafo(path, "a) ", 0)[0] == ("a) ", True, False, False)


def test_equations_and_images_are_untouched_by_a_removal(tmp_path):
    path = tmp_path / "objetos.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="Calcule", is_bold=True),
                    EquationBlock(xml=OMML),
                    ImageBlock(image="fig.png"),
                ],
            )
        ],
        images={
            "fig.png": DocumentImage(part_name="fig.png", content_type="image/png", data=PNG_1X1)
        },
    )

    write_docx(document, path, strip_formatting={(0, None): set(FORMATTING_FIELDS)})

    assert len(_equations(path)) == 1
    assert list(_media(path).values()) == [PNG_1X1]


def test_a_removed_bold_newline_keeps_being_a_manual_line_break(tmp_path):

    path = tmp_path / "quebra.docx"
    document = _document(
        [
            _exercise(
                "1",
                [
                    TextBlock(text="antes"),
                    TextBlock(text="\n", is_bold=True),
                    TextBlock(text="depois"),
                ],
            )
        ]
    )

    write_docx(document, path, strip_formatting={(0, None): {"is_bold"}})

    assert [t for t in _paragraphs(path) if t] == ["1. antes\ndepois"]


@pytest.mark.parametrize(
    "pedido,trecho",
    [
        ({(2, None): {"is_bold"}}, "exercício na posição 2"),
        ({(-1, None): {"is_bold"}}, "exercício na posição -1"),
        ({(0, 5): {"is_bold"}}, "alternativa na posição 5"),
        ({(0, None): {"is_underline"}}, "is_underline"),
        ({(0, None): {"bold"}}, "formatação desconhecida"),
    ],
)
def test_an_impossible_request_is_an_error(tmp_path, pedido, trecho):

    path = tmp_path / "erro.docx"

    with pytest.raises(ValueError, match=trecho):
        write_docx(_formatado(), path, strip_formatting=pedido)

    assert not path.exists()


def test_an_unknown_block_type_is_an_error(tmp_path):

    class BlocoNovo(Block):
        pass

    document = _document([_exercise("1", [BlocoNovo()])])

    with pytest.raises(TypeError, match="BlocoNovo"):
        write_docx(document, tmp_path / "desconhecido.docx")




def test_the_preamble_opens_the_generated_document(tmp_path):
    path = tmp_path / "preambulo.docx"
    document = _document(
        [_exercise("1", [TextBlock(text="Enunciado.")])],
        preamble=[
            TextBlock(text="PROVA DE HISTÓRIA", is_bold=True),
            TextBlock(text="\n"),
            TextBlock(text="Leia com atenção."),
        ],
    )

    write_docx(document, path)

    texts = [t for t in _paragraphs(path) if t]
    assert texts[:2] == ["PROVA DE HISTÓRIA", "Leia com atenção."]
    assert texts[2] == "1. Enunciado."


def test_a_document_without_a_preamble_does_not_start_with_a_blank_line(tmp_path):
    path = tmp_path / "sem_preambulo.docx"

    write_docx(_text_document(), path)

    assert _paragraphs(path)[0].startswith("1. ")


def test_a_document_without_exercises_still_writes_its_preamble(tmp_path):

    path = tmp_path / "so_preambulo.docx"
    document = _document([], preamble=[TextBlock(text="Texto sem exercícios.")])

    write_docx(document, path)

    assert [t for t in _paragraphs(path) if t] == ["Texto sem exercícios."]


def test_an_empty_document_generates_a_readable_file(tmp_path):
    path = tmp_path / "vazio.docx"

    write_docx(_document([]), path)

    assert docx.Document(str(path)).paragraphs == [] or _paragraphs(path) == [""]


def test_the_generated_file_is_a_real_docx_package(tmp_path):
    path = tmp_path / "pacote.docx"

    write_docx(_text_document(), path)

    with zipfile.ZipFile(path) as package:
        names = package.namelist()
    assert "[Content_Types].xml" in names
    assert "word/document.xml" in names


def test_write_docx_accepts_a_path_as_string(tmp_path):
    path = tmp_path / "string.docx"

    write_docx(_text_document(), str(path))

    assert path.exists()




def test_the_writer_only_imports_the_domain():

    import ast

    source = (
        Path(__file__).parent.parent.parent
        / "src"
        / "exercise_formatter"
        / "output"
        / "docx_writer.py"
    ).read_text(encoding="utf-8")

    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)

    do_pacote = {m for m in modules if m.startswith("exercise_formatter")}
    assert do_pacote == {"exercise_formatter.domain.models", "exercise_formatter.domain.xml_text"}, do_pacote


def test_a_formatting_the_user_removed_is_written_as_an_explicit_no(tmp_path):

    blocks = [
        TextBlock(text="negrito", is_bold=True), TextBlock(text=" itálico", is_italic=True),
        TextBlock(text=" tachado", is_strikethrough=True), TextBlock(text=" comum"),
    ]
    document = _document([_exercise("1", blocks)])
    path = tmp_path / "retirado.docx"

    write_docx(document, path, strip_formatting={(0, None): {"is_bold", "is_italic", "is_strikethrough"}})

    runs = docx.Document(str(path)).paragraphs[0].runs[1:]
    assert [(r.text, r.bold, r.italic, r.font.strike) for r in runs] == [
        ("negrito", False, None, None), (" itálico", None, False, None), (" tachado", None, None, False), (" comum", None, None, None),
    ]


def test_a_superscript_or_subscript_the_user_removed_is_an_explicit_no_and_a_kept_one_stays(tmp_path):
    from exercise_formatter.domain.models import VerticalAlign

    blocks = [
        TextBlock(text="x", vertical_align=VerticalAlign.SUPERSCRIPT), TextBlock(text="2", vertical_align=VerticalAlign.SUBSCRIPT),
    ]
    document = _document([_exercise("1", blocks)])
    kept, removed = tmp_path / "mantido.docx", tmp_path / "retirado.docx"

    write_docx(document, kept)
    write_docx(document, removed, strip_formatting={(0, None): {"is_superscript", "is_subscript"}})

    def aligns(path):
        return [r._r.xpath("string(w:rPr/w:vertAlign/@w:val)") for r in docx.Document(str(path)).paragraphs[0].runs[1:]]

    assert aligns(kept) == ["superscript", "subscript"]
    assert aligns(removed) == ["baseline", "baseline"]
