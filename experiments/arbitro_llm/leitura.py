"""Ler um documento com o árbitro, sem gancho no parser (o produto não tem mais ``Overrides`` nem o parâmetro ``arbiter``).

``parse_com_overrides`` repete o que o ``parse_docx_document_full(documento, overrides)`` do produto fazia: (1) ``force_sections``/``refuse_sections``
decidem se um parágrafo é título de seção (a função ``_is_section_title`` é trocada por uma que consulta as decisões) e (2) ``drop_markers`` entram na lista
de trechos bloqueados de ``segment_exercises``, ``_solution_labels`` e ``_answer_key_markers`` (os três lugares em que o produto passava a lista de bloqueados).
A troca vale só durante a chamada e é desfeita no fim, inclusive se ela levantar. ``test_repetir.py`` confere o resultado contra o do produto antes da retirada."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass

from arbitro_llm.arbitro import ArbiterConfig, Arbiter, NullArbiter, arbitrate
from arbitro_llm.modelos import ExerciseDocumentComArbitro

from exercise_formatter.extraction.pdf import PdfExtractor
from exercise_formatter.parsing import docx_parser
from exercise_formatter.parsing.docx_parser import assign_region_kinds, parse_docx_document_full


@dataclass(frozen=True)
class Overrides:
    """As decisões do árbitro: elas só mudam o **rótulo** de um bloco, nunca o texto."""

    drop_markers: frozenset[int] = frozenset()
    force_sections: frozenset[int] = frozenset()
    refuse_sections: frozenset[int] = frozenset()


@contextlib.contextmanager
def _com_decisoes(overrides: Overrides):
    original = {nome: getattr(docx_parser, nome) for nome in ("_is_section_title", "segment_exercises", "_solution_labels", "_answer_key_markers")}
    bloqueados = [(offset, offset + 1) for offset in overrides.drop_markers]

    def titulo(flat, paragraph, *args, **kwargs):
        if paragraph.is_title:
            texto = flat.text[paragraph.start:paragraph.end]
            if texto.strip():
                if paragraph.start in overrides.refuse_sections:
                    return False
                if paragraph.start in overrides.force_sections:
                    return True
        return original["_is_section_title"](flat, paragraph, *args, **kwargs)

    def com_bloqueio(nome, posicao):
        def chamada(*args, **kwargs):
            args = list(args)
            args[posicao] = [*args[posicao], *bloqueados]
            return original[nome](*args, **kwargs)

        return chamada

    docx_parser._is_section_title = titulo
    docx_parser.segment_exercises = com_bloqueio("segment_exercises", 1)
    docx_parser._solution_labels = com_bloqueio("_solution_labels", 1)
    docx_parser._answer_key_markers = com_bloqueio("_answer_key_markers", 1)
    try:
        yield
    finally:
        for nome, funcao in original.items():
            setattr(docx_parser, nome, funcao)


def parse_com_overrides(document, overrides: Overrides | None = None):
    if overrides is None:
        return parse_docx_document_full(document)
    with _com_decisoes(overrides):
        return parse_docx_document_full(document)


def document_from_rich(rich_document, arbiter: Arbiter | None = None, arbiter_config: ArbiterConfig | None = None) -> ExerciseDocumentComArbitro:

    exercises, preamble, sections = parse_docx_document_full(rich_document)
    summary = None
    if arbiter is not None and not isinstance(arbiter, NullArbiter):
        exercises, preamble, sections, summary = arbitrate(rich_document, (exercises, preamble, sections), arbiter, arbiter_config or ArbiterConfig())
    return ExerciseDocumentComArbitro(
        source_path=rich_document.source_path,
        source_format="pdf",
        exercises=exercises,
        preamble=preamble,
        images=rich_document.images,
        discarded=rich_document.discarded,
        regions=assign_region_kinds(exercises, rich_document.regions),
        sections=sections,
        arbiter=summary,
    )


def run_pdf(path, arbiter: Arbiter | None = None, arbiter_config: ArbiterConfig | None = None) -> ExerciseDocumentComArbitro:
    return document_from_rich(PdfExtractor(path).extract(), arbiter, arbiter_config)
