"""Sanidade da cadeia do assistente com o servidor REAL: os 20 prompts de referência do treino, o GGUF, a gramática e a API, de ponta a ponta; e a latência por decisão.

Uso: ``python tools/validar_cadeia_llm.py [--modelo <DADOS>/modelos/qwen15-Q4_K_M.gguf] [--threads 12 6] [--repeticoes 5] [--saida ARQUIVO.md]``. O comando do servidor vem de ``PROVARQ_LLAMA_SERVER``
(um modelo de comando com ``{modelo_wsl}``, ``{porta}``, ``{threads}``, ``{contexto}``; ver ``experiments/arbitro_llm/empacotamento.md``); sem ele, o ``llama-server`` ao lado do modelo ou no PATH.

Para cada número de threads: sobe o servidor (mede a subida), manda os 20 prompts (cada um com a sua gramática) ``--repeticoes`` vezes e compara a resposta da **primeira** passada com ``rotulo_esperado``;
mede a latência de cada decisão (média, mediana e p95; a primeira chamada de cada servidor entra à parte, é o aquecimento) e a confiança calculada (produto das probabilidades dos tokens decisivos, antes da gramática).
Se acertar menos de 19 em 20 o script diz que a cadeia tem defeito e que **não se mede mais nada** antes de achá-lo.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")

from arbitro_llm.assistente import abrir_assistente  # noqa: E402
from exercise_formatter.pipeline.llm import BackendIndisponivel  # noqa: E402

REFERENCIA = ROOT / "experiments" / "arbitro_llm" / "fixtures" / "llm" / "prompts_referencia.json"
DEFAULT_MODEL = os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "modelos", "qwen15-Q4_K_M.gguf")
OUT = ROOT / "experiments" / "medicao" / "llm_sanidade.md"


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1) + 0.4999))] if ordered else 0.0


def run(model: str, threads: int, examples: list[dict], repetitions: int) -> dict:
    assistente, motivo = abrir_assistente(model, timeout=120.0, timeout_inicio=240.0, threads=threads)
    if assistente is None:
        raise SystemExit(f"assistente indisponível: {motivo}")
    backend = assistente.backend
    result = {"threads": threads, "latencias": [], "aquecimento": None, "subida": None, "acertos": 0, "respostas": [], "confianca_certas": [], "confianca_erradas": [], "estaveis": 0}
    try:
        start = time.perf_counter()
        backend.iniciar()
        result["subida"] = time.perf_counter() - start
        result["pid"] = backend.pid
        first_pass: dict[int, str] = {}
        for repetition in range(repetitions):
            for example in examples:
                started = time.perf_counter()
                try:
                    answer = backend.gerar_restrito(example["prompt"], opcoes=example["candidates"])
                except BackendIndisponivel as error:
                    answer = f"ERRO: {error}"
                elapsed = time.perf_counter() - started
                if result["aquecimento"] is None:
                    result["aquecimento"] = elapsed
                else:
                    result["latencias"].append(elapsed)
                if repetition == 0:
                    first_pass[example["id"]] = answer
                    right = answer == example["rotulo_esperado"]
                    result["acertos"] += right
                    result["respostas"].append((example["id"], example["rotulo_esperado"], answer))
                    (result["confianca_certas"] if right else result["confianca_erradas"]).append(backend.ultima_confianca)
                elif answer == first_pass[example["id"]]:
                    result["estaveis"] += 1
    finally:
        assistente.encerrar()
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--modelo", default=DEFAULT_MODEL)
    parser.add_argument("--threads", type=int, nargs="+", default=[12, 6])
    parser.add_argument("--repeticoes", type=int, default=5)
    parser.add_argument("--referencia", default=str(REFERENCIA))
    parser.add_argument("--saida", default=str(OUT))
    args = parser.parse_args(argv)
    examples = json.loads(Path(args.referencia).read_text(encoding="utf-8"))["exemplos"]
    results = [run(args.modelo, threads, examples, args.repeticoes) for threads in args.threads]
    lines = ["# Sanidade da cadeia com o llama-server real", "",
             "Gerado por `tools/validar_cadeia_llm.py`. Servidor: " + (os.environ.get("PROVARQ_LLAMA_SERVER") or "llama-server ao lado do modelo") + f". Modelo: `{args.modelo}`. Os 20 prompts de `prompts_referencia.json` (formato v1, sem layout), cada um com a sua gramática, "
             f"temperatura 0, `cache_prompt: false`, `seed: 1`, `n_predict: 12`; {args.repeticoes} passadas.", "",
             "| threads | acertos (1ª passada) | respostas iguais nas outras passadas | subida do servidor (s) | 1ª decisão (s) | média (s) | mediana (s) | p95 (s) | confiança média dos acertos | dos erros |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    ok = True
    for r in results:
        latencies = r["latencias"]
        certas = [c for c in r["confianca_certas"] if c is not None]
        erradas = [c for c in r["confianca_erradas"] if c is not None]
        lines.append(f"| {r['threads']} | {r['acertos']} de {len(examples)} | {r['estaveis']} de {len(examples) * (args.repeticoes - 1)} | {r['subida']:.1f} | {r['aquecimento']:.2f} | {statistics.mean(latencies):.2f} | "
                     f"{statistics.median(latencies):.2f} | {percentile(latencies, 0.95):.2f} | {statistics.mean(certas) if certas else float('nan'):.4f} | {statistics.mean(erradas) if erradas else float('nan'):.4f} |")
        ok = ok and r["acertos"] >= 19
    errors = [(i, e, a) for r in results[:1] for i, e, a in r["respostas"] if e != a]
    if errors:
        lines += ["", "Erros da 1ª passada (id, esperado, resposta):", ""] + [f"- {i}: {e} -> {a}" for i, e, a in errors]
    lines += ["", ("**A cadeia está sã** (pelo menos 19 de 20)." if ok else "**DEFEITO NA CADEIA: menos de 19 de 20.** Não se mede mais nada antes de achar o defeito (formato, gramática, template de chat).")]
    Path(args.saida).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
