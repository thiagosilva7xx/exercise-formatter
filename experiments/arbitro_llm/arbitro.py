from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Protocol, runtime_checkable

from arbitro_llm.modelos import ArbiterChange, ArbiterSummary
from arbitro_llm.visao import DocumentView

from exercise_formatter.domain.models import (
    Confidence,
    Exercise,
    ExerciseKind,
    Preamble,
    Section,
)
from exercise_formatter.parsing.exercise_parser import flag

log = logging.getLogger(__name__)

ROTULOS = ("exercicio", "solucao", "passo_de_teoria", "titulo_do_documento", "secao", "continuacao", "preambulo")
MANTER = "manter"
ISSUE_PREFIX = "arbitro_alterou"

PONTOS: dict[str, tuple[str, ...]] = {
    "exercicio": ("exercicio", "passo_de_teoria", "continuacao"),
    "solucao": ("solucao", "continuacao"),
    "secao": ("secao", "titulo_do_documento", "preambulo", "continuacao"),
    "titulo_recusado": ("preambulo", "continuacao", "secao"),
}

EFEITOS: dict[tuple[str, str], str] = {
    ("exercicio", "passo_de_teoria"): "drop",
    ("exercicio", "continuacao"): "drop",
    ("solucao", "continuacao"): "drop",
    ("secao", "titulo_do_documento"): "refuse",
    ("secao", "preambulo"): "refuse",
    ("secao", "continuacao"): "refuse",
    ("titulo_recusado", "secao"): "force",
}

CONFIANCA_DA_BASE = {
    "palavra": Confidence.HIGH,
    "numerado": Confidence.MEDIUM,
    "capitulo": Confidence.MEDIUM,
    "fonte": Confidence.LOW,
}
NOME_DA_CONFIANCA = {Confidence.HIGH: "alta", Confidence.MEDIUM: "media", Confidence.LOW: "baixa"}

TEXTO_MAXIMO = 400


@dataclass(frozen=True)
class Pedido:
    """O que o árbitro recebe sobre um bloco."""

    id: str
    ponto: str
    texto: str
    contexto_antes: tuple[str, ...]
    contexto_depois: tuple[str, ...]
    rotulo_atual: str
    confianca: str
    permitidos: tuple[str, ...]
    inicio: int
    layout: dict = field(default_factory=dict)
    bloco: str = ""
    blocos_antes: tuple = ()
    blocos_depois: tuple = ()


@dataclass(frozen=True)
class Decisao:
    """A resposta do árbitro: um rótulo de ``Pedido.permitidos`` ou ``"manter"``, e a confiança que o modelo
    diz ter nela."""

    rotulo: str = MANTER
    confianca_do_modelo: float = 0.0
    aviso: str = ""


@runtime_checkable
class Arbiter(Protocol):
    """O contrato do árbitro de blocos: recebe um pedido e devolve uma decisão."""
    def decidir(self, pedido: Pedido) -> Decisao: ...


class NullArbiter:
    """O padrão: não consulta nada e não muda nada."""

    def decidir(self, pedido: Pedido) -> Decisao:
        return Decisao(MANTER, 0.0)


class FakeArbiter:
    """Árbitro para testes, que responde por um dicionário ou por uma função."""

    def __init__(self, respostas: dict[str, Decisao] | Callable[[Pedido], Decisao] | None = None) -> None:
        self.respostas = respostas or {}
        self.pedidos: list[Pedido] = []

    def decidir(self, pedido: Pedido) -> Decisao:
        self.pedidos.append(pedido)
        if callable(self.respostas):
            return self.respostas(pedido)
        if pedido.id in self.respostas:
            return self.respostas[pedido.id]
        for trecho, decisao in self.respostas.items():
            if trecho in pedido.texto:
                return decisao
        return Decisao(MANTER, 0.0)


@dataclass(frozen=True)
class ArbiterConfig:
    """Os parâmetros do árbitro: contexto, limiar de confiança, níveis consultados e teto de consultas."""
    contexto: int = 3
    limiar: float = 0.9
    niveis: tuple[Confidence, ...] = (Confidence.MEDIUM, Confidence.LOW)
    max_consultas: int = 120


def _texto(text: str) -> str:
    return text.strip()[:TEXTO_MAXIMO]


def collect_requests(
    view: DocumentView,
    exercises: list[Exercise],
    preamble: Preamble | None,
    sections: list[Section],
    config: ArbiterConfig = ArbiterConfig(),
    levels: tuple[Confidence, ...] | None = None,
) -> list[Pedido]:

    wanted = config.niveis if levels is None else levels
    requests: list[Pedido] = []

    def add(ponto: str, start: int, end: int, text: str, current: str, confidence: Confidence) -> None:
        if confidence not in wanted:
            return
        paragraph = view.paragraph_at(start)
        before, after = view.context(start, end, config.contexto)
        blocks_before, blocks_after = view.neighbors(start, 2)
        requests.append(Pedido(
            id=f"{ponto}@{start}", ponto=ponto, texto=_texto(text), contexto_antes=before, contexto_depois=after,
            rotulo_atual=current, confianca=NOME_DA_CONFIANCA[confidence], permitidos=PONTOS[ponto], inicio=start,
            layout=view.layout(paragraph, start), bloco=view.paragraph_text(start)[:2000], blocos_antes=tuple(b if b is None else b[:2000] for b in blocks_before),
            blocos_depois=tuple(b if b is None else b[:2000] for b in blocks_after),
        ))

    for exercise in exercises:
        solution = exercise.kind == ExerciseKind.SOLUTION
        add("solucao" if solution else "exercicio", exercise.position.start_offset, exercise.position.end_offset, exercise.raw_text,
            "solucao" if solution else "exercicio", exercise.confidence)
    section_starts = {section.position.start_offset for section in sections}
    for section in sections:
        paragraph = view.paragraph_at(section.position.start_offset)
        if paragraph is None or paragraph.start != section.position.start_offset:
            continue
        add("secao", paragraph.start, paragraph.end, section.title, "secao", CONFIANCA_DA_BASE[view.section_basis(paragraph)])
    preamble_end = preamble.position.end_offset if preamble is not None else 0
    for paragraph in view.large_titles():
        if paragraph.start not in section_starts:
            add("titulo_recusado", paragraph.start, paragraph.end, view.text[paragraph.start:paragraph.end],
                "preambulo" if paragraph.start < preamble_end else "continuacao", Confidence.LOW)
    return requests


def _accepted(pedido: Pedido, decision: Decisao, config: ArbiterConfig) -> str | None:
    if not isinstance(decision, Decisao) or decision.rotulo == MANTER or decision.rotulo not in pedido.permitidos:
        return None
    if decision.rotulo == pedido.rotulo_atual or not decision.confianca_do_modelo >= config.limiar:
        return None
    return EFEITOS.get((pedido.ponto, decision.rotulo))


def _ask(arbiter: Arbiter, pedido: Pedido) -> Decisao:
    try:
        return arbiter.decidir(pedido)
    except Exception as error:  # noqa: BLE001  (um árbitro que falha não derruba a leitura: o bloco fica como o parser leu)
        log.warning("o árbitro falhou no bloco %s; o rótulo foi mantido", pedido.id, exc_info=True)
        return Decisao(MANTER, 0.0, f"{type(error).__name__}: {error}")


def _note(exercises: list[Exercise], preamble: Preamble | None, sections: list[Section], offset: int, message: str) -> None:
    for exercise in exercises:
        if exercise.position.start_offset <= offset < exercise.position.end_offset:
            flag(exercise, message, Confidence.MEDIUM)
            return
    for section in sections:
        if section.position.start_offset <= offset < section.position.end_offset:
            section.issues.append(message)
            return
    if preamble is not None:
        preamble.issues.append(message)


FAILURE_PREFIX = "arbitro_indisponivel"


def _note_failures(exercises, preamble, sections, failed: list[tuple[Pedido, str]], total: int) -> None:
    if failed:
        pedido, reason = failed[0]
        _note(exercises, preamble, sections, pedido.inicio,
              f"{FAILURE_PREFIX}: {len(failed)} de {total} consultas ao assistente falharam (primeiro motivo: {reason[:120]}); esses blocos ficaram como o parser leu")


def arbitrate(
    document,
    parsed: tuple[list[Exercise], Preamble | None, list[Section]],
    arbiter: Arbiter,
    config: ArbiterConfig = ArbiterConfig(),
) -> tuple[list[Exercise], Preamble | None, list[Section], ArbiterSummary]:

    exercises, preamble, sections = parsed
    view = DocumentView(document)
    requests = collect_requests(view, exercises, preamble, sections, config)
    requests.sort(key=lambda p: p.ponto == "titulo_recusado")
    summary = ArbiterSummary(queried=min(len(requests), config.max_consultas), truncated=max(0, len(requests) - config.max_consultas))
    requests = requests[: config.max_consultas]
    chosen: list[tuple[Pedido, Decisao, str]] = []
    failed: list[tuple[Pedido, str]] = []
    for pedido in requests:
        decision = _ask(arbiter, pedido)
        if getattr(decision, "aviso", ""):
            failed.append((pedido, decision.aviso))
        effect = _accepted(pedido, decision, config)
        if effect is not None:
            chosen.append((pedido, decision, effect))
    summary.failures = len(failed)
    if not chosen:
        _note_failures(exercises, preamble, sections, failed, len(requests))
        return exercises, preamble, sections, summary

    from arbitro_llm.leitura import Overrides, parse_com_overrides

    overrides = Overrides(
        drop_markers=frozenset(p.inicio for p, _, e in chosen if e == "drop"),
        force_sections=frozenset(p.inicio for p, _, e in chosen if e == "force"),
        refuse_sections=frozenset(p.inicio for p, _, e in chosen if e == "refuse"),
    )
    new_exercises, new_preamble, new_sections = parse_com_overrides(document, overrides)
    before_exercises = {e.position.start_offset for e in exercises}
    after_exercises = {e.position.start_offset for e in new_exercises}
    before_sections = {s.position.start_offset for s in sections}
    after_sections = {s.position.start_offset for s in new_sections}
    for pedido, decision, effect in chosen:
        applied = {
            "drop": pedido.inicio in before_exercises and pedido.inicio not in after_exercises,
            "refuse": pedido.inicio in before_sections and pedido.inicio not in after_sections,
            "force": pedido.inicio in after_sections and pedido.inicio not in before_sections,
        }[effect]
        if not applied:
            continue
        message = (
            f'{ISSUE_PREFIX}: o bloco "{pedido.texto[:50]}" mudou de {pedido.rotulo_atual} para {decision.rotulo} '
            f"(confiança do modelo {decision.confianca_do_modelo:.2f})"
        )
        _note(new_exercises, new_preamble, new_sections, pedido.inicio, message)
        summary.changes.append(
            ArbiterChange(pedido.inicio, pedido.texto, pedido.rotulo_atual, decision.rotulo, decision.confianca_do_modelo)
        )
    _note_failures(new_exercises, new_preamble, new_sections, failed, len(requests))
    return new_exercises, new_preamble, new_sections, summary
