"""``LlamaServerBackend`` contra um servidor HTTP falso em stdlib (``tests/fixtures/fake_llama_server.py``) que roda como processo filho de verdade, sem modelo.

Confere: o processo filho é iniciado e encerrado (só ele), só se fala com 127.0.0.1, a pergunta leva temperatura 0 e a gramática dos rótulos, e qualquer falha (lenta, JSON inválido, rótulo fora do permitido, queda no meio, início lento) é ``BackendIndisponivel``. A confiança por
probabilidade e o árbitro sobre o servidor saíram do produto (``experiments/arbitro_llm/testes/test_llama_server_arbitro.py``).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from exercise_formatter.pipeline.llm import (
    HOST,
    BackendIndisponivel,
    LlamaServerBackend,
    LlamaServerConfig,
    caminho_wsl,
    expandir_comando,
    gramatica_de_opcoes,
)

FAKE = str(Path(__file__).resolve().parents[1] / "fixtures" / "fake_llama_server.py")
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
    assert enviado["temperature"] == 0 and enviado["prompt"] == "PROMPT" 
    assert enviado["grammar"] == gramatica_de_opcoes(OPCOES)
    command = item.comando(1234)
    assert command[-2:] == ["--port", "1234"]
    real = LlamaServerBackend(LlamaServerConfig("llama-server.exe", "modelo.gguf", threads=4)).comando(8081)
    assert real[:3] == ["llama-server.exe", "-m", "modelo.gguf"] and real[real.index("--host") + 1] == "127.0.0.1" and "-t" in real




@pytest.mark.parametrize("modo", ["json_invalido", "fora_do_permitido"])
def test_invalid_answers_are_backend_unavailable(servers, modo):
    item = servers("--modo", modo)

    with pytest.raises(BackendIndisponivel):
        item.gerar_restrito("P", opcoes=OPCOES)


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




def test_the_wsl_path_of_a_windows_model():
    assert caminho_wsl("C:\\TCC\\modelos\\qwen15-Q4_K_M.gguf") == "/mnt/c/TCC/modelos/qwen15-Q4_K_M.gguf"
    assert caminho_wsl("D:/m/x.gguf") == "/mnt/d/m/x.gguf" and caminho_wsl("/home/u/x.gguf") == "/home/u/x.gguf"


def test_a_command_template_is_expanded_word_by_word_and_must_pin_localhost():
    template = 'wsl.exe -d Ubuntu-22.04 -- "/home/u/build/bin/llama-server" -m {modelo_wsl} --host 127.0.0.1 --port {porta} -c {contexto} -t {threads} --parallel 1'

    command = expandir_comando(template, "C:\\TCC\\modelos\\q.gguf", 8089, 12, 2048)

    assert command == ["wsl.exe", "-d", "Ubuntu-22.04", "--", "/home/u/build/bin/llama-server", "-m", "/mnt/c/TCC/modelos/q.gguf", "--host", "127.0.0.1", "--port", "8089",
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




def test_the_server_starts_only_at_the_first_query(servers):
    item = servers("--modo", "ok")
    assert item.pid is None and item.tempo_de_subida is None

    item.gerar_restrito("P", opcoes=OPCOES)
    assert item.pid is not None and item.tempo_de_subida > 0
    antes = item.pid
    item.gerar_restrito("P", opcoes=OPCOES)
    assert item.pid == antes
