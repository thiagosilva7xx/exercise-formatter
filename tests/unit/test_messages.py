"""Mensagens compartilhadas pela CLI e pela interface gráfica.

``friendly_message`` traduz uma falha de ``run_file`` em texto legível. A CLI
e a GUI usam a mesma função; estes testes fixam o texto de cada caso e provam
que a CLI imprime exatamente o que a função devolve.
"""

from pathlib import Path

import pytest

import exercise_formatter.cli as cli
import exercise_formatter.extraction.docx as docx_extractor_module
from exercise_formatter.extraction.docx import DocxReadError
from exercise_formatter.extraction.pdf import EncryptedPdfError, PdfReadError, ScannedPdfError
from exercise_formatter.pipeline.messages import (
    EXPECTED_ERRORS,
    WORD_NUMBERING_HINT,
    friendly_message,
)
from exercise_formatter.pipeline.pipeline import UnsupportedFormatError, run_file

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
DOCX_FIXTURES = Path(__file__).parent.parent / "fixtures" / "docx"


def _failure(path):

    with pytest.raises(BaseException) as info:
        run_file(path)
    return info.value




def test_unsupported_format_message_is_used_as_is():
    error = UnsupportedFormatError("prova.odt")

    assert friendly_message(error, "prova.odt") == (
        "formato não suportado: .odt (formatos aceitos: .docx, .pdf, .txt)"
    )


def test_missing_dependency_message_keeps_the_install_instruction():
    error = ImportError("o suporte a DOCX requer a biblioteca python-docx ... pip install", name="docx")

    assert friendly_message(error, "prova.docx") == str(error)


def test_invalid_docx_message_is_used_as_is():
    error = DocxReadError("não foi possível ler prova.docx como DOCX: o arquivo é inválido")

    assert friendly_message(error, "prova.docx") == str(error)


def test_invalid_pdf_message_is_used_as_is():
    error = PdfReadError("não foi possível ler prova.pdf como PDF: o arquivo é inválido")

    assert friendly_message(error, "prova.pdf") == str(error)


def test_scanned_pdf_message_is_used_as_is():
    error = ScannedPdfError("prova.pdf não tem texto extraível: parece ser um PDF escaneado")

    assert friendly_message(error, "prova.pdf") == str(error)


def test_encrypted_pdf_message_is_used_as_is():
    error = EncryptedPdfError("prova.pdf está protegido por senha")

    assert friendly_message(error, "prova.pdf") == str(error)


def test_utf8_decoding_failure_has_a_friendly_message():
    error = UnicodeDecodeError("utf-8", b"abc\xe9", 3, 4, "invalid continuation byte")

    assert friendly_message(error, "prova.txt") == (
        "não foi possível ler prova.txt como UTF-8 (byte inválido na posição 3); "
        "salve o arquivo em UTF-8 e tente novamente"
    )


def test_missing_file_message():
    error = FileNotFoundError(2, "No such file or directory")

    assert friendly_message(error, "prova.txt") == "arquivo não encontrado: prova.txt"


def test_other_os_errors_show_the_system_reason():
    error = PermissionError(13, "Permission denied")

    assert friendly_message(error, "prova.txt") == "não foi possível ler prova.txt: Permission denied"


def test_os_error_without_a_reason_falls_back_to_its_text():
    assert friendly_message(OSError("falha estranha"), "p.txt") == "não foi possível ler p.txt: falha estranha"


def test_unexpected_errors_are_reported_with_their_type():

    message = friendly_message(RuntimeError("inconsistência interna"), "prova.docx")

    assert message == "erro inesperado ao processar prova.docx: RuntimeError: inconsistência interna"


@pytest.mark.parametrize(
    "error",
    [
        UnsupportedFormatError("x.pdf"),
        FileNotFoundError(2, "x"),
        PermissionError(13, "Permission denied"),
        UnicodeDecodeError("utf-8", b"\xe9", 0, 1, "invalid"),
        RuntimeError("boom"),
    ],
)
def test_messages_are_plain_single_line_text(error):

    message = friendly_message(error, "x")

    assert "Traceback" not in message
    assert "\n" not in message
    assert message == message.strip()




def test_expected_errors_are_the_ones_run_file_raises_for_usage_problems():
    assert set(EXPECTED_ERRORS) == {
        UnsupportedFormatError,
        ImportError,
        DocxReadError,
        PdfReadError,
        ScannedPdfError,
        EncryptedPdfError,
        UnicodeDecodeError,
        OSError,
    }


def test_unexpected_errors_are_not_in_the_expected_set():

    assert not isinstance(RuntimeError("bug"), EXPECTED_ERRORS)




def test_real_missing_txt_file(tmp_path):
    path = tmp_path / "nao_existe.txt"

    assert friendly_message(_failure(path), path) == f"arquivo não encontrado: {path}"


def test_real_non_utf8_txt_file(tmp_path):
    path = tmp_path / "latin1.txt"
    path.write_bytes("1. Qual é a capital?\na) Rio\n".encode("latin-1"))

    message = friendly_message(_failure(path), path)

    assert message.startswith(f"não foi possível ler {path} como UTF-8")
    assert "salve o arquivo em UTF-8" in message


def test_real_unsupported_format(tmp_path):
    path = tmp_path / "prova.odt"

    assert "formato não suportado: .odt" in friendly_message(_failure(path), path)


def test_real_missing_dependency(monkeypatch, tmp_path):
    monkeypatch.setattr(docx_extractor_module, "docx", None)
    path = tmp_path / "prova.docx"

    message = friendly_message(_failure(path), path)

    assert "python-docx" in message
    assert 'pip install "exercise-formatter[docx]"' in message


def test_real_invalid_docx(tmp_path):
    pytest.importorskip("docx")
    path = tmp_path / "quebrado.docx"
    path.write_bytes(b"isto nao e um docx")

    message = friendly_message(_failure(path), path)

    assert message.startswith(f"não foi possível ler {path} como DOCX")




@pytest.mark.parametrize("case", ["utf8", "unsupported", "missing_dependency", "invalid_docx", "invalid_pdf"])
def test_cli_prints_exactly_what_friendly_message_returns(case, tmp_path, capsys, monkeypatch):

    if case == "utf8":
        path = tmp_path / "latin1.txt"
        path.write_bytes("1. Qual é a capital?\na) Rio\n".encode("latin-1"))
    elif case == "unsupported":
        path = tmp_path / "prova.odt"
        path.write_bytes(b"PK")
    elif case == "invalid_pdf":
        pytest.importorskip("pymupdf")
        path = tmp_path / "quebrado.pdf"
        path.write_bytes(b"%PDF-1.4 truncado")
    elif case == "missing_dependency":
        monkeypatch.setattr(docx_extractor_module, "docx", None)
        path = tmp_path / "prova.docx"
        path.write_bytes(b"")
    else:
        pytest.importorskip("docx")
        path = tmp_path / "quebrado.docx"
        path.write_bytes(b"isto nao e um docx")

    expected = f"erro: {friendly_message(_failure(path), path)}\n"

    assert cli.main([str(path)]) == cli.EXIT_ERROR
    assert capsys.readouterr().err == expected




def test_numbering_hint_text_is_exactly_the_specified_message():
    assert WORD_NUMBERING_HINT == (
        "Dica: Se você utilizou a numeração automática do Word, a ferramenta não "
        "consegue identificá-la. Experimente digitar os números manualmente "
        '(ex: "1)").'
    )


def test_cli_and_messages_share_the_same_hint_object():

    assert cli.WORD_NUMBERING_HINT is WORD_NUMBERING_HINT
