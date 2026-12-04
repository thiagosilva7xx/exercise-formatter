from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from arbitro_llm.arbitro import Arbiter
from arbitro_llm.llm_arbitro import LlamaServerArbitroBackend, LlamaServerArbitroConfig, LLMArbiter

ENV_MODELO = "EXERCISE_FORMATTER_ASSISTENTE"
ENV_SERVIDOR = "EXERCISE_FORMATTER_LLAMA_SERVER"
ENV_MODELO_PROVARQ = "PROVARQ_ASSISTENTE"
ENV_SERVIDOR_PROVARQ = "PROVARQ_LLAMA_SERVER"
NOMES_DO_SERVIDOR = ("llama-server.exe", "llama-server")


@dataclass
class Assistente:
    """O árbitro pronto para usar e o backend por trás dele (``None`` se o árbitro é de outra origem, como
    nos testes)."""

    arbitro: Arbiter
    backend: LlamaServerArbitroBackend | None = None

    def encerrar(self) -> None:
        if self.backend is not None:
            self.backend.encerrar()


def modelo_configurado(opcao: str | None = None, preferencia: str | None = None) -> str | None:
    for candidato in (opcao, os.environ.get(ENV_MODELO_PROVARQ), os.environ.get(ENV_MODELO), preferencia):
        if candidato and candidato.strip():
            return candidato.strip()
    return None


def comando_do_servidor() -> str | None:
    valor = (os.environ.get(ENV_SERVIDOR_PROVARQ) or "").strip()
    return valor if "{" in valor else None


def localizar_servidor(modelo: Path) -> Path | None:
    candidatos = []
    for nome in (ENV_SERVIDOR_PROVARQ, ENV_SERVIDOR):
        ambiente = (os.environ.get(nome) or "").strip()
        if ambiente and "{" not in ambiente:
            candidatos.append(Path(ambiente))
    for pasta in (modelo.parent, modelo.parent / "llm"):
        candidatos.extend(pasta / nome for nome in NOMES_DO_SERVIDOR)
    for candidato in candidatos:
        if candidato.is_file():
            return candidato
    achado = next((shutil.which(nome) for nome in NOMES_DO_SERVIDOR if shutil.which(nome)), None)
    return Path(achado) if achado else None


def verificar(modelo: str | None) -> tuple[bool, str]:
    if not modelo:
        return False, "nenhum modelo configurado (use --assistente ou a variável EXERCISE_FORMATTER_ASSISTENTE)"
    caminho = Path(modelo)
    if not caminho.is_file():
        return False, f"o modelo não foi encontrado: {modelo}"
    if caminho.suffix.lower() != ".gguf":
        return False, f"o modelo precisa ser um arquivo .gguf: {modelo}"
    if comando_do_servidor() is None and localizar_servidor(caminho) is None:
        return False, "o llama-server não foi encontrado (coloque-o ao lado do modelo ou aponte EXERCISE_FORMATTER_LLAMA_SERVER)"
    return True, ""


def abrir_assistente(modelo: str | None, timeout: float = 20.0, timeout_inicio: float = 120.0, threads: int | None = None) -> tuple[Assistente | None, str]:
    pronto, motivo = verificar(modelo)
    if not pronto:
        return None, motivo
    caminho = Path(modelo)
    comando = comando_do_servidor()
    binario = "" if comando else str(localizar_servidor(caminho))
    backend = LlamaServerArbitroBackend(LlamaServerArbitroConfig(binario, str(caminho), timeout=timeout, timeout_inicio=timeout_inicio, threads=threads, modelo_comando=comando))
    return Assistente(LLMArbiter(backend), backend), ""
