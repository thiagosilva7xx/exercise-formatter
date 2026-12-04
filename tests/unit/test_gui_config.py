"""Configuração e biblioteca de modelos do usuário (``gui_config``), sem janela."""

import json
import os
import sys
from pathlib import Path

import pytest

from exercise_formatter.gui_config import (
    CONFIG_NAME,
    MAX_RECENTS,
    SCHEMA,
    ConfigStore,
    LibraryError,
    ModelLibrary,
    default_app_dir,
    file_hash,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _store(tmp_path) -> ConfigStore:
    return ConfigStore(tmp_path / "app")




def test_the_default_directory_is_under_appdata(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_app_dir() == tmp_path / "ExerciseFormatter"
    monkeypatch.delenv("APPDATA")
    assert default_app_dir().name == ".exerciseformatter"


def test_a_missing_file_gives_the_defaults_without_a_problem(tmp_path):
    store = _store(tmp_path)
    store.load()
    assert store.data == {"schema": SCHEMA, "recents": [], "prefs": {}, "models": {}} and store.problem is None


def test_the_config_is_saved_with_the_schema_and_read_back(tmp_path):
    store = _store(tmp_path)
    store.add_recent("C:/provas/a.docx")
    store.set_pref("columns", 2)
    store.set_model_entry("abc", fields={"docente": "Ana"})
    assert store.save() and store.writable

    written = json.loads((tmp_path / "app" / CONFIG_NAME).read_text(encoding="utf-8"))
    assert written["schema"] == SCHEMA
    other = _store(tmp_path)
    other.load()
    assert other.recents == ["C:/provas/a.docx"] and other.pref("columns") == 2
    assert other.model_entry("abc") == {"fields": {"docente": "Ana"}} and other.problem is None


def test_a_corrupted_config_is_reset_with_a_reason_and_never_raises(tmp_path):
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / CONFIG_NAME).write_text("{isto nao e json", encoding="utf-8")
    store = _store(tmp_path)
    store.load()
    assert store.recents == [] and "corrompida" in store.problem
    (folder / CONFIG_NAME).write_bytes(b"\xff\xfe\x00\x01")
    store.load()
    assert store.recents == [] and store.problem


@pytest.mark.parametrize("content", ['{"schema": 99, "recents": ["x"]}', "[]", '"texto"', '{"recents": ["x"]}'])
def test_a_config_of_another_schema_or_shape_is_reset(tmp_path, content):
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / CONFIG_NAME).write_text(content, encoding="utf-8")
    store = _store(tmp_path)
    store.load()
    assert store.recents == [] and "outra versão" in store.problem


def test_wrong_types_inside_a_valid_config_are_ignored(tmp_path):
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / CONFIG_NAME).write_text(
        json.dumps({"schema": SCHEMA, "recents": ["ok.docx", 7, None], "prefs": [], "models": "x"}), encoding="utf-8"
    )
    store = _store(tmp_path)
    store.load()
    assert store.recents == ["ok.docx"] and store.data["prefs"] == {} and store.data["models"] == {}
    assert store.model_entry("nada") == {}


def test_a_folder_that_cannot_be_written_does_not_break_anything(tmp_path):
    blocker = tmp_path / "ocupado"
    blocker.write_text("sou um arquivo, não uma pasta", encoding="utf-8")
    store = ConfigStore(blocker / "app")
    store.load()
    store.add_recent("a.docx")
    store.set_pref("word", False)
    assert store.save() is False and store.writable is False
    assert store.recents == ["a.docx"] and store.pref("word") is False
    assert store.problem is None


def test_an_unreadable_config_path_is_a_problem_not_a_crash(tmp_path):
    folder = tmp_path / "app"
    (folder / CONFIG_NAME).mkdir(parents=True)
    store = _store(tmp_path)
    store.load()
    assert store.problem and store.recents == []


def test_the_save_is_atomic_and_leaves_no_temporary_file(tmp_path):
    store = _store(tmp_path)
    store.save()
    store.set_pref("x", 1)
    store.save()
    assert sorted(p.name for p in (tmp_path / "app").iterdir()) == [CONFIG_NAME]


def test_recents_go_to_the_top_without_repeating_and_stop_at_the_limit(tmp_path):
    store = _store(tmp_path)
    for number in range(MAX_RECENTS + 3):
        store.add_recent(f"prova{number}.docx")
    assert len(store.recents) == MAX_RECENTS and store.recents[0] == f"prova{MAX_RECENTS + 2}.docx"
    store.add_recent("prova5.docx")
    assert store.recents[0] == "prova5.docx" and store.recents.count("prova5.docx") == 1
    store.forget_recent("prova5.docx")
    assert "prova5.docx" not in store.recents


def test_a_recent_is_the_same_file_whatever_the_spelling(tmp_path):
    store = _store(tmp_path)
    store.add_recent(str(tmp_path / "a.docx"))
    store.add_recent(str(tmp_path / "x" / ".." / "a.docx"))
    assert len(store.recents) == 1


def test_model_entries_are_set_updated_and_cleared_per_field(tmp_path):
    store = _store(tmp_path)
    store.set_model_entry("h", mark={"path": "3"}, fields={"docente": "Ana"})
    store.set_model_entry("h", mark=None)
    assert store.model_entry("h") == {"fields": {"docente": "Ana"}}
    assert store.model_entry("outro") == {}


def test_the_file_hash_changes_with_the_content(tmp_path):
    first = tmp_path / "a.bin"
    first.write_bytes(b"um")
    second = tmp_path / "b.bin"
    second.write_bytes(b"um")
    assert file_hash(first) == file_hash(second) and len(file_hash(first)) == 64
    second.write_bytes(b"dois")
    assert file_hash(first) != file_hash(second)
    with pytest.raises(OSError):
        file_hash(tmp_path / "nao_existe")




def _model_file(tmp_path, name="meu.docx", content=b"x") -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_adding_copies_the_model_and_leaves_the_original(tmp_path):
    library = ModelLibrary(tmp_path / "modelos")
    original = _model_file(tmp_path, content=b"conteudo")
    model = library.add(original, "Prova do 9º ano")

    assert model.name == "Prova do 9º ano" and model.path.read_bytes() == b"conteudo"
    assert original.read_bytes() == b"conteudo"
    assert [m.name for m in library.list()] == ["Prova do 9º ano"]
    assert library.find("prova do 9º ANO") == model


def test_a_dotx_keeps_its_extension_in_the_library(tmp_path):
    library = ModelLibrary(tmp_path / "modelos")
    model = library.add(_model_file(tmp_path, "modelo.dotx"), "Modelo")
    assert model.path.suffix == ".dotx" and library.list()[0].name == "Modelo"


def test_removing_deletes_only_the_library_copy(tmp_path):
    library = ModelLibrary(tmp_path / "modelos")
    original = _model_file(tmp_path)
    library.add(original, "Modelo")
    library.remove("modelo")
    assert library.list() == [] and original.exists()
    with pytest.raises(LibraryError, match="não está na biblioteca"):
        library.remove("Modelo")


def test_the_library_never_removes_a_file_outside_its_folder(tmp_path):
    library = ModelLibrary(tmp_path / "modelos")
    outside = _model_file(tmp_path, "fora.docx")
    library.add(outside, "Fora")
    library.find = lambda name: type("M", (), {"path": outside})()
    with pytest.raises(LibraryError, match="só as cópias da biblioteca"):
        library.remove("Fora")
    assert outside.exists()


@pytest.mark.parametrize("name", ["", "   ", "...", '<>:"/\\|?*'])
def test_an_unusable_name_is_a_friendly_error(tmp_path, name):
    with pytest.raises(LibraryError, match="dê um nome ao modelo"):
        ModelLibrary(tmp_path / "m").add(_model_file(tmp_path), name)


def test_a_name_with_forbidden_characters_is_cleaned(tmp_path):
    assert ModelLibrary.clean_name('  Prova: 9/A?  ') == "Prova 9 A"
    model = ModelLibrary(tmp_path / "m").add(_model_file(tmp_path), "Prova: 9/A?")
    assert model.path.name == "Prova 9 A.docx"


def test_a_duplicate_name_or_a_wrong_extension_or_a_missing_file_is_an_error(tmp_path):
    library = ModelLibrary(tmp_path / "modelos")
    library.add(_model_file(tmp_path), "Modelo")
    with pytest.raises(LibraryError, match="já existe um modelo chamado 'modelo'"):
        library.add(_model_file(tmp_path, "outro.docx"), "modelo")
    with pytest.raises(LibraryError, match="só modelos .docx ou .dotx"):
        library.add(_model_file(tmp_path, "texto.txt"), "Texto")
    with pytest.raises(LibraryError, match="não foi encontrado"):
        library.add(tmp_path / "nada.docx", "Nada")


def test_an_unwritable_library_is_a_friendly_error_and_listing_still_works(tmp_path):
    blocker = tmp_path / "ocupado"
    blocker.write_text("arquivo", encoding="utf-8")
    library = ModelLibrary(blocker / "modelos")
    assert library.list() == []
    with pytest.raises(LibraryError, match="o arquivo original continua onde estava"):
        library.add(_model_file(tmp_path), "Modelo")


def test_files_that_are_not_models_in_the_folder_are_ignored(tmp_path):
    folder = tmp_path / "modelos"
    folder.mkdir()
    (folder / "nota.txt").write_text("x", encoding="utf-8")
    (folder / "subpasta.docx").mkdir()
    (folder / "B.docx").write_bytes(b"x")
    (folder / "a.DOCX").write_bytes(b"x")
    assert [m.name for m in ModelLibrary(folder).list()] == ["a", "B"]
