"""A exportação em PDF com o LibreOffice de verdade.

Só roda onde há um ``soffice`` utilizável (``find_soffice``, contexto de
desenvolvimento: PATH ou instalação padrão) — na integração contínua, sem
LibreOffice, estes testes são pulados e o restante da suíte (que usa um
``soffice`` de mentira) cobre a lógica. Aqui o que só o conversor real mostra:
que o PDF sai de verdade a partir dos documentos do projeto, com equação,
imagem e colunas, e que **nenhum processo do conversor sobra**.
"""

import os
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

from exercise_formatter.output.docx_writer import ExamLayout  # noqa: E402
from exercise_formatter.output.pdf_writer import find_soffice, write_pdf  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_docx  # noqa: E402

SOFFICE = find_soffice(frozen=False)
pytestmark = pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não encontrado")

FIXTURES = Path(__file__).parent.parent / "fixtures" / "docx"


def _soffice_bin_pids() -> set[int]:

    if os.name != "nt":
        return set()
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq soffice.bin", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    pids = set()
    for line in result.stdout.splitlines():
        partes = [p.strip('"') for p in line.split('","')]
        if len(partes) > 1 and partes[0].strip('"').lower() == "soffice.bin":
            pids.add(int(partes[1]))
    return pids


@pytest.mark.parametrize("colunas", [1, 2])
@pytest.mark.parametrize(
    "fixture,trecho",
    [
        ("test_math.docx", "PROVA DE MATEM"),
        ("test_images.docx", None),
        ("test_mixed_styles.docx", None),
        ("test_chemistry.docx", "cal virgem"),
    ],
)
def test_a_real_pdf_comes_out_of_the_project_documents(tmp_path, fixture, trecho, colunas):
    destino = tmp_path / "prova.pdf"

    write_pdf(run_docx(FIXTURES / fixture), destino, ExamLayout(columns=colunas), soffice=SOFFICE)

    dados = destino.read_bytes()
    assert dados.startswith(b"%PDF-") and len(dados) > 5_000
    pypdf = pytest.importorskip("pypdf")
    leitor = pypdf.PdfReader(str(destino))
    assert len(leitor.pages) >= 1
    if trecho:
        texto = " ".join((p.extract_text() or "") for p in leitor.pages)
        assert trecho in "".join(c for c in texto if c >= " " or c.isspace())


def test_no_converter_process_is_left_behind(tmp_path):
    antes = _soffice_bin_pids()

    write_pdf(run_docx(FIXTURES / "test_math.docx"), tmp_path / "prova.pdf", soffice=SOFFICE)

    import time

    for _ in range(50):
        novos = _soffice_bin_pids() - antes
        if not novos:
            break
        time.sleep(0.2)
    assert novos == set(), f"soffice.bin que sobrou: {novos}"


def test_the_temporary_folders_of_a_real_conversion_are_removed(tmp_path, monkeypatch):
    import tempfile

    lixo = tmp_path / "temporarios"
    lixo.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(lixo))

    write_pdf(run_docx(FIXTURES / "test_math.docx"), tmp_path / "prova.pdf", soffice=SOFFICE)

    assert list(lixo.iterdir()) == []


def test_a_path_with_spaces_and_accents_works(tmp_path):
    pasta = tmp_path / "Prova de Química çãõ"
    pasta.mkdir()
    destino = pasta / "avaliação final.pdf"

    write_pdf(run_docx(FIXTURES / "test_chemistry.docx"), destino, soffice=SOFFICE)

    assert destino.read_bytes().startswith(b"%PDF-")


def test_the_pdf_without_a_model_is_a4(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    destino = tmp_path / "prova.pdf"

    write_pdf(run_docx(FIXTURES / "test_math.docx"), destino, soffice=SOFFICE)

    with pymupdf.open(destino) as pdf:
        assert (round(pdf[0].rect.width, 1), round(pdf[0].rect.height, 1)) == (595.3, 841.9)
