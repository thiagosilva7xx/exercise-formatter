"""``LlamaServerArbitroBackend`` (o servidor com a confiança do árbitro) contra um servidor HTTP falso em stdlib (``tests/fixtures/fake_llama_server.py``) que roda como processo filho de verdade, sem modelo.

Confere: o processo filho é iniciado e encerrado (só ele), só se fala com 127.0.0.1, a pergunta leva temperatura 0 e a gramática dos rótulos, a confiança vem das probabilidades dos tokens
decisivos, e qualquer falha (lenta, JSON inválido, rótulo fora do permitido, queda no meio, início lento) é ``BackendIndisponivel`` e, no árbitro, ``manter`` com um aviso.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import pytest

from arbitro_llm.arbitro import MANTER, PONTOS, Pedido
from arbitro_llm.llm_arbitro import LlamaServerArbitroBackend as LlamaServerBackend
from arbitro_llm.llm_arbitro import LlamaServerArbitroConfig as LlamaServerConfig
from arbitro_llm.llm_arbitro import LLMArbiter, confianca_da_decisao, prefixo_decisivo

from exercise_formatter.pipeline.llm import HOST, BackendIndisponivel, caminho_wsl, expandir_comando, gramatica_de_opcoes

FAKE = str(Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "fake_llama_server.py")
OPCOES = ["manter", "exercicio", "passo_de_teoria", "continuacao"]


def backend(*args: str, timeout: float = 20.0, timeout_inicio: float = 60.0) -> LlamaServerBackend:
    return LlamaServerBackend(LlamaServerConfig("", "", timeout=timeout, timeout_inicio=timeout_inicio, comando=(sys.executable, "-u", FAKE, *args)))


@pytest.fixture()
def servers():

    created: list[LlamaServerBackend] = []

    def make(*args, **kwargs):
        item = backend(*args, **kwargs)
        created.append(item)
        return item

    yield make
    for item in created:
        item.encerrar()


def pedido() -> Pedido:
    return Pedido(id="exercicio@10", ponto="exercicio", texto="2. Descarte o que não for essencial.", contexto_antes=("1. Calcule.",), contexto_depois=(),
                  rotulo_atual="exercicio", confianca="baixa", permitidos=PONTOS["exercicio"], inicio=10)




def test_the_decisive_prefix_is_the_shortest_start_no_other_option_has():
    assert prefixo_decisivo("continuacao", OPCOES) == 1
    assert prefixo_decisivo("passo_de_teoria", OPCOES) == 1
    assert prefixo_decisivo("exercicio", ["manter", "exercicio", "exemplo"]) == 4
    assert prefixo_decisivo("a", ["a", "ab"]) == 1


def test_the_confidence_is_the_product_of_the_decisive_tokens_only():
    opcoes = ["manter", "secao", "preambulo", "continuacao"]
    antigo = [{"content": "sec", "probs": [{"tok_str": "sec", "prob": 0.9}, {"tok_str": "x", "prob": 0.05}]}, {"content": "ao", "probs": [{"tok_str": "ao", "prob": 0.3}]}]
    novo = [{"token": "sec", "logprob": math.log(0.9)}, {"token": "ao", "logprob": math.log(0.3)}]
    assert confianca_da_decisao("secao", opcoes, antigo) == pytest.approx(0.9)
    assert confianca_da_decisao("secao", opcoes, novo) == pytest.approx(0.9)
    dois = [{"token": "e", "prob": 0.8}, {"token": "xer", "prob": 0.5}, {"token": "cicio", "prob": 0.1}]
    assert confianca_da_decisao("exercicio", ["manter", "exercicio", "exemplo"], dois) == pytest.approx(0.4)


def test_the_confidence_is_none_when_the_probabilities_are_missing_or_do_not_match():
    opcoes = ["manter", "secao"]
    assert confianca_da_decisao("secao", opcoes, []) is None
    assert confianca_da_decisao("secao", opcoes, [{"token": "sec"}]) is None
    assert confianca_da_decisao("secao", opcoes, [{"token": "xyz", "prob": 0.9}]) is None
    assert confianca_da_decisao("secao", opcoes, [{"content": "sec", "probs": [{"tok_str": "outro", "prob": 0.9}]}]) is None




def test_it_starts_a_child_asks_and_ends_only_that_child(servers, tmp_path):
    outro = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        log = tmp_path / "pedidos.jsonl"
        item = servers("--modo", "ok", "--rotulo", "passo_de_teoria", "--log", str(log))

        assert item.gerar_restrito("PROMPT", opcoes=OPCOES) == "passo_de_teoria"
        assert item.pid is not None and item.pid != outro.pid
        filho = item._processo
        assert filho.poll() is None
        item.encerrar()
        assert filho.poll() is not None
        assert outro.poll() is None
        item.encerrar()
    finally:
        outro.terminate()
        outro.wait(timeout=10)


def test_it_only_talks_to_localhost_and_asks_with_temperature_zero_and_the_grammar(servers, tmp_path):
    log = tmp_path / "pedidos.jsonl"
    item = servers("--modo", "ok", "--log", str(log))
    item.gerar_restrito("PROMPT", opcoes=OPCOES)

    assert HOST == "127.0.0.1" and item._url("/completion").startswith("http://127.0.0.1:")
    enviado = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    assert enviado["temperature"] == 0 and enviado["prompt"] == "PROMPT" and enviado["n_probs"] >= 1
    assert enviado["grammar"] == gramatica_de_opcoes(OPCOES)
    command = item.comando(1234)
    assert command[-2:] == ["--port", "1234"]
    real = LlamaServerBackend(LlamaServerConfig("llama-server.exe", "modelo.gguf", threads=4)).comando(8081)
    assert real[:3] == ["llama-server.exe", "-m", "modelo.gguf"] and real[real.index("--host") + 1] == "127.0.0.1" and "-t" in real


@pytest.mark.parametrize("modo", ["ok", "ok_novo"])
def test_the_confidence_comes_from_the_probabilities_of_the_decisive_token(servers, modo):
    item = servers("--modo", modo, "--rotulo", "passo_de_teoria", "--prob", "0.93")

    assert item.gerar_restrito("P", opcoes=OPCOES) == "passo_de_teoria"
    assert item.ultima_confianca == pytest.approx(0.93)


def test_without_probabilities_there_is_no_confidence(servers):
    item = servers("--modo", "sem_probs")

    assert item.gerar_restrito("P", opcoes=OPCOES) != ""
    assert item.ultima_confianca is None




@pytest.mark.parametrize("modo", ["json_invalido", "fora_do_permitido"])
def test_invalid_answers_are_backend_unavailable(servers, modo):
    item = servers("--modo", modo)

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    assert item.ultima_confianca is None


def test_a_slow_answer_times_out(servers):
    item = servers("--modo", "lento", timeout=0.5)
    inicio = time.monotonic()

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    assert time.monotonic() - inicio < 2.5


def test_a_crash_in_the_middle_is_unavailable_and_the_next_calls_fail_fast(servers):
    item = servers("--modo", "queda")

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    time.sleep(0.3)
    with pytest.raises(BackendIndisponivel) as erro:
        item.gerar_restrito("P", opcoes=OPCOES)
    assert "morreu" in str(erro.value)


def test_a_server_that_does_not_get_ready_in_time_is_ended_and_not_retried(servers):
    item = servers("--modo", "ok", "--demora-inicio", "30", timeout_inicio=0.6)

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    assert item._processo.poll() is not None
    pid = item.pid
    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    assert item.pid == pid


def test_without_the_binary_or_model_nothing_is_started(tmp_path):
    item = LlamaServerBackend(LlamaServerConfig(str(tmp_path / "llama-server.exe"), str(tmp_path / "modelo.gguf")))

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)
    assert item.pid is None




def test_the_arbiter_over_the_server_keeps_the_label_and_notes_when_the_server_fails(servers):
    arbiter = LLMArbiter(servers("--modo", "json_invalido"))

    decision = arbiter.decidir(pedido())
    assert (decision.rotulo, decision.confianca_do_modelo) == (MANTER, 0.0) and decision.aviso


def test_after_three_failures_in_a_row_the_assistant_is_not_asked_again():
    class Falha:
        chamadas = 0

        def gerar_restrito(self, *a, **k):
            Falha.chamadas += 1
            raise BackendIndisponivel("fora")

    arbiter = LLMArbiter(Falha())
    avisos = [arbiter.decidir(pedido()).aviso for _ in range(6)]

    assert Falha.chamadas == 3 and all(avisos) and "fora do ar" in avisos[-1]


def test_a_confident_answer_changes_the_label_and_an_unsure_one_does_not(servers, tmp_path):
    pytest.importorskip("pymupdf")
    from arbitro_llm.leitura import run_pdf as run_file

    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for number, text in ((1, "Calcule o valor da expressao numero um."), (2, "Calcule o valor da expressao numero dois."), (3, "Calcule o valor da expressao numero tres."), (2, "Descarte o que nao for essencial.")):
        page.insert_text((56, y), f"{number}. {text}", fontsize=9, fontname="helv"); y += 30
    path = tmp_path / "prova.pdf"
    doc.save(path)

    alvo = "Bloco alvo:\n2. Descarte"
    sure = run_file(str(path), LLMArbiter(servers("--modo", "ok", "--rotulo", "section_body", "--prob", "0.97", "--so-se-contem", alvo)))
    unsure = run_file(str(path), LLMArbiter(servers("--modo", "ok", "--rotulo", "section_body", "--prob", "0.5", "--so-se-contem", alvo)))
    broken = run_file(str(path), LLMArbiter(servers("--modo", "queda")))

    assert [e.identifier for e in sure.exercises] == ["1", "2", "3"] and sure.arbiter.changes
    assert [e.identifier for e in unsure.exercises] == ["1", "2", "3", "2"] and not unsure.arbiter.changes
    assert [e.identifier for e in broken.exercises] == ["1", "2", "3", "2"] and broken.arbiter.failures > 0
    assert any(i.startswith("arbitro_indisponivel") for e in broken.exercises for i in e.issues)




def test_the_wsl_path_of_a_windows_model():
    assert caminho_wsl("C:\\dados\\modelos\\qwen15-Q4_K_M.gguf") == "/mnt/c/dados/modelos/qwen15-Q4_K_M.gguf"
    assert caminho_wsl("D:/m/x.gguf") == "/mnt/d/m/x.gguf" and caminho_wsl("/home/u/x.gguf") == "/home/u/x.gguf"


def test_a_command_template_is_expanded_word_by_word_and_must_pin_localhost():
    template = 'wsl.exe -d Ubuntu-22.04 -- "/home/u/build/bin/llama-server" -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1'

    command = expandir_comando(template, "C:\\dados\\modelos\\q.gguf", 8089, 12, 2048)

    assert command == ["wsl.exe", "-d", "Ubuntu-22.04", "--", "/home/u/build/bin/llama-server", "-m", "/mnt/c/dados/modelos/q.gguf", "--host", "127.0.0.1", "--port", "8089",
                       "-c", "2048", "-t", "12", "--parallel", "1"]
    for bad in ("llama-server -m {modelo} --port {porta}", "llama-server -m {modelo} --host 0.0.0.0 --port {porta}"):
        with pytest.raises(BackendIndisponivel):
            expandir_comando(bad, "m.gguf", 1, None, 2048)


def test_the_template_mode_starts_the_server_and_a_refused_command_never_starts_anything(tmp_path):
    model = tmp_path / "modelo.gguf"
    model.write_bytes(b"")
    python = sys.executable.replace("\\", "/")
    template = f'"{python}" -u "{FAKE.replace(chr(92), "/")}" --modo ok --rotulo header --host 127.0.0.1 --port {{porta}}'
    item = LlamaServerBackend(LlamaServerConfig("", str(model), timeout=20, timeout_inicio=60, modelo_comando=template))
    try:
        assert item.gerar_restrito("P", opcoes=["header", "cover"]) == "header"
    finally:
        item.encerrar()

    refused = LlamaServerBackend(LlamaServerConfig("", str(model), modelo_comando="llama-server -m {modelo} --port {porta}"))
    with pytest.raises(BackendIndisponivel):
        refused.gerar_restrito("P", opcoes=["a"])
    assert refused.pid is None




def test_candidates_are_scored_by_log_likelihood_before_the_grammar(servers):
    item = servers("--modo", "ok_novo", "--prob", "0.8")

    pontos = item.pontuar_candidatos("PROMPT", ["header", "cover", "section_title"])

    assert set(pontos) == {"header", "cover", "section_title"}
    assert all(v == pytest.approx(math.log(0.8) + math.log(0.5)) for v in pontos.values())


def test_the_renormalized_confidence_is_the_softmax_over_the_candidates(servers):
    item = servers("--modo", "ok_novo", "--prob", "0.9")
    arbiter = LLMArbiter(item, renormalizada=True)

    decisao = arbiter.decidir(pedido())
    registro = arbiter.registro[0]

    assert decisao.rotulo == "exercicio"
    assert registro["confianca_renormalizada"] == pytest.approx(1 / 3)
    assert registro["confianca"] == pytest.approx(0.9 * 0.5) and set(registro["pontos"]) == {"exercise_start", "exercise_continuation", "section_body"}
    assert registro["tempo"] > 0 and registro["tempo_de_subida"] > 0 and registro["exemplo"]["candidates"] == ["exercise_start", "exercise_continuation", "section_body"]


def test_the_server_starts_only_at_the_first_query(servers, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from exercise_formatter.extraction.pdf import PdfExtractor
    from arbitro_llm.leitura import document_from_rich

    item = servers("--modo", "ok")
    arbiter = LLMArbiter(item)
    assert item.pid is None and item.tempo_de_subida is None

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for index, number in enumerate((1, 2, 3)):
        page.insert_text((56, 60 + 30 * index), f"{number}. Calcule o valor da expressao numero {number} no plano cartesiano.", fontsize=9, fontname="helv")
    path = tmp_path / "limpo.pdf"
    doc.save(path)
    document = document_from_rich(PdfExtractor(path).extract(), arbiter)
    assert document.arbiter.queried == 0 and item.pid is None

    arbiter.decidir(pedido())
    assert item.pid is not None and item.tempo_de_subida > 0
    antes = item.pid
    arbiter.decidir(pedido())
    assert item.pid == antes
