"""As estatísticas do LLM Q4_K_M e do TF-IDF nos casos reais, com o gold revisado pelo autor; escreve ``llm_reais_estatisticas.md``.

Uso: ``python experiments/medicao/llm_reais_estatisticas.py`` (depois de ``coletar_casos_faltantes.py``). Lê o registro de respostas da 7B (``reais_q4.jsonl``, que não é rodado de novo) e o ``rotulo_final`` do gold (``gold_casos.py``). O τ e a versão da
confiança vêm de ``llm_tau.json`` (escolhidos só no val, 7B.3); **nada aqui ajusta coisa alguma**.

Os 6 casos da etapa 6 (escolhidos por serem erros do parser) ficam **fora de todas as taxas**; os casos da folha (sorteados, em rodízio entre PDF e ponto) são os únicos que entram.
Certo = o **grupo** do rótulo coincide com o do humano (exercício, solução, seção, ou "não abre nada"). Decisão do árbitro = ``analisar_reais_llm.final_label`` (a troca vale se tem efeito e a confiança chega ao τ).
Calibração (Brier, ECE, risco-cobertura): a confiança que o modelo dá à **sua resposta** contra a resposta estar certa (o grupo do rótulo que ele escolheu é o do humano), sem limiar.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_casos  # noqa: E402
from analisar_reais_llm import final_label, wilson  # noqa: E402
from arbitros import group  # noqa: E402
from medir_llm import VERSOES  # noqa: E402

OUT = HERE / "llm_reais_estatisticas.md"
OLD = {"parser": 185, "llm": 141, "tfidf": 181, "n": 194, "danos": 47, "correcoes": 3, "p": 4e-11}
OLD_8D = {"parser": 187, "llm": 142, "tfidf": 183, "n": 199, "danos": 49, "correcoes": 4, "tfidf_danos": 4, "p": "7.1e-11", "p_tfidf": "0.125", "p_llm_tfidf": "2.7e-08",
          "llm_resposta": 141, "tfidf_resposta": 88, "brier_llm": 0.251, "ece_llm": 0.202, "brier_tfidf": 0.350, "ece_tfidf": 0.321}
CORRECTION_MARK = "valor da coluna dele na revisão: "


def frac(k: int, n: int) -> str:
    low, high = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% [{100 * low:.0f}–{100 * high:.0f}]"


def mcnemar_exato(a_certo: list[bool], b_certo: list[bool]) -> tuple[int, int, float]:

    only_a = sum(x and not y for x, y in zip(a_certo, b_certo))
    only_b = sum(y and not x for x, y in zip(a_certo, b_certo))
    n = only_a + only_b
    if n == 0:
        return only_a, only_b, 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return only_a, only_b, min(1.0, 2 * tail)


def fmt_p(p: float) -> str:
    return f"{p:.2g}" if p < 0.001 else f"{p:.3f}"


def brier(confs: list[float], certos: list[bool]) -> float:
    return sum((c - (1.0 if ok else 0.0)) ** 2 for c, ok in zip(confs, certos)) / len(confs)


def ece(confs: list[float], certos: list[bool], bins: int = 10) -> tuple[float, list[tuple[int, int, float, float]]]:
    total = len(confs)
    rows, value = [], 0.0
    for i in range(bins):
        low, high = i / bins, (i + 1) / bins
        idx = [j for j, c in enumerate(confs) if (low <= c < high) or (i == bins - 1 and c == 1.0)]
        if not idx:
            continue
        acc = sum(certos[j] for j in idx) / len(idx)
        conf = sum(confs[j] for j in idx) / len(idx)
        value += len(idx) / total * abs(acc - conf)
        rows.append((i, len(idx), conf, acc))
    return value, rows


def risco_cobertura(confs: list[float], certos: list[bool]) -> list[tuple[int, int, float]]:
    order = sorted(range(len(confs)), key=lambda j: -confs[j])
    out = []
    for share in (10, 25, 50, 75, 100):
        k = max(1, round(len(order) * share / 100))
        top = order[:k]
        out.append((share, k, sum(certos[j] for j in top) / k))
    return out


def decisoes(casos: list[dict], arbitro: str, campo: str, tau: float | None, humano) -> list[dict]:

    out = []
    for c in casos:
        fonte = c if arbitro == "llm" else c["tfidf"]
        final = final_label(fonte, campo, tau) if arbitro != "parser" else c["rotulo_atual"]
        out.append({"final": final, "certo": group(final) == group(humano(c)), "parser_certo": group(c["rotulo_atual"]) == group(humano(c)), "caso": c})
    return out


def resumo(dec: list[dict]) -> dict:
    return {"n": len(dec), "certos": sum(d["certo"] for d in dec), "correcoes": sum((not d["parser_certo"]) and d["certo"] for d in dec), "danos": sum(d["parser_certo"] and not d["certo"] for d in dec),
            "trocas": sum(d["final"] != d["caso"]["rotulo_atual"] for d in dec)}


def main() -> int:
    taus = json.loads((HERE / "llm_tau.json").read_text(encoding="utf-8"))
    tau, versao = taus["q4"]["tau"], taus["q4"]["versao"]
    campos = {"antes da gramática (`pre`)": VERSOES["pre"], "renormalizada (`renorm`)": VERSOES["renorm"]} if "renorm" in VERSOES else {"antes da gramática (`pre`)": VERSOES["pre"]}
    todos = gold_casos.carregar_casos("q4")
    gold_casos.adicionar_tfidf(todos)
    folha = [c for c in todos if c["fonte"] == "folha"]
    etapa6 = [c for c in todos if c["fonte"] == "etapa6"]
    humano_novo = lambda c: c["humano"]
    humano_antigo = lambda c: c["humano"]
    nao_sei_do_assistente = {(r["pdf"], r["id"].split(":", 1)[1]) for r in gold_casos.gold_da_folha().values() if r["rotulo_assistente"] == "nao_sei"}
    antigos = [c for c in gold_casos.entradas("q4") if c.get("humano") and c.get("fonte") == "folha" and (c["doc"], c["id"]) not in nao_sei_do_assistente]
    gold_casos.adicionar_tfidf(antigos)
    for c in antigos:
        c["caso"] = f"{c['doc'][:18]}:{c['id']}"
    por_chave = {(c["doc"], c["id"]): c["caso"] for c in folha}
    import csv

    for r in csv.DictReader(open(ROOT / "docs" / "gold_blocos_reais_fora_da_avaliacao.csv", encoding="utf-8-sig", newline="")):
        por_chave[(r["pdf"], r["id"].split(":", 1)[1])] = r["id"]
    for c in antigos:
        c["caso"] = por_chave.get((c["doc"], c["id"]), c["caso"])
    campo_pre = VERSOES[versao]

    def tres_decisores(casos, humano):
        return {"parser": decisoes(casos, "parser", campo_pre, None, humano), "llm": decisoes(casos, "llm", campo_pre, tau, humano), "tfidf": decisoes(casos, "tfidf", campo_pre, tau, humano)}

    novo = tres_decisores(folha, humano_novo)
    lines = [
        "# O LLM e o TF-IDF nos casos reais, com o gold revisado (recalculado com duas correções do autor)",
        "",
        f"Gerado por `experiments/medicao/llm_reais_estatisticas.py`. Gold: `docs/gold_blocos_reais.csv`, rótulo final (o do autor nos 49 casos que ele revisou e que seguem decididos; nos outros, o do assistente). **{len(folha)} casos da folha decididos**; "
        f"os {len(etapa6)} da etapa 6 (escolhidos por serem erros do parser) ficam fora de todas as taxas. Árbitros: o parser (`NullArbiter`), o LLM Q4_K_M e o TF-IDF, os dois com **τ = {tau}, confiança `{versao}` (antes da gramática)**, escolhidos só no val na 7B; "
        "as respostas do modelo são as gravadas na 7B (não foi rodado de novo, exceto o(s) caso(s) sem resposta, coletado(s) depois). Certo = o grupo do rótulo é o do humano. Entre colchetes, o intervalo de Wilson de 95%.",
        "",
        "## Acerto por árbitro, correções e danos",
        "",
        "| árbitro | acerto | corrigiu | estragou | trocas |",
        "| --- | --- | --- | --- | --- |",
    ]
    nomes = {"parser": "parser (NullArbiter)", "llm": f"LLM Q4_K_M, τ = {tau}", "tfidf": f"TF-IDF, τ = {tau}"}
    for chave, nome in nomes.items():
        r = resumo(novo[chave])
        lines.append(f"| {nome} | {frac(r['certos'], r['n'])} | {r['correcoes']} | {r['danos']} | {r['trocas']} |")
    for arb, rot in (("llm", "LLM sem limiar"), ("tfidf", "TF-IDF sem limiar")):
        r = resumo(decisoes(folha, arb, campo_pre, None, humano_novo))
        lines.append(f"| {rot} | {frac(r['certos'], r['n'])} | {r['correcoes']} | {r['danos']} | {r['trocas']} |")
    lines += ["", "Com a outra versão da confiança (a mesma τ = 0,5, só para ver; o τ foi escolhido na versão `pre`):", "", "| árbitro | acerto | corrigiu | estragou |", "| --- | --- | --- | --- |"]
    for nome_campo, campo in campos.items():
        for arb, rot in (("llm", "LLM"), ("tfidf", "TF-IDF")):
            r = resumo(decisoes(folha, arb, campo, tau, humano_novo))
            lines.append(f"| {rot}, {nome_campo} | {frac(r['certos'], r['n'])} | {r['correcoes']} | {r['danos']} |")

    lines += ["", "## Teste exato de McNemar (decisões com τ, pareadas por caso)", "", "| par | só o primeiro certo | só o segundo certo | p (bilateral, exato) |", "| --- | --- | --- | --- |"]
    pares = (("parser", "llm", "parser × LLM"), ("parser", "tfidf", "parser × TF-IDF"), ("llm", "tfidf", "LLM × TF-IDF"))
    mc_novo = {}
    for a, b, rot in pares:
        x, y, p = mcnemar_exato([d["certo"] for d in novo[a]], [d["certo"] for d in novo[b]])
        mc_novo[rot] = (x, y, p)
        lines.append(f"| {rot} | {x} | {y} | {fmt_p(p)} |")

    lines += ["", "## Calibração e risco–cobertura (sem limiar; a confiança do modelo na sua resposta)", ""]
    for arb, rot in (("llm", "LLM Q4_K_M"), ("tfidf", "TF-IDF")):
        for nome_campo, campo in campos.items():
            fonte = (lambda c: c) if arb == "llm" else (lambda c: c["tfidf"])
            confs = [fonte(c).get(campo) if campo in fonte(c) else None for c in folha]
            keep = [i for i, v in enumerate(confs) if v is not None]
            confs = [confs[i] for i in keep]
            certos = [group(fonte(folha[i])["rotulo"]) == group(folha[i]["humano"]) for i in keep]
            value, rows = ece(confs, certos)
            lines += [f"### {rot}, confiança {nome_campo} (n = {len(confs)})", "",
                      f"Acerto da resposta: {frac(sum(certos), len(certos))}. **Brier {brier(confs, certos):.3f}**, **ECE (10 faixas) {value:.3f}**.", "",
                      "| faixa de confiança | casos | confiança média | acerto |", "| --- | --- | --- | --- |"]
            for i, n, conf, acc in rows:
                lines.append(f"| {i / 10:.1f}–{(i + 1) / 10:.1f} | {n} | {conf:.3f} | {acc:.3f} |")
            lines += ["", "Risco–cobertura (acerto no topo das respostas por confiança): " + "; ".join(f"topo {s}% ({k} casos): {100 * acc:.0f}%" for s, k, acc in risco_cobertura(confs, certos)) + ".", ""]

    lines += ["## Os 6 casos da etapa 6 (fora das taxas)", "", "| caso | ponto | humano | parser | LLM (resposta) | TF-IDF (resposta) |", "| --- | --- | --- | --- | --- | --- |"]
    for c in etapa6:
        lines.append(f"| {c['caso']} | {c['ponto']} | {c['humano']} | {c['rotulo_atual']} | {c['rotulo']} | {c['tfidf']['rotulo']} |")

    antigo = tres_decisores(antigos, humano_antigo)
    mc_antigo = {rot: mcnemar_exato([d["certo"] for d in antigo[a]], [d["certo"] for d in antigo[b]]) for a, b, rot in pares}
    ra, rn = {k: resumo(v) for k, v in antigo.items()}, {k: resumo(v) for k, v in novo.items()}
    lines += [
        "",
        "## O que mudou frente à 7B",
        "",
        f"A coluna \"7B (relatório)\" são os números publicados ({OLD['n']} casos, rótulos do assistente); \"7B reproduzido\" refaz a conta com o mesmo código sobre os casos de então ({len(antigos)}), para provar que a diferença vem do gold e não do código.",
        "",
        "| medida | 7B (relatório) | 7B reproduzido | gold revisado |",
        "| --- | --- | --- | --- |",
        f"| casos da folha decididos | {OLD['n']} | {len(antigos)} | {len(folha)} |",
        f"| parser: acerto | {OLD['parser']}/{OLD['n']} | {ra['parser']['certos']}/{ra['parser']['n']} | {rn['parser']['certos']}/{rn['parser']['n']} |",
        f"| LLM τ = {tau}: acerto | {OLD['llm']}/{OLD['n']} | {ra['llm']['certos']}/{ra['llm']['n']} | {rn['llm']['certos']}/{rn['llm']['n']} |",
        f"| TF-IDF τ = {tau}: acerto | {OLD['tfidf']}/{OLD['n']} | {ra['tfidf']['certos']}/{ra['tfidf']['n']} | {rn['tfidf']['certos']}/{rn['tfidf']['n']} |",
        f"| LLM: danos / correções | {OLD['danos']} / {OLD['correcoes']} | {ra['llm']['danos']} / {ra['llm']['correcoes']} | {rn['llm']['danos']} / {rn['llm']['correcoes']} |",
        f"| McNemar parser × LLM (p) | {OLD['p']:.0e} | {fmt_p(mc_antigo['parser × LLM'][2])} | {fmt_p(mc_novo['parser × LLM'][2])} |",
        "",
    ]
    mudou = []
    for chave in ("parser", "llm", "tfidf"):
        antes = {d["caso"]["caso"]: d["certo"] for d in antigo[chave]}
        depois = {d["caso"]["caso"]: d["certo"] for d in novo[chave]}
        for caso in sorted(set(antes) | set(depois)):
            if antes.get(caso) != depois.get(caso):
                mudou.append((chave, caso, antes.get(caso), depois.get(caso)))
    lines += ["Casos em que a correção de um árbitro mudou por causa do gold (arbitro, caso, antes → depois; `—` = o caso não existia nesse gold):", ""]
    for chave, caso, a, d in mudou:
        sim = lambda v: "—" if v is None else ("certo" if v else "errado")
        lines.append(f"- {chave}: {caso}: {sim(a)} → {sim(d)}")
    lines += ["", f"Total: {len(mudou)} mudanças de correção; elas vêm de (i) rótulos que o autor mudou, (ii) os 6 casos que eram `nao_sei` e entraram, (iii) o R004, que saiu.", ""]
    antes_8g = {r["id"]: r["ajuste_do_autor"].split(CORRECTION_MARK, 1)[1].strip() for r in gold_casos.gold_da_folha().values() if CORRECTION_MARK in r["ajuste_do_autor"]}
    humano_8d = lambda c: antes_8g.get(c["caso"], c["humano"])
    d8 = tres_decisores(folha, humano_8d)
    r8 = {k: resumo(v) for k, v in d8.items()}
    mc8 = {rot: mcnemar_exato([d["certo"] for d in d8[a]], [d["certo"] for d in d8[b]]) for a, b, rot in pares}

    def resposta(arb, humano):
        fonte = (lambda c: c) if arb == "llm" else (lambda c: c["tfidf"])
        confs = [fonte(c)[campo_pre] for c in folha]
        certos = [group(fonte(c)["rotulo"]) == group(humano(c)) for c in folha]
        return sum(certos), brier(confs, certos), ece(confs, certos)[0]

    lines += [
        "## O que mudou com as duas correções do autor",
        "",
        "Depois da revisão, o autor corrigiu dois rótulos (" + "; ".join(f"{caso.split(':')[0]}: {antes} → " + next(c["humano"] for c in folha if c["caso"] == caso) for caso, antes in sorted(antes_8g.items()))
        + "). Nenhuma resposta do modelo foi consultada de novo: os casos são os mesmos, só o rótulo humano mudou, e as respostas gravadas na 7B (e a única coletada depois) foram reaproveitadas. "
        "A coluna \"revisão (relatório)\" são os números publicados; \"revisão reproduzida\" refaz a conta com este código e os dois rótulos de antes.",
        "",
        "| medida | revisão (relatório) | revisão reproduzida | com as correções |",
        "| --- | --- | --- | --- |",
        f"| parser: acerto | {OLD_8D['parser']}/{OLD_8D['n']} | {r8['parser']['certos']}/{r8['parser']['n']} | {frac(rn['parser']['certos'], rn['parser']['n'])} |",
        f"| LLM τ = {tau}: acerto | {OLD_8D['llm']}/{OLD_8D['n']} | {r8['llm']['certos']}/{r8['llm']['n']} | {frac(rn['llm']['certos'], rn['llm']['n'])} |",
        f"| LLM: correções / danos | {OLD_8D['correcoes']} / {OLD_8D['danos']} | {r8['llm']['correcoes']} / {r8['llm']['danos']} | {rn['llm']['correcoes']} / {rn['llm']['danos']} |",
        f"| TF-IDF τ = {tau}: acerto | {OLD_8D['tfidf']}/{OLD_8D['n']} | {r8['tfidf']['certos']}/{r8['tfidf']['n']} | {frac(rn['tfidf']['certos'], rn['tfidf']['n'])} |",
        f"| TF-IDF: correções / danos | 0 / {OLD_8D['tfidf_danos']} | {r8['tfidf']['correcoes']} / {r8['tfidf']['danos']} | {rn['tfidf']['correcoes']} / {rn['tfidf']['danos']} |",
        f"| McNemar parser × LLM (p) | {OLD_8D['p']} | {fmt_p(mc8['parser × LLM'][2])} | {fmt_p(mc_novo['parser × LLM'][2])} |",
        f"| McNemar parser × TF-IDF (p) | {OLD_8D['p_tfidf']} | {fmt_p(mc8['parser × TF-IDF'][2])} | {fmt_p(mc_novo['parser × TF-IDF'][2])} |",
        f"| McNemar LLM × TF-IDF (p) | {OLD_8D['p_llm_tfidf']} | {fmt_p(mc8['LLM × TF-IDF'][2])} | {fmt_p(mc_novo['LLM × TF-IDF'][2])} |",
    ]
    for arb, rot in (("llm", "LLM"), ("tfidf", "TF-IDF")):
        a8, b8, e8 = resposta(arb, humano_8d)
        ag, bg, eg = resposta(arb, humano_novo)
        lines.append(f"| {rot} sem limiar: acerto da resposta; Brier; ECE (`{versao}`) | {OLD_8D[arb + '_resposta']}/{OLD_8D['n']}; {OLD_8D['brier_' + arb]:.3f}; {OLD_8D['ece_' + arb]:.3f} | {a8}/{len(folha)}; {b8:.3f}; {e8:.3f} | {ag}/{len(folha)}; {bg:.3f}; {eg:.3f} |")
    lines += ["", "Casos em que a correção de um árbitro (com τ) mudou da revisão para as correções:", ""]
    trocou = 0
    for chave in ("parser", "llm", "tfidf"):
        for a, d in zip(d8[chave], novo[chave]):
            if a["certo"] != d["certo"]:
                trocou += 1
                lines.append(f"- {chave}: {d['caso']['caso']} (resposta `{d['final']}`): {'certo' if a['certo'] else 'errado'} → {'certo' if d['certo'] else 'errado'}")
    lines += ["", f"Total: {trocou} mudanças. Certo = o grupo do rótulo é o do humano; `preambulo` e `continuacao` são o mesmo grupo (não abrem nada) e `secao` é outro.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"gravado {OUT}")
    for k, v in rn.items():
        print(k, v)
    print({k: (v[0], v[1], fmt_p(v[2])) for k, v in mc_novo.items()})
    print("antigo reproduzido:", {k: v["certos"] for k, v in ra.items()}, ra["llm"]["danos"], ra["llm"]["correcoes"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
