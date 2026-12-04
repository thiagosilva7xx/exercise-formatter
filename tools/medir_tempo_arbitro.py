"""Tempo do árbitro por documento, em CPU, com o servidor falso (``tests/fixtures/fake_llama_server.py``, latência configurável): sem modelo real.

Uso: ``python tools/medir_tempo_arbitro.py [--latencia 0.3] [--teto 120] [--saida ARQUIVO.md] [PDF...]`` (sem PDFs, os 17 reais de ``gold_real``). Escreve ``experiments/medicao/tempo_arbitro.md``.

Para cada PDF: as consultas elegíveis (blocos de confiança média e baixa que chegariam ao árbitro), as feitas (até o teto de 120 por documento, ``ArbiterConfig.max_consultas``) e as cortadas; o tempo de ler o PDF
(extração e parser, sem árbitro) e o tempo **a mais** com o árbitro (o ``llama-server`` falso responde "manter" depois de ``--latencia`` segundos, então só se mede a consulta: o tempo de uma troca real é a leitura de novo).
O tempo sem o teto é **estimado**: elegíveis x (latência + o custo de uma consulta além dela, medido no próprio documento); medir o edital (1.684 candidatos) de verdade levaria o tempo da estimativa.
**A medição com o modelo real fica para a 7B**: a latência de um modelo de 1,5 a 3 B em CPU é um número a medir, não a suposição daqui.
"""

from __future__ import annotations

import argparse
import platform
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))
sys.stdout.reconfigure(encoding="utf-8")

import gold_real  # noqa: E402

from exercise_formatter.extraction.pdf import PdfExtractor  # noqa: E402
from arbitro_llm.visao import DocumentView  # noqa: E402
from exercise_formatter.parsing.docx_parser import parse_docx_document_full  # noqa: E402
from arbitro_llm.arbitro import ArbiterConfig, collect_requests  # noqa: E402
from arbitro_llm.llm_arbitro import LlamaServerArbitroBackend, LlamaServerArbitroConfig, LLMArbiter  # noqa: E402
from arbitro_llm.leitura import document_from_rich  # noqa: E402

FAKE = ROOT / "tests" / "fixtures" / "fake_llama_server.py"
OUT = ROOT / "experiments" / "medicao" / "tempo_arbitro.md"


def measure(path: Path, backend: LlamaServerArbitroBackend, latency: float, ceiling: int) -> dict:
    start = time.perf_counter()
    rich = PdfExtractor(path).extract()
    extraction = time.perf_counter() - start
    start = time.perf_counter()
    document_from_rich(rich)
    parsing = time.perf_counter() - start
    parsed = parse_docx_document_full(rich)
    eligible = len(collect_requests(DocumentView(rich), *parsed))
    done = min(eligible, ceiling)
    start = time.perf_counter()
    with_arbiter = document_from_rich(rich, LLMArbiter(backend), ArbiterConfig(max_consultas=ceiling))
    total = time.perf_counter() - start
    extra = max(0.0, total - parsing)
    per_query = extra / done if done else 0.0
    assert with_arbiter.arbiter is not None
    return {
        "pdf": path.name, "elegiveis": eligible, "feitas": with_arbiter.arbiter.queried, "cortadas": with_arbiter.arbiter.truncated, "falhas": with_arbiter.arbiter.failures,
        "leitura": extraction + parsing, "extra": extra, "por_consulta": per_query, "sem_teto": eligible * max(per_query, latency) if done else 0.0,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="*")
    parser.add_argument("--latencia", type=float, default=0.3, help="segundos que o servidor falso demora por consulta")
    parser.add_argument("--teto", type=int, default=120)
    parser.add_argument("--saida", default=str(OUT))
    args = parser.parse_args(argv)
    paths = [Path(p) for p in args.pdfs] or gold_real.pdf_files()
    config = LlamaServerArbitroConfig("", "", timeout=max(10.0, 10 * args.latencia), timeout_inicio=30.0,
                               comando=(sys.executable, "-u", str(FAKE), "--modo", "ok", "--rotulo", "manter", "--latencia", str(args.latencia)))
    rows = []
    with LlamaServerArbitroBackend(config) as backend:
        for path in paths:
            try:
                row = measure(path, backend, args.latencia, args.teto)
            except Exception as error:  # noqa: BLE001  (o PDF só de imagem não tem texto)
                print(f"{path.name}: {type(error).__name__}", file=sys.stderr)
                continue
            rows.append(row)
            print(f"{row['pdf'][:44]:44} elegíveis {row['elegiveis']:5} feitas {row['feitas']:4} extra {row['extra']:7.1f}s", flush=True)
    lines = ["# Tempo do árbitro por documento (servidor falso, CPU)", "",
             f"Gerado por `tools/medir_tempo_arbitro.py`. Latência do servidor falso: **{args.latencia:g} s por consulta**; teto: {args.teto} consultas por documento. Máquina: {platform.processor() or platform.machine()}, "
             f"{os.cpu_count()} CPUs lógicas, Python {platform.python_version()}. **Sem modelo real:** a medição com o modelo é da etapa 7B (a latência de um modelo de 1,5 a 3 B em CPU é um número a medir).", "",
             "| PDF | elegíveis | feitas (teto) | cortadas | falhas | ler o PDF (s) | árbitro a mais (s) | por consulta (s) | sem o teto (s, estimado) |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['pdf'][:48]} | {r['elegiveis']} | {r['feitas']} | {r['cortadas']} | {r['falhas']} | {r['leitura']:.1f} | {r['extra']:.1f} | {r['por_consulta']:.2f} | {r['sem_teto']:.0f} |")
    total_read, total_extra = sum(r["leitura"] for r in rows), sum(r["extra"] for r in rows)
    capped = sum(r["cortadas"] for r in rows)
    worst = max(rows, key=lambda r: r["extra"]) if rows else None
    lines += ["", f"Total: {len(rows)} PDFs; ler: {total_read:.0f} s; árbitro a mais: {total_extra:.0f} s ({100 * total_extra / max(total_read, 1):.0f}% do tempo de leitura); consultas cortadas pelo teto: {capped}.",
              f"Sem o teto, o total estimado do árbitro seria {sum(r['sem_teto'] for r in rows):.0f} s (o teto o limita a {total_extra:.0f} s)."]
    if worst:
        lines.append(f"Pior documento com o teto: {worst['pdf'][:60]}, {worst['extra']:.0f} s a mais. Com {args.teto} consultas por documento e uma latência de L segundos por consulta, o pior caso é cerca de {args.teto} x L s a mais por documento.")
    Path(args.saida).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
