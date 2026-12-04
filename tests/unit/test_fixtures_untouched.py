"""A guarda de ``tests/conftest.py`` (``fixtures_stay_untouched``): um arquivo novo, alterado ou apagado na pasta
de fixtures é apontado."""

import os

from conftest import fixture_changes, snapshot_fixtures


def test_the_guard_reports_new_changed_and_deleted_files(tmp_path):
    (tmp_path / "pdf").mkdir()
    (tmp_path / "pdf" / "a.pdf").write_bytes(b"1")
    (tmp_path / "pdf" / "b.pdf").write_bytes(b"22")
    before = snapshot_fixtures(tmp_path)
    assert fixture_changes(before, snapshot_fixtures(tmp_path)) == []

    (tmp_path / "pdf" / "a_formatado.docx").write_bytes(b"x")
    (tmp_path / "pdf" / "b.pdf").write_bytes(b"333")
    os.remove(tmp_path / "pdf" / "a.pdf")
    changes = fixture_changes(before, snapshot_fixtures(tmp_path))

    assert sorted(changes) == sorted([
        "novo: " + os.path.join("pdf", "a_formatado.docx"), "apagado: " + os.path.join("pdf", "a.pdf"), "alterado: " + os.path.join("pdf", "b.pdf"),
    ])


def test_pycache_does_not_count(tmp_path):
    (tmp_path / "__pycache__").mkdir()
    before = snapshot_fixtures(tmp_path)
    (tmp_path / "__pycache__" / "x.pyc").write_bytes(b"x")
    assert fixture_changes(before, snapshot_fixtures(tmp_path)) == []
