"""Folha de rotulagem dos PDFs reais (``tools/gerar_folha_rotulagem.py``) e o importador do gold (``tools/importar_gold_blocos.py``), com arquivos temporários e sem PDF real."""

from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))

import gerar_folha_rotulagem as gerar  # noqa: E402
import importar_gold_blocos as importar  # noqa: E402


class Case:
    def __init__(self, pdf, ponto, confianca, n):
        self.pdf = pdf
        self.request = type("R", (), {"ponto": ponto, "confianca": confianca, "id": f"{ponto}@{n}", "texto": f"texto {pdf} {ponto} {n}", "contexto_antes": ("antes",),
                                      "contexto_depois": ("depois",), "rotulo_atual": "exercicio", "layout": {"pagina": 1}})()


def test_round_robin_is_reproducible_and_balanced():
    strata = {("a", "x"): [("a", i) for i in range(100)], ("b", "x"): [("b", i) for i in range(100)], ("c", "y"): [("c", i) for i in range(3)]}
    first = gerar.round_robin(strata, 12, random.Random("s"))
    second = gerar.round_robin(strata, 12, random.Random("s"))

    assert first == second and len(first) == 12
    counts = {key: sum(1 for item in first if item[0] == key) for key in "abc"}
    assert counts == {"a": 5, "b": 4, "c": 3}
    assert gerar.round_robin(strata, 12, random.Random("outra")) != first


def test_a_big_pdf_does_not_dominate_the_sample(monkeypatch):
    cases = [Case("edital.pdf", "titulo_recusado", "baixa", n) for n in range(500)]
    cases += [Case(f"prova{k}.pdf", ponto, "baixa", n) for k in range(3) for ponto in ("exercicio", "solucao") for n in range(40)]
    cases += [Case(f"prova{k}.pdf", "exercicio", "alta", 100 + n) for k in range(3) for n in range(40)]
    monkeypatch.setattr(gerar, "load_cases", lambda known: [{"pdf": c.pdf, "request": c.request} for c in cases])

    rows, secret = gerar.build(1, [])

    assert len(rows) == 200 and sum(1 for v in secret.values() if v["amostra"] == "ambigua") == 150 and sum(1 for v in secret.values() if v["amostra"] == "alta") == 50
    assert sum(r["pdf"] == "edital.pdf" for r in rows) <= 30
    assert rows == gerar.build(1, [])[0]
    assert rows != gerar.build(2, [])[0]
    assert all(r["rotulo_humano"] == "" and "confianca" not in r for r in rows)


def test_the_sheet_and_the_legend_are_written_for_excel(tmp_path):
    rows = [{"id": "R001:exercicio@10", "pdf": "p.pdf", "pagina": 2, "trecho_anterior": "a", "trecho_do_caso": "linha um ⏎ linha dois; com ponto e vírgula", "trecho_seguinte": "c",
             "rotulo_parser": "exercicio", "rotulo_humano": "", "observacao": ""}]
    paths = gerar.write_sheet(tmp_path, 7, rows, {"R001:exercicio@10": {"confianca": "baixa", "estrato": ["p.pdf", "exercicio"], "amostra": "ambigua"}})

    raw = paths[0].read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    parsed = list(csv.DictReader(raw.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert list(parsed[0]) == gerar.FIELDS and parsed[0]["trecho_do_caso"].endswith("com ponto e vírgula")
    legend = paths[1].read_text(encoding="utf-8-sig")
    assert "passo_de_teoria" in legend and "nao_sei" in legend and "semente do sorteio;7" in legend
    assert json.loads(paths[2].read_text(encoding="utf-8"))["semente"] == 7 and "semente7" in paths[0].name




def sheet_rows(labels):
    return [{"id": f"R{i:03d}:{ponto}@{i}", "pdf": "p.pdf", "pagina": "3", "trecho_anterior": "", "trecho_do_caso": f"{i}. passo {i}", "trecho_seguinte": "",
             "rotulo_parser": "exercicio", "rotulo_humano": label, "observacao": ""} for i, (ponto, label) in enumerate(labels, 1)]


def test_validation_accepts_the_allowed_values_per_decision_point():
    rows = sheet_rows([("exercicio", "passo_de_teoria"), ("solucao", "continuacao"), ("secao", "preambulo"), ("titulo_recusado", "secao"), ("exercicio", "nao_sei")])

    assert importar.validate(rows) == []


def test_validation_reports_every_problem():
    rows = sheet_rows([("exercicio", ""), ("exercicio", "secao"), ("solucao", "exercicio"), ("exercicio", "passo_de_teoria")])
    rows.append(dict(rows[3]))
    rows.append({k: "" for k in rows[0]})
    problems = "\n".join(importar.validate(rows))

    assert "rotulo_humano vazio" in problems and "valor não permitido 'secao'" in problems and "valor não permitido 'exercicio'" in problems
    assert "id repetido" in problems and "o mesmo trecho do mesmo PDF" in problems and "linha vazia" in problems


def test_validation_detects_deleted_rows_against_the_lottery():
    rows = sheet_rows([("exercicio", "passo_de_teoria"), ("exercicio", "exercicio")])

    problems = importar.validate(rows, {rows[0]["id"], rows[1]["id"], "R999:exercicio@9"})

    assert any("apagados" in p for p in problems)


def write_sheet_file(path: Path, rows: list[dict]) -> Path:
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=importar.REQUIRED, delimiter=";", lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_the_import_appends_without_erasing_the_existing_cases_and_records_who_and_when(tmp_path):
    gold = tmp_path / "gold_blocos_reais.csv"
    gold.write_text("pdf,pagina,texto_curto,rotulo_parser,rotulo_correto\np.pdf,3,1. passo 1,exercicio,passo_de_teoria\nq.pdf,2,Título,preambulo,secao\n", encoding="utf-8")
    rows = sheet_rows([("exercicio", "passo_de_teoria"), ("exercicio", "exercicio"), ("exercicio", "nao_sei"), ("secao", "titulo_do_documento")])
    sheet = write_sheet_file(tmp_path / "folha_rotulagem_semente5.csv", rows)

    assert importar.main([str(sheet), "--rotulador", "Thiago Silva", "--data", "2026-12-01", "--destino", str(gold)]) == 0

    saved = list(csv.DictReader(open(gold, encoding="utf-8", newline="")))
    assert [r["texto_curto"] for r in saved][:2] == ["1. passo 1", "Título"]
    assert "etapa 6" in saved[0]["origem"] and saved[0]["uso"] == "avaliacao"
    assert len(saved) == 2 + 2
    assert [r["rotulo_correto"] for r in saved[2:]] == ["exercicio", "titulo_do_documento"]
    assert all(r["origem"] == "folha 7.4: rotulado por Thiago Silva em 2026-12-01" and r["uso"] == "avaliacao" for r in saved[2:])
    log = gold.with_suffix(".md").read_text(encoding="utf-8")
    assert "2026-12-01" in log and "Thiago Silva" in log and "2 caso(s)" in log


def test_a_sheet_with_problems_writes_nothing(tmp_path, capsys):
    gold = tmp_path / "gold_blocos_reais.csv"
    original = "pdf,pagina,texto_curto,rotulo_parser,rotulo_correto\np.pdf,3,1. x,exercicio,passo_de_teoria\n"
    gold.write_text(original, encoding="utf-8")
    sheet = write_sheet_file(tmp_path / "folha.csv", sheet_rows([("exercicio", ""), ("exercicio", "passo_de_teoria")]))

    assert importar.main([str(sheet), "--rotulador", "X", "--destino", str(gold)]) == 2

    assert gold.read_text(encoding="utf-8") == original and not gold.with_suffix(".md").exists()
    assert "rotulo_humano vazio" in capsys.readouterr().err


def test_a_missing_column_is_reported(tmp_path, capsys):
    sheet = tmp_path / "folha.csv"
    sheet.write_text("id;pdf\nR001:exercicio@1;p.pdf\n", encoding="utf-8-sig")

    assert importar.main([str(sheet), "--rotulador", "X", "--destino", str(tmp_path / "g.csv")]) == 2
    assert "faltam colunas" in capsys.readouterr().err


def test_the_real_gold_file_keeps_its_six_cases_readable():
    rows = list(csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais.csv", encoding="utf-8-sig", newline="")))

    assert len(rows) >= 6 and {"pdf", "pagina", "texto_curto", "rotulo_parser", "rotulo_correto"} <= set(rows[0])


def test_a_short_gold_text_only_matches_by_equality():

    from arbitros import block_matches

    assert block_matches("o", "o") and block_matches("livro7", "livro7")
    assert not block_matches("17. qual é o valor numérico da expressão", "o")
    assert not block_matches("livro7", "livro")
    assert block_matches("1. descarte os carbonos de dupla ou tripla.", "1. descarte os carbonos de dupla")
    assert block_matches("texto antes 2. prioritários do mesmo lado depois", "2. prioritários do mesmo lado")


def test_the_import_does_not_drop_cases_because_of_a_one_letter_gold_row(tmp_path):
    gold = tmp_path / "gold_blocos_reais.csv"
    gold.write_text("pdf,pagina,texto_curto,rotulo_parser,rotulo_correto\np.pdf,1,O,preambulo,preambulo\n", encoding="utf-8")
    rows = sheet_rows([("exercicio", "exercicio"), ("exercicio", "passo_de_teoria")])
    sheet = write_sheet_file(tmp_path / "folha.csv", rows)

    assert importar.main([str(sheet), "--rotulador", "X", "--destino", str(gold)]) == 0

    assert len(list(csv.DictReader(open(gold, encoding="utf-8", newline="")))) == 1 + 2


def write_semicolon(path: Path, fields: list[str], rows: list[dict]) -> Path:
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter=";", lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def review_fixture(tmp_path):
    gold = tmp_path / "gold_blocos_reais.csv"
    gold.write_text(
        "pdf,pagina,texto_curto,rotulo_parser,rotulo_correto,origem,uso\n"
        "p.pdf,1,Seis,preambulo,secao,etapa 6: x,avaliacao\n"
        "p.pdf,3,1. passo 1,exercicio,passo_de_teoria,folha 7.4: x,avaliacao\n"
        "p.pdf,3,3. passo 3,exercicio,exercicio,folha 7.4: x,avaliacao\n",
        encoding="utf-8",
    )
    rows = sheet_rows([("exercicio", "passo_de_teoria"), ("exercicio", "nao_sei"), ("exercicio", "exercicio"), ("titulo_recusado", "nao_sei")])
    rows[0]["rotulo_parser"] = "exercicio"
    rows[3]["rotulo_parser"] = "continuacao"
    sheet = write_sheet_file(tmp_path / "folha_rotulagem_semente5_rotulada.csv", rows)
    review_rows = [
        {"id": rows[0]["id"], "pdf": "p.pdf", "pagina": "3", "trecho_anterior": "", "trecho_do_caso": "1. passo 1", "trecho_seguinte": "", "rotulo_humano": "Exercício", "observacao": ""},
        {"id": rows[1]["id"], "pdf": "p.pdf", "pagina": "3", "trecho_anterior": "", "trecho_do_caso": "2. passo 2", "trecho_seguinte": "", "rotulo_humano": "não sei", "observacao": ""},
        {"id": "R004:titulo_recusado@4", "pdf": "p.pdf", "pagina": "3", "trecho_anterior": "", "trecho_do_caso": "4. passo 4", "trecho_seguinte": "", "rotulo_humano": "seção", "observacao": ""},
    ]
    review = write_semicolon(tmp_path / "revisao.csv", list(review_rows[0]), review_rows)
    key_rows = [
        {"id": rows[0]["id"], "grupo": "divergente", "rotulo_parser": "exercicio", "rotulo_assistente": "passo_de_teoria"},
        {"id": rows[1]["id"], "grupo": "sorteado", "rotulo_parser": "exercicio", "rotulo_assistente": "nao_sei"},
        {"id": "R004:titulo_recusado@4", "grupo": "nao_sei", "rotulo_parser": "continuacao", "rotulo_assistente": "nao_sei"},
    ]
    key = write_semicolon(tmp_path / "chave.csv", list(key_rows[0]), key_rows)
    return gold, sheet, review, key


def test_the_review_keeps_both_labels_applies_the_author_and_the_written_adjustments(tmp_path):
    gold, sheet, review, key = review_fixture(tmp_path)

    new, outside, report = importar.apply_review(gold, sheet, review, key, "Assistente", "2026-11-14")

    by_id = {r["id"]: r for r in new}
    first = by_id["R001:exercicio@1"]
    assert (first["rotulo_assistente"], first["rotulo_autor"], first["rotulo_final"], first["rotulo_correto"], first["revisado_pelo_autor"], first["data_revisao"]) == ("passo_de_teoria", "exercicio", "exercicio", "exercicio", "sim", "2026-11-14")
    third = by_id["R003:exercicio@3"]
    assert (third["rotulo_autor"], third["rotulo_final"], third["revisado_pelo_autor"], third["data_revisao"]) == ("", "exercicio", "nao", "")
    assert [r["id"] for r in outside] == ["R002:exercicio@2"] and outside[0]["rotulo_final"] == "nao_sei"
    assert "R002:exercicio@2" not in by_id
    assert report["revisados"] == 3 and report["etapa6"] == 1
    assert new[0]["id"] == "" and new[0]["revisado_pelo_autor"] == "nao" and new[0]["rotulo_final"] == "secao"


def test_a_review_that_disagrees_with_the_key_writes_nothing(tmp_path, capsys):
    gold, sheet, review, key = review_fixture(tmp_path)
    text = key.read_text(encoding="utf-8-sig").replace("passo_de_teoria", "secao", 1)
    key.write_text(text, encoding="utf-8-sig")
    before = gold.read_text(encoding="utf-8")

    code = importar.main([str(sheet), "--rotulador", "X", "--revisao", str(review), "--chave", str(key), "--data", "2026-11-14", "--destino", str(gold)])

    assert code == 2 and gold.read_text(encoding="utf-8") == before
    assert "difere da chave" in capsys.readouterr().err


def test_normalize_label_removes_accents_and_maps_nao_sei():
    assert importar.normalize_label(" Não sei ") == "nao_sei" and importar.normalize_label("SEÇÃO") == "secao" and importar.normalize_label("Preâmbulo") == "preambulo"


def test_the_real_gold_records_both_labels_and_the_final_rule():
    rows = list(csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais.csv", encoding="utf-8-sig", newline="")))
    sheet = [r for r in rows if r["id"]]

    assert len(sheet) == 199 and len(rows) == 205 and sum(r["revisado_pelo_autor"] == "sim" for r in rows) == 49
    assert all(r["rotulo_correto"] == r["rotulo_final"] and r["rotulo_final"] != "nao_sei" for r in rows)
    assert all((r["rotulo_autor"] or r["rotulo_assistente"]) == r["rotulo_final"] or r["ajuste_do_autor"] for r in sheet)


def test_the_two_corrections_of_after_the_review_change_the_author_label_and_are_recorded():
    rows = {r["id"].split(":", 1)[0]: r for r in csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais.csv", encoding="utf-8-sig", newline="")) if r["id"]}

    for code, before in (("R191", "preambulo"), ("R009", "continuacao")):
        row = rows[code]
        assert row["rotulo_autor"] == row["rotulo_final"] == row["rotulo_correto"] == "secao"
        assert f"valor da coluna dele na revisão: {before}" in row["ajuste_do_autor"] and "decisão do autor" in row["origem_revisao"]
        assert "secao" in importar.PONTOS[row["id"].split(":", 1)[1].split("@")[0]]
    assert rows["R138"]["rotulo_final"] == "secao" and not rows["R138"]["ajuste_do_autor"]


def test_the_key_column_with_the_assistant_label_is_read_under_its_current_or_an_older_name():
    assert importar.assistant_label({"id": "1", "rotulo_parser": "x", "rotulo_assistente": " passo_de_teoria "}) == "passo_de_teoria"
    assert importar.assistant_label({"id": "1", "rotulo_parser": "x", "rotulo_do_modelo": " nao_sei "}) == "nao_sei"
    assert importar.assistant_label({"id": "1", "rotulo_parser": "x"}) == ""
