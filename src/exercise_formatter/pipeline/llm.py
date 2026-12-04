from __future__ import annotations

import atexit
import json
import logging
import os
import shlex
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from exercise_formatter.pipeline.interprete import NAO_ENTENDI, REGISTRO

log = logging.getLogger(__name__)


class BackendIndisponivel(RuntimeError):
    """O modelo ou o programa de inferência não está disponível ou falhou: quem chamou segue sem o modelo."""


@runtime_checkable
class LLMBackend(Protocol):
    """O contrato de um motor de inferência: responde ao prompt preso a opções, gramática ou esquema."""
    def gerar_restrito(
        self, prompt: str, opcoes: Sequence[str] | None = None, gramatica: str | None = None, esquema_json: dict | None = None
    ) -> str:
        pass


def gramatica_de_opcoes(opcoes: Sequence[str]) -> str:
    literais = " | ".join('"' + opcao.replace("\\", "\\\\").replace('"', '\\"') + '"' for opcao in opcoes)
    return f"root ::= {literais}"


class FakeBackend:
    """Para testes: responde pela função ``resposta(prompt, opcoes)`` ou por uma lista de respostas em ordem."""

    def __init__(self, resposta: Callable[[str, Sequence[str] | None], str] | Sequence[str] = ()) -> None:
        self._resposta = resposta
        self.chamadas: list[dict] = []
        self._indice = 0

    def gerar_restrito(self, prompt, opcoes=None, gramatica=None, esquema_json=None) -> str:
        self.chamadas.append({"prompt": prompt, "opcoes": opcoes, "gramatica": gramatica, "esquema_json": esquema_json})
        if callable(self._resposta):
            return self._resposta(prompt, opcoes)
        if self._indice >= len(self._resposta):
            raise BackendIndisponivel("sem mais respostas")
        self._indice += 1
        return self._resposta[self._indice - 1]


@dataclass(frozen=True)
class LlamaCppConfig:
    """A configuração da chamada ao llama.cpp por subprocesso."""
    binario: str
    modelo: str
    timeout: float = 20.0
    max_tokens: int = 64
    threads: int | None = None
    contexto: int = 2048


class LlamaCppBackend:
    """Chama o llama.cpp por subprocesso, com a saída presa por gramática ou esquema, temperatura 0 e tempo
    limite."""

    def __init__(self, config: LlamaCppConfig) -> None:
        self.config = config

    def disponivel(self) -> bool:
        return Path(self.config.binario).is_file() and Path(self.config.modelo).is_file()

    def comando(self, prompt: str, opcoes=None, gramatica=None, esquema_json=None) -> list[str]:
        c = self.config
        args = [c.binario, "-m", c.modelo, "-p", prompt, "--temp", "0", "-n", str(c.max_tokens), "-c", str(c.contexto), "--no-display-prompt"]
        if c.threads:
            args += ["-t", str(c.threads)]
        if opcoes:
            gramatica = gramatica_de_opcoes(opcoes)
        if gramatica:
            args += ["--grammar", gramatica]
        elif esquema_json is not None:
            args += ["--json-schema", json.dumps(esquema_json, ensure_ascii=False)]
        return args

    def gerar_restrito(self, prompt, opcoes=None, gramatica=None, esquema_json=None) -> str:
        if not self.disponivel():
            raise BackendIndisponivel("o modelo ou o llama.cpp não estão instalados")
        try:
            done = subprocess.run(
                self.comando(prompt, opcoes, gramatica, esquema_json), capture_output=True, text=True, encoding="utf-8",
                timeout=self.config.timeout, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise BackendIndisponivel(f"{type(error).__name__}: {error}") from error
        saida = done.stdout.strip()
        if done.returncode != 0 or not saida:
            raise BackendIndisponivel(f"o llama.cpp saiu com {done.returncode} e saída {'vazia' if not saida else 'não vazia'}")
        if opcoes and saida not in opcoes:
            raise BackendIndisponivel("a saída não é uma das opções (a gramática não foi respeitada)")
        return saida


HOST = "127.0.0.1"
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class LlamaServerConfig:
    """A configuração do llama-server filho: caminho, modelo, porta e tempos limite."""
    binario: str
    modelo: str
    porta: int = 0
    timeout_inicio: float = 60.0
    timeout: float = 20.0
    max_tokens: int = 12
    threads: int | None = None
    contexto: int = 2048
    comando: tuple[str, ...] | None = None
    modelo_comando: str | None = None


def caminho_wsl(caminho: str) -> str:
    texto = caminho.replace("\\", "/")
    if len(texto) >= 2 and texto[1] == ":" and texto[0].isalpha():
        return f"/mnt/{texto[0].lower()}{texto[2:]}"
    return texto


def expandir_comando(modelo: str, caminho_do_modelo: str, porta: int, threads: int | None, contexto: int) -> list[str]:
    valores = {
        "{modelo}": caminho_do_modelo, "{modelo_wsl}": caminho_wsl(caminho_do_modelo), "{porta}": str(porta),
        "{threads}": str(threads or os.cpu_count() or 4), "{contexto}": str(contexto),
    }
    argumentos = []
    for palavra in shlex.split(modelo.replace("\\", "/")):
        for chave, valor in valores.items():
            palavra = palavra.replace(chave, valor)
        argumentos.append(palavra)
    if "--host" not in argumentos or argumentos[argumentos.index("--host") + 1 : argumentos.index("--host") + 2] != [HOST]:
        raise BackendIndisponivel(f"o comando do servidor precisa conter --host {HOST} (nenhuma rede externa)")
    return argumentos


def _porta_livre() -> int:
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


class LlamaServerBackend:
    """O ``llama-server`` como processo filho em 127.0.0.1."""

    def __init__(self, config: LlamaServerConfig) -> None:
        self.config = config
        self.pid: int | None = None
        self.tempo_de_subida: float | None = None
        self._processo: subprocess.Popen | None = None
        self._porta = 0
        self._motivo_indisponivel = ""
        atexit.register(self.encerrar)


    def disponivel(self) -> bool:
        c = self.config
        if c.modelo_comando:
            return Path(c.modelo).is_file()
        return bool(c.comando) or (Path(c.binario).is_file() and Path(c.modelo).is_file())

    def comando(self, porta: int) -> list[str]:
        c = self.config
        if c.comando:
            return [*c.comando, "--port", str(porta)]
        if c.modelo_comando:
            return expandir_comando(c.modelo_comando, c.modelo, porta, c.threads, c.contexto)
        args = [c.binario, "-m", c.modelo, "--host", HOST, "--port", str(porta), "-c", str(c.contexto)]
        if c.threads:
            args += ["-t", str(c.threads)]
        return args

    def _url(self, caminho: str) -> str:
        return f"http://{HOST}:{self._porta}{caminho}"

    def iniciar(self) -> None:
        if self._motivo_indisponivel:
            raise BackendIndisponivel(self._motivo_indisponivel)
        if self._processo is not None and self._processo.poll() is None:
            return
        if self._processo is not None:
            self._motivo_indisponivel = f"o llama-server morreu ({self._processo.returncode})"
            raise BackendIndisponivel(self._motivo_indisponivel)
        if not self.disponivel():
            self._motivo_indisponivel = "o modelo ou o llama-server não estão instalados"
            raise BackendIndisponivel(self._motivo_indisponivel)
        self._porta = self.config.porta or _porta_livre()
        try:
            self._processo = subprocess.Popen(
                self.comando(self._porta), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=SEM_JANELA,
            )
        except BackendIndisponivel as error:
            self._motivo_indisponivel = str(error)
            raise
        except OSError as error:
            self._motivo_indisponivel = f"não deu para iniciar o llama-server: {error}"
            raise BackendIndisponivel(self._motivo_indisponivel) from error
        self.pid = self._processo.pid
        comeco = time.monotonic()
        limite = comeco + self.config.timeout_inicio
        while time.monotonic() < limite:
            if self._processo.poll() is not None:
                self._falhou_ao_iniciar(f"o llama-server saiu com {self._processo.returncode} ao iniciar")
            try:
                with urllib.request.urlopen(self._url("/health"), timeout=2) as resposta:
                    if resposta.status == 200:
                        self.tempo_de_subida = time.monotonic() - comeco
                        return
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(0.1)
        self._falhou_ao_iniciar(f"o llama-server não ficou pronto em {self.config.timeout_inicio:g} s")

    def _falhou_ao_iniciar(self, motivo: str) -> None:
        self.encerrar()
        self._motivo_indisponivel = motivo
        raise BackendIndisponivel(motivo)

    def encerrar(self) -> None:
        processo = self._processo
        if processo is None or processo.poll() is not None:
            return
        processo.terminate()
        try:
            processo.wait(timeout=5)
        except subprocess.TimeoutExpired:
            processo.kill()
            processo.wait(timeout=5)

    def __enter__(self) -> "LlamaServerBackend":
        return self

    def __exit__(self, *exc) -> None:
        self.encerrar()


    def _completar(self, corpo: dict) -> dict:
        pedido = urllib.request.Request(
            self._url("/completion"), data=json.dumps(corpo).encode("utf-8"), headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(pedido, timeout=self.config.timeout) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
            if not isinstance(dados["content"], str):
                raise TypeError("content não é texto")
        except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as erro:
            raise BackendIndisponivel(f"{type(erro).__name__}: {erro}") from erro
        return dados

    def gerar_restrito(self, prompt, opcoes=None, gramatica=None, esquema_json=None) -> str:
        self.iniciar()
        corpo = {"prompt": prompt, "temperature": 0, "seed": 1, "n_predict": self.config.max_tokens, "stream": False, "cache_prompt": False}
        if opcoes:
            corpo["grammar"] = gramatica_de_opcoes(opcoes)
        elif gramatica:
            corpo["grammar"] = gramatica
        elif esquema_json is not None:
            corpo["json_schema"] = esquema_json
        dados = self._completar(corpo)
        conteudo = dados["content"]
        conteudo = conteudo.strip()
        if opcoes:
            if conteudo not in opcoes:
                raise BackendIndisponivel(f"rótulo fora do permitido: {conteudo[:40]!r}")
        return conteudo


def criar_backend(config: LlamaCppConfig | None) -> LLMBackend | None:
    if config is None:
        return None
    backend = LlamaCppBackend(config)
    if not backend.disponivel():
        log.info("modelo de linguagem não encontrado (%s); o programa segue sem ele", config.modelo)
        return None
    return backend


def esquema_do_interprete() -> dict:
    return {
        "type": "object",
        "properties": {"funcao": {"enum": [*REGISTRO, NAO_ENTENDI]}, "parametros": {"type": "object"}},
        "required": ["funcao", "parametros"],
        "additionalProperties": False,
    }


def prompt_do_interprete(pedido: str) -> str:
    funcoes = []
    for funcao in REGISTRO.values():
        parametros = ", ".join(f"{p.nome}: {p.tipo}{'(' + '|'.join(p.opcoes) + ')' if p.opcoes else ''}" for p in funcao.parametros)
        funcoes.append(f"- {funcao.nome}({parametros}): {funcao.descricao}")
    return (
        "Escolha UMA função da lista para o pedido do professor e responda só com JSON {\"funcao\": nome, \"parametros\": {...}}. "
        f"Se nenhuma serve, responda {{\"funcao\": \"{NAO_ENTENDI}\", \"parametros\": {{}}}}.\n" + "\n".join(funcoes) + f"\nPedido: {pedido}\nJSON:"
    )


class LLMInterpreter:
    """O intérprete sobre um backend: a saída (JSON preso ao esquema) vai para ``interprete.validar``, que
    decide se vale."""

    def __init__(self, backend: LLMBackend) -> None:
        self.backend = backend

    def interpretar(self, pedido: str) -> str:
        try:
            return self.backend.gerar_restrito(prompt_do_interprete(pedido), esquema_json=esquema_do_interprete())
        except BackendIndisponivel:
            return json.dumps({"funcao": NAO_ENTENDI, "parametros": {}})
