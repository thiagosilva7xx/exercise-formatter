"""Um DOCX (ou modelo) é um ZIP: antes de abri-lo, o ZIP é conferido (número de entradas, tamanho descompactado total e
por entrada, razão de compressão suspeita). Um ZIP de poucos KB que se expande em centenas de MB é recusado com uma
mensagem em português, sem descompactar nada. Os limites são generosos para documentos reais com muitas imagens. Uma
entidade XML externa ou em expansão não é resolvida, e uma imagem enorme não derruba a pré-visualização."""

import io
import os
import time
import zipfile

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.extraction import zip_limits  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor, DocxReadError  # noqa: E402
from exercise_formatter.extraction.zip_limits import UnsafeZipError, check_zip  # noqa: E402
from exercise_formatter.output import model_docx  # noqa: E402


def _base(tmp_path):
    document = docx.Document()
    document.add_paragraph("1. Quanto vale 1 + 1?")
    document.add_paragraph("a) um")
    document.add_paragraph("b) dois")
    path = tmp_path / "base.docx"
    document.save(str(path))
    return path


def _with_extra(source, destination, name, data: bytes, count=1):
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, zin.read(item.filename))
        for index in range(count):
            zout.writestr(name.format(index), data)
    return destination




def test_a_few_kb_zip_that_expands_to_hundreds_of_mb_is_refused_with_a_friendly_message(tmp_path):
    bomb = _with_extra(_base(tmp_path), tmp_path / "bomba.docx", "word/media/imagem.bin", b"\0" * (200 * 1024 * 1024))
    assert bomb.stat().st_size < 2 * 1024 * 1024

    started = time.perf_counter()
    with pytest.raises(DocxReadError) as error:
        DocxExtractor(bomb).extract()

    assert time.perf_counter() - started < 5
    message = str(error.value)
    assert "compactação" in message and "MB" in message


def test_the_same_check_refuses_a_bomb_as_a_model(tmp_path):
    bomb = _with_extra(_base(tmp_path), tmp_path / "modelo_bomba.docx", "word/media/imagem.bin", b"\0" * (200 * 1024 * 1024))
    with pytest.raises(model_docx.ModelError) as error:
        model_docx.open_model(bomb)
    assert "compactação" in str(error.value)


@pytest.mark.parametrize(
    "limit, value, expected",
    [("MAX_ENTRIES", 5, "entradas"), ("MAX_ENTRY_BYTES", 1000, "descompactada"), ("MAX_TOTAL_BYTES", 5000, "total")],
)
def test_each_named_limit_refuses(tmp_path, monkeypatch, limit, value, expected):
    path = _with_extra(_base(tmp_path), tmp_path / "grande.docx", "extra/{}.txt", os.urandom(4000), count=10)
    monkeypatch.setattr(zip_limits, limit, value)
    with pytest.raises(UnsafeZipError) as error:
        check_zip(path)
    assert expected in str(error.value)
    with pytest.raises(DocxReadError):
        DocxExtractor(path).extract()


def test_the_limits_are_named_and_generous():
    assert zip_limits.MAX_ENTRIES >= 5_000
    assert zip_limits.MAX_ENTRY_BYTES >= 256 * 1024 * 1024 and zip_limits.MAX_TOTAL_BYTES >= 1024 * 1024 * 1024
    assert zip_limits.MAX_COMPRESSION_RATIO >= 50 and zip_limits.RATIO_MIN_BYTES >= 1024 * 1024


def test_a_real_looking_document_with_big_incompressible_images_is_accepted(tmp_path):
    big = _with_extra(_base(tmp_path), tmp_path / "imagens.docx", "word/media/foto{}.jpg", os.urandom(6 * 1024 * 1024), count=4)
    check_zip(big)
    assert [p for p in DocxExtractor(big).extract().paragraphs]


def test_a_large_but_normal_xml_is_accepted(tmp_path):
    runs = "".join(f"<w:r><w:rPr><w:b/></w:rPr><w:t>questao {i} valor {i * 7919 % 10007}</w:t></w:r>" for i in range(120_000))
    xml = f"<w:p>{runs}</w:p>".encode()
    path = _with_extra(_base(tmp_path), tmp_path / "xml.docx", "customXml/dados.xml", xml)
    check_zip(path)


def test_a_file_that_is_not_a_zip_is_left_to_the_reader(tmp_path):
    texto = tmp_path / "falso.docx"
    texto.write_text("não sou um zip", encoding="utf-8")
    check_zip(texto)
    check_zip(tmp_path / "inexistente.docx")
    with pytest.raises(DocxReadError):
        DocxExtractor(texto).extract()




def _with_document_xml(source, destination, xml: str):
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = xml.encode("utf-8") if item.filename == "word/document.xml" else zin.read(item.filename)
            zout.writestr(item, data)
    return destination


_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def test_an_external_entity_is_not_resolved(tmp_path):
    secret = tmp_path / "segredo.txt"
    secret.write_text("CONTEUDO-SECRETO", encoding="utf-8")
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<!DOCTYPE w:document [<!ENTITY externa SYSTEM "{secret.as_uri()}">]>'
        f'<w:document {_W}><w:body><w:p><w:r><w:t>1. Pergunta &externa; ?</w:t></w:r></w:p></w:body></w:document>'
    )
    path = _with_document_xml(_base(tmp_path), tmp_path / "xxe.docx", xml)
    try:
        extracted = DocxExtractor(path).extract()
    except DocxReadError:
        return
    text = "".join(getattr(r, "text", "") for p in extracted.paragraphs for r in p.runs)
    assert "CONTEUDO-SECRETO" not in text


def test_an_entity_expansion_is_not_expanded(tmp_path):
    levels = "".join(f'<!ENTITY l{i} "&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};&l{i - 1};">' for i in range(1, 10))
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<!DOCTYPE w:document [<!ENTITY l0 "lol">{levels}]>'
        f'<w:document {_W}><w:body><w:p><w:r><w:t>&l9;</w:t></w:r></w:p></w:body></w:document>'
    )
    path = _with_document_xml(_base(tmp_path), tmp_path / "lol.docx", xml)
    started = time.perf_counter()
    try:
        extracted = DocxExtractor(path).extract()
        total = sum(len(getattr(r, "text", "")) for p in extracted.paragraphs for r in p.runs)
    except DocxReadError:
        total = 0
    assert time.perf_counter() - started < 10 and total < 100_000




def test_a_decompression_bomb_image_never_breaks_the_preview(monkeypatch):
    PIL_Image = pytest.importorskip("PIL.Image")
    from exercise_formatter import gui_model

    buffer = io.BytesIO()
    PIL_Image.new("RGB", (400, 300), "white").save(buffer, "PNG")
    monkeypatch.setattr(PIL_Image, "MAX_IMAGE_PIXELS", 50_000)
    assert gui_model.render_image(buffer.getvalue()) is None
    monkeypatch.setattr(PIL_Image, "MAX_IMAGE_PIXELS", 100_000)
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert gui_model.render_image(buffer.getvalue()) is None
