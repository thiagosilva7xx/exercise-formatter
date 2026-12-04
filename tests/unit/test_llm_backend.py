"""Backend de inferência (``pipeline/llm.py``): só interface e esqueleto. Sem modelo nem binário o programa segue como sempre."""

from __future__ import annotations

import json
import subprocess

import pytest

from exercise_formatter.pipeline import llm
from exercise_formatter.pipeline.interprete import NAO_ENTENDI, validar
from exercise_formatter.pipeline.llm import (
    BackendIndisponivel,
    FakeBackend,
    LLMInterpreter,
    LlamaCppBackend,
    LlamaCppConfig,
    criar_backend,
    gramatica_de_opcoes,
)


def test_the_grammar_allows_only_the_options():
    assert gramatica_de_opcoes(["manter", "secao"]) == 'root ::= "manter" | "secao"'
    assert gramatica_de_opcoes(['a"b']) == 'root ::= "a\\"b"'


def test_without_model_or_binary_the_backend_is_none_and_nothing_breaks(tmp_path):
    assert criar_backend(None) is None
    assert criar_backend(LlamaCppConfig(str(tmp_path / "llama-cli.exe"), str(tmp_path / "modelo.gguf"))) is None
    backend = LlamaCppBackend(LlamaCppConfig(str(tmp_path / "llama-cli.exe"), str(tmp_path / "modelo.gguf")))
    with pytest.raises(BackendIndisponivel):
        backend.gerar_restrito("oi", opcoes=["a", "b"])
    assert validar(LLMInterpreter(backend).interpretar("marca tudo")).funcao == NAO_ENTENDI


@pytest.fixture()
def installed(tmp_path):
    binary, model = tmp_path / "llama-cli.exe", tmp_path / "modelo.gguf"
    binary.write_bytes(b"")
    model.write_bytes(b"")
    return LlamaCppConfig(str(binary), str(model), timeout=5, max_tokens=8, threads=4)


def test_the_command_is_constrained_and_deterministic(installed):
    command = LlamaCppBackend(installed).comando("PROMPT", opcoes=["manter", "secao"])

    assert command[:3] == [installed.binario, "-m", installed.modelo]
    assert command[command.index("--temp") + 1] == "0"
    assert command[command.index("--grammar") + 1] == 'root ::= "manter" | "secao"'
    assert command[command.index("-n") + 1] == "8" and command[command.index("-t") + 1] == "4"
    schema = LlamaCppBackend(installed).comando("PROMPT", esquema_json={"type": "object"})
    assert schema[schema.index("--json-schema") + 1] == '{"type": "object"}' and "--grammar" not in schema


def test_failures_become_backend_unavailable(installed, monkeypatch):
    backend = LlamaCppBackend(installed)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("llama", 5)

    monkeypatch.setattr(llm.subprocess, "run", timeout)
    with pytest.raises(BackendIndisponivel):
        backend.gerar_restrito("p", opcoes=["a"])
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "erro"))
    with pytest.raises(BackendIndisponivel):
        backend.gerar_restrito("p", opcoes=["a"])
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "outra coisa\n", ""))
    with pytest.raises(BackendIndisponivel):
        backend.gerar_restrito("p", opcoes=["a", "b"])
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "b\n", ""))
    assert backend.gerar_restrito("p", opcoes=["a", "b"]) == "b"


def test_the_interpreter_over_a_backend_is_validated_afterwards():
    certo = json.dumps({"funcao": "selecionar_tudo", "parametros": {}})
    assert validar(LLMInterpreter(FakeBackend([certo])).interpretar("marca tudo")).funcao == "selecionar_tudo"
    assert validar(LLMInterpreter(FakeBackend(["lixo"])).interpretar("marca tudo")).funcao == NAO_ENTENDI
    backend = FakeBackend([certo])
    LLMInterpreter(backend).interpretar("marca tudo")
    schema = backend.chamadas[0]["esquema_json"]
    assert "selecionar_tudo" in schema["properties"]["funcao"]["enum"] and NAO_ENTENDI in schema["properties"]["funcao"]["enum"]
    assert "marca tudo" in backend.chamadas[0]["prompt"]
