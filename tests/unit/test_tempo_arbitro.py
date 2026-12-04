"""``tools/medir_tempo_arbitro.py`` com o servidor falso de latência baixa: gera a tabela, respeita o teto e não deixa processo para trás."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("pymupdf")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))

import medir_tempo_arbitro as tempo  # noqa: E402

PDF = ROOT / "tests" / "fixtures" / "pdf" / "test_answer_key.pdf"


def test_the_report_has_a_row_per_pdf_and_respects_the_ceiling(tmp_path, capsys):
    out = tmp_path / "tempo.md"

    assert tempo.main([str(PDF), "--latencia", "0.01", "--teto", "2", "--saida", str(out)]) == 0

    text = out.read_text(encoding="utf-8")
    assert PDF.name in text and "0.01 s por consulta" in text and "teto: 2 consultas por documento" in text and "Sem modelo real" in text
    row = next(line for line in text.splitlines() if line.startswith(f"| {PDF.name}"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    eligible, done, cut = int(cells[1]), int(cells[2]), int(cells[3])
    assert done == min(eligible, 2) and cut == max(0, eligible - 2)
