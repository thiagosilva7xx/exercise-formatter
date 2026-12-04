"""A exportação em PDF: a decisão pura de habilitar, os nomes sugeridos e o ``--self-test-pdf``.

Ele fica **desabilitado, e não escondido**, quando não há conversor utilizável
(a versão em arquivo único, ou o código-fonte sem LibreOffice), e passar o
mouse por cima diz por quê. A decisão de habilitar é pura (``gui_model``); a
conversão é a de ``output.pdf_writer``, aqui com um ``soffice`` de mentira.
"""

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import exercise_formatter.gui as gui  # noqa: E402
import exercise_formatter.output.pdf_writer as pdf_writer  # noqa: E402
from exercise_formatter.gui_model import (  # noqa: E402
    default_combined_pdf_name,
    default_pdf_name,
)

ROOT = Path(__file__).parent.parent.parent
DOCX_FIXTURES = ROOT / "tests" / "fixtures" / "docx"
MIXED = DOCX_FIXTURES / "test_mixed_styles.docx"
MATH = DOCX_FIXTURES / "test_math.docx"




def test_the_suggested_pdf_name_is_the_word_name_with_another_extension():
    assert default_pdf_name(r"C:\provas\lista.docx") == "lista_formatado.pdf"


def test_a_montada_gets_a_montada_name():
    assert default_combined_pdf_name(["a.docx"]) == "a_formatado.pdf"
    assert default_combined_pdf_name(["a.docx", "b.docx"]) == "prova_montada.pdf"


def _with_converter(monkeypatch, path):

    found = None if path is None else Path(path)
    monkeypatch.setattr(gui, "find_soffice", lambda **kwargs: found)
    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: found)




def test_the_self_test_pdf_reports_ok_and_keeps_the_files(monkeypatch, tmp_path, capsys, fake_soffice):
    _with_converter(monkeypatch, fake_soffice.path)

    codigo = gui.run_self_test_pdf(str(MIXED), str(tmp_path / "saida"))

    saida = capsys.readouterr().out
    assert codigo == 0
    assert saida.startswith("self-test-pdf OK: conversor ")
    assert "1 coluna(s): " in saida and "2 coluna(s): " in saida
    assert saida.isascii()
    assert sorted(p.name for p in (tmp_path / "saida").iterdir()) == [
        "self_test_1col.pdf", "self_test_2col.pdf",
    ]


def test_the_self_test_pdf_exports_the_default_selection_without_the_solutions(monkeypatch, tmp_path, fake_soffice):

    pytest.importorskip("pymupdf")
    _with_converter(monkeypatch, fake_soffice.path)
    received = []

    def fake_write_pdf(document, target, layout=None):
        received.append(len(document.exercises))
        Path(target).write_bytes(b"%PDF-1.4 fake")

    monkeypatch.setattr(gui, "write_pdf", fake_write_pdf)

    assert gui.run_self_test_pdf(str(ROOT / "tests" / "fixtures" / "pdf" / "test_solutions.pdf")) == 0
    assert received == [3, 3]


def test_the_self_test_pdf_leaves_nothing_without_a_folder(monkeypatch, tmp_path, fake_soffice):
    import tempfile

    lixo = tmp_path / "temporarios"
    lixo.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(lixo))
    _with_converter(monkeypatch, fake_soffice.path)

    assert gui.run_self_test_pdf(str(MIXED)) == 0

    assert list(lixo.iterdir()) == []


def test_without_a_converter_the_self_test_pdf_says_so_and_exits_2(monkeypatch, capsys):

    _with_converter(monkeypatch, None)

    codigo = gui.run_self_test_pdf(str(MIXED))

    saida = capsys.readouterr().out
    assert codigo == 2
    assert saida.startswith("self-test-pdf INDISPONIVEL: ")
    assert saida.isascii()


def test_a_failing_conversion_makes_the_self_test_pdf_fail(monkeypatch, capsys, fake_soffice):
    _with_converter(monkeypatch, fake_soffice.path)
    fake_soffice.set_mode("fail")

    codigo = gui.run_self_test_pdf(str(MIXED))

    assert codigo == 1
    assert "self-test-pdf FALHOU" in capsys.readouterr().out


def test_the_flag_adds_the_pdf_after_the_usual_self_test(monkeypatch, capsys, fake_soffice):
    _with_converter(monkeypatch, fake_soffice.path)

    codigo = gui.main(["--self-test", str(MIXED), "--self-test-pdf"])

    linhas = capsys.readouterr().out.strip().splitlines()
    assert codigo == 0
    assert linhas[0].startswith("self-test OK: docx")
    assert linhas[1].startswith("self-test-pdf OK: ")


def test_without_the_flag_the_self_test_output_is_what_it_always_was(monkeypatch, capsys, fake_soffice):

    _with_converter(monkeypatch, fake_soffice.path)

    codigo = gui.main(["--self-test", str(MIXED)])

    linhas = capsys.readouterr().out.strip().splitlines()
    assert codigo == 0
    assert len(linhas) == 1 and linhas[0].startswith("self-test OK: docx")
    assert fake_soffice.calls() == []
