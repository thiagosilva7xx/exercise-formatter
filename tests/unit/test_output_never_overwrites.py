"""A saída nunca sobrescreve a entrada **nem o modelo** (CLI e janela), e duas provas de mesmo nome em pastas diferentes
não colidem na saída (o JSON de uma não sobrescreve o da outra, e cada saída fica amarrada ao documento dela)."""

import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")

from exercise_formatter.cli import EXIT_ERROR, main  # noqa: E402
from exercise_formatter.gui_config import ConfigStore, ModelLibrary  # noqa: E402
from exercise_formatter.gui_controller import Controller, UserError, run_inspection  # noqa: E402
from exercise_formatter.pipeline.json_export import to_json  # noqa: E402
from exercise_formatter.pipeline.output_paths import same_file  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
import model_builders as mb  # noqa: E402

VALID = FIXTURES / "txt" / "prova_completa_dot.txt"
OTHER = FIXTURES / "txt" / "prova_discursiva.txt"




@pytest.mark.parametrize("flag", ["--output-docx", "--output-pdf"])
def test_cli_refuses_an_output_over_the_model(tmp_path, capsys, flag):
    model = mb.build_model_b(tmp_path / "modelo.docx")
    before = model.read_bytes()

    code = main([str(VALID), flag, str(model), "--model", str(model)])

    assert code == EXIT_ERROR
    assert "o arquivo de saída é o mesmo do modelo" in capsys.readouterr().err
    assert model.read_bytes() == before


def test_cli_refuses_the_model_written_another_way(tmp_path, capsys):
    model = mb.build_model_b(tmp_path / "modelo.docx")
    before = model.read_bytes()

    code = main([str(VALID), "--output-docx", str(tmp_path / "." / "modelo.docx"), "--model", str(model)])

    assert code == EXIT_ERROR and "mesmo do modelo" in capsys.readouterr().err
    assert model.read_bytes() == before


def test_cli_still_writes_to_another_path_with_a_model(tmp_path):
    model = mb.build_model_b(tmp_path / "modelo.docx")
    target = tmp_path / "saida.docx"
    assert main([str(VALID), "--output-docx", str(target), "--model", str(model)]) == 0 and target.exists()


def test_same_file_compares_existing_files_by_identity_and_missing_ones_by_normalized_path(tmp_path):
    first = tmp_path / "a.docx"
    first.write_bytes(b"x")
    assert same_file(first, tmp_path / "." / "a.docx") and not same_file(first, tmp_path / "b.docx")
    assert same_file(tmp_path / "novo.docx", tmp_path / "x" / ".." / "novo.docx")
    if sys.platform == "win32":
        assert same_file(tmp_path / "Novo.docx", tmp_path / "novo.DOCX")




def _controller(tmp_path) -> Controller:
    return Controller(ConfigStore(tmp_path / "cfg"), ModelLibrary(tmp_path / "cfg" / "modelos"), today=date(2026, 3, 9))


def test_the_window_refuses_to_overwrite_the_model(tmp_path):
    controller = _controller(tmp_path)
    controller.load_file(VALID)
    out = tmp_path / "saida"
    out.mkdir()
    model = mb.build_model_b(out / "prova_completa_dot_formatado.docx")
    before = model.read_bytes()
    controller.set_model(model)
    controller.accept_inspection(run_inspection(model, controller.model.mark))
    controller.options.output_dir = str(out)
    controller.options.pdf = controller.options.json = False

    with pytest.raises(UserError) as error:
        controller.generate()

    assert error.value.title == "Não foi possível gerar" and "o mesmo do modelo" in error.value.message
    assert model.read_bytes() == before




def _two_same_named(tmp_path) -> tuple[Path, Path]:
    one, other = tmp_path / "a" / "prova.txt", tmp_path / "b" / "prova.txt"
    for path, source in ((one, VALID), (other, OTHER)):
        path.parent.mkdir()
        shutil.copyfile(source, path)
    return one, other


def test_two_sources_with_the_same_name_get_distinct_json_names_in_document_order(tmp_path):
    one, other = _two_same_named(tmp_path)
    controller = _controller(tmp_path)
    controller.load_file(one)
    controller.load_file(other)
    controller.options.output_dir = str(tmp_path / "saida")
    controller.options.word = controller.options.pdf = False
    controller.options.json = True

    names = [Path(f.path).name for f in controller.planned_files()]
    assert names == ["prova.json", "prova_2.json"]
    assert names == [Path(f.path).name for f in controller.planned_files()]


def test_each_json_is_the_one_of_its_own_document(tmp_path):
    one, other = _two_same_named(tmp_path)
    controller = _controller(tmp_path)
    controller.load_file(one)
    controller.load_file(other)
    out = tmp_path / "saida"
    controller.options.output_dir = str(out)
    controller.options.word = controller.options.pdf = False
    controller.options.json = True

    result = controller.generate()

    assert [Path(f.path).name for f in result.files] == ["prova.json", "prova_2.json"]
    assert (out / "prova.json").read_text(encoding="utf-8") == to_json(run_file(one)) + "\n"
    assert (out / "prova_2.json").read_text(encoding="utf-8") == to_json(run_file(other)) + "\n"


def test_a_suffixed_name_never_collides_with_a_source_that_already_has_it(tmp_path):
    one, other = _two_same_named(tmp_path)
    third = tmp_path / "c" / "prova_2.txt"
    third.parent.mkdir()
    shutil.copyfile(VALID, third)
    controller = _controller(tmp_path)
    for path in (one, other, third):
        controller.load_file(path)
    controller.options.output_dir = str(tmp_path / "saida")
    controller.options.word = controller.options.pdf = False
    controller.options.json = True

    names = [Path(f.path).name for f in controller.planned_files()]
    assert len(set(names)) == 3 and names[0] == "prova.json"
