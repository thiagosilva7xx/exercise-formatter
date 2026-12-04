"""A CLI com modelo de prova: ``--model``, ``--field``, ``--insert-at``, ``--list-model-blocks`` e
``--inspect-model``, e o código de saída próprio (3) quando o lugar das questões não está decidido."""

import sys
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.cli import EXIT_ERROR, EXIT_NEEDS_MARK, EXIT_OK, main  # noqa: E402
from exercise_formatter.output import model_docx as md  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

TXT = FIXTURES / "txt" / "prova_completa_dot.txt"


def _model(tmp_path, name: str) -> str:
    return str(getattr(mb, f"build_model_{name}")(tmp_path / f"modelo_{name}.docx"))


def _run(capsys, *argv):
    code = main([str(a) for a in argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_the_model_is_the_base_of_the_word_with_fields_and_warnings(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, stdout, stderr = _run(
        capsys, TXT, "--model", _model(tmp_path, "a"), "--output-docx", out,
        "--field", "docente=Ana Paula", "--field", "disciplina=Geografia", "--field", "data=auto",
    )

    assert code == EXIT_OK and stdout == ""
    document = docx.Document(str(out))
    assert document.sections[0].header.paragraphs[0].text == "Colégio Modelo — Prova de Geografia — Prof. Ana Paula"
    assert "3 exercício(s) gravado(s)" in stderr and "(colunas do modelo)" in stderr
    assert "aviso: campos sem valor (ficaram vazios): {serie}, {turma}, {cidade}" in stderr
    assert "estilo das questões: enunciado, estilo do modelo 'Questão'; alternativas, estilo do modelo 'Alternativa'" in stderr


def test_the_auto_detected_blocks_become_a_warning(tmp_path, capsys):
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "b"), "--output-docx", tmp_path / "prova.docx")
    assert code == EXIT_OK
    assert "aviso: 9 bloco(s) de questões de exemplo do modelo (blocos 3 a 11) serão substituídos" in stderr
    assert "formato das questões de exemplo do modelo" in stderr


def test_columns_with_a_model_apply_only_to_the_range(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "a"), "--columns", "2", "--output-docx", out)
    assert code == EXIT_OK and "(modelo; 2 colunas na faixa das questões)" in stderr
    assert len(list(docx.Document(str(out)).element.body.iter(md.qn("w:sectPr")))) == 3


def test_a_json_output_goes_with_the_model_docx(tmp_path, capsys):
    code, _, _ = _run(
        capsys, TXT, "--model", _model(tmp_path, "a"), "--output-docx", tmp_path / "p.docx", "-o", tmp_path / "p.json"
    )
    assert code == EXIT_OK and (tmp_path / "p.json").exists() and (tmp_path / "p.docx").exists()


@pytest.mark.parametrize("name, status", [("c", "needs_user_mark"), ("f", "needs_user_mark"), ("no_questions", "needs_user_mark")])
def test_needs_user_mark_exits_with_its_own_code_and_writes_nothing(tmp_path, capsys, name, status):
    model = _model(tmp_path, name)
    before = Path(model).read_bytes()
    out, json_out = tmp_path / "prova.docx", tmp_path / "prova.json"
    code, stdout, stderr = _run(capsys, TXT, "--model", model, "--output-docx", out, "-o", json_out)

    assert code == EXIT_NEEDS_MARK == 3 and code not in (EXIT_OK, EXIT_ERROR, 2)
    assert md.MESSAGE_NEEDS_USER_MARK in stderr
    assert "--list-model-blocks" in stderr and "--insert-at" in stderr and "{{QUESTOES}}" in stderr
    assert "candidato " in stderr and "Nada foi gravado." in stderr
    assert not out.exists() and not json_out.exists() and stdout == ""
    assert Path(model).read_bytes() == before


def test_the_candidates_are_printed_with_the_portuguese_kind(tmp_path, capsys):
    _, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "c"), "--output-docx", tmp_path / "p.docx")
    assert "candidato 1/0/0/0  célula" in stderr


def test_needs_explicit_marker_exits_with_its_own_code_and_the_ready_message(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "g"), "--output-docx", out, "--insert-at", "0")
    assert code == EXIT_NEEDS_MARK
    assert md.MESSAGE_NEEDS_EXPLICIT_MARKER in stderr
    assert "só o marcador resolve" in stderr and "--insert-at não vale" in stderr and "Nada foi gravado." in stderr
    assert not out.exists()


def test_the_manual_mark_resolves_a_model_that_needs_the_user(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, _, stderr = _run(
        capsys, TXT, "--model", _model(tmp_path, "c"), "--output-docx", out,
        "--insert-at", "1/0/0/0", "--insert-mode", "replace",
    )
    assert code == EXIT_OK and "posição dada pelo professor: replace no bloco 1/0/0/0" in stderr
    cell = docx.Document(str(out)).tables[0].cell(0, 0)
    assert "1. Qual é o maior bioma" in cell.text and "Quanto vale 1 + 1?" not in cell.text


def test_replace_through_replaces_a_range(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, _, stderr = _run(
        capsys, TXT, "--model", _model(tmp_path, "f"), "--output-docx", out,
        "--insert-at", "1", "--insert-mode", "replace", "--replace-through", "6",
    )
    assert code == EXIT_OK and "6 bloco(s) do modelo serão substituídos" in stderr
    lines = [p.text for p in docx.Document(str(out)).paragraphs]
    assert "1. Quanto vale 1?" not in lines and "3. Quanto vale 3?" in lines


def test_an_invalid_path_is_a_friendly_error_and_nothing_is_written(tmp_path, capsys):
    out = tmp_path / "prova.docx"
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "c"), "--output-docx", out, "--insert-at", "99")
    assert code == EXIT_ERROR and stderr.startswith("erro: o bloco 99 não existe no modelo: o corpo tem 3 bloco(s)")
    assert not out.exists()
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "c"), "--output-docx", out, "--insert-at", "x/y")
    assert code == EXIT_ERROR and "caminho de bloco inválido" in stderr


def test_a_bad_model_file_is_a_friendly_error(tmp_path, capsys):
    (tmp_path / "velho.doc").write_bytes(b"x")
    code, _, stderr = _run(capsys, TXT, "--model", tmp_path / "velho.doc", "--output-docx", tmp_path / "p.docx")
    assert code == EXIT_ERROR and "o formato .doc (Word 97-2003) não é aceito" in stderr
    code, _, stderr = _run(capsys, TXT, "--model", tmp_path / "nao_existe.docx", "--output-docx", tmp_path / "p.docx")
    assert code == EXIT_ERROR and "modelo não encontrado" in stderr
    (tmp_path / "macros.docm").write_bytes(b"x")
    code, _, stderr = _run(capsys, TXT, "--model", tmp_path / "macros.docm", "--output-docx", tmp_path / "p.docx")
    assert code == EXIT_ERROR and "as macros não são preservadas" in stderr


def test_an_unknown_field_is_a_friendly_error(tmp_path, capsys):
    code, _, stderr = _run(
        capsys, TXT, "--model", _model(tmp_path, "a"), "--output-docx", tmp_path / "p.docx", "--field", "professor=Ana"
    )
    assert code == EXIT_ERROR and "campo desconhecido: 'professor'" in stderr and "docente" in stderr


@pytest.mark.parametrize(
    "argv, fragment",
    [
        (["--field", "docente=Ana"], "--field só tem efeito com --model"),
        (["--insert-at", "1"], "--insert-at só tem efeito com --model"),
        (["--insert-mode", "after"], "--insert-mode só tem efeito com --model"),
        (["--replace-through", "3"], "--replace-through só tem efeito com --model"),
    ],
)
def test_model_options_without_a_model_are_a_usage_error(capsys, argv, fragment):
    with pytest.raises(SystemExit) as exit_info:
        main([str(TXT), "--output-docx", "x.docx", *argv])
    assert exit_info.value.code == 2 and fragment in capsys.readouterr().err


def test_the_model_needs_a_word_or_pdf_output(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([str(TXT), "--model", "modelo.docx"])
    assert exit_info.value.code == 2 and "--model só tem efeito com --output-docx ou --output-pdf" in capsys.readouterr().err


def test_insert_mode_and_replace_through_need_insert_at(tmp_path, capsys):
    for option in (["--insert-mode", "after"], ["--replace-through", "3"]):
        with pytest.raises(SystemExit) as exit_info:
            main([str(TXT), "--model", _model(tmp_path, "c"), "--output-docx", str(tmp_path / "p.docx"), *option])
        assert exit_info.value.code == 2 and "só tem efeito com --insert-at" in capsys.readouterr().err


def test_a_field_without_equals_is_a_usage_error(tmp_path, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([str(TXT), "--model", _model(tmp_path, "a"), "--output-docx", str(tmp_path / "p.docx"), "--field", "docente"])
    assert exit_info.value.code == 2 and "--field espera NOME=VALOR" in capsys.readouterr().err


def test_a_field_value_may_contain_equals_signs(tmp_path, capsys):
    out = tmp_path / "p.docx"
    code, _, _ = _run(capsys, TXT, "--model", _model(tmp_path, "a"), "--output-docx", out, "--field", "docente=a=b")
    assert code == EXIT_OK
    assert "Prof. a=b" in docx.Document(str(out)).sections[0].header.paragraphs[0].text




def test_list_model_blocks_prints_path_kind_style_and_excerpt_and_marks_candidates(tmp_path, capsys):
    model = _model(tmp_path, "f")
    before = Path(model).read_bytes()
    code, stdout, stderr = _run(capsys, "--list-model-blocks", model)
    lines = stdout.splitlines()

    assert code == EXIT_OK and "* = candidato sugerido" in stderr
    assert lines[0] == "  0          parágrafo  Normal                   'PROVA'"
    assert lines[1].startswith("* 1          parágrafo  Normal") and "'1. Quanto vale 1?'" in lines[1]
    assert any(line.startswith("  7          tabela") for line in lines)
    assert any(line.startswith("  7/0/0/0    célula") and "'PARTE II'" in line for line in lines)
    assert Path(model).read_bytes() == before


def test_list_model_blocks_truncates_the_excerpt_at_60_characters(tmp_path, capsys):
    document = docx.Document()
    document.add_paragraph("x" * 100)
    model = tmp_path / "longo.docx"
    document.save(str(model))
    _, stdout, _ = _run(capsys, "--list-model-blocks", model)
    assert repr("x" * 59 + "…") in stdout


def test_list_model_blocks_on_a_bad_model_is_a_friendly_error(tmp_path, capsys):
    code, _, stderr = _run(capsys, "--list-model-blocks", tmp_path / "nao_existe.docx")
    assert code == EXIT_ERROR and "modelo não encontrado" in stderr


def test_inspect_model_describes_model_a(tmp_path, capsys):
    code, stdout, _ = _run(capsys, "--inspect-model", _model(tmp_path, "a"))

    assert code == EXIT_OK
    assert "estado: explicit_marker" in stdout and "modo de inserção: marker" in stdout
    assert "campos encontrados:" in stdout and "  corpo: {serie}" in stdout
    assert "  cabeçalho da seção 1: {disciplina} {docente}" in stdout
    assert "estilo do enunciado: estilo do modelo 'Questão'" in stdout
    assert "estilo das alternativas: estilo do modelo 'Alternativa'" in stdout
    assert "  Arial -> Liberation Sans" in stdout
    assert "seção 1: 1 coluna(s), com bordas de página, cabeçalho diferente na primeira página" in stdout
    assert "cabeçalho diferente nas páginas pares: não" in stdout


def test_inspect_model_lists_the_blocks_the_auto_mode_would_remove(tmp_path, capsys):
    _, stdout, _ = _run(capsys, "--inspect-model", _model(tmp_path, "b"))
    assert "estado: auto_detected" in stdout and "modo de inserção: auto" in stdout
    assert "blocos que o modo automático removeria (9):" in stdout
    assert "  3          parágrafo  Normal                   '1. Quanto vale 1 + 1?'" in stdout
    assert "aviso: 9 bloco(s) de questões de exemplo do modelo" in stdout


def test_inspect_model_shows_the_message_and_candidates_when_the_user_must_act(tmp_path, capsys):
    _, stdout, _ = _run(capsys, "--inspect-model", _model(tmp_path, "g"))
    assert "estado: needs_explicit_marker" in stdout and "(nenhum: o lugar não está decidido)" in stdout
    assert f"mensagem: {md.MESSAGE_NEEDS_EXPLICIT_MARKER}" in stdout
    _, stdout, _ = _run(capsys, "--inspect-model", _model(tmp_path, "c"))
    assert "estado: needs_user_mark" in stdout and "candidatos (para --insert-at):" in stdout and "1/0/0/0" in stdout


def test_inspect_model_warns_about_fonts_without_a_free_equivalent(tmp_path, capsys):
    document = docx.Document()
    document.add_paragraph().add_run("x").font.name = "Comic Sans MS"
    document.add_paragraph("{{QUESTOES}}")
    model = tmp_path / "fonte.docx"
    document.save(str(model))
    _, stdout, _ = _run(capsys, "--inspect-model", model)
    assert "  Comic Sans MS -> sem equivalente livre no LibreOffice embutido" in stdout
    assert "aviso: a fonte 'Comic Sans MS' do modelo não tem equivalente livre" in stdout


def test_inspect_model_reports_errors_and_macros(tmp_path, capsys):
    code, stdout, _ = _run(capsys, "--inspect-model", tmp_path / "nao_existe.docx")
    assert code == EXIT_ERROR and "erro: modelo não encontrado" in stdout
    import zipfile

    model = Path(_model(tmp_path, "a"))
    with zipfile.ZipFile(model, "a") as package:
        package.writestr("word/vbaProject.bin", b"x")
    _, stdout, _ = _run(capsys, "--inspect-model", model)
    assert "aviso: o modelo tem macros, que não são preservadas" in stdout


def test_the_read_only_options_take_no_input_and_cannot_be_combined(tmp_path, capsys):
    model = _model(tmp_path, "a")
    for argv in (["--inspect-model", model, str(TXT)], ["--list-model-blocks", model, str(TXT)],
                 ["--inspect-model", model, "--list-model-blocks", model]):
        with pytest.raises(SystemExit) as exit_info:
            main(argv)
        assert exit_info.value.code == 2
    capsys.readouterr()


def test_an_input_is_still_required_without_the_read_only_options(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([])
    assert exit_info.value.code == 2 and "ARQUIVO é obrigatório" in capsys.readouterr().err


def test_without_model_options_the_old_behaviour_is_untouched(tmp_path, capsys):
    out = tmp_path / "plain.docx"
    code, _, stderr = _run(capsys, TXT, "--output-docx", out)
    assert code == EXIT_OK and "(1 coluna)" in stderr and "estilo das questões" not in stderr
    assert docx.Document(str(out)).sections[0].header.paragraphs[0].text == ""


def test_the_pdf_output_with_a_model(tmp_path, capsys):
    from exercise_formatter.output import pdf_writer

    try:
        pdf_writer.require_soffice()
    except ImportError:
        pytest.skip("o LibreOffice não está disponível")
    out = tmp_path / "prova.pdf"
    code, _, stderr = _run(capsys, TXT, "--model", _model(tmp_path, "a"), "--output-pdf", out, "--field", "cidade=Recife")
    assert code == EXIT_OK and out.read_bytes().startswith(b"%PDF-") and "estilo das questões" in stderr
