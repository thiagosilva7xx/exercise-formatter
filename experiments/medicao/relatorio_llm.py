"""7B.3: o relatório de train e val com e sem LLM, e a escolha do limiar τ **só no val**.

Uso: ``python experiments/medicao/relatorio_llm.py [--rotulos q4 q8 tfidf]``. Lê ``llm_<rotulo>_<parte>.json`` (``medir_llm.py``), escreve ``llm_medicao.md`` e ``llm_tau.json`` (o τ e a versão da confiança de cada rotulo).

**Regra do τ** (fixada antes de ver os números, só com o val): entre os ajustes (versão da confiança x limiar) em que, no **val**, o dano é 0 (nenhuma troca estragou) e nenhum F1 (exercícios, soluções, seções) fica menor que o sem LLM, escolhe-se o de **mais correções**; empate, o de **maior limiar** (o mais conservador). Se nenhum ajuste corrige algo
sem dano, não há τ. Os reais e o test2 só **aplicam** o τ fixo; o train só é **relatado** (e, para o LLM, é inflado: o modelo treinou nos templates T01 a T28).
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDEM = ("pre", "renorm")
NOMES = {"q4": "LLM Qwen2.5-1.5B Q4_K_M", "q8": "LLM Qwen2.5-1.5B Q8_0", "tfidf": "TF-IDF (referência)"}
PARTES = {"train": "train (T01 a T28; inflado para os modelos: o LLM e o TF-IDF treinaram neles)", "val": "val (T29 a T34; independente do treino do LLM, mas saturado: um TF-IDF de caracteres faz 100% nos papéis)"}


def carregar(rotulo: str, parte: str) -> dict | None:
    caminho = HERE / f"llm_{rotulo}_{parte}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def escolher_tau(resumo: dict) -> tuple[str, float] | None:

    base = resumo["sem_llm"]
    melhores = []
    for chave, r in resumo.items():
        if chave == "sem_llm":
            continue
        versao, tau = chave.split("@")
        sem_perda = all(float(r[k]) >= float(base[k]) for k in ("exercicios", "solucoes", "secoes"))
        if r["estragou"] == 0 and sem_perda and r["corrigiu"] > 0:
            melhores.append((r["corrigiu"], float(tau), versao))
    if not melhores:
        return None
    corrigiu, tau, versao = max(melhores, key=lambda m: (m[0], m[1], m[2] == "pre"))
    return versao, tau


def tabela(resumo: dict) -> list[str]:
    linhas = ["| ajuste | F1 exerc. | F1 sol. | F1 seç. | consultas | trocas | corrigiram | estragaram | sem gabarito | dano |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    base = resumo["sem_llm"]
    linhas.append(f"| sem LLM | {base['exercicios']} | {base['solucoes']} | {base['secoes']} | 0 | 0 | 0 | 0 | 0 | — |")
    for versao in ORDEM:
        for chave, r in resumo.items():
            if chave.startswith(versao + "@"):
                dano = "—" if r["dano"] is None else f"{r['dano']:.3f}"
                linhas.append(f"| {chave} | {r['exercicios']} | {r['solucoes']} | {r['secoes']} | {r['consultados']} | {r['trocas']} | {r['corrigiu']} | {r['estragou']} | {r['sem_gabarito']} | {dano} |")
    return linhas


def tempos(dados: dict) -> list[str]:
    docs = dados["documentos"]
    com_consulta = [d for d in docs if d["consultas"]]
    por_doc = [d["extracao"] + d["parser"] + d["llm"] for d in docs]
    llm = [d["llm"] for d in com_consulta]
    ordenado = sorted(llm)
    p95 = ordenado[min(len(ordenado) - 1, round(0.95 * (len(ordenado) - 1)))] if ordenado else 0.0
    subida = dados.get("subida_do_servidor_s")
    primeiro = next((d for d in docs if d.get("subida_incluida")), None)
    linhas = [
        f"- Documentos: {len(docs)}; com consulta ao LLM: {len(com_consulta)} ({sum(d['consultas'] for d in docs)} consultas, {statistics.mean(d['consultas'] for d in com_consulta):.1f} por documento com consulta, máximo {max(d['consultas'] for d in com_consulta)})." if com_consulta else "- Nenhuma consulta.",
        f"- Tempo do LLM por documento **sem a subida do servidor** (só as perguntas): média {statistics.mean(llm):.1f} s, mediana {statistics.median(llm):.1f} s, p95 {p95:.1f} s, máximo {max(llm):.1f} s (por consulta: {sum(llm) / max(sum(d['consultas'] for d in com_consulta), 1):.2f} s)." if llm else "",
        f"- Tempo total por documento (ler o PDF + parser + LLM, sem a subida): média {statistics.mean(por_doc):.1f} s, mediana {statistics.median(por_doc):.1f} s.",
    ]
    if subida:
        linhas.append(f"- **Subida do servidor: {subida:.1f} s**, paga **uma vez**, na 1ª consulta do processo (o servidor não sobe antes: conferido no harness e em teste). O 1º documento com consulta levaria {primeiro['llm'] + subida:.1f} s de LLM com a subida, contra {primeiro['llm']:.1f} s sem ela." if primeiro else f"- Subida do servidor: {subida:.1f} s (paga uma vez, na 1ª consulta).")
    return [linha for linha in linhas if linha]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rotulos", nargs="+", default=["q4", "q8", "tfidf"])
    args = parser.parse_args(argv)
    texto = ["# Árbitro LLM medido de ponta a ponta em train e val (7B.3)", "",
             "Gerado por `experiments/medicao/relatorio_llm.py` a partir de `medir_llm.py`. Corpus sintético: **só train e val; o test e o test2 não são lidos aqui**. Dano = trocas que estragaram / trocas (um bloco que o parser tinha certo e o árbitro errou). "
             "Versões da confiança: `pre` (antes da gramática, produto das probabilidades dos tokens decisivos) e `renorm` (renormalizada sobre os candidatos). Critério de aceite: dano 0 em train e val, nenhum F1 menor, zero_perda com 0 defeitos.", "",
             "**Regra do τ (só no val):** o ajuste com dano 0 no val, nenhum F1 menor que o sem LLM e mais correções; empate, o de maior limiar. Os reais e o test2 só aplicam o τ fixo.", "",
             "**Repetição com o Q8_0:** só valeria se o Q4_K_M não tivesse dano 0 em **nenhum** limiar no val; ele tem dano 0 em todos os limiares da grade que fazem alguma troca, então não foi acionada (o Q8_0 só aparece na sanidade da cadeia: 19 de 20 contra 18 de 20).", "",
             "**zero_perda com o LLM aplicado no τ escolhido** (`zero_perda.py --arbitro cache`): 0 defeitos (b) em val (40 PDFs), train (200) e nos 17 PDFs reais.", ""]
    taus = {}
    for rotulo in args.rotulos:
        val = carregar(rotulo, "val")
        if val is None:
            continue
        escolha = escolher_tau(val["resumo"])
        taus[rotulo] = {"versao": escolha[0], "tau": escolha[1]} if escolha else None
        texto += [f"## {NOMES.get(rotulo, rotulo)}", ""]
        texto.append(f"**τ escolhido no val:** " + (f"versão `{escolha[0]}`, τ = {escolha[1]}" if escolha else "**nenhum**: não há ajuste com dano 0, nenhum F1 menor e alguma correção no val.") + "")
        for parte, legenda in PARTES.items():
            dados = carregar(rotulo, parte)
            if dados is None:
                continue
            texto += ["", f"### {legenda}", ""] + tabela(dados["resumo"]) + [""] + tempos(dados)
    (HERE / "llm_medicao.md").write_text("\n".join(texto) + "\n", encoding="utf-8", newline="\n")
    (HERE / "llm_tau.json").write_text(json.dumps(taus, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(texto))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
