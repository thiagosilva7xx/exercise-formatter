"""``--output-pdf`` na CLI: mesmo estilo de ``--output-docx``, combinável com as
outras saídas, com o conversor achado pelo PATH/instalação (contexto de
desenvolvimento), aqui um ``soffice`` de mentira (``fake_soffice``)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402

import exercise_formatter.output.pdf_writer as pdf_writer  # noqa: E402
from exercise_formatter.cli import EXIT_ERROR, EXIT_OK, _build_parser, main  # noqa: E402
from exercise_formatter.output.pdf_writer import unavailable_message  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
VALID = ROOT / "tests" / "fixtures" / "txt" / "prova_completa_dot.txt"
MIXED = ROOT / "tests" / "fixtures" / "docx" / "test_mixed_styles.docx"


@pytest.fixture
def conversor(fake_soffice, monkeypatch):

    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: fake_soffice.path)
    return fake_soffice


@pytest.fixture
def sem_conversor(monkeypatch):
    monkeypatch.setattr(pdf_writer, "find_soffice", lambda **kwargs: None)


def _columns(path) -> str:
    element = docx.Document(str(path)).sections[0]._sectPr
    cols = element.find(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}cols"
    )
    return None if cols is None else cols.get(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}num"
    )


def _body(path) -> str:
    return docx.Document(str(path)).element.body.xml




def test_output_pdf_writes_the_file_and_keeps_stdout_empty(tmp_path, capsys, conversor):
    destino = tmp_path / "prova.pdf"

    codigo = main([str(VALID), "--output-pdf", str(destino)])

    saida = capsys.readouterr()
    assert codigo == EXIT_OK
    assert destino.read_bytes().startswith(b"%PDF-")
    assert saida.out == ""
    assert f"3 exercício(s) gravado(s) em {destino} (1 coluna)" in saida.err


def test_the_pdf_is_the_word_the_generator_writes(tmp_path, conversor):
    word = tmp_path / "prova.docx"

    main([str(MIXED), "--output-docx", str(word)])
    main([str(MIXED), "--output-pdf", str(tmp_path / "prova.pdf")])

    assert _body(conversor.received_docx()) == _body(word)


@pytest.mark.parametrize("colunas", ["1", "2"])
def test_columns_reaches_the_converted_word(tmp_path, conversor, colunas):
    main([str(MIXED), "--output-pdf", str(tmp_path / "p.pdf"), "--columns", colunas])

    assert _columns(conversor.received_docx()) == colunas


def test_the_summary_says_how_many_columns(tmp_path, capsys, conversor):
    main([str(VALID), "--output-pdf", str(tmp_path / "p.pdf"), "--columns", "2"])

    assert "(2 colunas)" in capsys.readouterr().err


def test_columns_is_accepted_with_only_output_pdf(tmp_path, conversor):
    assert main([str(VALID), "--output-pdf", str(tmp_path / "p.pdf"), "--columns", "2"]) == EXIT_OK


def test_columns_alone_is_still_a_usage_error(capsys):
    with pytest.raises(SystemExit) as raised:
        main([str(VALID), "--columns", "2"])

    assert raised.value.code == 2
    assert "--columns só tem efeito com --output-docx ou --output-pdf" in capsys.readouterr().err


def test_it_combines_with_the_other_outputs_in_one_run(tmp_path, capsys, conversor):
    json_path, docx_path, pdf_path = (tmp_path / "r.json", tmp_path / "p.docx", tmp_path / "p.pdf")

    codigo = main(
        [str(VALID), "-o", str(json_path), "--output-docx", str(docx_path), "--output-pdf", str(pdf_path)]
    )

    assert codigo == EXIT_OK
    assert json.loads(json_path.read_text(encoding="utf-8"))["exercise_count"] == 3
    assert docx_path.exists() and pdf_path.read_bytes().startswith(b"%PDF-")
    assert capsys.readouterr().out == ""


def test_each_output_is_independent(tmp_path, conversor):

    main([str(VALID), "-o", str(tmp_path / "r.json"), "--output-pdf", str(tmp_path / "p.pdf")])

    assert sorted(p.suffix for p in tmp_path.iterdir() if p.name in {"r.json", "p.pdf", "p.docx"}) == [
        ".json", ".pdf",
    ]
    assert not (tmp_path / "p.docx").exists()


def test_an_existing_pdf_is_overwritten(tmp_path, conversor):
    destino = tmp_path / "p.pdf"
    destino.write_bytes(b"antigo")

    assert main([str(VALID), "--output-pdf", str(destino)]) == EXIT_OK

    assert destino.read_bytes().startswith(b"%PDF-")




def test_without_a_converter_it_is_a_friendly_error(tmp_path, capsys, sem_conversor):
    destino = tmp_path / "p.pdf"

    codigo = main([str(VALID), "--output-pdf", str(destino)])

    assert codigo == EXIT_ERROR
    assert capsys.readouterr().err == f"erro: {unavailable_message()}\n"
    assert not destino.exists()


def test_the_missing_converter_is_reported_before_anything_is_processed(tmp_path, capsys, sem_conversor):

    json_path = tmp_path / "r.json"

    codigo = main([str(VALID), "-o", str(json_path), "--output-pdf", str(tmp_path / "p.pdf")])

    assert codigo == EXIT_ERROR
    assert not json_path.exists()


def test_a_failed_conversion_is_exit_1_with_the_write_failure_message(tmp_path, capsys, conversor):
    conversor.set_mode("fail")
    destino = tmp_path / "p.pdf"

    codigo = main([str(VALID), "--output-pdf", str(destino)])

    err = capsys.readouterr().err
    assert codigo == EXIT_ERROR
    assert err.startswith(f"erro: não foi possível gravar {destino}: a conversão para PDF falhou")
    assert "código de saída 3" in err and "falha simulada do conversor" in err
    assert "Traceback" not in err
    assert not destino.exists()


def test_the_pdf_cannot_be_the_input(tmp_path, capsys, conversor):
    copia = tmp_path / "prova.docx"
    copia.write_bytes(MIXED.read_bytes())

    codigo = main([str(copia), "--output-pdf", str(copia)])

    assert codigo == EXIT_ERROR
    assert "o arquivo de saída é o mesmo da entrada" in capsys.readouterr().err
    assert copia.read_bytes() == MIXED.read_bytes()


@pytest.mark.parametrize(
    "flags",
    [
        ("--output", "--output-pdf"),
        ("--output-docx", "--output-pdf"),
        ("--output", "--output-docx"),
    ],
)
def test_two_outputs_cannot_be_the_same_file(tmp_path, capsys, conversor, flags):
    alvo = tmp_path / "mesmo.saida"

    codigo = main([str(VALID), flags[0], str(alvo), flags[1], str(alvo)])

    assert codigo == EXIT_ERROR
    assert (
        f"erro: {flags[0]} e {flags[1]} apontam para o mesmo arquivo ({alvo}); "
        "um sobrescreveria o outro"
    ) in capsys.readouterr().err
    assert not alvo.exists()


def test_a_missing_output_folder_is_reported(tmp_path, capsys, conversor):
    codigo = main([str(VALID), "--output-pdf", str(tmp_path / "nao_existe" / "p.pdf")])

    assert codigo == EXIT_ERROR
    assert "o diretório de saída não existe" in capsys.readouterr().err


def test_an_output_folder_is_reported(tmp_path, capsys, conversor):
    codigo = main([str(VALID), "--output-pdf", str(tmp_path)])

    assert codigo == EXIT_ERROR
    assert "o caminho de saída é um diretório" in capsys.readouterr().err




def test_help_documents_the_pdf_option(capsys):
    with pytest.raises(SystemExit) as raised:
        main(["--help"])

    texto = capsys.readouterr().out
    assert raised.value.code == 0
    assert "--output-pdf" in texto and "SAIDA_PDF" in texto
    assert "LibreOffice" in texto
    assert "--output-docx ou --output-pdf" in " ".join(texto.split())


def test_the_pdf_option_is_registered_next_to_the_word_one():
    opcoes = {o for action in _build_parser()._actions for o in action.option_strings}

    assert {"--output-docx", "--output-pdf"} <= opcoes
