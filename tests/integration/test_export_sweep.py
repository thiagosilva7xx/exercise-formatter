"""A varredura de regressão, sobre os fixtures sintéticos.

Exportar para o Word, em 1 e em 2 colunas, **todos** os fixtures legíveis
(TXT, DOCX e PDF) e reabrir cada ``.docx`` gerado com o extrator do projeto.
Foi a varredura dos documentos de validação que achou, de uma vez, as duas
quedas da exportação (caractere de controle no texto de PDF e mais de 26
alternativas): um fixture novo que quebre o gerador aparece aqui, mesmo sem
teste próprio.

Onde há o Word, ele abre os casos que já derrubaram a exportação, sem o
reparo automático: o arquivo tem de abrir como está.
"""

import re
import subprocess
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx")

from conftest import pdf_fixture_generator  # noqa: E402
from exercise_formatter.domain.models import Alternative, ExerciseDocument, ExerciseType, SourcePosition  # noqa: E402
from exercise_formatter.domain.models import Exercise, Statement, TextBlock  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.output.docx_writer import ExamLayout, write_docx  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_docx, run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
UNREADABLE = {"test_scanned.pdf", "test_encrypted.pdf"}
SOURCES = sorted(
    [*(FIXTURES / "txt").glob("*.txt"), *(FIXTURES / "docx").glob("*.docx"), *(FIXTURES / "pdf").glob("*.pdf")],
    key=lambda p: (p.suffix, p.name),
)
SOURCES = [p for p in SOURCES if p.name not in UNREADABLE and not p.name.endswith("_word.pdf")]
REOPENED_EXTRA_EXERCISES = {"test_false_markers.pdf": 2}
XML_FORBIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def test_the_sweep_covers_every_kind_of_fixture():
    suffixes = {p.suffix for p in SOURCES}
    assert suffixes == {".txt", ".docx", ".pdf"}
    assert {"test_control_characters.pdf", "caracteres_de_controle.txt"} <= {p.name for p in SOURCES}


@pytest.mark.parametrize("columns", [1, 2])
@pytest.mark.parametrize("source", SOURCES, ids=lambda p: p.name)
def test_every_fixture_exports_and_reopens(tmp_path, source, columns):
    if source.suffix == ".pdf":
        pytest.importorskip("pymupdf")
    document = run_file(source)
    target = tmp_path / "prova.docx"

    write_docx(document, target, ExamLayout(columns=columns))

    with zipfile.ZipFile(target) as package:
        assert not XML_FORBIDDEN.search(package.read("word/document.xml").decode("utf-8"))
    DocxExtractor(target).extract()
    assert len(run_docx(target).exercises) == len(document.exercises) + REOPENED_EXTRA_EXERCISES.get(source.name, 0)



_OPEN_IN_WORD = """
$w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.DisplayAlerts = 0
try {{
  foreach ($p in @({paths})) {{
    try {{
      $d = $w.Documents.Open($p, $false, $true, $false, '', '', $false, '', '', 0, [Type]::Missing, $false, $false)
      Write-Output ('ABRIU ' + $d.Paragraphs.Count); $d.Close($false)
    }} catch {{ Write-Output ('FALHOU ' + $_.Exception.Message) }}
  }}
}} finally {{ $w.Quit() }}
"""


def _open_in_word(paths: list[Path]) -> list[str]:
    script = _OPEN_IN_WORD.format(paths=", ".join(f"'{p.resolve()}'" for p in paths))
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=300,
    )
    return [line for line in result.stdout.splitlines() if line.startswith(("ABRIU", "FALHOU"))]


def _thirty_alternatives() -> ExerciseDocument:
    position = SourcePosition(0, 1, 1, 1)
    exercise = Exercise(
        identifier="1",
        exercise_type=ExerciseType.MULTIPLE_CHOICE,
        statement=Statement(blocks=[TextBlock(text="Liste:")], position=position),
        alternatives=[Alternative(label="Q", blocks=[TextBlock(text=f"item {n}")], position=position) for n in range(30)],
        raw_text="",
        position=position,
    )
    return ExerciseDocument(source_path="x.txt", source_format="txt", exercises=[exercise])


def test_word_opens_the_exports_that_used_to_fail_without_repairing(tmp_path):
    if not pdf_fixture_generator().word_available():
        pytest.skip("Microsoft Word não encontrado")
    pytest.importorskip("pymupdf")
    files = []
    for name, document in (
        ("controle_pdf", run_file(FIXTURES / "pdf" / "test_control_characters.pdf")),
        ("controle_txt", run_file(FIXTURES / "txt" / "caracteres_de_controle.txt")),
        ("trinta", _thirty_alternatives()),
    ):
        for columns in (1, 2):
            path = tmp_path / f"{name}_{columns}.docx"
            write_docx(document, path, ExamLayout(columns=columns))
            files.append(path)

    outcome = _open_in_word(files)

    assert len(outcome) == len(files) and all(line.startswith("ABRIU") for line in outcome), outcome


def test_the_word_check_does_catch_an_invalid_file(tmp_path):

    if not pdf_fixture_generator().word_available():
        pytest.skip("Microsoft Word não encontrado")
    import docx

    base = tmp_path / "base.docx"
    document = docx.Document()
    document.add_paragraph("XXXX")
    document.save(str(base))
    broken = tmp_path / "quebrado.docx"
    with zipfile.ZipFile(base) as source, zipfile.ZipFile(broken, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(b"XXXX", b"&#1;")
            target.writestr(item, data)

    [outcome] = _open_in_word([broken])
    assert outcome.startswith("FALHOU")
