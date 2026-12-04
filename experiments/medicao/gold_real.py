"""Gabarito dos PDFs reais: contagens obtidas agora (preenchidas pelo script) contra as esperadas (preenchidas à mão)."""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("EF_SRC", str(Path(__file__).resolve().parent.parent.parent / "src")))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

CSV_PATH = Path(__file__).with_name("gold_real.csv")
TABLE_PATH = Path(__file__).with_name("gold_real_tabela.md")
FOLDERS = [os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "pdfs_validacao", "reais"), os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "pdfs_validacao", "propria"), str(Path.home() / "Downloads")]
ONLY = ("2024_SISTEMATICA2_6oANO_prova.pdf.pdf",)
FIELDS = ["pdf", "status", "origem", "ex_obtido", "sol_obtido", "secoes_obtido", "aux_obtido", "ex_esperado", "sol_esperado",
          "secoes_esperado", "secoes_com_aux_esperado", "nota"]

ORIGEM = {
    "Geometria Analitica - Ponto e Reta 3a serie.pdf": "49/49 já no gold desde 14b60ec (origem não registrada) + contagem do PDF + convenção 4.3 (seções)",
    "Matematica Basica - Lista de Exercicios (do comeco).pdf": "contagem do PDF + convenção 4.3 (seções 10 -> 9: o 'Gabarito' é auxiliar)",
    "Geometria Euclidiana - Posicao Diedros e Plano Bissetor 1a serie.pdf": "conferido à mão em 8/11 pela estrutura do PDF (etapa 7); 13 seções com auxiliares, 6 sem",
    "2024_SISTEMATICA2_7oANO_prova.pdf.pdf": "contagem do PDF (50 números distintos, 55 itens impressos, 9 cabeçalhos 'Matéria – Questões de X a Y')",
    "Isomeria Geometrica e Optica - Guia Rapido.pdf": "conferido à mão em 8/11 pela estrutura do PDF, sem usar a saída do parser (etapa 7)",
    "C5 - TEORIA.pdf": "conferido à mão em 8/11 pela estrutura do PDF, sem usar a saída do parser (etapa 7)",
}
COM_AUX = {"Geometria Euclidiana - Posicao Diedros e Plano Bissetor 1a serie.pdf": "13"}
DEFAULT_ORIGEM = "contagem do PDF"

SEED = {
    "Geometria Analitica - Ponto e Reta 3a serie.pdf": ("ok", "49", "49", "8", "8 títulos numerados (+ 8 'Exercícios' e 1 'Gabarito' = 17 com auxiliares)"),
    "Geometria Euclidiana - Posicao Diedros e Plano Bissetor 1a serie.pdf": (
        "ok", "35", "35", "6", "conferido à mão em 8/11 (etapa 7): 35/35 e 13 seções com auxiliares = 6 títulos numerados + 6 subtítulos de exercícios (o primeiro, 'Exercícios teóricos') + 'Gabarito'; sem auxiliares: 6. O parser lê 12 (falta o 'Exercícios teóricos')"),
    "C5 - TEORIA.pdf": ("ok", "0", "0", "7", "conferido à mão em 8/11 (etapa 7): 7 títulos numerados; só exemplos e dicas, sem exercícios"),
    "Matematica Basica - Lista de Exercicios (do comeco).pdf": (
        "ok", "49", "49", "9", "rótulos 1.1 a 9.x; gabarito na p.8; 9 blocos + '10 Gabarito' (a proposta conta 10; o Gabarito é auxiliar: 9)"),
    "lista_questoes_selecionadas_24-09-2026_19h20.pdf": ("ok", "27", "27", "", "QUESTÃO 1 a 27 e 27 'Resolução:'; seções em branco (ambíguo)"),
    "2024_SISTEMATICA2_7oANO_prova.pdf.pdf": (
        "ok", "55", "0", "9", "CONFIRMADO: 50 números distintos (01 a 50) e 55 itens impressos: 21 a 25 saem em Inglês e em Espanhol (o aluno escolhe uma língua). Ler os 55 é decisão de projeto (zero perda), não divergência. 9 cabeçalhos 'Matéria – Questões de X a Y'; o programa lê 8 (falta o 'Língua Portuguesa – Questões de 01 a 10', p.2: há um texto-base entre o título e a questão 01)"),
    "Simulado_ENEM_Mat_3serie.pdf": ("ok", "15", "0", "", "QUESTÃO 01 a 15; seções em branco"),
    "Isomeria Geometrica e Optica - Guia Rapido.pdf": (
        "ok", "10", "10", "", "conferido à mão em 8/11 (etapa 7): Questões 1 a 10 (p.7) e Gabarito comentado 1 a 10 (p.8). Divergência do PARSER, não do gold: as 5 questões a mais (15 lidas) são os passos numerados das p.3 e p.4 (2 + 3). As 10 soluções (gabarito comentado, formato 'N x)') o parser já lê desde a etapa 5, e não 0; seções em aberto (6 pela convenção de títulos numerados, mas o guia tem subtítulos grandes)"),
    "MHS Pendulo e Massa-Mola - Lista de Exercicios.pdf": ("ok", "16", "0", "", "seções em branco"),
    "aquecimento-física-Fenômenos Ondulatórios-25-11-2021-e965db2db879cd75d96c6d50461d48ee.pdf": (
        "ok", "15", "0", "", "5 'fixação' + 10 'vestibulares'; seções em branco"),
    "edital-no-019-2023-resultado-final-do-concurso-seed-2022.pdf": ("ok", "0", "0", "", "sem exercícios"),
    "C5E1.pdf": ("fora_de_escopo", "12", "12", "2", "slides PIC-AP (beta 2); exercícios distintos 'Ver solução'/'Ver enunciado'"),
    "C5E2.pdf": ("fora_de_escopo", "12", "12", "2", "slides PIC-AP (beta 2)"),
    "C6E1.pdf": ("fora_de_escopo", "12", "12", "2", "slides PIC-AP (beta 2)"),
    "C6E2.pdf": ("fora_de_escopo", "12", "12", "2", "slides PIC-AP (beta 2)"),
    "Cartão de Confirmação.pdf": ("sem_texto", "", "", "", "só imagem (sem OCR)"),
    "2024_SISTEMATICA2_6oANO_prova.pdf.pdf": ("vazio", "", "", "", "SAS 6º ano: fora de pdfs_validacao; não entra na comparação"),
}


def pdf_files() -> list[Path]:
    folders = os.environ.get("EF_PDFS", ";".join(FOLDERS)).split(";")
    files = []
    for folder in folders:
        for path in sorted(Path(folder).glob("*.pdf")):
            if "Downloads" in folder and path.name not in ONLY:
                continue
            files.append(path)
    return sorted(files, key=lambda p: p.name)


def counts(path: Path) -> tuple[str, str, str, str]:
    from exercise_formatter.pipeline.pipeline import run_file

    import medir

    try:
        document = run_file(str(path))
    except Exception as error:  # noqa: BLE001  (um PDF só de imagem, por exemplo, não é lido)
        from exercise_formatter.pipeline.messages import friendly_message

        print(f"{path.name}: {friendly_message(error, path.name)}")
        return "sem texto", "sem texto", "sem texto", "sem texto"
    kinds = [e.kind.value for e in document.exercises]
    titles = [s.title for s in document.sections]
    content, _aux = medir.split_sections(titles)
    return (str(len(kinds) - kinds.count("solution")), str(kinds.count("solution")), str(len(content)), str(len(titles) - len(content)))


def read_rows() -> dict[str, dict]:
    if not CSV_PATH.exists():
        return {}
    with open(CSV_PATH, encoding="utf-8", newline="") as handle:
        return {row["pdf"]: row for row in csv.DictReader(handle)}


def generate() -> None:
    old = read_rows()
    rows = []
    for path in pdf_files():
        ex, sol, sec, aux = counts(path)
        kept = old.get(path.name, {})
        status, s_ex, s_sol, s_sec, s_note = SEED.get(path.name, ("vazio", "", "", "", ""))
        rows.append({
            "pdf": path.name, "status": kept.get("status") or status, "origem": kept.get("origem") or ORIGEM.get(path.name, DEFAULT_ORIGEM),
            "ex_obtido": ex, "sol_obtido": sol, "secoes_obtido": sec,
            "aux_obtido": aux, "ex_esperado": kept.get("ex_esperado") or s_ex, "sol_esperado": kept.get("sol_esperado") or s_sol,
            "secoes_esperado": kept.get("secoes_esperado") or s_sec,
            "secoes_com_aux_esperado": kept.get("secoes_com_aux_esperado") or COM_AUX.get(path.name, ""), "nota": kept.get("nota") or s_note,
        })
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} PDFs em {CSV_PATH.name}")


def compare() -> int:
    lines = ["# gold_real: esperado x obtido (exercícios / soluções / seções)", "",
             "Seções sem os títulos auxiliares (convenção 4.3). Células em branco no esperado não são comparadas; `fora_de_escopo` não entra nas médias.", "",
             "`situação`: confere / diverge (status `ok` e o obtido difere do esperado) / a_confirmar (o esperado não está firme) / —.", "",
             "| PDF | status | situação | esperado | obtido | origem do esperado |", "| --- | --- | --- | --- | --- | --- |"]
    compared = matched = 0
    for name, row in read_rows().items():
        want = (row["ex_esperado"], row["sol_esperado"], row["secoes_esperado"])
        got = (row["ex_obtido"], row["sol_obtido"], row["secoes_obtido"])
        pairs = [(g, w) for g, w in zip(got, want) if w != ""]
        if row.get("secoes_com_aux_esperado"):
            pairs.append((str(int(row["secoes_obtido"]) + int(row["aux_obtido"])), row["secoes_com_aux_esperado"]))
        ok = all(g == w for g, w in pairs)
        if row["status"] in ("fora_de_escopo", "sem_texto", "vazio") or not pairs:
            mark = "—"
        elif row["status"] == "a_confirmar":
            mark = "a_confirmar (confere)" if ok else "a_confirmar (difere)"
        else:
            mark = "confere" if ok else "diverge"
            compared += 1
            matched += ok
        show = lambda t: " / ".join(x or "-" for x in t)  # noqa: E731
        if row.get("secoes_com_aux_esperado"):
            want_text = f"{show(want)} (seções com aux.: {row['secoes_com_aux_esperado']})"
            got_text = f"{show(got)} (com aux.: {int(row['secoes_obtido']) + int(row['aux_obtido'])})"
        else:
            want_text, got_text = show(want), show(got)
        lines.append(f"| {name[:56]} | {row['status']} | {mark} | {want_text} | {got_text} | {row.get('origem', '')[:60]} |")
    lines += ["", f"Conferem: {matched} de {compared} (status `ok`; `a_confirmar`, `fora_de_escopo`, `sem_texto` e `vazio` ficam de fora)."]
    TABLE_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0 if matched == compared else 1


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "comparar"
    if action == "gerar":
        generate()
    else:
        sys.exit(compare())
