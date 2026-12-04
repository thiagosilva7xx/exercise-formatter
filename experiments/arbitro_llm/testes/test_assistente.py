"""Como o assistente (o árbitro sobre o ``llama-server``) acha o modelo e o servidor, sem modelo real, e o texto que nunca se perde com um árbitro que erra à vontade
(zero_perda com 0 defeitos). Antes da retirada do árbitro do produto havia aqui também a CLI (``--assistente``) e a caixa da janela; saíram junto. O teto de 120
consultas por documento é o do árbitro (``ArbiterConfig``)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arbitro_llm.arbitro import ArbiterConfig
from arbitro_llm.assistente import comando_do_servidor, ENV_MODELO, ENV_MODELO_PROVARQ, ENV_SERVIDOR, ENV_SERVIDOR_PROVARQ, abrir_assistente, localizar_servidor, modelo_configurado, verificar

ROOT = Path(__file__).resolve().parents[3]
PDFS = ROOT / "tests" / "fixtures" / "pdf"

pymupdf = pytest.importorskip("pymupdf")
from arbitros import RandomArbiter  # noqa: E402


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in (ENV_MODELO, ENV_SERVIDOR, ENV_MODELO_PROVARQ, ENV_SERVIDOR_PROVARQ):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("name", ["test_basic.pdf", "test_answer_key.pdf", "test_false_markers.pdf", "test_repeated_elements.pdf"])
@pytest.mark.parametrize("seed", [1, 2])
def test_zero_loss_with_a_random_arbiter_on_the_fixtures(name, seed):
    import zero_perda

    entry = zero_perda.verify(PDFS / name, RandomArbiter(seed))

    assert entry["camada1"]["b"] == 0 and entry["camada2"]["b"] == 0


def test_the_model_comes_from_the_option_then_the_environment_then_the_preference(monkeypatch):
    assert modelo_configurado(None, None) is None
    assert modelo_configurado(None, "pref.gguf") == "pref.gguf"
    monkeypatch.setenv(ENV_MODELO, "env.gguf")
    assert modelo_configurado(None, "pref.gguf") == "env.gguf"
    assert modelo_configurado("opcao.gguf", "pref.gguf") == "opcao.gguf"
    assert modelo_configurado("  ", None) == "env.gguf"


def test_verify_explains_why_the_assistant_is_not_available(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "vazio"))
    assert verificar(None)[0] is False
    assert "não foi encontrado" in verificar(str(tmp_path / "x.gguf"))[1]
    texto = tmp_path / "modelo.bin"
    texto.write_bytes(b"")
    assert ".gguf" in verificar(str(texto))[1]
    modelo = tmp_path / "modelo.gguf"
    modelo.write_bytes(b"")
    assert "llama-server não foi encontrado" in verificar(str(modelo))[1]
    servidor = tmp_path / "llm" / "llama-server.exe"
    servidor.parent.mkdir()
    servidor.write_bytes(b"")
    assert verificar(str(modelo)) == (True, "") and localizar_servidor(modelo) == servidor
    assistente, motivo = abrir_assistente(str(modelo))
    assert assistente is not None and motivo == "" and assistente.backend.pid is None
    assert abrir_assistente(None)[0] is None


def test_the_ceiling_of_120_queries_per_document_is_kept():
    assert ArbiterConfig().max_consultas == 120


def test_provarq_variables_take_precedence_and_a_command_template_replaces_the_executable(tmp_path, monkeypatch):
    model = tmp_path / "modelo.gguf"
    model.write_bytes(b"")
    monkeypatch.setenv(ENV_MODELO, "velho.gguf")
    monkeypatch.setenv(ENV_MODELO_PROVARQ, str(model))
    assert modelo_configurado(None, None) == str(model)

    monkeypatch.setenv("PATH", str(tmp_path / "vazio"))
    assert verificar(str(model))[0] is False
    monkeypatch.setenv(ENV_SERVIDOR_PROVARQ, "wsl.exe -d Ubuntu-22.04 -- /home/u/llama-server -m {modelo_wsl} --host 127.0.0.1 --port {porta}")
    assert comando_do_servidor() is not None and verificar(str(model)) == (True, "")
    assistente, _ = abrir_assistente(str(model), threads=6)
    command = assistente.backend.comando(8123)
    assert command[:5] == ["wsl.exe", "-d", "Ubuntu-22.04", "--", "/home/u/llama-server"] and command[-1] == "8123"
    assert command[command.index("-m") + 1].startswith("/mnt/")

    monkeypatch.setenv(ENV_SERVIDOR_PROVARQ, str(tmp_path / "llama-server.exe"))
    assert comando_do_servidor() is None
