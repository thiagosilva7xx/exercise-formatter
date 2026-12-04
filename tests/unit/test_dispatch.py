"""Despachante do pipeline: escolhe ``run`` ou ``run_docx`` pela extensão.

O despachante só olha a extensão do nome do arquivo; nunca abre o
arquivo para adivinhar o formato. Os testes usam funções falsas no lugar
de ``run``/``run_docx`` para verificar a escolha sem depender do
``python-docx``.
"""

from pathlib import Path

import pytest

import exercise_formatter.pipeline.pipeline as pipeline
from exercise_formatter.pipeline.pipeline import (
    SUPPORTED_EXTENSIONS,
    UnsupportedFormatError,
    run,
    run_file,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


@pytest.fixture
def calls(monkeypatch):

    registered = []
    monkeypatch.setattr(pipeline, "run", lambda path: registered.append(("txt", path)) or "TXT")
    monkeypatch.setattr(pipeline, "run_docx", lambda path: registered.append(("docx", path)) or "DOCX")
    return registered




@pytest.mark.parametrize("name", ["prova.txt", "prova.TXT", "Prova.Txt", "pasta/sub/prova.txt"])
def test_txt_extension_goes_to_the_txt_pipeline(calls, name):
    assert run_file(name) == "TXT"
    assert calls == [("txt", name)]


@pytest.mark.parametrize("name", ["prova.docx", "prova.DOCX", "Prova.Docx", "pasta/sub/prova.docx"])
def test_docx_extension_goes_to_the_docx_pipeline(calls, name):
    assert run_file(name) == "DOCX"
    assert calls == [("docx", name)]


def test_path_objects_are_accepted(calls):
    run_file(Path("prova.docx"))

    assert calls == [("docx", Path("prova.docx"))]


def test_only_the_last_extension_counts(calls):
    assert run_file("prova.docx.txt") == "TXT"
    assert run_file("prova.txt.docx") == "DOCX"


def test_dispatcher_on_a_real_txt_gives_the_txt_pipeline_result():

    path = FIXTURES / "prova_completa_dot.txt"

    assert run_file(path) == run(path)




@pytest.mark.parametrize(
    "name,suffix",
    [
        ("prova.doc", ".doc"),
        ("prova.ODT", ".odt"),
        ("prova.odt", ".odt"),
        ("prova.md", ".md"),
        ("prova.txt.bak", ".bak"),
        ("prova", ""),
        (".txt", ""),
    ],
)
def test_other_extensions_are_rejected_without_running_any_pipeline(calls, name, suffix):
    with pytest.raises(UnsupportedFormatError) as error:
        run_file(name)

    assert calls == []
    assert error.value.suffix == suffix
    assert error.value.path == Path(name)


def test_unsupported_error_lists_the_accepted_formats():
    with pytest.raises(UnsupportedFormatError) as error:
        run_file("prova.odt")

    message = str(error.value)
    assert "formato não suportado: .odt" in message
    for extension in SUPPORTED_EXTENSIONS:
        assert extension in message


def test_file_without_extension_has_a_specific_message():
    with pytest.raises(UnsupportedFormatError) as error:
        run_file("prova")

    assert "arquivo sem extensão" in str(error.value)


def test_unsupported_format_is_rejected_even_when_the_file_does_not_exist():

    with pytest.raises(UnsupportedFormatError):
        run_file("nao_existe.odt")


def test_unsupported_error_is_a_value_error():
    assert issubclass(UnsupportedFormatError, ValueError)


def test_supported_extensions_are_exactly_txt_docx_and_pdf():
    assert set(SUPPORTED_EXTENSIONS) == {".txt", ".docx", ".pdf"}
