"""Testes da CLI chamando ``main()`` em-processo.

A CLI é só uma camada de entrada sobre o pipeline: aqui se verifica
argumentos, códigos de saída, mensagens e que o JSON é exatamente o do
exportador existente. O comportamento do parser em si já é coberto
pelos demais testes.
"""

import json
import shutil
from pathlib import Path

import pytest

from exercise_formatter.cli import EXIT_ERROR, EXIT_OK, main
from exercise_formatter.pipeline.json_export import to_json
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"
VALID = FIXTURES / "prova_completa_dot.txt"




def test_valid_file_exits_zero_and_prints_json_to_stdout(capsys):
    code = main([str(VALID)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    payload = json.loads(captured.out)
    assert payload["exercise_count"] == 3
    assert payload["source_format"] == "txt"
    assert captured.err == ""


def test_stdout_json_is_exactly_the_library_exporter_output(capsys):

    main([str(VALID)])

    assert capsys.readouterr().out == to_json(run(VALID)) + "\n"




def test_output_option_writes_json_file_and_keeps_stdout_empty(tmp_path, capsys):
    destination = tmp_path / "resultado.json"

    code = main([str(VALID), "--output", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    assert captured.out == ""
    assert destination.read_bytes().decode("utf-8") == to_json(run(VALID)) + "\n"
    assert "3 exercício(s)" in captured.err
    assert str(destination) in captured.err


def test_short_output_flag_is_equivalent(tmp_path):
    destination = tmp_path / "curto.json"

    assert main([str(VALID), "-o", str(destination)]) == EXIT_OK
    assert json.loads(destination.read_text(encoding="utf-8"))["exercise_count"] == 3


def test_output_file_is_utf8_without_bom(tmp_path):
    destination = tmp_path / "saida.json"
    main([str(FIXTURES / "prova_discursiva.txt"), "-o", str(destination)])
    raw = destination.read_bytes()

    assert not raw.startswith(b"\xef\xbb\xbf")
    assert "HISTÓRIA".encode("utf-8") in raw


def test_existing_output_file_is_overwritten(tmp_path):
    destination = tmp_path / "resultado.json"
    destination.write_text("conteúdo antigo", encoding="utf-8")

    assert main([str(VALID), "-o", str(destination)]) == EXIT_OK
    assert "conteúdo antigo" not in destination.read_text(encoding="utf-8")
    assert json.loads(destination.read_text(encoding="utf-8"))["exercise_count"] == 3




@pytest.mark.parametrize("filename", sorted(p.name for p in FIXTURES.glob("*.txt")))
def test_cli_output_preserves_original_content(filename, tmp_path):

    source = FIXTURES / filename
    destination = tmp_path / "saida.json"
    assert main([str(source), "-o", str(destination)]) == EXIT_OK

    payload = json.loads(destination.read_text(encoding="utf-8"))
    original = source.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")

    exercises = payload["exercises"]
    if exercises:
        first_start = exercises[0]["position"]["start_offset"]
        assert "".join(e["raw_text"] for e in exercises) == original[first_start:]
        expected_preamble = original[:first_start].strip()
    else:
        expected_preamble = original.strip()

    if expected_preamble:
        assert payload["preamble"]["blocks"][0]["text"] == expected_preamble
    else:
        assert payload["preamble"] is None

    for exercise in exercises:
        assert exercise["statement"]["blocks"][0]["text"] in original
        for alternative in exercise["alternatives"]:
            assert alternative["blocks"][0]["text"] in original


def test_ambiguity_signals_reach_the_json_unchanged(capsys):

    main([str(FIXTURES / "alternativa_duplicada.txt")])
    payload = json.loads(capsys.readouterr().out)
    primeira = payload["exercises"][0]

    assert primeira["confidence"] == "low"
    assert any("duplicados" in issue for issue in primeira["issues"])


def test_document_without_exercises_succeeds_with_a_warning(capsys):
    code = main([str(FIXTURES / "sem_exercicios.txt")])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == EXIT_OK
    assert payload["exercise_count"] == 0
    assert "AVISO IMPORTANTE AOS ALUNOS" in payload["preamble"]["blocks"][0]["text"]
    assert "aviso: nenhum exercício identificado" in captured.err


def test_empty_file_succeeds_with_a_warning(tmp_path, capsys):
    empty = tmp_path / "vazio.txt"
    empty.write_bytes(b"")

    code = main([str(empty)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == EXIT_OK
    assert payload["exercise_count"] == 0
    assert payload["preamble"] is None
    assert "nenhum exercício identificado" in captured.err




def test_missing_input_file_reports_a_clear_error(tmp_path, capsys):
    missing = tmp_path / "nao_existe.txt"

    code = main([str(missing)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.out == ""
    assert captured.err.startswith("erro: arquivo não encontrado:")
    assert str(missing) in captured.err


def test_missing_input_does_not_create_the_output_file(tmp_path):
    destination = tmp_path / "resultado.json"

    assert main([str(tmp_path / "nao_existe.txt"), "-o", str(destination)]) == EXIT_ERROR
    assert not destination.exists()


def test_directory_as_input_is_rejected(tmp_path, capsys):
    code = main([str(tmp_path)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert "não é um arquivo" in captured.err


def test_file_that_is_not_utf8_is_rejected_without_output(tmp_path, capsys):
    latin1 = tmp_path / "latin1.txt"
    latin1.write_bytes("1. Qual é a capital?\na) Rio\nb) Brasília\n".encode("latin-1"))
    destination = tmp_path / "resultado.json"

    code = main([str(latin1), "-o", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert "UTF-8" in captured.err
    assert str(latin1) in captured.err
    assert not destination.exists()


def test_unreadable_file_reports_a_clear_error(monkeypatch, capsys):

    def fail(_path):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("exercise_formatter.cli.run_file", fail)

    code = main([str(VALID)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.err.startswith("erro: não foi possível ler")
    assert "Permission denied" in captured.err
    assert captured.out == ""




def test_output_in_a_missing_directory_is_rejected(tmp_path, capsys):
    destination = tmp_path / "nao_existe" / "resultado.json"

    code = main([str(VALID), "-o", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert "diretório de saída não existe" in captured.err


def test_output_path_that_is_a_directory_is_rejected(tmp_path, capsys):
    code = main([str(VALID), "-o", str(tmp_path)])

    assert code == EXIT_ERROR
    assert "diretório" in capsys.readouterr().err


def test_write_failure_reports_a_clear_error(tmp_path, monkeypatch, capsys):
    def fail(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "write_text", fail)

    code = main([str(VALID), "-o", str(tmp_path / "resultado.json")])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.err.startswith("erro: não foi possível gravar")
    assert "Permission denied" in captured.err


@pytest.mark.parametrize("spelling", ["direto", "com_ponto"])
def test_output_equal_to_input_never_overwrites_the_source(tmp_path, capsys, spelling):
    source = tmp_path / "prova.txt"
    shutil.copyfile(VALID, source)
    original_bytes = source.read_bytes()
    same_file = source if spelling == "direto" else tmp_path / "." / "prova.txt"

    code = main([str(source), "-o", str(same_file)])

    assert code == EXIT_ERROR
    assert "mesmo da entrada" in capsys.readouterr().err
    assert source.read_bytes() == original_bytes




def test_no_arguments_exits_with_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([])

    assert exit_info.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_unknown_option_exits_with_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([str(VALID), "--formato", "latex"])

    assert exit_info.value.code == 2
    assert "--formato" in capsys.readouterr().err


def test_output_option_without_value_exits_with_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([str(VALID), "--output"])

    assert exit_info.value.code == 2
    assert "--output" in capsys.readouterr().err


def test_more_than_one_input_file_exits_with_usage_error():
    with pytest.raises(SystemExit) as exit_info:
        main([str(VALID), str(FIXTURES / "discursive.txt")])

    assert exit_info.value.code == 2


def test_help_documents_the_output_option(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])

    assert exit_info.value.code == 0
    assert "--output" in capsys.readouterr().out



DOCX_FIXTURES = FIXTURES.parent / "docx"
EXAM_DOCX = DOCX_FIXTURES / "test_exam.docx"

EXAM_TEXT = (
    "PROVA DE HISTÓRIA\n"
    "Fonte: www.exemplo.com.br\n"
    "\n"
    "1. Qual foi a causa principal da Revolução Francesa?\n"
    "a) A crise financeira\n"
    "b) A invasão estrangeira\n"
    "\n"
    "2. Leia o texto (disponível em: www.exemplo.com/texto) e explique."
)


def _blocks_text(blocks) -> str:
    return "".join(block["text"] for block in blocks)




def test_docx_file_exits_zero_and_prints_json_with_formatting(capsys):
    pytest.importorskip("docx")

    code = main([str(EXAM_DOCX)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    first = payload["exercises"][0]

    assert code == EXIT_OK
    assert captured.err == ""
    assert payload["source_format"] == "docx"
    assert payload["exercise_count"] == 2

    assert first["statement"]["blocks"] == [
        {
            "type": "text",
            "text": "Qual foi a causa principal da Revolução Francesa?",
            "is_bold": True,
            "is_italic": False,
            "is_strikethrough": False,
            "vertical_align": "baseline",
        }
    ]
    assert first["alternatives"][1]["blocks"] == [
        {"type": "text", "text": "A invasão estrangeira", "is_bold": False, "is_italic": True, "is_strikethrough": False, "vertical_align": "baseline"}
    ]
    assert first["confidence"] == "high"


def test_docx_stdout_json_is_exactly_the_library_exporter_output(capsys):

    pytest.importorskip("docx")
    from exercise_formatter.pipeline.pipeline import run_docx

    main([str(EXAM_DOCX)])

    assert capsys.readouterr().out == to_json(run_docx(EXAM_DOCX)) + "\n"


def test_docx_output_option_writes_the_json_file(tmp_path, capsys):
    pytest.importorskip("docx")
    destination = tmp_path / "resultado.json"

    code = main([str(EXAM_DOCX), "--output", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    assert captured.out == ""
    assert "2 exercício(s)" in captured.err
    payload = json.loads(destination.read_bytes().decode("utf-8"))
    assert payload["source_format"] == "docx"
    assert not destination.read_bytes().startswith(b"\xef\xbb\xbf")


def test_docx_cli_output_preserves_the_whole_document(tmp_path):

    pytest.importorskip("docx")
    destination = tmp_path / "saida.json"
    assert main([str(EXAM_DOCX), "-o", str(destination)]) == EXIT_OK
    payload = json.loads(destination.read_text(encoding="utf-8"))

    exercises = payload["exercises"]
    first_start = exercises[0]["position"]["start_offset"]

    assert "".join(e["raw_text"] for e in exercises) == EXAM_TEXT[first_start:]
    assert EXAM_TEXT[:first_start].strip() == _blocks_text(payload["preamble"]["blocks"])
    assert _blocks_text(payload["preamble"]["blocks"]) == "PROVA DE HISTÓRIA\nFonte: www.exemplo.com.br"
    for exercise in exercises:
        start, end = exercise["position"]["start_offset"], exercise["position"]["end_offset"]
        assert EXAM_TEXT[start:end] == exercise["raw_text"]


def test_docx_hyperlink_text_reaches_the_json(capsys):
    pytest.importorskip("docx")

    main([str(EXAM_DOCX)])
    payload = json.loads(capsys.readouterr().out)

    assert "www.exemplo.com.br" in _blocks_text(payload["preamble"]["blocks"])
    assert _blocks_text(payload["exercises"][1]["statement"]["blocks"]) == (
        "Leia o texto (disponível em: www.exemplo.com/texto) e explique."
    )


@pytest.mark.parametrize("name", ["PROVA.DOCX", "Prova.Docx"])
def test_docx_extension_is_case_insensitive(tmp_path, name):
    pytest.importorskip("docx")
    copy = tmp_path / name
    shutil.copyfile(EXAM_DOCX, copy)

    assert main([str(copy)]) == EXIT_OK


def test_txt_extension_is_case_insensitive(tmp_path, capsys):
    copy = tmp_path / "PROVA.TXT"
    shutil.copyfile(VALID, copy)

    assert main([str(copy)]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["source_format"] == "txt"


def test_docx_without_recognized_exercises_warns_and_succeeds(capsys):

    pytest.importorskip("docx")

    code = main([str(DOCX_FIXTURES / "test_formatting.docx")])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == EXIT_OK
    assert payload["exercise_count"] == 0
    assert payload["preamble"] is not None
    assert "aviso: nenhum exercício identificado" in captured.err




@pytest.fixture
def docx_not_installed(monkeypatch):

    import exercise_formatter.extraction.docx as extractor_module

    monkeypatch.setattr(extractor_module, "docx", None)


def test_missing_dependency_prints_a_friendly_error_and_exits_1(tmp_path, capsys, docx_not_installed):
    source = tmp_path / "prova.docx"
    source.write_bytes(b"")

    code = main([str(source)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.out == ""
    assert captured.err.startswith("erro: ")
    assert "python-docx" in captured.err
    assert 'pip install "exercise-formatter[docx]"' in captured.err
    assert "Traceback" not in captured.err


def test_missing_dependency_does_not_create_the_output_file(tmp_path, docx_not_installed):
    source = tmp_path / "prova.docx"
    source.write_bytes(b"")
    destination = tmp_path / "resultado.json"

    assert main([str(source), "-o", str(destination)]) == EXIT_ERROR
    assert not destination.exists()


def test_missing_dependency_does_not_affect_txt(capsys, docx_not_installed):
    code = main([str(VALID)])

    assert code == EXIT_OK
    assert json.loads(capsys.readouterr().out)["source_format"] == "txt"


def test_missing_dependency_is_reported_even_for_uppercase_extension(tmp_path, capsys, docx_not_installed):
    source = tmp_path / "PROVA.DOCX"
    source.write_bytes(b"")

    assert main([str(source)]) == EXIT_ERROR
    assert "pip install" in capsys.readouterr().err




@pytest.mark.parametrize("name", ["prova.odt", "prova.ODT", "prova.doc", "prova.md", "prova"])
def test_unsupported_format_is_rejected_with_a_clear_error(tmp_path, capsys, name):
    source = tmp_path / name
    source.write_bytes(b"conteudo qualquer")

    code = main([str(source)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.out == ""
    assert captured.err.startswith("erro: formato não suportado")
    assert ".docx" in captured.err and ".pdf" in captured.err and ".txt" in captured.err
    assert "Traceback" not in captured.err


def test_unsupported_format_names_the_offending_extension(tmp_path, capsys):
    source = tmp_path / "prova.odt"
    source.write_bytes(b"PK")

    main([str(source)])

    assert "formato não suportado: .odt" in capsys.readouterr().err


def test_file_without_extension_has_a_specific_message(tmp_path, capsys):
    source = tmp_path / "prova"
    source.write_text("1. Pergunta?\na) x\nb) y\n", encoding="utf-8")

    main([str(source)])

    assert "arquivo sem extensão" in capsys.readouterr().err


def test_unsupported_format_does_not_create_the_output_file(tmp_path):
    source = tmp_path / "prova.odt"
    source.write_bytes(b"PK")
    destination = tmp_path / "resultado.json"

    assert main([str(source), "-o", str(destination)]) == EXIT_ERROR
    assert not destination.exists()


def test_a_missing_file_is_reported_as_missing_before_its_format(tmp_path, capsys):

    main([str(tmp_path / "nao_existe.odt")])

    assert capsys.readouterr().err.startswith("erro: arquivo não encontrado")


def test_supported_content_with_the_wrong_extension_is_not_guessed(tmp_path, capsys):

    source = tmp_path / "prova.pdf"
    shutil.copyfile(VALID, source)

    assert main([str(source)]) == EXIT_ERROR
    assert "como PDF" in capsys.readouterr().err




@pytest.mark.parametrize("content", [b"", "isto não é um docx".encode("utf-8"), b"PK\x03\x04truncado"])
def test_invalid_docx_reports_a_clear_error_without_output(tmp_path, capsys, content):
    pytest.importorskip("docx")
    source = tmp_path / "quebrado.docx"
    source.write_bytes(content)
    destination = tmp_path / "resultado.json"

    code = main([str(source), "-o", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_ERROR
    assert captured.err.startswith("erro: não foi possível ler")
    assert "como DOCX" in captured.err
    assert str(source) in captured.err
    assert "Traceback" not in captured.err
    assert not destination.exists()


def test_help_mentions_both_formats(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])

    out = capsys.readouterr().out
    assert ".docx" in out and ".txt" in out
    assert "exercise-formatter[docx]" in out



HINT_LINE = (
    "Dica: Se você utilizou a numeração automática do Word, a ferramenta não "
    "consegue identificá-la. Experimente digitar os números manualmente "
    '(ex: "1)").'
)
NO_EXERCISES_WARNING = "aviso: nenhum exercício identificado em"


def _word_list_docx(path: Path) -> Path:

    import docx

    document = docx.Document()
    document.add_paragraph("Qual é a capital do Brasil?", style="List Number")
    document.add_paragraph("Rio de Janeiro", style="List Bullet")
    document.add_paragraph("Brasília", style="List Bullet")
    document.add_paragraph("Qual é a capital da França?", style="List Number")
    document.add_paragraph("Paris", style="List Bullet")
    document.add_paragraph("Lyon", style="List Bullet")
    document.save(path)
    return path


def test_hint_text_is_exactly_the_specified_message():
    from exercise_formatter.cli import WORD_NUMBERING_HINT

    assert WORD_NUMBERING_HINT == HINT_LINE


def test_docx_with_zero_exercises_prints_the_standard_warning_and_the_hint(capsys):
    pytest.importorskip("docx")

    code = main([str(DOCX_FIXTURES / "test_formatting.docx")])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    lines = captured.err.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith(NO_EXERCISES_WARNING)
    assert lines[1] == HINT_LINE
    assert captured.err.count("Dica:") == 1


def test_word_automatic_numbering_is_now_read_and_the_hint_is_not_printed(tmp_path, capsys):

    pytest.importorskip("docx")
    source = _word_list_docx(tmp_path / "prova_lista_automatica.docx")

    code = main([str(source)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == EXIT_OK
    assert payload["exercise_count"] == 2
    assert HINT_LINE not in captured.err.splitlines()


def test_hint_never_reaches_stdout(capsys):

    pytest.importorskip("docx")

    main([str(DOCX_FIXTURES / "test_formatting.docx")])
    captured = capsys.readouterr()

    assert "Dica" not in captured.out
    json.loads(captured.out)


def test_hint_is_also_printed_when_writing_to_a_file(tmp_path, capsys):
    pytest.importorskip("docx")
    destination = tmp_path / "resultado.json"

    code = main([str(DOCX_FIXTURES / "test_formatting.docx"), "-o", str(destination)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    assert HINT_LINE in captured.err.splitlines()
    assert "0 exercício(s) gravado(s)" in captured.err
    assert "Dica" not in destination.read_text(encoding="utf-8")


def test_docx_with_exercises_prints_no_hint(capsys):
    pytest.importorskip("docx")

    code = main([str(EXAM_DOCX)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    assert "Dica" not in captured.err
    assert captured.err == ""


@pytest.mark.parametrize("name", ["sem_exercicios.txt", "vazio.txt", "PROVA.TXT"])
def test_txt_with_zero_exercises_prints_the_warning_but_never_the_hint(tmp_path, capsys, name):

    source = tmp_path / name
    if name == "vazio.txt":
        source.write_bytes(b"")
    else:
        shutil.copyfile(FIXTURES / "sem_exercicios.txt", source)

    code = main([str(source)])
    captured = capsys.readouterr()

    assert code == EXIT_OK
    assert NO_EXERCISES_WARNING in captured.err
    assert "Dica" not in captured.err
    assert "numeração automática" not in captured.err


def test_hint_is_not_printed_when_a_docx_fails_to_read(tmp_path, capsys):
    pytest.importorskip("docx")
    source = tmp_path / "quebrado.docx"
    source.write_bytes(b"isto nao e um docx")

    assert main([str(source)]) == EXIT_ERROR
    assert "Dica" not in capsys.readouterr().err


def test_hint_is_not_printed_when_python_docx_is_missing(tmp_path, capsys, docx_not_installed):
    source = tmp_path / "prova.docx"
    source.write_bytes(b"")

    assert main([str(source)]) == EXIT_ERROR
    assert "Dica" not in capsys.readouterr().err



MATH_DOCX = DOCX_FIXTURES / "test_math.docx"
EQUATION_MARK = chr(0xFFFC)

MATH_TEXT = (
    "PROVA DE MATEMÁTICA\n"
    f"Use a fórmula {EQUATION_MARK} quando necessário.\n"
    "\n"
    f"1. Qual é o valor de {EQUATION_MARK} quando x = 3?\n"
    f"a) {EQUATION_MARK}\n"
    f"b) {EQUATION_MARK} do total\n"
    "\n"
    "2. Resolva a equação:\n"
    f"{EQUATION_MARK}\n"
    "a) x = 2\n"
    "b) x = 3"
)


def _blocks_marked(blocks) -> str:

    return "".join(b["text"] if b["type"] == "text" else EQUATION_MARK for b in blocks)


def test_docx_equations_reach_the_json_as_equation_blocks(capsys):
    pytest.importorskip("docx")

    code = main([str(MATH_DOCX)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    first, second = payload["exercises"]

    assert code == EXIT_OK
    assert captured.err == ""
    assert [b["type"] for b in first["statement"]["blocks"]] == ["text", "equation", "text"]
    equation = first["statement"]["blocks"][1]
    assert set(equation) == {"type", "xml", "is_display"}
    assert equation["is_display"] is False
    assert equation["xml"].startswith("<m:oMath")

    assert [b["type"] for b in first["alternatives"][0]["blocks"]] == ["equation"]
    assert [b["type"] for b in first["alternatives"][1]["blocks"]] == ["equation", "text"]
    assert second["statement"]["blocks"][-1]["type"] == "equation"
    assert second["statement"]["blocks"][-1]["is_display"] is True


def test_docx_equation_xml_is_well_formed_after_the_cli(tmp_path):

    import xml.etree.ElementTree as ElementTree

    pytest.importorskip("docx")
    destination = tmp_path / "saida.json"
    assert main([str(MATH_DOCX), "-o", str(destination)]) == EXIT_OK
    payload = json.loads(destination.read_text(encoding="utf-8"))

    quadratic = payload["exercises"][1]["statement"]["blocks"][-1]["xml"]
    root = ElementTree.fromstring(quadratic)

    assert root.tag == "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMathPara"
    assert "−b±" in quadratic
    assert "Cambria Math" in quadratic


def test_docx_cli_output_with_equations_preserves_the_whole_document(tmp_path):

    pytest.importorskip("docx")
    destination = tmp_path / "saida.json"
    assert main([str(MATH_DOCX), "-o", str(destination)]) == EXIT_OK
    payload = json.loads(destination.read_text(encoding="utf-8"))

    exercises = payload["exercises"]
    first_start = exercises[0]["position"]["start_offset"]
    assert "".join(e["raw_text"] for e in exercises) == MATH_TEXT[first_start:]
    assert MATH_TEXT[:first_start].strip() == _blocks_marked(payload["preamble"]["blocks"])

    all_blocks = list(payload["preamble"]["blocks"])
    for exercise in exercises:
        all_blocks += exercise["statement"]["blocks"]
        for alternative in exercise["alternatives"]:
            all_blocks += alternative["blocks"]
    assert sum(b["type"] == "equation" for b in all_blocks) == MATH_TEXT.count(EQUATION_MARK) == 5


def test_docx_stdout_with_equations_is_exactly_the_library_exporter_output(capsys):
    pytest.importorskip("docx")
    from exercise_formatter.pipeline.pipeline import run_docx

    main([str(MATH_DOCX)])

    assert capsys.readouterr().out == to_json(run_docx(MATH_DOCX)) + "\n"


def test_docx_with_equations_and_exercises_prints_no_numbering_hint(capsys):
    pytest.importorskip("docx")

    main([str(MATH_DOCX)])

    assert "Dica" not in capsys.readouterr().err



MIXED_DOCX = DOCX_FIXTURES / "test_mixed_styles.docx"


def _document_text(path) -> list[str]:

    import docx

    return [paragraph.text for paragraph in docx.Document(str(path)).paragraphs]


def _columns_of(path) -> str:
    import docx
    from docx.oxml.ns import qn

    section = docx.Document(str(path)).sections[0]._sectPr
    return section.find(qn("w:cols")).get(qn("w:num"))


def test_output_docx_writes_the_word_file(tmp_path, capsys):
    pytest.importorskip("docx")
    destination = tmp_path / "prova_nova.docx"

    code = main([str(VALID), "--output-docx", str(destination)])

    assert code == EXIT_OK
    assert destination.exists()
    assert capsys.readouterr().err.count("gravado(s) em") == 1


def test_output_docx_writes_exactly_what_the_library_writes(tmp_path):

    pytest.importorskip("docx")
    from exercise_formatter.output.docx_writer import write_docx

    from_cli = tmp_path / "cli.docx"
    from_library = tmp_path / "lib.docx"

    assert main([str(VALID), "--output-docx", str(from_cli)]) == EXIT_OK
    write_docx(run(VALID), from_library)

    assert _document_text(from_cli) == _document_text(from_library)


def test_output_docx_renumbers_and_standardizes(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "saida.docx"

    assert main([str(MIXED_DOCX), "--output-docx", str(destination)]) == EXIT_OK

    texts = _document_text(destination)
    assert any(t.startswith("1. Qual") for t in texts), texts
    assert "a) Brasília" in texts
    assert not any(t.startswith("3. Qual") for t in texts), texts


def test_output_docx_and_output_run_together(tmp_path, capsys):

    pytest.importorskip("docx")
    json_path = tmp_path / "saida.json"
    docx_path = tmp_path / "saida.docx"

    code = main([str(VALID), "-o", str(json_path), "--output-docx", str(docx_path)])

    assert code == EXIT_OK
    assert json.loads(json_path.read_text(encoding="utf-8"))["exercise_count"] == 3
    assert docx_path.exists()
    err = capsys.readouterr().err
    assert str(json_path) in err and str(docx_path) in err


def test_output_docx_alone_does_not_print_the_json_to_stdout(tmp_path, capsys):

    pytest.importorskip("docx")

    main([str(VALID), "--output-docx", str(tmp_path / "saida.docx")])

    assert capsys.readouterr().out == ""


def test_without_any_output_option_the_json_still_goes_to_stdout(capsys):

    main([str(VALID)])

    assert json.loads(capsys.readouterr().out)["exercise_count"] == 3


def test_columns_reaches_the_generated_file(tmp_path):
    pytest.importorskip("docx")
    uma, duas = tmp_path / "uma.docx", tmp_path / "duas.docx"

    assert main([str(VALID), "--output-docx", str(uma), "--columns", "1"]) == EXIT_OK
    assert main([str(VALID), "--output-docx", str(duas), "--columns", "2"]) == EXIT_OK

    assert (_columns_of(uma), _columns_of(duas)) == ("1", "2")


def test_one_column_is_the_default(tmp_path):
    pytest.importorskip("docx")
    destination = tmp_path / "padrao.docx"

    assert main([str(VALID), "--output-docx", str(destination)]) == EXIT_OK

    assert _columns_of(destination) == "1"


def test_the_summary_says_how_many_columns(tmp_path, capsys):
    pytest.importorskip("docx")

    main([str(VALID), "--output-docx", str(tmp_path / "a.docx"), "--columns", "2"])
    assert "(2 colunas)" in capsys.readouterr().err

    main([str(VALID), "--output-docx", str(tmp_path / "b.docx")])
    assert "(1 coluna)" in capsys.readouterr().err




def test_output_docx_to_a_missing_folder_is_an_error(tmp_path, capsys):
    code = main([str(VALID), "--output-docx", str(tmp_path / "nao_existe" / "a.docx")])

    assert code == EXIT_ERROR
    assert "o diretório de saída não existe" in capsys.readouterr().err


def test_output_docx_over_the_input_is_refused(tmp_path, capsys):
    source = tmp_path / "prova.txt"
    shutil.copyfile(VALID, source)
    original = source.read_bytes()

    code = main([str(source), "--output-docx", str(source)])

    assert code == EXIT_ERROR
    assert "o arquivo de saída é o mesmo da entrada" in capsys.readouterr().err
    assert source.read_bytes() == original


def test_the_two_outputs_cannot_be_the_same_file(tmp_path, capsys):

    destination = tmp_path / "saida.docx"

    code = main([str(VALID), "-o", str(destination), "--output-docx", str(destination)])

    assert code == EXIT_ERROR
    assert "apontam para o mesmo arquivo" in capsys.readouterr().err
    assert not destination.exists()


def test_columns_without_output_docx_is_a_usage_error(capsys):

    with pytest.raises(SystemExit) as exit_info:
        main([str(VALID), "--columns", "2"])

    assert exit_info.value.code == 2
    assert "--columns só tem efeito com --output-docx" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "3", "abc"])
def test_an_unsupported_column_count_is_a_usage_error(value, tmp_path):
    with pytest.raises(SystemExit) as exit_info:
        main([str(VALID), "--output-docx", str(tmp_path / "a.docx"), "--columns", value])

    assert exit_info.value.code == 2


def test_output_docx_without_python_docx_explains_how_to_install(tmp_path, capsys, monkeypatch):

    import exercise_formatter.output.docx_writer as writer

    monkeypatch.setattr(writer, "docx", None)
    destination = tmp_path / "saida.docx"

    code = main([str(VALID), "--output-docx", str(destination)])

    assert code == EXIT_ERROR
    err = capsys.readouterr().err
    assert "python-docx" in err and "pip install" in err
    assert "inesperado" not in err
    assert err.startswith("erro: a geração de DOCX requer")
    assert not destination.exists()




def test_the_cli_has_no_formatting_option():
    from exercise_formatter.cli import _build_parser

    opcoes = {o for action in _build_parser()._actions for o in action.option_strings}

    assert opcoes == {
        "-h", "--help", "-o", "--output", "--output-docx", "--output-pdf", "--columns",
        "--math", "--figures", "--no-figures", "--solutions",
        "--model", "--field", "--insert-at", "--insert-mode", "--replace-through",
        "--list-model-blocks", "--inspect-model", "--preamble",
    }


def test_the_cli_never_asks_to_strip_formatting(tmp_path, monkeypatch):

    import exercise_formatter.cli as cli_module

    chamadas = []
    monkeypatch.setattr(
        cli_module, "write_docx", lambda *args, **kwargs: chamadas.append((args, kwargs))
    )

    assert main([str(VALID), "--output-docx", str(tmp_path / "a.docx")]) == EXIT_OK

    ((args, kwargs),) = chamadas
    assert len(args) <= 3
    assert kwargs.get("strip_formatting") is None


def test_the_cli_word_keeps_bold_italic_and_strikethrough(tmp_path):

    pytest.importorskip("docx")
    import docx

    destination = tmp_path / "saida.docx"

    assert main([str(MIXED_DOCX), "--output-docx", str(destination)]) == EXIT_OK

    runs = {
        r.text: (bool(r.bold), bool(r.italic), bool(r.font.strike))
        for p in docx.Document(str(destination)).paragraphs
        for r in p.runs
    }
    assert runs["capital"] == (True, False, False)
    assert runs["Rio de Janeiro"] == (False, True, False)
    assert runs["9"] == (False, False, True)
