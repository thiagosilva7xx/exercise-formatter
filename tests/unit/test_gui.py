"""O modo ``--self-test`` do executável (``run_self_test``) e os helpers que ele usa.

A janela em si é testada em ``test_gui_window.py`` (com o controlador e os diálogos de mentira) e o
``--gui-selftest`` em ``test_gui_selftest.py``; a lógica pura, em ``test_gui_model.py`` e
``test_gui_controller.py``. Sem display disponível, os testes que abrem o Tk são pulados.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

import exercise_formatter.extraction.docx as docx_extractor_module  # noqa: E402
import exercise_formatter.gui as gui  # noqa: E402
from exercise_formatter.gui import run_self_test  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "txt"
DOCX_FIXTURES = ROOT / "tests" / "fixtures" / "docx"
COMPLETE = FIXTURES / "prova_completa_dot.txt"




def test_self_test_on_a_docx_reports_the_summary(capsys):
    pytest.importorskip("docx")

    code = run_self_test(str(DOCX_FIXTURES / "test_math.docx"))
    output = capsys.readouterr().out

    assert code == 0
    assert output.startswith(
        "self-test OK: docx, 2 exercicio(s), 5 equacao(oes), "
        "0 imagem(ns) em 0 arquivo(s), 0 decodificada(s), Tcl/Tk "
    )
    assert output.strip().endswith("0 erros")


def test_self_test_reports_the_export_round_trip_for_both_layouts(capsys):

    pytest.importorskip("docx")

    code = run_self_test(str(DOCX_FIXTURES / "test_images.docx"))
    output = capsys.readouterr().out

    assert code == 0
    assert "3 exercicio(s), 1 equacao(oes), 5 imagem(ns) em 2 arquivo(s)" in output
    assert (
        "ida e volta (exercicio/equacao/imagem) 1 coluna(s): 3/1/5, 2 coluna(s): 3/1/5"
        in output
    )


def test_the_self_test_export_leaves_no_file_behind(capsys, tmp_path, monkeypatch):

    pytest.importorskip("docx")
    monkeypatch.setattr(gui.tempfile, "tempdir", str(tmp_path))

    assert run_self_test(str(DOCX_FIXTURES / "test_images.docx")) == 0

    assert list(tmp_path.glob("**/*.docx")) == []
    assert list(tmp_path.iterdir()) == []


def test_the_self_test_fails_when_the_round_trip_loses_content(capsys, monkeypatch):

    pytest.importorskip("docx")
    from dataclasses import replace

    real_write = gui.write_docx

    def write_without_the_last_exercise(document, path, layout=None):
        real_write(replace(document, exercises=document.exercises[:-1]), path, layout)

    monkeypatch.setattr(gui, "write_docx", write_without_the_last_exercise)

    code = run_self_test(str(DOCX_FIXTURES / "test_images.docx"))
    output = capsys.readouterr().out

    assert code == 1
    assert "self-test FALHOU" in output
    assert "nao bate com o original" in output
    assert "esperado 3/1/5" in output


def test_the_self_test_fails_when_the_writer_cannot_be_used(capsys, monkeypatch):

    pytest.importorskip("docx")

    import exercise_formatter.output.docx_writer as writer

    monkeypatch.setattr(writer, "docx", None)

    code = run_self_test(str(DOCX_FIXTURES / "test_images.docx"))
    output = capsys.readouterr().out

    assert code == 1
    assert "self-test FALHOU" in output
    assert "python-docx" in output


def test_the_self_test_exercises_both_column_counts():
    assert gui.SELF_TEST_COLUMNS == (1, 2)


def test_the_self_test_can_keep_the_generated_files(tmp_path):

    pytest.importorskip("docx")

    assert run_self_test(str(DOCX_FIXTURES / "test_images.docx"), str(tmp_path)) == 0

    gerados = sorted(p.name for p in tmp_path.glob("*.docx"))
    assert gerados == ["self_test_1col.docx", "self_test_2col.docx"]
    assert all((tmp_path / name).stat().st_size > 0 for name in gerados)


def test_each_generated_file_really_has_the_layout_it_says(tmp_path):

    pytest.importorskip("docx")
    import docx
    from docx.oxml.ns import qn

    assert run_self_test(str(DOCX_FIXTURES / "test_images.docx"), str(tmp_path)) == 0

    def colunas(nome):
        section = docx.Document(str(tmp_path / nome)).sections[0]._sectPr
        return section.find(qn("w:cols")).get(qn("w:num"))

    assert colunas("self_test_1col.docx") == "1"
    assert colunas("self_test_2col.docx") == "2"


def test_main_passes_the_output_folder_to_the_self_test(tmp_path, capsys):
    pytest.importorskip("docx")

    code = gui.main(["--self-test", str(COMPLETE), "--self-test-dir", str(tmp_path)])

    assert code == 0
    assert "self-test OK" in capsys.readouterr().out
    assert len(list(tmp_path.glob("*.docx"))) == 2


def test_self_test_summary_is_plain_ascii(capsys):

    pytest.importorskip("docx")

    run_self_test(str(COMPLETE))

    capsys.readouterr().out.encode("ascii")


def test_self_test_fails_with_a_traceback_and_exit_code_1(capsys, tmp_path):
    code = run_self_test(str(tmp_path / "nao_existe.txt"))
    output = capsys.readouterr().out

    assert code == 1
    assert output.startswith("self-test FALHOU")
    assert "Traceback" in output


def test_self_test_proves_the_optional_dependency_is_missing(capsys, monkeypatch):

    monkeypatch.setattr(docx_extractor_module, "docx", None)

    code = run_self_test(str(DOCX_FIXTURES / "test_exam.docx"))
    output = capsys.readouterr().out

    assert code == 1
    assert "self-test FALHOU" in output
    assert "python-docx" in output


def test_main_dispatches_the_hidden_self_test_flag(capsys):
    pytest.importorskip("docx")

    code = gui.main(["--self-test", str(COMPLETE)])

    assert code == 0
    assert "self-test OK: txt, 3 exercicio(s)" in capsys.readouterr().out


def test_self_test_as_a_real_process():
    pytest.importorskip("docx")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}

    result = subprocess.run(
        [sys.executable, "-m", "exercise_formatter.gui", "--self-test", str(DOCX_FIXTURES / "test_math.docx")],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=ROOT,
        env=env,
    )

    assert result.returncode == 0, result.stderr
    assert "self-test OK: docx, 2 exercicio(s), 5 equacao(oes), 0 imagem(ns) em 0 arquivo(s)" in result.stdout



PDF_FIXTURES = ROOT / "tests" / "fixtures" / "pdf"


def test_the_self_test_exports_the_default_selection_without_the_solutions(capsys):

    pytest.importorskip("docx")
    pytest.importorskip("pymupdf")

    code = run_self_test(str(PDF_FIXTURES / "test_solutions.pdf"))
    output = capsys.readouterr().out

    assert code == 0
    assert output.startswith("self-test OK: pdf, 6 exercicio(s), ")
    assert "ida e volta (exercicio/equacao/imagem) 1 coluna(s): 3/0/0, 2 coluna(s): 3/0/0" in output


def test_the_self_test_accepts_what_the_reread_word_cannot_know_about_a_pdf(capsys):

    pytest.importorskip("docx")
    pytest.importorskip("pymupdf")

    assert run_self_test(str(PDF_FIXTURES / "test_false_markers.pdf")) == 0
    assert "1 coluna(s): 5/0/0, 2 coluna(s): 5/0/0" in capsys.readouterr().out
    assert run_self_test(str(PDF_FIXTURES / "test_inline_fallback.pdf")) == 0
    assert "1 coluna(s): 4/0/3, 2 coluna(s): 4/0/3" in capsys.readouterr().out


def test_the_self_test_still_fails_when_a_pdf_export_loses_an_exercise(capsys, monkeypatch):
    pytest.importorskip("docx")
    pytest.importorskip("pymupdf")
    from dataclasses import replace

    real_write = gui.write_docx

    def write_without_the_last_exercise(document, path, layout=None):
        real_write(replace(document, exercises=document.exercises[:-1]), path, layout)

    monkeypatch.setattr(gui, "write_docx", write_without_the_last_exercise)

    code = run_self_test(str(PDF_FIXTURES / "test_scripts.pdf"))
    output = capsys.readouterr().out

    assert code == 1 and "nao bate com o original" in output and "esperado 2/0/0" in output


def test_a_docx_round_trip_that_gains_an_exercise_still_fails(capsys, monkeypatch):

    pytest.importorskip("docx")
    monkeypatch.setattr(gui, "_export_round_trip", lambda document, columns, folder: (4, 1, 5))

    code = run_self_test(str(DOCX_FIXTURES / "test_images.docx"))
    assert code == 1
    assert "esperado 3/1/5 (exercicio/equacao/imagem), obtido 4/1/5" in capsys.readouterr().out


def test_the_round_trip_rule_for_pdf_and_for_the_rest():
    for source_format, expected, got, ok in (
        ("pdf", (3, 0, 0), (5, 0, 2), True),
        ("pdf", (3, 0, 0), (3, 0, 0), True),
        ("pdf", (3, 0, 0), (2, 0, 0), False),
        ("pdf", (3, 1, 4), (3, 1, 3), False),
        ("pdf", (3, 1, 4), (3, 2, 4), False),
        ("pdf", (3, 1, 4), (3, 0, 4), False),
        ("docx", (3, 1, 5), (3, 1, 5), True),
        ("docx", (3, 1, 5), (4, 1, 5), False),
        ("txt", (3, 0, 0), (3, 0, 1), False),
    ):
        assert gui._round_trip_matches(source_format, expected, got) is ok, (source_format, expected, got)


def test_the_default_export_drops_only_the_solutions():
    class Item:
        def __init__(self, kind):
            self.kind = type("Kind", (), {"value": kind})()

    from dataclasses import dataclass

    @dataclass
    class Doc:
        exercises: list

    statement, undefined, solution = Item("statement"), Item("undefined"), Item("solution")
    assert gui._default_export(Doc([statement, undefined, solution])).exercises == [statement, undefined]
    plain = Doc([statement])
    assert gui._default_export(plain) is plain
