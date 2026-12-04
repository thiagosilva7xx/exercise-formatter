"""A concordância entre o assistente e o autor nos casos que o Thiago revisou; escreve ``concordancia_gold.md``.

Uso: ``python experiments/medicao/concordancia_gold.py``. Lê ``docs/gold_blocos_reais.csv`` (os dois rótulos de cada caso) e a revisão do autor com a chave dos grupos (fora do repositório: ``<DADOS>\\corpus\\rotulagem``; a variável
``EF_ROTULAGEM`` troca a pasta). O rótulo do autor aqui é o **da coluna dele** (normalizado), antes dos dois ajustes que ele deu por escrito (que só mexem nos 5 "QUESTÃO n" e no R098): a concordância mede o que ele marcou, não o valor final.
Os rótulos são só de avaliação: nada daqui ajusta treino, limiar ou regra.
"""

from __future__ import annotations

import csv
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "tools"))
sys.stdout.reconfigure(encoding="utf-8")

from analisar_reais_llm import wilson  # noqa: E402
from importar_gold_blocos import normalize_label  # noqa: E402

ROOT = HERE.parent.parent
FOLDER = Path(os.environ.get("EF_ROTULAGEM", os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "rotulagem")))
OUT = HERE / "concordancia_gold.md"
TITLE_LABELS = {"secao", "preambulo", "titulo_do_documento", "continuacao"}


def cohen_kappa(pairs: list[tuple[str, str]]) -> float:
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(first[c] * second[c] for c in set(first) | set(second)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def snippet(text: str, size: int = 40) -> str:
    return re.sub(r"\s+", " ", text.replace("⏎", " ")).strip()[:size].replace("|", "/")


def main() -> int:
    review = {r["id"].strip(): r for r in csv.DictReader((FOLDER / "revisao_thiago.csv").read_text(encoding="utf-8-sig").splitlines(), delimiter=";")}
    key = {r["id"].strip(): r for r in csv.DictReader(next(FOLDER.glob("_trabalho_*/revisao_thiago_chave.csv")).read_text(encoding="utf-8-sig").splitlines(), delimiter=";")}
    gold = {r["id"]: r for r in csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais.csv", encoding="utf-8-sig", newline="")) if r["id"]}
    gold.update({r["id"]: r for r in csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais_fora_da_avaliacao.csv", encoding="utf-8-sig", newline=""))})
    cases = []
    for case_id, row in review.items():
        k, g = key[case_id], gold[case_id]
        cases.append({"id": case_id, "grupo": k["grupo"], "autor": normalize_label(row["rotulo_humano"]), "assistente": g["rotulo_assistente"], "parser": g["rotulo_parser"], "final": g["rotulo_final"],
                      "ponto": case_id.split(":", 1)[1].split("@")[0], "texto": row["trecho_do_caso"], "ajuste": g["ajuste_do_autor"], "autor_8g": g["rotulo_autor"]})
    sorteados = [c for c in cases if c["grupo"] == "sorteado"]
    divergentes = [c for c in cases if c["grupo"] == "divergente"]
    nao_sei = [c for c in cases if c["grupo"] == "nao_sei"]

    pairs = [(c["autor"], c["assistente"]) for c in sorteados]
    agree = sum(a == b for a, b in pairs)
    low, high = wilson(agree, len(pairs))
    kappa = cohen_kappa(pairs)
    sem_nao_sei = [(a, b) for a, b in pairs if a != "nao_sei"]
    agree2 = sum(a == b for a, b in sem_nao_sei)
    low2, high2 = wilson(agree2, len(sem_nao_sei))
    kappa2 = cohen_kappa(sem_nao_sei)

    for c in divergentes:
        c["quem"] = "assistente" if c["autor"] == c["assistente"] else "parser" if c["autor"] == c["parser"] else "nenhum"
    quem = Counter(c["quem"] for c in divergentes)

    disagreements = [c for c in sorteados + divergentes if c["autor"] != c["assistente"]]
    lines = [
        "# Concordância entre o assistente e o autor",
        "",
        "Gerado por `experiments/medicao/concordancia_gold.py`. O autor (Thiago) revisou, de forma independente, **50** dos 200 casos da folha de rotulagem (semente 20261108): as 14 divergências entre o parser e o assistente, os 6 casos que o assistente deixou `nao_sei` "
        "e 30 sorteados (semente 20261114) entre os que concordavam. O rótulo do autor usado aqui é **o da coluna dele**, antes dos dois ajustes que ele deu por escrito (os 5 \"QUESTÃO n\" e o R098); os rótulos são só de avaliação.",
        "",
        "## (a) Nos 30 sorteados (casos em que o parser e o assistente concordavam)",
        "",
        "| versão | n | acordos | proporção | Wilson 95% | kappa de Cohen |",
        "| --- | --- | --- | --- | --- | --- |",
        f"| todos os 30 (o `nao_sei` do R004 conta como desacordo) | {len(pairs)} | {agree} | {100 * agree / len(pairs):.0f}% | {100 * low:.0f}–{100 * high:.0f}% | {kappa:.2f} |",
        f"| sem o R004 (o autor não soube rotular) | {len(sem_nao_sei)} | {agree2} | {100 * agree2 / len(sem_nao_sei):.0f}% | {100 * low2:.0f}–{100 * high2:.0f}% | {kappa2:.2f} |",
        "",
        "Referência calculada fora: 26 de 30 (87%), kappa ≈ 0,80: **confere**" if (agree, round(kappa, 1)) == (26, 0.8) else f"Referência calculada fora: 26 de 30 (87%), kappa ≈ 0,80: **não confere** (aqui {agree} de 30, kappa {kappa:.2f})",
        "",
        "O intervalo é largo (n = 30): a concordância verdadeira pode estar entre cerca de 70% e 95%. **Atenção ao viés de seleção:** estes 30 foram sorteados entre os casos em que o parser **e** o assistente já concordavam; a concordância assistente × autor "
        "aqui não vale para os 150 casos que o autor não revisou nem para os casos duvidosos (esses estão nas 14 divergências abaixo).",
        "",
        "## (b) Nas 14 divergências entre o parser e o assistente",
        "",
        f"O autor deu razão **ao assistente em {quem['assistente']}**, **ao parser em {quem['parser']}** e **a nenhum dos dois em {quem['nenhum']}**.",
        "",
        "| caso | autor | assistente | parser | quem tinha razão |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in divergentes:
        lines.append(f"| {c['id'].split(':')[0]} | {c['autor']} | {c['assistente']} | {c['parser']} | {c['quem']} |")
    lines += [
        "",
        "## (c) Nos 6 casos que o assistente deixou `nao_sei`",
        "",
        "| caso | texto (40 caracteres) | o autor rotulou | valor final (com o ajuste) | vale no ponto? |",
        "| --- | --- | --- | --- | --- |",
    ]
    from arbitro_llm.arbitro import PONTOS

    for c in nao_sei:
        valid = "sim" if c["final"] in PONTOS[c["ponto"]] else "não"
        lines.append(f"| {c['id'].split(':')[0]} | {snippet(c['texto'])} | {c['autor']} | {c['final']} | {valid} |")
    lines += [
        "",
        "Cinco são \"QUESTÃO n\" (ponto `titulo_recusado`): a coluna do autor diz `secao`, mas por escrito ele disse que funcionam como preâmbulo do exercício, e vale `preambulo`. O sexto (\"8 · Problemas\", ponto `secao`) é `secao`. "
        "Nenhum ficou como `nao_sei`; o único `nao_sei` do autor é o R004 (o bloco \"O\" da capa, sorteado), que sai da avaliação.",
        "",
        "## (d) As discordâncias entre o autor e o assistente",
        "",
        f"Nos 44 casos em que o assistente deu rótulo (30 sorteados e 14 divergentes), o autor discordou do assistente em **{len(disagreements)}** (os 6 `nao_sei` do assistente estão em (c)).",
        "",
        "| caso | ponto | autor | assistente | parser | texto (40 caracteres) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in disagreements:
        lines.append(f"| {c['id'].split(':')[0]} | {c['ponto']} | {c['autor']} | {c['assistente']} | {c['parser']} | {snippet(c['texto'])} |")
    border = [c for c in disagreements if {c["autor"], c["assistente"]} <= TITLE_LABELS]
    pairs_count = Counter(tuple(sorted((c["autor"], c["assistente"]))) for c in disagreements)
    by_point = Counter(c["ponto"] for c in disagreements)
    lines += [
        "",
        f"**Onde se concentram:** {len(border)} das {len(disagreements)} discordâncias são **fronteira entre seção, preâmbulo, continuação e título do documento**, em blocos com cara de título (ponto `secao` ou `titulo_recusado`); "
        f"por ponto: " + ", ".join(f"{p} {n}" for p, n in by_point.most_common()) + ". Pares (autor × assistente): " + "; ".join(f"{a} × {b}: {n}" for (a, b), n in pairs_count.most_common()) + ".",
        "",
        "O que sobra fora dessa fronteira: " + (", ".join(f"{c['id'].split(':')[0]} (autor {c['autor']}, assistente {c['assistente']})" for c in disagreements if c not in border) or "nada") + ". "
        "Nenhuma discordância é entre `exercicio`, `passo_de_teoria` e `solucao` sobre um exercício de verdade, exceto o R098 (autor `exercicio` num ponto em que ele não vale: ver `docs/gold_blocos_reais.md`).",
        "",
        "**Leitura:** o assistente erra, quando erra, onde a fronteira é de convenção: o que é título de seção, de documento ou só cabeçalho. As convenções do autor estão em `docs/gold_blocos_reais.md`. "
        "O caso R191 (\"Matemática – Questões de 11 a 20\", `preambulo` na revisão independente) contradizia o gabarito de seções dos reais, que conta esses cabeçalhos como seção; o autor o corrigiu para `secao` depois da revisão (seção (e)).",
        "",
    ]
    changed = [c for c in cases if c["autor_8g"] != c["autor"]]
    pairs_8g = [(c["autor_8g"], c["assistente"]) for c in sorteados]
    agree_8g = sum(a == b for a, b in pairs_8g)
    low_8g, high_8g = wilson(agree_8g, len(pairs_8g))
    quem_8g = Counter("assistente" if c["autor_8g"] == c["assistente"] else "parser" if c["autor_8g"] == c["parser"] else "nenhum" for c in divergentes)
    disagreements_8g = [c for c in sorteados + divergentes if c["autor_8g"] != c["assistente"]]
    lines += [
        "## (e) Depois das duas correções do autor depois da revisão",
        "",
        "As seções (a) a (d) usam a coluna da revisão **independente** (o autor não tinha visto o rótulo do assistente nem o do parser) e não mudam. Depois dela, em 14/11/2026, o autor corrigiu dois rótulos, "
        "já sabendo da contradição com o gabarito de seções (R191) e da diferença para o R138 (R009): **essas duas correções não são independentes**, e os números abaixo não substituem os de (a) como medida de concordância.",
        "",
        "| caso | grupo | na revisão | depois das correções | assistente | parser |",
        "| --- | --- | --- | --- | --- | --- |",
        *(f"| {c['id'].split(':')[0]} | {c['grupo']} | {c['autor']} | {c['autor_8g']} | {c['assistente']} | {c['parser']} |" for c in changed),
        "",
        "| medida | revisão independente | com as correções do autor |",
        "| --- | --- | --- |",
        f"| acordos nos 30 sorteados (Wilson 95%; kappa) | {agree} ({100 * low:.0f}–{100 * high:.0f}%; {kappa:.2f}) | {agree_8g} ({100 * low_8g:.0f}–{100 * high_8g:.0f}%; {cohen_kappa(pairs_8g):.2f}) |",
        f"| nas 14 divergências: assistente / parser / nenhum | {quem['assistente']} / {quem['parser']} / {quem['nenhum']} | {quem_8g['assistente']} / {quem_8g['parser']} / {quem_8g['nenhum']} |",
        f"| discordâncias autor × assistente nos 44 | {len(disagreements)} | {len(disagreements_8g)} |",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"gravado {OUT}: sorteados {agree}/{len(pairs)} kappa {kappa:.3f}; divergentes {dict(quem)}; discordâncias {len(disagreements)} (fronteira {len(border)})")
    print(f"com as correções do autor: sorteados {agree_8g}/{len(pairs_8g)} kappa {cohen_kappa(pairs_8g):.3f}; divergentes {dict(quem_8g)}; discordâncias {len(disagreements_8g)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
