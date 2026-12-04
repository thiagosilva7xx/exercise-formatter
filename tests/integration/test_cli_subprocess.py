"""A CLI executada como usuário a executaria: ``python -m exercise_formatter``.

Os testes em-processo (``tests/unit/test_cli.py``) cobrem a lógica.
Estes cobrem o que só um processo real mostra: o ponto de entrada
``__main__``, o código de saída do processo e o encoding dos bytes
enviados por pipe para stdout/stderr.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent.parent
SRC = ROOT / "src"
FIXTURES = ROOT / "tests" / "fixtures" / "txt"
VALID = FIXTURES / "prova_completa_dot.txt"


def _run_cli(*args) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONIOENCODING", "PYTHONUTF8"}}
    env["PYTHONPATH"] = str(SRC)
    return subprocess.run(
        [sys.executable, "-m", "exercise_formatter", *[str(a) for a in args]],
        capture_output=True,
        env=env,
        timeout=60,
    )


def test_module_invocation_prints_utf8_json_to_stdout():
    result = _run_cli(VALID)

    assert result.returncode == 0
    payload = json.loads(result.stdout.decode("utf-8"))
    assert payload["exercise_count"] == 3
    assert "COLÉGIO ESTADUAL".encode("utf-8") in result.stdout
    assert result.stderr == b""


def test_output_option_writes_the_json_file(tmp_path):
    destination = tmp_path / "resultado.json"

    result = _run_cli(VALID, "--output", destination)

    assert result.returncode == 0
    assert result.stdout == b""
    assert "3 exercício(s) gravado(s)".encode("utf-8") in result.stderr

    raw = destination.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    payload = json.loads(raw.decode("utf-8"))
    assert payload["exercises"][0]["identifier"] == "1"
    assert "Amazônia".encode("utf-8") in raw


def test_stdout_and_output_file_carry_the_same_json(tmp_path):
    destination = tmp_path / "resultado.json"

    to_stdout = _run_cli(VALID)
    to_file = _run_cli(VALID, "-o", destination)

    assert to_stdout.returncode == to_file.returncode == 0
    assert destination.read_bytes() == to_stdout.stdout


def test_missing_file_exits_with_code_1_and_a_clear_message(tmp_path):
    result = _run_cli(tmp_path / "nao_existe.txt")

    assert result.returncode == 1
    assert result.stdout == b""
    assert "erro: arquivo não encontrado:".encode("utf-8") in result.stderr
    assert b"Traceback" not in result.stderr


def test_non_utf8_file_exits_with_code_1_and_no_traceback(tmp_path):
    latin1 = tmp_path / "latin1.txt"
    latin1.write_bytes("1. Qual é a capital?\na) Rio\nb) Brasília\n".encode("latin-1"))

    result = _run_cli(latin1)

    assert result.returncode == 1
    assert b"UTF-8" in result.stderr
    assert b"Traceback" not in result.stderr


def test_no_arguments_exits_with_code_2_and_usage():
    result = _run_cli()

    assert result.returncode == 2
    assert b"usage:" in result.stderr
    assert result.stdout == b""


def test_unknown_option_exits_with_code_2():
    result = _run_cli(VALID, "--formato", "latex")

    assert result.returncode == 2
    assert b"--formato" in result.stderr


def test_help_exits_with_code_0_and_lists_the_options():
    result = _run_cli("--help")

    assert result.returncode == 0
    assert b"--output" in result.stdout



DOCX_FIXTURES = ROOT / "tests" / "fixtures" / "docx"
EXAM_DOCX = DOCX_FIXTURES / "test_exam.docx"


def _run_cli_without_python_docx(*args) -> subprocess.CompletedProcess:

    code = (
        "import runpy, sys\n"
        "sys.modules['docx'] = None\n"
        f"sys.argv = ['exercise_formatter'] + {[str(a) for a in args]!r}\n"
        "runpy.run_module('exercise_formatter', run_name='__main__')\n"
    )
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONIOENCODING", "PYTHONUTF8"}}
    env["PYTHONPATH"] = str(SRC)
    return subprocess.run(
        [sys.executable, "-c", code], capture_output=True, env=env, timeout=60
    )


def test_docx_module_invocation_prints_utf8_json_with_formatting():
    pytest.importorskip("docx")

    result = _run_cli(EXAM_DOCX)

    assert result.returncode == 0
    payload = json.loads(result.stdout.decode("utf-8"))
    assert payload["source_format"] == "docx"
    assert payload["exercise_count"] == 2
    assert payload["exercises"][0]["statement"]["blocks"][0]["is_bold"] is True
    assert "Revolução Francesa".encode("utf-8") in result.stdout
    assert result.stderr == b""


def test_docx_stdout_and_output_file_carry_the_same_json(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "resultado.json"

    to_stdout = _run_cli(EXAM_DOCX)
    to_file = _run_cli(EXAM_DOCX, "-o", destination)

    assert to_stdout.returncode == to_file.returncode == 0
    assert destination.read_bytes() == to_stdout.stdout
    assert "2 exercício(s) gravado(s)".encode("utf-8") in to_file.stderr


def test_docx_json_matches_the_txt_json_schema():

    pytest.importorskip("docx")

    from_docx = json.loads(_run_cli(EXAM_DOCX).stdout.decode("utf-8"))
    from_txt = json.loads(_run_cli(VALID).stdout.decode("utf-8"))

    assert set(from_docx) == set(from_txt)
    assert set(from_docx["exercises"][0]) == set(from_txt["exercises"][0])
    assert set(from_docx["exercises"][0]["statement"]) == set(from_txt["exercises"][0]["statement"])


def test_missing_python_docx_exits_with_code_1_and_recommends_the_extra(tmp_path):
    source = tmp_path / "prova.docx"
    source.write_bytes(b"")

    result = _run_cli_without_python_docx(source)

    assert result.returncode == 1
    assert result.stdout == b""
    assert b"erro: " in result.stderr
    assert 'pip install "exercise-formatter[docx]"'.encode("utf-8") in result.stderr
    assert b"Traceback" not in result.stderr


def test_missing_python_docx_still_processes_txt():
    result = _run_cli_without_python_docx(VALID)

    assert result.returncode == 0
    assert json.loads(result.stdout.decode("utf-8"))["source_format"] == "txt"


def test_missing_python_docx_creates_no_output_file(tmp_path):
    source = tmp_path / "prova.docx"
    source.write_bytes(b"")
    destination = tmp_path / "resultado.json"

    result = _run_cli_without_python_docx(source, "-o", destination)

    assert result.returncode == 1
    assert not destination.exists()


def test_unsupported_format_exits_with_code_1(tmp_path):
    source = tmp_path / "prova.odt"
    source.write_bytes(b"PK\x03\x04")

    result = _run_cli(source)

    assert result.returncode == 1
    assert result.stdout == b""
    assert b"erro: formato n\xc3\xa3o suportado: .odt" in result.stderr
    assert b".docx" in result.stderr and b".pdf" in result.stderr and b".txt" in result.stderr
    assert b"Traceback" not in result.stderr


def test_unsupported_format_creates_no_output_file(tmp_path):
    source = tmp_path / "prova.odt"
    source.write_bytes(b"PK\x03\x04")
    destination = tmp_path / "resultado.json"

    result = _run_cli(source, "-o", destination)

    assert result.returncode == 1
    assert not destination.exists()


def test_invalid_docx_exits_with_code_1_and_no_traceback(tmp_path):
    pytest.importorskip("docx")
    source = tmp_path / "quebrado.docx"
    source.write_text("isto não é um docx", encoding="utf-8")

    result = _run_cli(source)

    assert result.returncode == 1
    assert result.stdout == b""
    assert b"como DOCX" in result.stderr
    assert b"Traceback" not in result.stderr


def test_missing_docx_file_exits_with_code_1(tmp_path):
    result = _run_cli(tmp_path / "nao_existe.docx")

    assert result.returncode == 1
    assert "erro: arquivo não encontrado:".encode("utf-8") in result.stderr



HINT_LINE = (
    "Dica: Se você utilizou a numeração automática do Word, a ferramenta não "
    "consegue identificá-la. Experimente digitar os números manualmente "
    '(ex: "1)").'
)


def test_docx_with_zero_exercises_prints_the_hint_as_utf8_on_stderr():
    pytest.importorskip("docx")

    result = _run_cli(DOCX_FIXTURES / "test_formatting.docx")

    assert result.returncode == 0
    assert HINT_LINE.encode("utf-8") in result.stderr
    assert b"Dica" not in result.stdout
    assert json.loads(result.stdout.decode("utf-8"))["exercise_count"] == 0


def test_txt_with_zero_exercises_prints_no_hint(tmp_path):
    source = tmp_path / "aviso.txt"
    source.write_text("Comunicado aos alunos.\nA prova foi adiada.\n", encoding="utf-8")

    result = _run_cli(source)

    assert result.returncode == 0
    assert "nenhum exercício identificado".encode("utf-8") in result.stderr
    assert b"Dica" not in result.stderr



MATH_DOCX = DOCX_FIXTURES / "test_math.docx"


def test_docx_with_equations_json_is_valid_utf8_with_math_symbols_intact():

    pytest.importorskip("docx")

    result = _run_cli(MATH_DOCX)

    assert result.returncode == 0
    assert result.stderr == b""
    payload = json.loads(result.stdout.decode("utf-8"))
    assert payload["exercise_count"] == 2
    assert "−b±".encode("utf-8") in result.stdout
    assert chr(0xFFFC).encode("utf-8") in result.stdout
    equation = payload["exercises"][0]["statement"]["blocks"][1]
    assert equation["type"] == "equation"
    assert equation["xml"].startswith("<m:oMath")


def test_docx_with_equations_stdout_and_output_file_are_identical(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "resultado.json"

    to_stdout = _run_cli(MATH_DOCX)
    to_file = _run_cli(MATH_DOCX, "-o", destination)

    assert to_stdout.returncode == to_file.returncode == 0
    assert destination.read_bytes() == to_stdout.stdout




def test_output_docx_writes_a_real_word_file(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "prova_nova.docx"

    result = _run_cli(VALID, "--output-docx", destination)

    assert result.returncode == 0
    assert result.stdout == b""
    assert "3 exercício(s) gravado(s)".encode("utf-8") in result.stderr
    assert "(1 coluna)".encode("utf-8") in result.stderr
    assert destination.read_bytes()[:2] == b"PK"


def test_output_docx_and_output_write_both_files(tmp_path):
    pytest.importorskip("docx")
    json_path = tmp_path / "saida.json"
    docx_path = tmp_path / "saida.docx"

    result = _run_cli(VALID, "-o", json_path, "--output-docx", docx_path, "--columns", "2")

    assert result.returncode == 0
    assert result.stdout == b""
    assert json.loads(json_path.read_bytes().decode("utf-8"))["exercise_count"] == 3
    assert docx_path.exists()
    assert "(2 colunas)".encode("utf-8") in result.stderr


def test_output_docx_to_a_missing_folder_exits_with_code_1(tmp_path):
    result = _run_cli(VALID, "--output-docx", tmp_path / "nao_existe" / "a.docx")

    assert result.returncode == 1
    assert "erro: o diretório de saída não existe:".encode("utf-8") in result.stderr
    assert b"Traceback" not in result.stderr


def test_output_docx_over_the_input_exits_with_code_1(tmp_path):
    source = tmp_path / "prova.txt"
    source.write_bytes(VALID.read_bytes())

    result = _run_cli(source, "--output-docx", source)

    assert result.returncode == 1
    assert "erro: o arquivo de saída é o mesmo da entrada".encode("utf-8") in result.stderr
    assert source.read_bytes() == VALID.read_bytes()


def test_the_two_output_options_cannot_point_to_the_same_file(tmp_path):
    destination = tmp_path / "saida.docx"

    result = _run_cli(VALID, "-o", destination, "--output-docx", destination)

    assert result.returncode == 1
    assert "erro: --output e --output-docx apontam para o mesmo arquivo".encode(
        "utf-8"
    ) in result.stderr
    assert not destination.exists()


def test_columns_without_output_docx_exits_with_code_2(tmp_path):
    result = _run_cli(VALID, "--columns", "2")

    assert result.returncode == 2
    assert b"usage:" in result.stderr
    assert "--columns só tem efeito com --output-docx".encode("utf-8") in result.stderr


def test_an_unsupported_column_count_exits_with_code_2(tmp_path):
    result = _run_cli(VALID, "--output-docx", tmp_path / "a.docx", "--columns", "3")

    assert result.returncode == 2
    assert b"--columns" in result.stderr
    assert not (tmp_path / "a.docx").exists()


def test_help_lists_the_word_options():
    result = _run_cli("--help")

    assert result.returncode == 0
    assert b"--output-docx" in result.stdout
    assert b"--columns" in result.stdout




def _run_cli_without_libreoffice(*args) -> subprocess.CompletedProcess:

    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONIOENCODING", "PYTHONUTF8"}}
    env["PYTHONPATH"] = str(SRC)
    env["PATH"] = str(SRC)
    for variavel in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        env.pop(variavel, None)
    return subprocess.run(
        [sys.executable, "-m", "exercise_formatter", *[str(a) for a in args]],
        capture_output=True,
        env=env,
        timeout=60,
    )


@pytest.mark.skipif(
    os.path.exists("/usr/bin/soffice") or os.path.exists("/Applications/LibreOffice.app"),
    reason="há um LibreOffice numa pasta padrão fora do Windows",
)
def test_output_pdf_without_libreoffice_exits_1_with_a_friendly_message(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "prova.pdf"

    result = _run_cli_without_libreoffice(VALID, "--output-pdf", destination)

    stderr = result.stderr.decode("utf-8")
    assert result.returncode == 1
    assert result.stdout == b""
    assert stderr.startswith("erro: a exportação em PDF precisa do LibreOffice")
    assert "Traceback" not in stderr
    assert not destination.exists()


def test_help_lists_the_pdf_option():
    result = _run_cli("--help")

    assert result.returncode == 0
    assert b"--output-pdf" in result.stdout
