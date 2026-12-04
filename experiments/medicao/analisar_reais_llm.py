"""7B.4 (análise): o LLM e o TF-IDF nos casos reais rotulados, e a tabela do eixo de estrutura com todos os exercícios rotulados.

Uso: ``python experiments/medicao/analisar_reais_llm.py [--rotulo q4]`` (depois de ``coletar_reais_llm.py``). Escreve ``llm_reais.md``. O τ e a versão da confiança vêm de ``llm_tau.json`` (escolhidos no **val**); aqui só se **aplicam**.

Os casos decididos da folha (``docs/gold_blocos_reais.csv``) têm o ``rotulo_final``: o do autor (Thiago) nos 49 que ele revisou e que seguem decididos (50 revisados; o R004 saiu), em 14/11/2026, o do assistente de IA nos outros; ``gold_casos.py`` troca o rótulo do registro da 7B por esse. As respostas do
modelo são as gravadas na 7B. Os 6 casos da etapa 6 (escolhidos por serem erros do parser) não entram nas taxas. **Nada daqui ajusta coisa alguma** (treino, calibração, prompt, regra ou τ).

Certo, para um árbitro, é o **grupo** do rótulo coincidir com o do rótulo humano (exercício, solução, seção, ou "não abre nada": passo de teoria, continuação, preâmbulo, título do documento), porque é o grupo que muda a leitura. Intervalos: Wilson de 95%.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.path.insert(0, str(HERE.parent.parent / "tools"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_casos  # noqa: E402
from arbitros import group  # noqa: E402
from medir_llm import LOGS, VERSOES  # noqa: E402

from arbitro_llm.arbitro import EFEITOS  # noqa: E402

PONTOS = ("exercicio", "solucao", "secao", "titulo_recusado")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margem = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centro - margem), min(1.0, centro + margem))


def frac(k: int, n: int) -> str:
    if n == 0:
        return "n/d"
    low, high = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.0f}% [{100 * low:.0f}–{100 * high:.0f}]"


def final_label(entry: dict, version_field: str, tau: float | None) -> str:

    atual, novo = entry["rotulo_atual"], entry.get("rotulo")
    if novo is None or novo == atual or EFEITOS.get((entry["ponto"], novo)) is None:
        return atual
    confianca = entry.get(version_field)
    if tau is not None and (confianca is None or confianca < tau):
        return atual
    return novo


def metricas(casos: list[dict], decisor) -> dict:
    cp = sum(group(c["rotulo_atual"]) == group(c["humano"]) for c in casos)
    final = [decisor(c) for c in casos]
    cf = sum(group(f) == group(c["humano"]) for f, c in zip(final, casos))
    correcoes = sum(group(c["rotulo_atual"]) != group(c["humano"]) and group(f) == group(c["humano"]) for f, c in zip(final, casos))
    danos = sum(group(c["rotulo_atual"]) == group(c["humano"]) and group(f) != group(c["humano"]) for f, c in zip(final, casos))
    trocas = sum(f != c["rotulo_atual"] for f, c in zip(final, casos))
    return {"n": len(casos), "parser": cp, "arbitro": cf, "correcoes": correcoes, "danos": danos, "trocas": trocas}


def linha(nome: str, casos: list[dict], decisores: dict) -> str:
    base = metricas(casos, lambda c: c["rotulo_atual"])
    cells = [nome, str(len(casos)), frac(base["parser"], base["n"])]
    for decisor in decisores.values():
        m = metricas(casos, decisor)
        cells += [frac(m["arbitro"], m["n"]), f"{m['correcoes']} / {m['danos']} ({m['trocas']} trocas)"]
    return "| " + " | ".join(cells) + " |"


def cabecalho(decisores: dict) -> list[str]:
    cols = ["grupo", "casos", "NullArbiter (o parser)"]
    for nome in decisores:
        cols += [f"{nome}: acerto", f"{nome}: corrigiu / estragou"]
    return ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rotulo", default="q4")
    args = parser.parse_args(argv)
    taus = json.loads((HERE / "llm_tau.json").read_text(encoding="utf-8"))
    escolha = taus.get(args.rotulo)
    if not escolha:
        raise SystemExit(f"sem τ para {args.rotulo}: ver llm_medicao.md (o val não achou ajuste sem dano)")
    campo, tau = VERSOES[escolha["versao"]], escolha["tau"]
    casos = gold_casos.carregar_casos(args.rotulo)
    folha = [c for c in casos if c["fonte"] == "folha"]
    gold_casos.adicionar_tfidf(casos)
    tfidf_taus = taus.get("tfidf")

    decisores = {
        f"LLM τ={tau} ({escolha['versao']})": lambda c: final_label(c, campo, tau),
        "LLM sem limiar": lambda c: final_label(c, campo, None),
    }
    if tfidf_taus:
        tf_campo, tf_tau = VERSOES[tfidf_taus["versao"]], tfidf_taus["tau"]
        decisores[f"TF-IDF τ={tf_tau} ({tfidf_taus['versao']})"] = lambda c: final_label(c["tfidf"], tf_campo, tf_tau)
    decisores["TF-IDF sem limiar"] = lambda c: final_label(c["tfidf"], "confianca", None)

    texto = ["# O LLM e o TF-IDF nos casos reais rotulados (7B.4)", "",
             f"Gerado por `experiments/medicao/analisar_reais_llm.py`. Árbitro: `{args.rotulo}`, confiança `{escolha['versao']}`, **τ = {tau} escolhido no val** (`llm_medicao.md`) e só aplicado aqui. Casos: {len(folha)} decididos da folha de rotulagem "
             f"(gold revisado pelo autor em 14/11/2026: o rótulo final é o dele nos 49 casos que ele revisou e que seguem decididos e o do assistente de IA nos outros) e {len(casos) - len(folha)} da etapa 6. Certo = o grupo do rótulo (exercício, solução, seção, ou não abre nada) coincide com o do rótulo humano. Entre colchetes, o intervalo de Wilson de 95%.", "",
             f"**Poucas divergências:** dos {len(folha)} casos da folha, o parser diverge do rótulo humano em {sum(group(c['rotulo_atual']) != group(c['humano']) for c in folha)} no grupo ({sum(c['rotulo_atual'] != c['humano'] for c in folha)} no rótulo exato: preambulo e continuacao são do mesmo grupo); correções e danos são contagens pequenas, e nada aqui autoriza concluir além delas.", ""]
    texto += [f"## Por ponto de decisão ({len(folha)} casos da folha)", ""] + cabecalho(decisores)
    for ponto in PONTOS:
        sub = [c for c in folha if c["ponto"] == ponto]
        if sub:
            texto.append(linha(ponto, sub, decisores))
    texto.append(linha("**todos**", folha, decisores))
    texto += ["", f"## Por faixa de confiança do parser ({len(folha)} casos da folha)", ""] + cabecalho(decisores)
    for faixa, nome in (("alta", f"alta (os {sum(c['confianca_parser'] == 'alta' for c in folha)} decididos do erro confiante)"), ("media", "média"), ("baixa", "baixa")):
        sub = [c for c in folha if c["confianca_parser"] == faixa]
        if sub:
            texto.append(linha(nome, sub, decisores))
    alta = [c for c in folha if c["confianca_parser"] == "alta"]
    erros_alta = [c for c in alta if group(c["rotulo_atual"]) != group(c["humano"])]
    texto += ["", f"**Erro confiante** (blocos de confiança alta, que o programa **não** consultaria): o parser erra {frac(len(erros_alta), len(alta))} dos {len(alta)} casos de confiança alta. Aqui o LLM foi perguntado neles só para medir.", ""]
    for c in erros_alta:
        texto.append(f"- {c['ponto']}: parser `{c['rotulo_atual']}`, humano `{c['humano']}`, LLM `{c.get('rotulo')}` (confiança {c.get(campo, 0) or 0:.3f})")

    quer = [c for c in folha if c.get("rotulo") and c["rotulo"] != c["rotulo_atual"] and EFEITOS.get((c["ponto"], c["rotulo"])) is not None]
    texto += ["", "## Calibração do LLM nos reais (descritiva; não escolhe nada)", "",
              f"Os {len(quer)} casos da folha em que o LLM quer mudar o rótulo (com efeito), por confiança (`{escolha['versao']}`): quantos o humano confirma (o grupo do LLM é o do humano) e quantos contradiz (o do parser é o do humano).", "",
              "| confiança do LLM | quer mudar | humano confirma o LLM | humano contradiz o LLM (o parser estava certo) | nenhum dos dois |", "| --- | --- | --- | --- | --- |"]
    for nome, baixo, alto in (("< 0,5", 0.0, 0.5), ("0,5 a 0,9", 0.5, 0.9), ("0,9 a 0,99", 0.9, 0.99), (">= 0,99", 0.99, 1.01)):
        faixa = [c for c in quer if baixo <= (c.get(campo) or 0.0) < alto]
        confirma = sum(group(c["rotulo"]) == group(c["humano"]) and group(c["rotulo_atual"]) != group(c["humano"]) for c in faixa)
        contradiz = sum(group(c["rotulo_atual"]) == group(c["humano"]) and group(c["rotulo"]) != group(c["humano"]) for c in faixa)
        texto.append(f"| {nome} | {len(faixa)} | {confirma} | {contradiz} | {len(faixa) - confirma - contradiz} |")
    por_ponto = Counter((c["ponto"], c["rotulo_atual"], c["rotulo"]) for c in quer if group(c["rotulo_atual"]) == group(c["humano"]) and group(c["rotulo"]) != group(c["humano"]))
    texto += ["", "Onde o LLM contradiz um parser que estava certo (ponto, rótulo do parser, rótulo do LLM): " + "; ".join(f"{v}× {k}" for k, v in por_ponto.most_common()) + ".", ""]
    texto += ["", "## Eixo de estrutura (7.3): todos os exercícios rotulados", "",
              f"Exercícios e soluções rotulados: {sum(1 for c in folha if c['ponto'] in ('exercicio', 'solucao') and c.get('eixos'))} da folha ({sum(1 for c in folha if c['ponto'] in ('exercicio', 'solucao') and c.get('eixos') and group(c['rotulo_atual']) != group(c['humano']))} errados do parser) e os 5 passos de teoria da Isomeria (etapa 6, errados). `estrutura` conta os sinais `numeracao`, `estilo_minoritario`, `sem_alternativas` e `texto_de_instrucao` (`experiments/arbitro_llm/structure_axis.py`). "
              "**Só medição**: o critério de consulta não mudou.", ""]
    for ponto, nome in (("exercicio", "Exercícios"), ("solucao", "Soluções")):
        sub = [c for c in casos if c["ponto"] == ponto and c.get("eixos")]
        texto += [f"### {nome} ({len(sub)})", "", "| estrutura | certos | errados | sinais (nos certos / nos errados) |", "| --- | --- | --- | --- |"]
        for nivel in ("alta", "media", "baixa"):
            certos = [c for c in sub if c["eixos"]["estrutura"] == nivel and group(c["rotulo_atual"]) == group(c["humano"])]
            errados = [c for c in sub if c["eixos"]["estrutura"] == nivel and group(c["rotulo_atual"]) != group(c["humano"])]
            sinais_c = Counter(s for c in certos for s in c["eixos"]["sinais"])
            sinais_e = Counter(s for c in errados for s in c["eixos"]["sinais"])
            texto.append(f"| {nivel} | {len(certos)} | {len(errados)} | {dict(sinais_c) or '-'} / {dict(sinais_e) or '-'} |")
        certos_mb = sum(1 for c in sub if c["eixos"]["estrutura"] != "alta" and group(c["rotulo_atual"]) == group(c["humano"]))
        certos = sum(1 for c in sub if group(c["rotulo_atual"]) == group(c["humano"]))
        errados_alta = sum(1 for c in sub if c["eixos"]["estrutura"] == "alta" and group(c["rotulo_atual"]) != group(c["humano"]))
        errados = sum(1 for c in sub if group(c["rotulo_atual"]) != group(c["humano"]))
        texto += ["", f"- **Custo de consulta** se o eixo mandasse consultar: {frac(certos_mb, certos)} dos certos cairiam em estrutura média ou baixa (consultas sem necessidade).",
                  f"- **Erro confiante**: {errados_alta} de {errados} errados ficam em estrutura alta (não seriam consultados)." if errados else "- Nenhum exercício errado entre os rotulados.", ""]
    resumo = HERE / f"llm_reais_{args.rotulo}.json"
    if resumo.exists():
        dados = json.loads(resumo.read_text(encoding="utf-8"))
        texto += ["## Guarda dos 17 PDFs com o LLM ligado no τ fixo", "",
                  "| PDF | consultas (programa) | trocas | sem LLM | com LLM | esperado (gold_real) |", "| --- | --- | --- | --- | --- | --- |"]
        iguais = 0
        for d in dados["documentos"]:
            texto.append(f"| {d['doc'][:46]} | {d['do_programa']} | {d['trocas']} | {'/'.join(d['contagens_sem'])} | {'/'.join(d['contagens_com'])} | {'/'.join(d['esperado']) if d['esperado'] else '—'} |")
            iguais += d["contagens_sem"] == d["contagens_com"]
        texto += ["", f"Contagens (exercícios/soluções/seções sem auxiliares) iguais com e sem LLM em {iguais} de {len(dados['documentos'])} PDFs.", ""]
        import statistics

        docs = dados["documentos"]
        llm = [d["llm"] for d in docs]
        ordenado = sorted(llm)
        p95 = ordenado[min(len(ordenado) - 1, round(0.95 * (len(ordenado) - 1)))]
        total_programa = sum(d["do_programa"] for d in docs)
        subida = dados.get("subida_do_servidor_s")
        primeiro = next((d for d in docs if d.get("subida_incluida")), None)
        texto += ["### Tempo por documento nos reais (as perguntas do programa mais as dos casos rotulados; sem a subida)", "",
                  f"- Tempo do LLM por documento: média {statistics.mean(llm):.0f} s, mediana {statistics.median(llm):.0f} s, p95 {p95:.0f} s, máximo {max(llm):.0f} s ({max(docs, key=lambda d: d['llm'])['doc'][:30]}); "
                  f"{sum(d['consultas'] for d in docs)} consultas em {len(docs)} documentos, das quais {total_programa} são as que o programa faria (teto de 120 por documento).",
                  f"- O teto de 120 corta o edital (1.684 candidatos, só 120 perguntados); sem o teto o tempo dele seria cerca de 14 vezes maior.",
                  (f"- Subida do servidor: **{subida:.1f} s**, paga uma vez, na 1ª consulta. O 1º documento com consulta ({primeiro['doc'][:30]}) levou {primeiro['llm'] + subida:.0f} s de LLM com a subida e {primeiro['llm']:.0f} s sem ela." if primeiro and subida else ""), ""]
    (HERE / "llm_reais.md").write_text("\n".join(texto) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(texto))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
