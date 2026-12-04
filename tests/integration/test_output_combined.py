"""Prova montada com exercícios de mais de um documento (``write_exam``).

Os documentos passam pelo pipeline de verdade, a prova é gravada e depois
reextraída: o que se confere é o Word resultante, não a chamada.

O risco desta montagem é a colisão. Dois arquivos costumam ter um
"Exercício 1", e costumam guardar figuras diferentes sob a mesma chave
(``word/media/image1.png`` é o nome que o Word dá à primeira imagem de
qualquer documento). Numeração, formatação e imagem precisam sair do lugar
certo mesmo assim.
"""

import struct
import zlib
from io import BytesIO
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402

from exercise_formatter.domain.models import (  # noqa: E402
    EquationBlock,
    ImageBlock,
    TextBlock,
)
from exercise_formatter.output.docx_writer import (  # noqa: E402
    ExamItem,
    write_docx,
    write_exam,
)
from exercise_formatter.pipeline.pipeline import run_docx  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures" / "docx"
IMAGES = FIXTURES / "test_images.docx"
MATH = FIXTURES / "test_math.docx"
MIXED = FIXTURES / "test_mixed_styles.docx"


def _png(largura: int, altura: int, cor: bytes) -> bytes:

    def chunk(tipo: bytes, dados: bytes) -> bytes:
        return (
            struct.pack(">I", len(dados))
            + tipo
            + dados
            + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
        )

    linhas = b"".join(b"\x00" + cor * largura for _ in range(altura))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(linhas))
        + chunk(b"IEND", b"")
    )


PNG_VERMELHO = _png(3, 2, b"\xff\x00\x00")


@pytest.fixture(scope="module")
def outra_prova(tmp_path_factory) -> Path:

    document = docx.Document()
    document.add_paragraph("CABEÇALHO DA OUTRA PROVA")
    primeiro = document.add_paragraph()
    primeiro.add_run("1. Observe a outra figura ")
    primeiro.add_run().add_picture(BytesIO(PNG_VERMELHO))
    document.add_paragraph("a) Vermelho")
    document.add_paragraph("b) Azul")
    path = tmp_path_factory.mktemp("outra") / "outra.docx"
    document.save(path)
    return path


def _items(document, *indices):
    return [ExamItem(source=document, exercise=document.exercises[i]) for i in indices]


def _enunciados(document) -> list[str]:
    return [
        "".join(b.text for b in e.statement.blocks if isinstance(b, TextBlock))
        for e in document.exercises
    ]


def _paragrafos(path: Path) -> list[str]:
    return [p.text for p in docx.Document(str(path)).paragraphs]




def test_only_the_selected_exercises_come_out(tmp_path):
    imagens, matematica = run_docx(IMAGES), run_docx(MATH)
    path = tmp_path / "montada.docx"

    write_exam(_items(imagens, 0, 2) + _items(matematica, 1), path)

    volta = run_docx(path)
    assert _enunciados(volta) == [
        _enunciados(imagens)[0],
        _enunciados(imagens)[2],
        _enunciados(matematica)[1],
    ]


def test_the_order_of_the_list_is_the_order_of_the_exam(tmp_path):

    imagens, matematica = run_docx(IMAGES), run_docx(MATH)
    path = tmp_path / "ordem.docx"

    write_exam(_items(matematica, 1) + _items(imagens, 0) + _items(matematica, 0), path)

    assert _enunciados(run_docx(path)) == [
        _enunciados(matematica)[1],
        _enunciados(imagens)[0],
        _enunciados(matematica)[0],
    ]


def test_numbers_and_labels_come_from_the_final_position(tmp_path):

    mixed = run_docx(MIXED)
    path = tmp_path / "numeros.docx"

    write_exam(_items(mixed, 1, 0), path)

    textos = _paragrafos(path)
    assert any(t.startswith("1. Calcule") for t in textos), textos
    assert any(t.startswith("2. Qual é a capital") for t in textos), textos
    assert [e.identifier for e in run_docx(path).exercises] == ["1", "2"]


def test_moving_an_exercise_moves_its_number_and_labels(tmp_path):
    mixed = run_docx(MIXED)
    antes, depois = tmp_path / "antes.docx", tmp_path / "depois.docx"

    write_exam(_items(mixed, 0, 1), antes)
    write_exam(_items(mixed, 1, 0), depois)

    assert any(t.startswith("1. Qual é a capital") for t in _paragrafos(antes))
    assert any(t.startswith("2. Qual é a capital") for t in _paragrafos(depois))
    assert "a) Brasília" in _paragrafos(depois)


def test_an_empty_selection_still_writes_a_readable_file(tmp_path):
    path = tmp_path / "vazia.docx"

    write_exam([], path)

    assert docx.Document(str(path)).paragraphs == [] or _paragrafos(path) == [""]




def test_repeated_identifiers_from_different_files_do_not_collide(tmp_path):

    imagens, matematica = run_docx(IMAGES), run_docx(MATH)
    assert imagens.exercises[0].identifier == matematica.exercises[0].identifier == "1"
    path = tmp_path / "repetidos.docx"

    write_exam(_items(imagens, 0) + _items(matematica, 0), path)

    volta = run_docx(path)
    assert [e.identifier for e in volta.exercises] == ["1", "2"]
    assert _enunciados(volta) == [_enunciados(imagens)[0], _enunciados(matematica)[0]]


def test_each_exercise_takes_its_image_from_its_own_document(tmp_path, outra_prova):

    imagens, outra = run_docx(IMAGES), run_docx(outra_prova)
    chave = "word/media/image1.png"
    assert chave in imagens.images and chave in outra.images
    assert imagens.images[chave].data != outra.images[chave].data

    path = tmp_path / "figuras.docx"
    write_exam(_items(imagens, 0) + _items(outra, 0), path)

    volta = run_docx(path)

    def figuras(exercise):
        return [
            volta.images[b.image].data
            for b in exercise.statement.blocks
            if isinstance(b, ImageBlock)
        ]

    assert figuras(volta.exercises[0]) == [imagens.images[chave].data]
    assert figuras(volta.exercises[1]) == [PNG_VERMELHO]


def test_the_same_key_in_two_documents_is_two_files_in_the_exam(tmp_path, outra_prova):

    import zipfile

    path = tmp_path / "duas.docx"
    write_exam(_items(run_docx(IMAGES), 0) + _items(run_docx(outra_prova), 0), path)

    with zipfile.ZipFile(path) as pacote:
        midia = [n for n in pacote.namelist() if n.startswith("word/media/")]
    assert len(midia) == 2


def test_equations_and_images_from_different_files_sit_side_by_side(tmp_path):
    imagens, matematica = run_docx(IMAGES), run_docx(MATH)
    path = tmp_path / "misturada.docx"

    write_exam(_items(matematica, 0) + _items(imagens, 0), path)

    volta = run_docx(path)
    primeiro, segundo = volta.exercises

    def tipos(exercise):
        blocos = list(exercise.statement.blocks)
        for alternativa in exercise.alternatives:
            blocos.extend(alternativa.blocks)
        return {type(b) for b in blocos}

    assert EquationBlock in tipos(primeiro) and ImageBlock not in tipos(primeiro)
    assert ImageBlock in tipos(segundo)


def test_formatting_removal_is_keyed_by_the_final_position(tmp_path):

    mixed = run_docx(MIXED)
    path = tmp_path / "formatacao.docx"

    write_exam(_items(mixed, 0, 0), path, strip_formatting={(1, None): {"is_bold"}})

    negritos = [
        r.text
        for p in docx.Document(str(path)).paragraphs
        for r in p.runs
        if r.bold and r.text == "capital"
    ]
    assert negritos == ["capital"]


def test_a_removal_outside_the_exam_is_an_error(tmp_path):
    mixed = run_docx(MIXED)
    path = tmp_path / "erro.docx"

    with pytest.raises(ValueError, match="a prova tem 1"):
        write_exam(_items(mixed, 0), path, strip_formatting={(1, None): {"is_bold"}})

    assert not path.exists()




def test_the_chosen_preambles_open_the_exam_in_order(tmp_path, outra_prova):
    imagens, outra = run_docx(IMAGES), run_docx(outra_prova)
    path = tmp_path / "preambulos.docx"

    write_exam(_items(imagens, 0), path, preambles=[outra, imagens])

    textos = [t for t in _paragrafos(path) if t]
    assert textos[0] == "CABEÇALHO DA OUTRA PROVA"
    assert textos[1] == "PROVA COM IMAGENS"
    assert textos.index("PROVA COM IMAGENS") < next(
        i for i, t in enumerate(textos) if t.startswith("1. ")
    )


def test_without_preambles_the_exam_starts_at_the_first_exercise(tmp_path):
    path = tmp_path / "sem.docx"

    write_exam(_items(run_docx(IMAGES), 0), path)

    assert _paragrafos(path)[0].startswith("1. ")


def test_a_document_without_preamble_is_skipped(tmp_path):

    from exercise_formatter.pipeline.pipeline import run

    sem = run(Path(__file__).parent.parent / "fixtures" / "txt" / "numeracao_paren_tres.txt")
    assert sem.preamble is None
    path = tmp_path / "pulado.docx"

    write_exam(_items(sem, 0), path, preambles=[sem])

    assert _paragrafos(path)[0].startswith("1. ")




def test_write_docx_is_write_exam_with_everything_in_order(tmp_path):

    mixed = run_docx(MIXED)
    atalho, montada = tmp_path / "atalho.docx", tmp_path / "montada.docx"

    write_docx(mixed, atalho)
    write_exam(_items(mixed, 0, 1, 2), montada, preambles=[mixed])

    corpo = [docx.Document(str(p)).element.body.xml for p in (atalho, montada)]
    assert corpo[0] == corpo[1]

