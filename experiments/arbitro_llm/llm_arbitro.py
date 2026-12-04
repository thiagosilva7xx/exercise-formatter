"""O árbitro sobre um motor de inferência, e o que só ele usava do ``llama-server`` (confiança da resposta por probabilidade dos tokens
e pontuação por candidatos). Saiu de ``pipeline/llm.py`` na retirada do árbitro do produto: o motor e o intérprete ficaram lá."""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass

from arbitro_llm.arbitro import MANTER, Decisao, Pedido
from arbitro_llm.prompt_arbitro import exemplo_do_pedido, prompt_do_pedido, rotulo_do_papel

from exercise_formatter.pipeline.llm import BackendIndisponivel, LLMBackend, LlamaServerBackend, LlamaServerConfig, gramatica_de_opcoes

FALHAS_SEGUIDAS = 3


def prefixo_decisivo(rotulo: str, opcoes: Sequence[str]) -> int:
    outras = [o for o in opcoes if o != rotulo]
    for tamanho in range(1, len(rotulo) + 1):
        if not any(o.startswith(rotulo[:tamanho]) for o in outras):
            return tamanho
    return len(rotulo)


def _token_e_probabilidade(entrada: dict) -> tuple[str, float] | None:
    if "probs" in entrada:
        texto = entrada.get("content", "")
        for alternativa in entrada["probs"]:
            if alternativa.get("tok_str") == texto and isinstance(alternativa.get("prob"), (int, float)):
                return texto, float(alternativa["prob"])
        return None
    texto = entrada.get("token", entrada.get("content", ""))
    if isinstance(entrada.get("prob"), (int, float)):
        return texto, float(entrada["prob"])
    if isinstance(entrada.get("logprob"), (int, float)):
        return texto, math.exp(entrada["logprob"])
    return None


def confianca_da_decisao(rotulo: str, opcoes: Sequence[str], entradas: Sequence[dict]) -> float | None:
    if not entradas:
        return None
    alvo, texto, produto = prefixo_decisivo(rotulo, opcoes), "", 1.0
    for entrada in entradas:
        achado = _token_e_probabilidade(entrada) if isinstance(entrada, dict) else None
        if achado is None:
            return None
        token, probabilidade = achado
        texto += token.strip() if not texto else token
        produto *= max(0.0, min(1.0, probabilidade))
        if len(texto.strip()) >= alvo:
            break
    else:
        return None
    return produto if rotulo.startswith(texto.strip()) else None


@dataclass(frozen=True)
class LlamaServerArbitroConfig(LlamaServerConfig):
    """A configuração do servidor do árbitro: a do motor, mais quantas probabilidades pedir por token."""

    n_probs: int = 5


class LlamaServerArbitroBackend(LlamaServerBackend):
    """O ``llama-server`` com o que o árbitro pedia: a confiança da escolha e a pontuação por candidatos."""

    def __init__(self, config: LlamaServerArbitroConfig) -> None:
        super().__init__(config)
        self.ultima_confianca: float | None = None

    def pontuar_candidatos(self, prompt: str, candidatos: Sequence[str]) -> dict[str, float]:
        self.iniciar()
        pontos: dict[str, float] = {}
        for candidato in candidatos:
            corpo = {"prompt": prompt, "temperature": 0, "seed": 1, "n_predict": self.config.max_tokens, "stream": False, "cache_prompt": True,
                     "grammar": gramatica_de_opcoes([candidato]), "n_probs": 1}
            entradas = self._completar(corpo).get("completion_probabilities") or []
            total, texto = 0.0, ""
            for entrada in entradas:
                token = entrada.get("token", "") if isinstance(entrada, dict) else ""
                if not token:
                    continue
                if not isinstance(entrada.get("logprob"), (int, float)):
                    texto = None
                    break
                total += float(entrada["logprob"])
                texto += token
            if texto is not None and texto.strip() == candidato:
                pontos[candidato] = total
        return pontos

    def gerar_restrito(self, prompt, opcoes=None, gramatica=None, esquema_json=None) -> str:
        self.ultima_confianca = None
        if not opcoes:
            return super().gerar_restrito(prompt, opcoes, gramatica, esquema_json)
        self.iniciar()
        corpo = {"prompt": prompt, "temperature": 0, "seed": 1, "n_predict": self.config.max_tokens, "stream": False, "cache_prompt": False,
                 "grammar": gramatica_de_opcoes(opcoes), "n_probs": self.config.n_probs}
        dados = self._completar(corpo)
        conteudo = dados["content"].strip()
        if conteudo not in opcoes:
            raise BackendIndisponivel(f"rótulo fora do permitido: {conteudo[:40]!r}")
        self.ultima_confianca = confianca_da_decisao(conteudo, opcoes, dados.get("completion_probabilities") or [])
        return conteudo


class LLMArbiter:
    """O árbitro sobre um backend."""

    def __init__(self, backend: LLMBackend, renormalizada: bool = False) -> None:
        self.backend = backend
        self.renormalizada = renormalizada
        self._seguidas = 0
        self._ultimo_motivo = ""
        self.registro: list[dict] = []

    def decidir(self, pedido: Pedido) -> Decisao:
        if self._seguidas >= FALHAS_SEGUIDAS:
            return Decisao(MANTER, 0.0, f"assistente fora do ar ({self._ultimo_motivo})")
        prompt, papeis = prompt_do_pedido(pedido)
        inicio = time.perf_counter()
        try:
            papel = self.backend.gerar_restrito(prompt, opcoes=papeis)
        except BackendIndisponivel as error:
            self._seguidas += 1
            self._ultimo_motivo = str(error)
            return Decisao(MANTER, 0.0, str(error))
        self._seguidas = 0
        tempo_pergunta = time.perf_counter() - inicio
        rotulo = rotulo_do_papel(pedido.ponto, papel)
        confianca = getattr(self.backend, "ultima_confianca", None)
        confianca = float(confianca) if confianca is not None else 0.0
        entrada = {"id": pedido.id, "ponto": pedido.ponto, "papel": papel, "rotulo": rotulo, "confianca": confianca}
        if self.renormalizada and hasattr(self.backend, "pontuar_candidatos"):
            try:
                pontos = self.backend.pontuar_candidatos(prompt, papeis)
            except BackendIndisponivel:
                pontos = {}
            if papel in pontos:
                maior = max(pontos.values())
                soma = sum(math.exp(v - maior) for v in pontos.values())
                entrada["confianca_renormalizada"] = math.exp(pontos[papel] - maior) / soma
            entrada["pontos"] = pontos
        entrada["tempo"] = time.perf_counter() - inicio
        entrada["tempo_pergunta"] = tempo_pergunta
        entrada["tempo_de_subida"] = getattr(self.backend, "tempo_de_subida", None)
        entrada["exemplo"] = exemplo_do_pedido(pedido)
        self.registro.append(entrada)
        return Decisao(rotulo if rotulo is not None else MANTER, confianca)
