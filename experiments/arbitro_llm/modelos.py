"""O que o árbitro fez num documento (saiu de ``domain/models.py`` na retirada do árbitro do produto)."""

from __future__ import annotations

from dataclasses import dataclass, field

from exercise_formatter.domain.models import ExerciseDocument


@dataclass
class ArbiterChange:
    """Uma troca de rótulo que o árbitro fez e a leitura aplicou, com o trecho para o professor conferir."""

    start_offset: int
    text: str
    previous_label: str
    new_label: str
    model_confidence: float


@dataclass
class ArbiterSummary:
    """O que o árbitro fez num documento: quantos blocos de confiança média ou baixa foram consultados e as
    trocas aplicadas."""

    queried: int = 0
    changes: list[ArbiterChange] = field(default_factory=list)
    truncated: int = 0
    failures: int = 0


@dataclass
class ExerciseDocumentComArbitro(ExerciseDocument):
    """O documento lido com o resumo do árbitro (o que o produto trazia em ``ExerciseDocument.arbiter``)."""

    arbiter: ArbiterSummary | None = None
