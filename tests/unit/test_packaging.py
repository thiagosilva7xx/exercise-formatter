"""A ferramenta de empacotamento (``packaging/``): a redução do LibreOffice e
o pós-build do onedir.

Nada aqui exige o LibreOffice: a conversão é substituída por um stub que
"quebra" ou "muda o PDF" conforme falte um arquivo da árvore falsa. O que se
prova é a lógica — o que sai, o que volta, o que nunca pode sair — e as
garantias de que o arquivo único **nunca** recebe o LibreOffice.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from exercise_formatter.pipeline import agpl_3_0, third_party

ROOT = Path(__file__).parent.parent.parent
PACKAGING = ROOT / "packaging"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, PACKAGING / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


lo = _load("packaging_libreoffice_under_test", "libreoffice.py")


def _touch(base: Path, *paths: str) -> None:
    for path in paths:
        file = base / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"x" * 10)


def _exists(base: Path, *paths: str) -> list[bool]:
    return [(base / p).exists() for p in paths]




def test_a_pattern_matches_the_last_component_inside_its_folder(tmp_path):
    _touch(tmp_path, "share/extensions/dict-pt/a", "share/extensions/dict-en/b", "share/other/c")
    group = lo.Group("dicionários", ("share/extensions/*",), "teste")

    found = lo.expand(tmp_path, group)

    assert [p.name for p in found] == ["dict-en", "dict-pt"]


def test_keep_leaves_the_matching_names(tmp_path):
    _touch(tmp_path, "program/resource/pt/a", "program/resource/de/b", "program/resource/common/c")
    group = lo.Group("idiomas", ("program/resource/*",), "teste", keep=("common",))

    assert [p.name for p in lo.expand(tmp_path, group)] == ["de", "pt"]


def test_a_missing_folder_is_no_match_and_not_an_error(tmp_path):
    assert lo.expand(tmp_path, lo.Group("g", ("nao/existe/*",), "teste")) == []


def test_remove_moves_to_the_backup_and_restore_brings_it_back(tmp_path):
    tree, backup = tmp_path / "arvore", tmp_path / "backup"
    _touch(tree, "share/gallery/a.png", "share/gallery/sub/b.png", "program/keep.dll")
    group = lo.Group("galeria", ("share/gallery",), "teste")

    items = lo.apply_group(tree, group, backup)

    assert _exists(tree, "share/gallery", "program/keep.dll") == [False, True]
    assert (backup / "share/gallery/sub/b.png").exists()
    lo.restore_group(tree, items, backup)
    assert _exists(tree, "share/gallery/a.png", "share/gallery/sub/b.png") == [True, True]
    assert not (backup / "share/gallery").exists()


@pytest.mark.parametrize("pattern", ["LICENSE.html", "license.txt", "NOTICE", "*"])
def test_a_group_that_would_remove_a_license_is_refused(tmp_path, pattern):
    tree = tmp_path / "arvore"
    _touch(tree, "LICENSE.html", "license.txt", "NOTICE", "program/x.dll")

    with pytest.raises(lo.ReductionError, match="licença"):
        lo.apply_group(tree, lo.Group("ruim", (pattern,), "teste"), tmp_path / "backup")

    assert all(_exists(tree, "LICENSE.html", "license.txt", "NOTICE"))




def test_group_names_are_unique_and_documented():
    names = [g.name for g in lo.GROUPS]

    assert len(names) == len(set(names))
    assert all(g.why.strip() and g.patterns for g in lo.GROUPS)


def test_patterns_are_relative_and_stay_inside_the_tree():
    for group in lo.GROUPS:
        for pattern in group.patterns:
            assert not pattern.startswith(("/", "\\")) and ":" not in pattern, pattern
            assert ".." not in pattern.split("/"), pattern


def _fake_full_tree(base: Path) -> None:
    _touch(
        base,
        "LICENSE.html", "license.txt", "NOTICE", "LO.msi",
        "program/soffice.exe", "program/mergedlo.dll", "program/swlo.dll", "program/smlo.dll",
        "program/resource/common/x.mo", "program/resource/pt_BR/x.mo", "program/resource/de/x.mo",
        "share/fonts/truetype/Caladea-Regular.ttf", "share/fonts/truetype/Carlito-Regular.ttf",
        "share/fonts/truetype/opens___.ttf", "share/fonts/truetype/Amiri-Regular.ttf",
        "share/registry/main.xcd", "share/registry/writer.xcd", "share/registry/res/en-US.xcd",
        "share/registry/res/pt-BR.xcd", "share/registry/res/de.xcd",
        "share/config/soffice.cfg/modules/swriter/x", "share/config/soffice.cfg/modules/scalc/x",
    )
    for path in lo.KEPT:
        if " " not in path and "," not in path:
            _touch(base, path if "." in path.rsplit("/", 1)[-1] else path + "/arquivo")


def test_no_real_group_touches_a_license(tmp_path):
    _fake_full_tree(tmp_path)

    for group in lo.GROUPS:
        removed = {p.name for p in lo.expand(tmp_path, group) if p.parent == tmp_path}
        assert not removed & set(lo.PROTECTED), group.name


def test_what_is_documented_as_not_removable_is_never_removed(tmp_path):

    _fake_full_tree(tmp_path)
    removed = set()
    for group in lo.GROUPS:
        removed |= {str(p.relative_to(tmp_path)).replace("\\", "/") for p in lo.expand(tmp_path, group)}

    for path in lo.KEPT:
        if " " in path or "," in path:
            continue
        assert not any(r == path or path.startswith(r + "/") for r in removed), path


def test_the_latin_fonts_and_the_math_symbols_stay(tmp_path):
    _fake_full_tree(tmp_path)
    removed = {p.name for g in lo.GROUPS for p in lo.expand(tmp_path, g)}

    assert {"Caladea-Regular.ttf", "Carlito-Regular.ttf", "opens___.ttf"}.isdisjoint(removed)
    assert "Amiri-Regular.ttf" in removed
    assert "common" not in removed




def _sig(**changes):
    base = {"pages": 2, "text": "aaa", "chars": 100, "fonts": ["Cambria"], "kb": 200.0}
    base.update(changes)
    return {"doc": base}


def test_equal_signatures_have_no_differences():
    assert lo.compare(_sig(), _sig()) == []


@pytest.mark.parametrize(
    "change,fragment",
    [
        ({"pages": 3}, "páginas 2 -> 3"),
        ({"text": "bbb", "chars": 90}, "texto diferente"),
        ({"fonts": ["Cambria", "SegoeUI"]}, "fontes"),
        ({"kb": 260.0}, "PDF de 200 para 260 KB"),
    ],
)
def test_each_kind_of_difference_is_reported(change, fragment):
    (difference,) = lo.compare(_sig(), _sig(**change))

    assert fragment in difference


def test_a_small_size_change_is_tolerated():
    assert lo.compare(_sig(), _sig(kb=205.0)) == []




@pytest.fixture
def stub_conversion(monkeypatch):

    def convert_all(soffice, documents, out_dir, timeout=150):
        tree = soffice.parent.parent
        if not (tree / "program" / "essential.dll").exists():
            return "doc: DLL não encontrada"
        fonts = ["Cambria"] if (tree / "share" / "config" / "font.cfg").exists() else ["SegoeUI"]
        return {"doc": {"pages": 1, "text": "t", "chars": 1, "fonts": fonts, "kb": 10.0}}

    monkeypatch.setattr(lo, "convert_all", convert_all)


def _reduction_tree(base: Path) -> Path:
    tree = base / "completa"
    _touch(
        tree,
        "LICENSE.html", "license.txt", "NOTICE", "program/soffice.exe", "program/essential.dll",
        "share/config/font.cfg", "share/junk/a", "share/junk2/b",
    )
    return tree


GROUPS = (
    lo.Group("lixo", ("share/junk",), "sai sem problema"),
    lo.Group("essencial", ("program/essential.dll",), "quebra a conversão"),
    lo.Group("fonte", ("share/config/font.cfg",), "muda o PDF"),
    lo.Group("mais lixo", ("share/junk2",), "sai sem problema"),
    lo.Group("nada", ("share/nao_existe",), "não casa"),
)


def test_a_group_that_passes_stays_removed_and_one_that_fails_comes_back(tmp_path, stub_conversion):
    full = _reduction_tree(tmp_path)

    report = lo.reduce_tree(
        full, tmp_path / "reduzida", [tmp_path / "doc.docx"], tmp_path / "trabalho",
        groups=GROUPS, log=lambda text: None,
    )

    reduced = tmp_path / "reduzida"
    assert _exists(reduced, "share/junk", "share/junk2") == [False, False]
    assert _exists(reduced, "program/essential.dll", "share/config/font.cfg") == [True, True]
    assert [(r.name, r.kept_out) for r in report.results] == [
        ("lixo", True), ("essencial", False), ("fonte", False), ("mais lixo", True), ("nada", False),
    ]


def test_the_reason_a_group_was_reverted_is_reported(tmp_path, stub_conversion):
    full = _reduction_tree(tmp_path)

    report = lo.reduce_tree(
        full, tmp_path / "reduzida", [tmp_path / "doc.docx"], tmp_path / "trabalho",
        groups=GROUPS, log=lambda text: None,
    )

    assert any("'essencial' foi revertido: doc: DLL não encontrada" in w for w in report.warnings)
    assert any("'fonte' foi revertido" in w and "fontes" in w for w in report.warnings)


def test_the_full_tree_is_never_touched(tmp_path, stub_conversion):
    full = _reduction_tree(tmp_path)
    before = sorted(str(p.relative_to(full)) for p in full.rglob("*"))

    lo.reduce_tree(
        full, tmp_path / "reduzida", [tmp_path / "doc.docx"], tmp_path / "trabalho",
        groups=GROUPS, log=lambda text: None,
    )

    assert sorted(str(p.relative_to(full)) for p in full.rglob("*")) == before


def test_the_license_files_survive_a_whole_reduction(tmp_path, stub_conversion):
    full = _reduction_tree(tmp_path)

    lo.reduce_tree(
        full, tmp_path / "reduzida", [tmp_path / "doc.docx"], tmp_path / "trabalho",
        groups=GROUPS, log=lambda text: None,
    )

    assert all(_exists(tmp_path / "reduzida", "LICENSE.html", "license.txt", "NOTICE"))


def test_fast_mode_tests_once_at_the_end_and_fails_if_the_result_is_broken(tmp_path, stub_conversion):
    full = _reduction_tree(tmp_path)

    with pytest.raises(lo.ReductionError, match="teste final"):
        lo.reduce_tree(
            full, tmp_path / "reduzida", [tmp_path / "doc.docx"], tmp_path / "trabalho",
            groups=GROUPS, fast=True, log=lambda text: None,
        )


def test_a_reference_that_does_not_convert_stops_the_tool(tmp_path, monkeypatch):

    monkeypatch.setattr(lo, "convert_all", lambda *a, **k: "doc: quebrou")
    full = _reduction_tree(tmp_path)

    with pytest.raises(lo.ReductionError, match="referência"):
        lo.reduce_tree(full, tmp_path / "reduzida", [], tmp_path / "trabalho", groups=GROUPS, log=print)


def test_the_result_is_checked_against_the_lock():
    lock = {"version": "1.2.3.4", "reduced": {"files": 10, "bytes": 100}}

    assert lo.check_against_lock(lo.Report(files=10, bytes=100), lock) == []
    (warning,) = lo.check_against_lock(lo.Report(files=11, bytes=100), lock)
    assert "11 arquivos" in warning and "1.2.3.4" in warning




def test_a_wrong_installer_hash_is_a_warning(tmp_path):
    msi = tmp_path / "x.msi"
    msi.write_bytes(b"nao e o instalador")
    lock = {"msi": {"sha256": "0" * 64, "signer": "The Document Foundation"}}

    warnings = lo.verify_msi(msi, lock)

    assert any("SHA-256" in w for w in warnings)


def test_the_right_hash_passes_the_hash_check(tmp_path):
    msi = tmp_path / "x.msi"
    msi.write_bytes(b"conteudo")
    lock = {"msi": {"sha256": lo.sha256_of(msi), "signer": "The Document Foundation"}}

    assert not any("SHA-256" in w for w in lo.verify_msi(msi, lock))


def test_the_lock_is_well_formed():
    lock = lo.load_lock()

    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", lock["version"])
    assert re.fullmatch(r"[0-9a-f]{40}", lock["buildid"])
    assert re.fullmatch(r"[0-9A-F]{64}", lock["msi"]["sha256"])
    assert lock["msi"]["url"].startswith("https://download.documentfoundation.org/")
    assert lock["source"]["url"].startswith("https://download.documentfoundation.org/libreoffice/src/")
    assert lock["source"]["tarball"] == f"libreoffice-{lock['version']}.tar.xz"
    assert lock["reduced"]["files"] > 0 and lock["reduced"]["bytes"] > 0


def test_the_notices_file_matches_the_lock():

    from exercise_formatter.pipeline.third_party import NOTICES as notices

    lock = lo.load_lock()

    assert lock["version"] in notices
    assert lock["buildid"] in notices
    assert lock["source"]["url"] in notices
    assert lock["source"]["tarball"] in notices
    for term in ("MPL", "OFL", "LICENSE.html", "license.txt", "NOTICE"):
        assert term in notices


def test_the_notices_say_the_program_is_not_libreoffice():

    from exercise_formatter.pipeline.third_party import NOTICES as notices

    assert "NÃO é o LibreOffice" in notices
    assert "is not LibreOffice" in " ".join(notices.split())


def test_the_test_documents_cover_equation_image_and_both_column_layouts(tmp_path):
    pytest.importorskip("docx")

    documents = lo.build_test_documents(tmp_path)

    names = {d.name for d in documents}
    assert len(documents) == len(lo.TEST_FIXTURES) * 2
    assert {"test_math_1col.docx", "test_math_2col.docx", "test_images_2col.docx"} <= names




def _fake_libreoffice(base: Path, fonts: str = "share/fonts/truetype") -> Path:
    tree = base / "lo"
    _touch(
        tree, "LICENSE.html", "license.txt", "NOTICE", "program/soffice.exe", "program/a.dll",
        f"{fonts}/Caladea-Regular.ttf", f"{fonts}/Rubik-Regular.ttf",
        *(f"System64/{name}" for name in lo.VC_RUNTIME_REQUIRED),
    )
    return tree




def test_the_fonts_are_moved_not_copied(tmp_path):
    tree = _fake_libreoffice(tmp_path, fonts="Fonts")
    (tree / "Fonts" / "Rubik-Regular.ttf").write_bytes(b"rubik")
    before = lo.tree_size(tree)

    assert lo.relocate_fonts(tree) == 2

    assert not (tree / "Fonts").exists()
    assert (tree / "share/fonts/truetype/Rubik-Regular.ttf").read_bytes() == b"rubik"
    assert (tree / "share/fonts/truetype/Caladea-Regular.ttf").is_file()
    assert lo.tree_size(tree) == before


def test_relocating_an_arranged_tree_moves_nothing(tmp_path):
    tree = _fake_libreoffice(tmp_path)
    before = lo.tree_size(tree)

    assert lo.relocate_fonts(tree) == 0
    assert lo.tree_size(tree) == before


def test_relocating_never_overwrites_a_font(tmp_path):
    tree = _fake_libreoffice(tmp_path, fonts="Fonts")
    _touch(tree, "share/fonts/truetype/Rubik-Regular.ttf")

    with pytest.raises(lo.ReductionError, match="Rubik-Regular.ttf"):
        lo.relocate_fonts(tree)
    assert (tree / "Fonts" / "Rubik-Regular.ttf").is_file()


def test_relocating_refuses_a_fonts_folder_with_subfolders(tmp_path):
    tree = _fake_libreoffice(tmp_path, fonts="Fonts")
    _touch(tree, "Fonts/sub/estranho.ttf")

    with pytest.raises(lo.ReductionError, match="subpastas"):
        lo.relocate_fonts(tree)


@pytest.mark.parametrize("fonts", ["Fonts", "outra/pasta"])
def test_a_copy_with_the_fonts_out_of_place_is_not_installed(tmp_path, fonts):
    onedir, tree = _fake_onedir(tmp_path), _fake_libreoffice(tmp_path, fonts=fonts)
    notices = tmp_path / "n.txt"
    notices.write_text("x", encoding="utf-8")

    with pytest.raises(lo.ReductionError, match="share/fonts/truetype"):
        lo.install_into_onedir(onedir, tree, notices)
    assert not (onedir / "libreoffice").exists()


def test_the_libreoffice_build_moves_the_fonts_before_the_reference_conversion(tmp_path, monkeypatch):

    seen = {}

    def extract(msi, target):
        _fake_libreoffice(target.parent, fonts="Fonts").rename(target)

    def reduce(full, reduced, documents, work, fast=False, log=print):
        seen["fonts"] = sorted(p.name for p in (full / "share/fonts/truetype").iterdir())
        seen["old"] = (full / "Fonts").exists()
        reduced.mkdir(parents=True)
        return lo.Report()

    monkeypatch.setattr(lo, "verify_msi", lambda msi, lock: [])
    monkeypatch.setattr(lo, "administrative_install", extract)
    monkeypatch.setattr(lo, "build_test_documents", lambda folder, extra: [])
    monkeypatch.setattr(lo, "reduce_tree", reduce)
    monkeypatch.setattr(lo, "write_manifest", lambda *args: None)
    monkeypatch.setattr(lo, "check_against_lock", lambda report, lock: [])

    lo.build_libreoffice(tmp_path / "x.msi", tmp_path / "saida" / "libreoffice", tmp_path / "work", log=lambda m: None)

    assert seen == {"fonts": ["Caladea-Regular.ttf", "Rubik-Regular.ttf"], "old": False}


def _fake_onedir(base: Path) -> Path:
    onedir = base / "Provarq"
    _touch(onedir, "Provarq.exe", "_internal/base_library.zip")
    return onedir


def test_the_copy_goes_next_to_the_executable_with_the_notices(tmp_path):
    onedir, tree = _fake_onedir(tmp_path), _fake_libreoffice(tmp_path)
    notices = tmp_path / "THIRD_PARTY_NOTICES.txt"
    notices.write_text("avisos", encoding="utf-8")

    lo.install_into_onedir(onedir, tree, notices)

    assert (onedir / "libreoffice" / "program" / "soffice.exe").is_file()
    assert all(_exists(onedir / "libreoffice", "LICENSE.html", "license.txt", "NOTICE"))
    assert (onedir / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8") == "avisos"
    files, size = lo.tree_size(tree)
    added = len(lo.VC_RUNTIME_REQUIRED)
    assert lo.tree_size(onedir / "libreoffice") == (files + added, size + 10 * added)
    assert all((onedir / "libreoffice" / "program" / name).is_file() for name in lo.VC_RUNTIME_REQUIRED)


def test_an_old_copy_is_replaced_not_merged(tmp_path):
    onedir, tree = _fake_onedir(tmp_path), _fake_libreoffice(tmp_path)
    _touch(onedir, "libreoffice/antigo/sobra.dll")
    notices = tmp_path / "n.txt"
    notices.write_text("x", encoding="utf-8")

    lo.install_into_onedir(onedir, tree, notices)

    assert not (onedir / "libreoffice" / "antigo").exists()


def test_only_a_folder_with_the_executable_is_an_onedir(tmp_path):
    tree = _fake_libreoffice(tmp_path)
    notices = tmp_path / "n.txt"
    notices.write_text("x", encoding="utf-8")
    onefile = tmp_path / "Provarq.exe"
    onefile.write_bytes(b"x")
    vazia = tmp_path / "vazia"
    vazia.mkdir()

    for alvo in (onefile, vazia, tmp_path / "nao_existe"):
        with pytest.raises(lo.ReductionError, match="onedir"):
            lo.install_into_onedir(alvo, tree, notices)

    assert not (tmp_path / "libreoffice").exists()


def test_a_copy_without_a_license_is_refused(tmp_path):
    onedir, tree = _fake_onedir(tmp_path), _fake_libreoffice(tmp_path)
    (tree / "NOTICE").unlink()
    notices = tmp_path / "n.txt"
    notices.write_text("x", encoding="utf-8")

    with pytest.raises(lo.ReductionError, match="NOTICE"):
        lo.install_into_onedir(onedir, tree, notices)

    assert not (onedir / "libreoffice").exists()


def test_a_folder_that_is_not_libreoffice_is_refused(tmp_path):
    onedir = _fake_onedir(tmp_path)
    notices = tmp_path / "n.txt"
    notices.write_text("x", encoding="utf-8")
    (tmp_path / "outra").mkdir()

    with pytest.raises(lo.ReductionError, match="soffice"):
        lo.install_into_onedir(onedir, tmp_path / "outra", notices)




build = _load("packaging_build_under_test", "build.py")


@pytest.mark.parametrize("kind", ["onedir", "onefile"])
def test_the_pyinstaller_command_has_no_add_data(kind):

    command = build.pyinstaller_command(kind)

    assert f"--{kind}" in command
    assert not any("add-data" in part or "add-binary" in part or "libreoffice" in part.lower() for part in command)
    assert command[command.index("--distpath") + 1] == f"dist/{kind}"


@pytest.mark.parametrize("kind", ["onedir", "onefile"])
def test_the_pyinstaller_command_excludes_packages_the_program_does_not_import(kind):
    command = build.pyinstaller_command(kind)

    excluded = {command[i + 1] for i, part in enumerate(command) if part == "--exclude-module"}
    assert excluded == {"numpy", "fontTools", "charset_normalizer"}
    assert command[-1] == "src/exercise_formatter/gui.py"


def test_an_unknown_build_kind_is_an_error():
    with pytest.raises(ValueError):
        build.pyinstaller_command("onefolder")


def test_the_onefile_build_never_installs_libreoffice(tmp_path, monkeypatch, capsys):
    executable = tmp_path / "dist" / "onefile" / "Provarq.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"x" * 100)
    _touch(executable.parent, "libreoffice/program/soffice.exe")
    monkeypatch.setattr(build, "ONEFILE", executable)
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: calls.append(kind))
    monkeypatch.setattr(
        build.lo, "install_into_onedir", lambda *a, **k: pytest.fail("o onefile não recebe o LibreOffice")
    )
    calls = []

    assert build.main(["onefile"]) == 0

    assert calls == ["onefile"]
    assert not (executable.parent / "libreoffice").exists()


def test_the_onedir_build_needs_the_reduced_copy_first(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(build, "LIBREOFFICE_OUTPUT", tmp_path / "nao_existe")
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: pytest.fail("não devia construir"))

    assert build.main(["onedir"]) == 1

    assert "python packaging/build.py libreoffice" in capsys.readouterr().err


@pytest.mark.parametrize("fonts", ["share/fonts/truetype", "Fonts"])
def test_the_onedir_build_installs_the_copy_and_runs_the_smoke_test(tmp_path, monkeypatch, capsys, fonts):

    tree, onedir = _fake_libreoffice(tmp_path, fonts=fonts), _fake_onedir(tmp_path)
    monkeypatch.setattr(build, "LIBREOFFICE_OUTPUT", tree)
    monkeypatch.setattr(build, "ONEDIR", onedir)
    monkeypatch.setattr(build, "NOTICES", tmp_path / "build" / "THIRD_PARTY_NOTICES.txt")
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: None)
    smoke = []
    monkeypatch.setattr(build.lo, "smoke_test", lambda folder, lock: smoke.append(folder) or "LibreOffice 26.8.0.3")

    assert build.main(["onedir"]) == 0

    assert (onedir / "libreoffice" / "program" / "soffice.exe").is_file()
    assert (onedir / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8") == third_party.NOTICES
    assert (onedir / "LICENSE-AGPL-3.0.txt").read_text(encoding="utf-8") == agpl_3_0.TEXT
    assert smoke == [onedir]
    assert (onedir / "libreoffice/share/fonts/truetype/Rubik-Regular.ttf").is_file()
    assert not (onedir / "libreoffice/Fonts").exists()
    output = capsys.readouterr()
    assert "onedir pronto" in output.out
    assert "https://github.com/thiagosilva7xx/exercise-formatter" in (onedir / "THIRD_PARTY_NOTICES.txt").read_text(
        encoding="utf-8"
    )
    assert "marcador" not in output.err


def test_the_build_warns_while_the_source_url_is_a_placeholder(tmp_path, monkeypatch, capsys):

    monkeypatch.setattr(build.third_party, "PROJECT_SOURCE_URL", "<ENDEREÇO - PREENCHER>")
    build.warn_if_source_url_is_a_placeholder()
    assert "marcador" in capsys.readouterr().err
    build.write_notices(tmp_path / "avisos.txt")
    assert "marcador" in capsys.readouterr().err

    monkeypatch.setattr(build.third_party, "PROJECT_SOURCE_URL", "https://github.com/thiagosilva7xx/exercise-formatter")
    build.warn_if_source_url_is_a_placeholder()
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("kind", ["onedir", "onefile"])
def test_a_release_build_refuses_a_placeholder_source_url_before_building_anything(tmp_path, monkeypatch, capsys, kind):
    monkeypatch.setattr(build.third_party, "PROJECT_SOURCE_URL", "<ENDEREÇO - PREENCHER>")
    monkeypatch.setattr(build, "LIBREOFFICE_OUTPUT", _fake_libreoffice(tmp_path))
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: pytest.fail("um build de lançamento não devia começar"))

    assert build.main([kind, "--release"]) == 1

    err = capsys.readouterr().err
    assert err.startswith("erro:") and "PROJECT_SOURCE_URL" in err and "--release" in err


def test_without_the_release_flag_a_placeholder_is_still_only_a_warning(tmp_path, monkeypatch, capsys):
    executable = tmp_path / "dist" / "onefile" / "Provarq.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"x" * 100)
    monkeypatch.setattr(build, "ONEFILE", executable)
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: None)
    monkeypatch.setattr(build.third_party, "PROJECT_SOURCE_URL", "<ENDEREÇO - PREENCHER>")

    assert build.main(["onefile"]) == 0

    assert "marcador" in capsys.readouterr().err


def test_a_release_build_with_a_real_source_url_goes_on(tmp_path, monkeypatch):
    executable = tmp_path / "dist" / "onefile" / "Provarq.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"x" * 100)
    calls = []
    monkeypatch.setattr(build, "ONEFILE", executable)
    monkeypatch.setattr(build, "run_pyinstaller", lambda kind: calls.append(kind))

    assert build.main(["onefile", "--release"]) == 0 and calls == ["onefile"]


def test_the_lock_file_is_valid_json_with_the_documented_keys():
    lock = json.loads((PACKAGING / "libreoffice.lock.json").read_text(encoding="utf-8"))

    assert {"version", "buildid", "msi", "source", "reduced"} <= set(lock)




def _stub_build(monkeypatch, verify, installed):

    def extract(msi, target):
        installed.append(msi)
        _fake_libreoffice(target.parent, fonts="Fonts").rename(target)

    def reduce(full, reduced, documents, work, fast=False, log=print):
        reduced.mkdir(parents=True)
        return lo.Report()

    monkeypatch.setattr(lo, "verify_msi", verify)
    monkeypatch.setattr(lo, "administrative_install", extract)
    monkeypatch.setattr(lo, "build_test_documents", lambda folder, extra: [])
    monkeypatch.setattr(lo, "reduce_tree", reduce)
    monkeypatch.setattr(lo, "write_manifest", lambda *args: None)
    monkeypatch.setattr(lo, "check_against_lock", lambda report, lock: [])


def _run_build(tmp_path, **kwargs):
    return lo.build_libreoffice(
        tmp_path / "x.msi", tmp_path / "saida" / "libreoffice", tmp_path / "work", log=lambda m: None, **kwargs
    )


def test_a_hash_that_differs_from_the_lock_aborts_before_any_msiexec(tmp_path, monkeypatch):
    installed = []
    _stub_build(monkeypatch, lambda msi, lock: ["o SHA-256 do instalador (AAAA) não é o do lock (BBBB)"], installed)

    with pytest.raises(lo.ReductionError, match="não foi verificado") as error:
        _run_build(tmp_path)

    assert installed == [] and "--allow-unverified" in str(error.value) and "SHA-256" in str(error.value)
    assert not (tmp_path / "work").exists() and not (tmp_path / "saida").exists()


def test_a_signature_that_is_not_valid_aborts_before_any_msiexec(tmp_path, monkeypatch):

    if lo.os.name != "nt":
        pytest.skip("a assinatura Authenticode só é conferida no Windows")
    msi = tmp_path / "x.msi"
    msi.write_bytes(b"conteudo")
    commands = []

    class Result:
        stdout = "NotSigned|"
        stderr = ""
        returncode = 0

    def fake_run(command, *args, **kwargs):
        commands.append(command[0])
        return Result()

    monkeypatch.setattr(lo.subprocess, "run", fake_run)
    monkeypatch.setattr(lo, "load_lock", lambda path=lo.LOCK_PATH: {"msi": {"sha256": lo.sha256_of(msi), "signer": "The Document Foundation"}})
    installed = []
    monkeypatch.setattr(lo, "administrative_install", lambda msi, target: installed.append(msi))

    with pytest.raises(lo.ReductionError, match="assinatura"):
        lo.build_libreoffice(msi, tmp_path / "saida" / "libreoffice", tmp_path / "work", log=lambda m: None)

    assert commands == ["powershell"] and "msiexec" not in commands and installed == []


def test_a_powershell_that_cannot_run_is_an_unverified_installer_not_a_crash(tmp_path, monkeypatch):
    if lo.os.name != "nt":
        pytest.skip("a assinatura Authenticode só é conferida no Windows")
    msi = tmp_path / "x.msi"
    msi.write_bytes(b"conteudo")

    def fake_run(command, *args, **kwargs):
        raise FileNotFoundError("powershell")

    monkeypatch.setattr(lo.subprocess, "run", fake_run)
    warnings = lo.verify_msi(msi, {"msi": {"sha256": lo.sha256_of(msi), "signer": "The Document Foundation"}})
    assert any("assinatura" in w and "não foi possível" in w for w in warnings)


def test_allow_unverified_goes_on_and_records_a_strong_warning(tmp_path, monkeypatch):
    installed = []
    _stub_build(monkeypatch, lambda msi, lock: ["o SHA-256 do instalador (AAAA) não é o do lock (BBBB)"], installed)
    logged = []

    report = lo.build_libreoffice(
        tmp_path / "x.msi", tmp_path / "saida" / "libreoffice", tmp_path / "work", log=logged.append, allow_unverified=True
    )

    assert len(installed) == 1
    (strong, *_) = report.warnings
    assert "NÃO VERIFICADO" in strong and "SHA-256" in strong
    assert any("NÃO VERIFICADO" in line for line in logged)


def test_a_verified_installer_needs_no_flag_and_adds_no_warning(tmp_path, monkeypatch):
    installed = []
    _stub_build(monkeypatch, lambda msi, lock: [], installed)
    report = _run_build(tmp_path)
    assert len(installed) == 1 and not any("VERIFICADO" in w for w in report.warnings)


def test_the_build_command_passes_the_flag_through_and_refuses_without_it(tmp_path, monkeypatch, capsys):
    seen = {}

    def fake_build(msi, output, work, **kwargs):
        seen.update(kwargs)
        return build.lo.Report()

    monkeypatch.setattr(build.lo, "build_libreoffice", fake_build)
    monkeypatch.setattr(build.lo, "load_lock", lambda: {"msi": {"file": "x.msi"}})
    msi = tmp_path / "x.msi"
    msi.write_bytes(b"x")
    build.main(["libreoffice", "--msi", str(msi)])
    assert seen["allow_unverified"] is False
    build.main(["libreoffice", "--msi", str(msi), "--allow-unverified"])
    assert seen["allow_unverified"] is True

    def refusing(msi, output, work, **kwargs):
        raise build.lo.ReductionError("o instalador não foi verificado")

    monkeypatch.setattr(build.lo, "build_libreoffice", refusing)
    assert build.main(["libreoffice", "--msi", str(msi)]) == 1
    assert "não foi verificado" in capsys.readouterr().err




def test_the_vc_runtime_is_copied_from_system64_to_program(tmp_path):
    system64 = {name: name.encode() for name in lo.VC_RUNTIME_DLLS}
    for name, data in system64.items():
        (tmp_path / "System64").mkdir(exist_ok=True)
        (tmp_path / "System64" / name).write_bytes(data)
    (tmp_path / "program").mkdir()
    (tmp_path / "System").mkdir()
    (tmp_path / "System" / "msvcp140.dll").write_bytes(b"32 bits: nao e esta")

    copied = lo.bundle_vc_runtime(tmp_path)

    assert sorted(copied) == sorted(lo.VC_RUNTIME_DLLS)
    for name, data in system64.items():
        assert (tmp_path / "program" / name).read_bytes() == data


def test_the_optional_runtime_dlls_are_copied_only_when_they_exist(tmp_path):
    (tmp_path / "System64").mkdir()
    (tmp_path / "program").mkdir()
    for name in lo.VC_RUNTIME_REQUIRED:
        (tmp_path / "System64" / name).write_bytes(b"x")

    assert sorted(lo.bundle_vc_runtime(tmp_path)) == sorted(lo.VC_RUNTIME_REQUIRED)
    assert not (tmp_path / "program" / "concrt140.dll").exists()


def test_a_missing_required_runtime_dll_stops_the_build(tmp_path):
    (tmp_path / "System64").mkdir()
    (tmp_path / "program").mkdir()
    (tmp_path / "System64" / "msvcp140.dll").write_bytes(b"x")

    with pytest.raises(lo.ReductionError, match="vcruntime140.dll"):
        lo.bundle_vc_runtime(tmp_path)


def test_the_notices_cite_the_microsoft_runtime_for_the_libreoffice_folder():
    notices = third_party.NOTICES
    assert "Microsoft Distributable Code" in notices and r"libreoffice\program" in notices
    assert "msvcp140" in notices and "vcruntime140" in notices
