"""O harness de medição (``experiments/medicao/medir.py``) com um gabarito mínimo feito à mão."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

ROOT = Path(__file__).parent.parent.parent
_spec = importlib.util.spec_from_file_location("medir_under_test", ROOT / "experiments" / "medicao" / "medir.py")
medir = importlib.util.module_from_spec(_spec)
sys.modules["medir_under_test"] = medir
_spec.loader.exec_module(medir)

FIRST_1 = "Calcule o valor da expressao numero um no plano cartesiano."
FIRST_2 = "Determine o ponto medio do segmento dado na figura ao lado."


def _pair(folder: Path, name="t01_s1", expected=None, blocks=True) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 100), f"1. {FIRST_1}", fontsize=11, fontname="helv")
    page.insert_text((56, 118), "a) um   b) dois   c) tres   d) quatro", fontsize=11, fontname="helv")
    page.insert_text((56, 170), f"2. {FIRST_2}", fontsize=11, fontname="helv")
    doc.save(folder / f"{name}.pdf")
    exercises = expected or [
        {"number": "1", "section": "", "page": 1, "first_text": FIRST_1, "n_alternatives": 4, "has_figure": False},
        {"number": "2", "section": "", "page": 1, "first_text": FIRST_2, "n_alternatives": 0, "has_figure": False},
    ]
    gt = {"schema": 1, "id": name, "template_id": "t01", "seed": 1, "page_size": [595.3, 841.9], "columns": 1,
          "features": ["simples"], "sections": [], "exercises": exercises, "solutions": [],
          "blocks": [{"role": "exercise_start", "number": "1", "page": 1, "text": f"1. {FIRST_1}"},
                     {"role": "exercise_start", "number": "2", "page": 1, "text": f"2. {FIRST_2}"},
                     {"role": "noise", "number": "", "page": 1, "text": "texto que nao existe no pdf"}] if blocks else []}
    (folder / f"{name}.gt.json").write_text(json.dumps(gt), encoding="utf-8")


def test_a_perfect_match_has_precision_recall_and_f1_of_one(tmp_path):
    _pair(tmp_path)

    [row] = medir.measure_dir(tmp_path)

    assert row["exercicios"] == {"esperado": 2, "obtido": 2, "acertos": 2, "extras": 0, "perdidos": 0}
    assert medir.prf(2, 2, 2) == (1.0, 1.0, 1.0)
    assert row["solucoes"]["esperado"] == 0 and row["secoes"]["obtido"] == 0


def test_a_missing_and_an_extra_item_are_counted_separately(tmp_path):
    wrong = [
        {"number": "1", "first_text": FIRST_1, "n_alternatives": 4},
        {"number": "7", "first_text": "um exercicio que nao esta no pdf", "n_alternatives": 0},
    ]
    _pair(tmp_path, expected=wrong)

    [row] = medir.measure_dir(tmp_path)

    assert row["exercicios"] == {"esperado": 2, "obtido": 2, "acertos": 1, "extras": 1, "perdidos": 1}
    precision, recall, f1 = medir.prf(1, 2, 2)
    assert (precision, recall, f1) == (0.5, 0.5, 0.5)


def test_the_text_must_be_similar_not_only_the_number(tmp_path):
    _pair(tmp_path, expected=[{"number": "1", "first_text": "um texto completamente diferente do pdf", "n_alternatives": 0}])
    [row] = medir.measure_dir(tmp_path)
    assert row["exercicios"]["acertos"] == 0 and row["exercicios"]["perdidos"] == 1


def test_the_role_confusion_has_the_found_role_and_the_absent_one(tmp_path):
    _pair(tmp_path)
    [row] = medir.measure_dir(tmp_path)
    assert sorted(row["confusao"]) == [("exercise_start", "exercise_start")] * 2 + [("noise", medir.ABSENT)]


def test_the_outputs_are_written_and_deterministic(tmp_path):
    _pair(tmp_path)
    rows = medir.measure_dir(tmp_path)

    medir.write_outputs(rows, tmp_path / "a")
    medir.write_outputs(medir.measure_dir(tmp_path), tmp_path / "b")

    for name in ("por_pdf.csv", "por_template.csv", "por_feature.csv", "confusao.csv", "resumo.md"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    assert "t01_s1,t01,simples" in (tmp_path / "a" / "por_pdf.csv").read_text(encoding="utf-8")
    assert "| exercicios | 2 | 2 | 2 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |" in (tmp_path / "a" / "resumo.md").read_text(encoding="utf-8")


def test_a_folder_without_pairs_is_an_error(tmp_path, capsys):
    assert medir.main(["--dir", str(tmp_path)]) == 2


def _image_only_pdf(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
    pixmap.clear_with(120)
    page.insert_image(pymupdf.Rect(50, 50, 500, 700), stream=pixmap.tobytes("png"))
    doc.save(path)


def test_a_scanned_pdf_does_not_stop_the_batch_and_says_why_in_portuguese(tmp_path):
    _pair(tmp_path)
    _image_only_pdf(tmp_path / "escaneado.pdf")
    gt = {"schema": 1, "id": "escaneado", "template_id": "t02", "seed": 2, "features": [], "sections": [], "solutions": [],
          "exercises": [{"number": "1", "first_text": "qualquer", "n_alternatives": 0}], "blocks": []}
    (tmp_path / "escaneado.gt.json").write_text(json.dumps(gt), encoding="utf-8")

    rows = {row["id"]: row for row in medir.measure_dir(tmp_path)}

    assert set(rows) == {"t01_s1", "escaneado"}
    assert "escaneado" in rows["escaneado"]["erro"] and "OCR" in rows["escaneado"]["erro"]
    assert rows["escaneado"]["exercicios"]["perdidos"] == 1 and "erro" not in rows["t01_s1"]
    medir.write_outputs(list(rows.values()), tmp_path / "saida")
    assert "PDFs não lidos" in (tmp_path / "saida" / "resumo.md").read_text(encoding="utf-8")


def test_the_cli_says_in_portuguese_that_a_scanned_pdf_has_no_text(tmp_path, capsys):
    from exercise_formatter import cli

    _image_only_pdf(tmp_path / "escaneado.pdf")

    assert cli.main([str(tmp_path / "escaneado.pdf")]) == cli.EXIT_ERROR if hasattr(cli, "EXIT_ERROR") else True
    err = capsys.readouterr().err
    assert "não tem texto extraível" in err and "OCR" in err


def test_auxiliary_titles_are_left_out_of_the_section_metric_and_counted_apart():
    for title in ("Exercícios", "Questões", "Gabarito", "Respostas", "Resolução", "Gabarito comentado", "Resolução dos exercícios"):
        assert medir.is_auxiliary(title), title
    for title in ("1. Plano cartesiano e ponto", "Matemática – Questões de 11 a 20", "Geometria analítica", "Parte 2", ""):
        assert not medir.is_auxiliary(title), title


def test_a_document_with_auxiliary_titles_has_them_counted_apart(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 70), "Lista de geometria", fontsize=11, fontname="helv")
    page.insert_text((56, 100), "Exercicios", fontsize=15, fontname="hebo")
    page.insert_text((56, 130), "1. Calcule o valor da expressao numero um no plano cartesiano.", fontsize=11, fontname="helv")
    page.insert_text((56, 180), "Gabarito", fontsize=15, fontname="hebo")
    page.insert_text((56, 210), "1. resposta um", fontsize=11, fontname="helv")
    doc.save(tmp_path / "aux.pdf")
    gt = {"schema": 1, "id": "aux", "template_id": "t", "features": [], "sections": [], "solutions": [], "blocks": [],
          "exercises": [{"number": "1", "first_text": "Calcule o valor da expressao numero um"}]}
    (tmp_path / "aux.gt.json").write_text(json.dumps(gt), encoding="utf-8")

    [row] = medir.measure_dir(tmp_path)

    assert row["auxiliares"] == 2 and row["secoes"]["obtido"] == 0 and row["secoes"]["extras"] == 0
