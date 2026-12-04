"""A conversão para PDF passa ao LibreOffice **caminhos absolutos**: um ``-arquivo.docx`` relativo nunca vira uma opção
do ``soffice``, e um caminho com espaço e acento chega inteiro. Com um ``soffice`` de mentira (``fake_soffice``)."""

import os
import shutil
import threading
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from exercise_formatter.output.pdf_writer import convert_docx_to_pdf, find_soffice  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "docx" / "test_exam.docx"


def test_a_relative_name_that_starts_with_a_dash_never_becomes_an_option(tmp_path, fake_soffice, monkeypatch):
    work = tmp_path / "trabalho"
    work.mkdir()
    shutil.copyfile(FIXTURE, work / "-arquivo.docx")
    monkeypatch.chdir(work)

    convert_docx_to_pdf(Path("-arquivo.docx"), Path("saida.pdf"), soffice=fake_soffice.path)

    (call,) = fake_soffice.calls()
    assert os.path.isabs(call["entrada"]) and not call["argv"][-1].startswith("-")
    assert Path(call["entrada"]).name == "-arquivo.docx" and call["entrada_existe"]
    assert (work / "saida.pdf").read_bytes().startswith(b"%PDF-")


def test_a_path_with_a_space_and_an_accent_reaches_the_converter_whole(tmp_path, fake_soffice):
    folder = tmp_path / "Provas do João çé 2026"
    folder.mkdir()
    source = folder / "prova de matemática.docx"
    shutil.copyfile(FIXTURE, source)

    convert_docx_to_pdf(source, folder / "saída final.pdf", soffice=fake_soffice.path)

    (call,) = fake_soffice.calls()
    assert call["entrada"] == str(source.resolve()) and call["entrada_existe"]
    assert (folder / "saída final.pdf").is_file()


def test_each_conversion_has_its_own_isolated_profile_inside_its_own_temporary_folder(tmp_path, fake_soffice):
    for name in ("um", "dois"):
        shutil.copyfile(FIXTURE, tmp_path / f"{name}.docx")
        convert_docx_to_pdf(tmp_path / f"{name}.docx", tmp_path / f"{name}.pdf", soffice=fake_soffice.path)
    first, second = fake_soffice.calls()
    assert first["perfil_uri"] and first["perfil_uri"] != second["perfil_uri"]
    assert first["saida"] != second["saida"] and not Path(first["saida"]).exists()


def _real_soffice() -> Path | None:
    for folder in ("Provarq", "ExerciseFormatter"):
        bundled = ROOT / "dist" / "onedir" / folder / "libreoffice" / "program" / "soffice.exe"
        if bundled.is_file():
            return bundled
    return find_soffice()


@pytest.mark.skipif(_real_soffice() is None, reason="sem LibreOffice neste ambiente")
def test_two_simultaneous_real_conversions_do_not_interfere(tmp_path):
    soffice = _real_soffice()
    results: dict[str, object] = {}

    def convert(name: str) -> None:
        source = tmp_path / f"{name} çé.docx"
        shutil.copyfile(FIXTURE, source)
        try:
            convert_docx_to_pdf(source, tmp_path / f"{name}.pdf", soffice=soffice, timeout=180)
            results[name] = (tmp_path / f"{name}.pdf").read_bytes()[:5]
        except Exception as error:  # noqa: BLE001
            results[name] = error

    threads = [threading.Thread(target=convert, args=(name,)) for name in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == {"a": b"%PDF-", "b": b"%PDF-"}
