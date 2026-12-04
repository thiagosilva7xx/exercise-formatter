"""Os textos de licença embutidos (``pipeline/third_party_texts.py``) são os dos arquivos instalados no ambiente de
build, byte a byte (com as quebras de linha normalizadas): ninguém os escreveu de memória nem ficaram defasados
depois de atualizar uma dependência. Onde um componente não está instalado, a conferência dele é pulada."""

import importlib.util
from pathlib import Path

import pytest

from exercise_formatter.pipeline.third_party_texts import TEXTS

ROOT = Path(__file__).parent.parent.parent


def _generator():
    spec = importlib.util.spec_from_file_location("gen_third_party_texts", ROOT / "packaging" / "gen_third_party_texts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("key", sorted(TEXTS))
def test_each_embedded_text_is_the_installed_license_file(key):
    generator = _generator()
    source = generator.SOURCES[key]
    try:
        if source[0] == "dist":
            installed = generator.read_distribution_file(source[1], source[2])
        elif source[0] == "python":
            installed = generator.read_python_file(source[1])
        else:
            installed = generator.read_rst_section(source[1], source[2])
    except (FileNotFoundError, ValueError, OSError, ModuleNotFoundError) as error:
        pytest.skip(f"componente não instalado neste ambiente: {error}")
    except Exception as error:
        if type(error).__name__ == "PackageNotFoundError":
            pytest.skip("distribuição não instalada neste ambiente")
        raise
    assert TEXTS[key] == installed.replace("\r\n", "\n"), f"{key}: rode python packaging/gen_third_party_texts.py"


def test_the_generator_check_passes():
    generator = _generator()
    try:
        assert generator.main(["--check"]) == 0
    except Exception as error:
        if type(error).__name__ in ("PackageNotFoundError", "FileNotFoundError"):
            pytest.skip("um componente não está instalado neste ambiente")
        raise


def test_the_texts_are_the_licenses_they_claim_to_be():
    assert "MIT License" in TEXTS["python-docx"] and "Steve Canny" in TEXTS["python-docx"]
    assert "BSD 3-Clause License" in TEXTS["lxml"] and "Infrae" in TEXTS["lxml"]
    assert "MIT-CMU" in TEXTS["pillow"] and "freetype" in TEXTS["pillow"].lower()
    assert "PYTHON SOFTWARE FOUNDATION LICENSE" in TEXTS["python"].upper() and "Apache License" in TEXTS["python"]
    assert "Licenses and Acknowledgements for Incorporated Software" in TEXTS["python-incorporated"]
    assert "expat" in TEXTS["python-incorporated"].lower() and "zlib" in TEXTS["python-incorporated"].lower()
