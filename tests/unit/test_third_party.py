"""Avisos de terceiros: uma fonte só (``pipeline/third_party.py``), que o
pacote em pasta grava ao lado do executável e o arquivo único imprime com
``--licenses``."""

import hashlib
import importlib.metadata
import re
from pathlib import Path

import pytest

from exercise_formatter.pipeline import agpl_3_0, third_party

AGPL_SHA256 = "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0"


def test_the_agpl_text_is_the_official_one_byte_for_byte():
    assert hashlib.sha256(agpl_3_0.TEXT.encode("utf-8")).hexdigest() == AGPL_SHA256
    assert agpl_3_0.TEXT.lstrip().startswith("GNU AFFERO GENERAL PUBLIC LICENSE")


def test_the_notices_name_pymupdf_mupdf_the_agpl_and_where_the_sources_are():
    notices = third_party.NOTICES

    for term in ("PyMuPDF", "MuPDF", "Artifex", "AGPL v3", "https://github.com/pymupdf/pymupdf",
                 "https://github.com/ArtifexSoftware/mupdf", "https://www.gnu.org/licenses/agpl-3.0.html",
                 third_party.LICENSE_FILE, "--licenses"):
        assert term in notices, term
    assert third_party.PROJECT_SOURCE_URL in notices


def test_the_notices_carry_the_sv_ttk_mit_license_and_its_installed_version():
    notices = third_party.NOTICES

    for term in ("sv-ttk", "MIT License", "Copyright (c) rdbende", "THE SOFTWARE IS PROVIDED"):
        assert term in notices, term
    importlib_metadata = pytest.importorskip("importlib.metadata")
    try:
        installed = importlib_metadata.version("sv-ttk")
    except importlib_metadata.PackageNotFoundError:
        pytest.skip("sv-ttk não instalado")
    assert third_party.SV_TTK_VERSION == installed


def test_the_pymupdf_version_in_the_notices_is_the_installed_one():

    pymupdf = pytest.importorskip("pymupdf")

    assert third_party.PYMUPDF_VERSION == importlib.metadata.version("PyMuPDF")
    assert third_party.MUPDF_VERSION == pymupdf.VersionFitz
    assert f"PyMuPDF {pymupdf.VersionBind}" in third_party.NOTICES


def test_the_project_source_url_is_the_public_repository():
    assert third_party.PROJECT_SOURCE_URL == "https://github.com/thiagosilva7xx/exercise-formatter"
    assert "PREENCHER" not in third_party.NOTICES and "<" not in third_party.PROJECT_SOURCE_URL


def test_the_libreoffice_notice_says_it_is_only_in_the_folder_package():
    notices = third_party.NOTICES
    assert notices.index("Somente no pacote em pasta") < notices.index("LibreOffice\n-----------")


@pytest.mark.parametrize(
    "font,license_name",
    [
        ("Caladea", "Apache License 2.0"),
        ("Carlito", "SIL Open Font License 1.1"),
        ("Liberation", "SIL Open Font License 1.1"),
        ("DejaVu", "Bitstream Vera"),
        ("Linux Libertine G", "GPL v2"),
    ],
)
def test_each_bundled_font_is_named_with_its_own_license(font, license_name):

    notices = third_party.NOTICES
    start = notices.index("As fontes incluídas")
    table = notices[start:notices.index("Código-fonte / Source code", start)]
    entries = re.split(r"\n    (?=\S)", table)
    [entry] = [e for e in entries if e.startswith(font) or f", {font}" in e or f"\n      {font}" in e]
    assert license_name in entry, entry
    assert "libreoffice\\share\\fonts\\truetype" in table


ROOT = Path(__file__).parent.parent.parent


def test_the_license_file_is_the_agpl_byte_for_byte():

    data = (ROOT / "LICENSE").read_bytes()
    assert hashlib.sha256(data).hexdigest() == AGPL_SHA256
    assert data == agpl_3_0.TEXT.encode("utf-8")
    assert "LICENSE text eol=lf" in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()


def test_the_package_declares_agpl_3_0_or_later():
    import tomllib

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "AGPL-3.0-or-later"
    assert project["license-files"] == ["LICENSE"]


def test_the_notices_open_with_the_license_of_the_program_itself():
    notices = third_party.NOTICES
    own = notices.index("Provarq (este programa / this program)\n---")

    assert own < notices.index("PyMuPDF / MuPDF")
    section = notices[own:notices.index("PyMuPDF / MuPDF")]
    assert section.count("AGPL-3.0-or-later") == 2
    assert third_party.PROJECT_SOURCE_URL in section
    assert third_party.LICENSE_FILE in section


def test_full_text_is_the_notices_then_the_license():
    text = third_party.full_text()

    assert text.startswith(third_party.NOTICES)
    assert text.endswith(agpl_3_0.TEXT)


def test_licenses_prints_everything_and_does_not_open_a_window(capsys, monkeypatch):
    pytest.importorskip("tkinter")
    import exercise_formatter.gui as gui

    monkeypatch.setattr(gui.tk, "Tk", lambda *a, **k: pytest.fail("abriu uma janela"))

    assert gui.main(["--licenses"]) == 0

    out = capsys.readouterr().out
    assert "PyMuPDF 1.28.2" in out and "MuPDF" in out
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in out
    assert "Código-fonte" in out and "©" in out
    assert "END OF TERMS AND CONDITIONS" in out


@pytest.mark.parametrize("encoding", ["cp1252", "cp437", "ascii"])
def test_licenses_comes_out_as_utf8_whatever_the_console_encoding_and_never_breaks(encoding):

    import os
    import subprocess

    env = {**os.environ, "PYTHONIOENCODING": encoding, "PYTHONUTF8": "0"}
    done = subprocess.run(
        [sys.executable, "-m", "exercise_formatter.gui", "--licenses"], capture_output=True, env=env, timeout=120
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    text = done.stdout.decode("utf-8")
    assert "©" in text and "Código-fonte" in text and "GNU AFFERO GENERAL PUBLIC LICENSE" in text



import re  # noqa: E402
import sys  # noqa: E402
import tomllib  # noqa: E402
from importlib import metadata  # noqa: E402
from pathlib import Path  # noqa: E402

from exercise_formatter.pipeline.third_party_texts import TEXTS  # noqa: E402

ROOT = Path(__file__).parent.parent.parent


def _canon(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _installed() -> dict[str, str]:
    return {_canon(d.metadata["Name"]): d.version for d in metadata.distributions()}


def test_every_installed_distribution_has_a_notice_or_a_justified_exception():

    covered = {_canon(c.distribution) for c in third_party.COMPONENTS if c.distribution} | {_canon(n) for n in third_party.DEV_ONLY}
    missing = sorted(set(_installed()) - covered)
    assert missing == [], f"distribuições instaladas sem aviso nem exceção justificada: {missing}"


def test_the_exceptions_are_justified_and_not_also_notices():
    assert all(reason.strip() for reason in third_party.DEV_ONLY.values())
    noticed = {_canon(c.distribution) for c in third_party.COMPONENTS if c.distribution}
    assert noticed.isdisjoint(_canon(name) for name in third_party.DEV_ONLY)


def test_the_installed_versions_are_the_ones_in_the_notices():
    installed = _installed()
    for component in third_party.COMPONENTS:
        if component.distribution and _canon(component.distribution) in installed:
            assert installed[_canon(component.distribution)] == component.version, component.name
    assert sys.version.startswith(next(c.version for c in third_party.COMPONENTS if c.name.startswith("Python (")))


def test_every_component_has_its_copyright_notice_and_its_license_text_in_the_notices():
    for component in third_party.COMPONENTS:
        assert component.license and component.copyright and component.version, component.name
        source = "".join(TEXTS[key] for key in component.texts) if component.texts else third_party._BASE
        if component.name.startswith("libzstd"):
            assert component.copyright in TEXTS["python"] and "For Zstandard software" in TEXTS["python"]
            assert "For Zstandard software" in third_party.NOTICES
            continue
        if component.name.startswith(("Componentes incorporados", "Bibliotecas nativas", "PyInstaller")):
            continue
        assert component.copyright in source, component.name
        for key in component.texts:
            assert TEXTS[key].rstrip() in third_party.NOTICES, (component.name, key)
    assert {key for c in third_party.COMPONENTS for key in c.texts} == set(TEXTS)


def test_the_runtime_dependencies_of_the_packaged_extras_are_all_noticed():

    extras = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]
    pending = [re.match(r"[A-Za-z0-9_.\-]+", spec).group() for extra in ("docx", "gui", "pdfin") for spec in extras[extra]]
    seen: set[str] = set()
    while pending:
        name = _canon(pending.pop())
        if name in seen:
            continue
        seen.add(name)
        try:
            requires = metadata.requires(name) or []
        except metadata.PackageNotFoundError:
            continue
        pending += [re.match(r"[A-Za-z0-9_.\-]+", spec).group() for spec in requires if "extra ==" not in spec]
    noticed = {_canon(c.distribution) for c in third_party.COMPONENTS if c.distribution}
    assert seen - noticed == set(), f"dependências de execução sem aviso: {sorted(seen - noticed)}"


def test_the_installed_pypdf_is_not_in_the_package():

    assert "pypdf" in third_party.DEV_ONLY and not any(c.distribution == "pypdf" for c in third_party.COMPONENTS)
    spec = (ROOT / "Provarq.spec").read_text(encoding="utf-8") if (ROOT / "Provarq.spec").exists() else ""
    assert "pypdf" not in spec


def test_licenses_survives_a_reader_that_closes_the_pipe_early():

    import subprocess

    process = subprocess.Popen(
        [sys.executable, "-m", "exercise_formatter.gui", "--licenses"], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    assert process.stdout.read(200)
    process.stdout.close()
    try:
        _, error = process.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        process.kill()
        pytest.fail("o programa ficou preso com o pipe fechado")
    assert process.returncode == 0, error.decode("utf-8", "replace")
    assert b"Traceback" not in error and b"Error" not in error
