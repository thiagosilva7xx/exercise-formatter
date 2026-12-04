"""Exportação em PDF (``output/pdf_writer.py``): resolução do conversor e a
conversão, com um ``soffice`` de mentira (``fake_soffice``, em conftest).

O que importa aqui, além do caminho feliz: o programa empacotado procura o
conversor **só** ao lado do próprio executável; a conversão não deixa nada
para trás (pasta temporária, perfil, processo); e um conversor que trava é
morto **com os filhos** — o ``soffice.exe`` real é só o lançador do
``soffice.bin``.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402

from conftest import wait_until_gone  # noqa: E402
from exercise_formatter.output import pdf_writer  # noqa: E402
from exercise_formatter.output.docx_writer import ExamItem, ExamLayout, write_docx, write_exam  # noqa: E402
from exercise_formatter.output.pdf_writer import (  # noqa: E402
    PdfExportError,
    PdfExportUnavailable,
    convert_docx_to_pdf,
    find_soffice,
    require_soffice,
    unavailable_message,
    write_exam_pdf,
    write_pdf,
)
from exercise_formatter.pipeline.messages import write_failure_message  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_docx  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "docx"
MIXED = FIXTURES / "test_mixed_styles.docx"
MATH = FIXTURES / "test_math.docx"


def _make_embedded(app_dir: Path) -> Path:
    soffice = app_dir / "libreoffice" / "program" / "soffice.exe"
    soffice.parent.mkdir(parents=True)
    soffice.write_bytes(b"")
    return soffice


def _no_path(_name):
    raise AssertionError("o PATH não podia ser consultado neste caminho")


def _body(path: Path) -> str:
    return docx.Document(str(path)).element.body.xml




def test_the_embedded_copy_wins_over_the_path(tmp_path):
    embedded = _make_embedded(tmp_path)

    found = find_soffice(frozen=False, app_dir=tmp_path, which=lambda name: r"C:\outro\soffice.exe")

    assert found == embedded


def test_without_the_embedded_copy_it_falls_back_to_the_path(tmp_path):
    consultados = []

    def which(name):
        consultados.append(name)
        return str(tmp_path / "no_path" / "soffice.exe")

    found = find_soffice(frozen=False, app_dir=tmp_path, which=which)

    assert found == tmp_path / "no_path" / "soffice.exe"
    assert consultados[0] == "soffice.exe"


def test_from_source_there_is_no_embedded_lookup_unless_told(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)
    _make_embedded(tmp_path)

    assert find_soffice(frozen=False, which=lambda name: None, environ={}) is None


def test_the_path_miss_falls_back_to_the_standard_install_folders(tmp_path):
    instalado = tmp_path / "Program Files" / "LibreOffice" / "program" / "soffice.exe"
    instalado.parent.mkdir(parents=True)
    instalado.write_bytes(b"")

    found = find_soffice(
        frozen=False, which=lambda name: None, environ={"ProgramFiles": str(tmp_path / "Program Files")}
    )

    assert found == instalado


def test_nothing_anywhere_is_none(tmp_path):
    assert find_soffice(frozen=False, which=lambda name: None, environ={"ProgramFiles": str(tmp_path)}) is None


def test_the_packaged_program_finds_only_the_copy_next_to_the_executable(tmp_path, monkeypatch):

    aqui = tmp_path / "programa"
    aqui.mkdir()
    embedded = _make_embedded(aqui)
    outro = tmp_path / "outro"
    outro.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(aqui / "Provarq.exe"))
    monkeypatch.chdir(outro)

    assert find_soffice(which=_no_path) == embedded


def test_the_packaged_program_never_falls_back_to_the_path(tmp_path, monkeypatch):

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Provarq.exe"))
    instalado = tmp_path / "Program Files" / "LibreOffice" / "program" / "soffice.exe"
    instalado.parent.mkdir(parents=True)
    instalado.write_bytes(b"")

    assert (
        find_soffice(which=_no_path, environ={"ProgramFiles": str(tmp_path / "Program Files")})
        is None
    )


def test_a_working_directory_copy_does_not_count_when_packaged(tmp_path, monkeypatch):
    aqui = tmp_path / "programa"
    aqui.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    _make_embedded(cwd)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(aqui / "Provarq.exe"))
    monkeypatch.chdir(cwd)

    assert find_soffice(which=_no_path) is None


def test_the_default_is_not_frozen_when_running_from_source():
    assert pdf_writer.is_frozen() is False




def test_unavailable_is_an_import_error_like_a_missing_python_docx():
    assert issubclass(PdfExportUnavailable, ImportError)


def test_a_conversion_failure_is_an_os_error_like_any_failure_to_write():
    assert issubclass(PdfExportError, OSError)


def test_the_packaged_message_says_which_version_has_pdf():
    text = unavailable_message(frozen=True)

    assert "versão em pasta (onedir)" in text and "arquivo único (onefile)" in text
    assert "não inclui" in text


def test_the_source_message_says_what_to_install():
    text = unavailable_message(frozen=False)

    assert "LibreOffice" in text and "PATH" in text


def test_require_soffice_prefers_what_it_is_given(tmp_path):
    assert require_soffice(tmp_path / "x.exe") == tmp_path / "x.exe"


def test_require_soffice_raises_the_context_message(monkeypatch):
    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: None)

    with pytest.raises(PdfExportUnavailable) as raised:
        require_soffice()

    assert str(raised.value) == unavailable_message()


def test_the_interfaces_translate_both_errors_with_the_existing_messages(tmp_path):

    assert write_failure_message(PdfExportUnavailable("sem conversor"), "x.pdf") == "sem conversor"
    assert (
        write_failure_message(PdfExportError("a conversão falhou"), "x.pdf")
        == "não foi possível gravar x.pdf: a conversão falhou"
    )




@pytest.fixture
def docx_pronto(tmp_path) -> Path:
    path = tmp_path / "entrada.docx"
    write_docx(run_docx(MIXED), path)
    return path


def test_the_pdf_arrives_at_the_destination(tmp_path, fake_soffice, docx_pronto):
    destino = tmp_path / "saida.pdf"

    convert_docx_to_pdf(docx_pronto, destino, soffice=fake_soffice.path)

    assert destino.read_bytes().startswith(b"%PDF-")


def test_the_command_is_the_headless_conversion_with_an_isolated_profile(
    tmp_path, fake_soffice, docx_pronto
):
    convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    (chamada,) = fake_soffice.calls()
    argv = chamada["argv"]
    assert "--headless" in argv and "--norestore" in argv
    assert argv[argv.index("--convert-to") + 1] == "pdf"
    assert Path(chamada["entrada"]).suffix == ".docx" and chamada["entrada_existe"]
    assert chamada["perfil_uri"].startswith("file:///")
    assert "exercise_formatter_pdf_" in chamada["perfil_uri"]
    assert "exercise_formatter_pdf_" in chamada["saida"]


def test_each_call_gets_a_new_profile(tmp_path, fake_soffice, docx_pronto):
    for n in range(2):
        convert_docx_to_pdf(docx_pronto, tmp_path / f"saida{n}.pdf", soffice=fake_soffice.path)

    primeiro, segundo = fake_soffice.calls()
    assert primeiro["perfil_uri"] != segundo["perfil_uri"]


def test_the_call_has_no_console_and_no_stdin(tmp_path, fake_soffice, docx_pronto, monkeypatch):

    capturado = {}
    original = subprocess.Popen

    class Espia(original):
        def __init__(self, *args, **kwargs):
            capturado.update(kwargs)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(pdf_writer.subprocess, "Popen", Espia)

    convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    assert capturado["stdin"] == subprocess.DEVNULL
    if os.name == "nt":
        assert capturado["creationflags"] & 0x08000000
    else:
        assert capturado["start_new_session"] is True


def test_the_temporary_folders_are_removed(tmp_path, fake_soffice, docx_pronto, monkeypatch):
    lixo = tmp_path / "temporarios"
    lixo.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(lixo))

    convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    assert list(lixo.iterdir()) == []


def test_no_partial_file_is_left_next_to_the_destination(tmp_path, fake_soffice, docx_pronto):
    convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    assert not list(tmp_path.glob("*.parcial"))


def test_an_existing_destination_is_replaced(tmp_path, fake_soffice, docx_pronto):
    destino = tmp_path / "saida.pdf"
    destino.write_bytes(b"antigo")

    convert_docx_to_pdf(docx_pronto, destino, soffice=fake_soffice.path)

    assert destino.read_bytes().startswith(b"%PDF-")


@pytest.mark.parametrize(
    "modo,trecho",
    [
        ("fail", "código de saída 3"),
        ("nopdf", "código de saída 0"),
        ("empty", "código de saída 0"),
        ("badpdf", "não produziu um PDF válido"),
    ],
)
def test_a_failed_conversion_is_an_error_and_leaves_no_file(
    tmp_path, fake_soffice, docx_pronto, modo, trecho
):
    fake_soffice.set_mode(modo)
    destino = tmp_path / "saida.pdf"
    destino.write_bytes(b"antigo")

    with pytest.raises(PdfExportError, match=trecho):
        convert_docx_to_pdf(docx_pronto, destino, soffice=fake_soffice.path)

    assert destino.read_bytes() == b"antigo"
    assert not list(tmp_path.glob("*.parcial"))


def test_a_converter_that_fails_but_leaves_a_pdf_is_still_a_failure(tmp_path, fake_soffice, docx_pronto):

    fake_soffice.set_mode("failpdf")
    destino = tmp_path / "saida.pdf"

    with pytest.raises(PdfExportError, match="código de saída 1"):
        convert_docx_to_pdf(docx_pronto, destino, soffice=fake_soffice.path)

    assert not destino.exists()


def test_a_failure_replacing_the_destination_leaves_no_partial_file(
    tmp_path, fake_soffice, docx_pronto, monkeypatch
):

    def bloqueado(origem, destino):
        raise PermissionError("destino bloqueado")

    monkeypatch.setattr(pdf_writer.os, "replace", bloqueado)

    with pytest.raises(PermissionError):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    assert list(tmp_path.glob("*.parcial")) == []
    assert not (tmp_path / "saida.pdf").exists()


def test_the_converters_own_message_is_in_the_error(tmp_path, fake_soffice, docx_pronto):
    fake_soffice.set_mode("fail")

    with pytest.raises(PdfExportError, match="falha simulada do conversor"):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)


def test_a_missing_converter_program_is_an_os_error(tmp_path, docx_pronto):
    with pytest.raises(OSError):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=tmp_path / "nao_existe.exe")


def test_no_converter_at_all_is_unavailable(tmp_path, docx_pronto, monkeypatch):
    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: None)

    with pytest.raises(PdfExportUnavailable):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf")




def test_a_converter_that_hangs_times_out_and_is_killed_with_its_children(
    tmp_path, fake_soffice, docx_pronto
):

    fake_soffice.set_mode("hang")

    with pytest.raises(PdfExportError, match="passou de 2 s"):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path, timeout=2)

    vivos = wait_until_gone(fake_soffice.pids())
    assert vivos == [], f"processos que sobraram: {vivos}"
    assert not (tmp_path / "saida.pdf").exists()


def test_a_timeout_leaves_no_temporary_folder(tmp_path, fake_soffice, docx_pronto, monkeypatch):
    lixo = tmp_path / "temporarios"
    lixo.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(lixo))
    fake_soffice.set_mode("hang")

    with pytest.raises(PdfExportError):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path, timeout=2)

    wait_until_gone(fake_soffice.pids())
    assert list(lixo.iterdir()) == []


def test_an_interruption_also_kills_the_converter(tmp_path, fake_soffice, docx_pronto, monkeypatch):

    fake_soffice.set_mode("hang")
    original = subprocess.Popen
    espera = []

    class Interrompido(original):
        def communicate(self, *args, **kwargs):
            if espera:
                return super().communicate(*args, **kwargs)
            import time

            for _ in range(50):
                if (fake_soffice.folder / "pids.txt").exists():
                    break
                time.sleep(0.1)
            espera.append(True)
            raise KeyboardInterrupt

    monkeypatch.setattr(pdf_writer.subprocess, "Popen", Interrompido)

    with pytest.raises(KeyboardInterrupt):
        convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    assert espera
    assert wait_until_gone(fake_soffice.pids()) == []


def test_a_normal_conversion_leaves_no_process(tmp_path, fake_soffice, docx_pronto):
    convert_docx_to_pdf(docx_pronto, tmp_path / "saida.pdf", soffice=fake_soffice.path)

    (chamada,) = fake_soffice.calls()
    assert wait_until_gone([chamada["pid"]]) == []




def test_write_pdf_converts_exactly_what_write_docx_writes(tmp_path, fake_soffice):
    documento = run_docx(MIXED)
    esperado = tmp_path / "esperado.docx"
    write_docx(documento, esperado, ExamLayout(columns=2))

    write_pdf(documento, tmp_path / "saida.pdf", ExamLayout(columns=2), soffice=fake_soffice.path)

    assert (tmp_path / "saida.pdf").exists()
    assert _body(fake_soffice.received_docx()) == _body(esperado)


def test_write_pdf_passes_the_formatting_choices(tmp_path, fake_soffice):
    documento = run_docx(MIXED)
    strip = {(0, None): {"is_bold"}}
    esperado = tmp_path / "esperado.docx"
    write_docx(documento, esperado, strip_formatting=strip)

    write_pdf(documento, tmp_path / "saida.pdf", strip_formatting=strip, soffice=fake_soffice.path)

    assert _body(fake_soffice.received_docx()) == _body(esperado)


def test_write_exam_pdf_converts_exactly_what_write_exam_writes(tmp_path, fake_soffice):
    a, b = run_docx(MIXED), run_docx(MATH)
    itens = [ExamItem(b, b.exercises[0]), ExamItem(a, a.exercises[2]), ExamItem(a, a.exercises[0])]
    esperado = tmp_path / "esperado.docx"
    write_exam(itens, esperado, ExamLayout(columns=2), preambles=[a])

    write_exam_pdf(
        itens, tmp_path / "prova.pdf", ExamLayout(columns=2), preambles=[a], soffice=fake_soffice.path
    )

    assert _body(fake_soffice.received_docx()) == _body(esperado)


def test_the_converter_is_found_before_the_word_is_written(tmp_path, monkeypatch):

    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: None)
    chamadas = []
    monkeypatch.setattr(pdf_writer, "write_docx", lambda *a, **k: chamadas.append(a))

    with pytest.raises(PdfExportUnavailable):
        write_pdf(run_docx(MIXED), tmp_path / "saida.pdf")

    assert chamadas == []


def test_an_impossible_request_fails_before_any_conversion(tmp_path, fake_soffice):
    with pytest.raises(ValueError):
        write_pdf(
            run_docx(MIXED), tmp_path / "saida.pdf", strip_formatting={(99, None): {"is_bold"}},
            soffice=fake_soffice.path,
        )

    assert fake_soffice.calls() == []
    assert not (tmp_path / "saida.pdf").exists()


def test_the_layer_only_imports_the_domain_and_its_sibling_writer():

    import ast

    source = (ROOT / "src" / "exercise_formatter" / "output" / "pdf_writer.py").read_text(
        encoding="utf-8"
    )
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)

    assert {m for m in modules if m.startswith("exercise_formatter")} == {
        "exercise_formatter.domain.models",
        "exercise_formatter.output.docx_writer",
    }
