from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from exercise_formatter.domain.models import Exercise, ExerciseKind
from exercise_formatter.patterns import EXERCISE_PATTERNS

STYLE_RUN_MIN = 5
ALTERNATIVES_SHARE = 0.5
ALTERNATIVES_MIN = 3

STRUCTURAL_PREFIXES = (
    "identificador duplicado",
    "numeração regride",
    "numeração fora de sequência",
    "solução sem exercício",
    "a numeração recomeça",
    "enumeração dentro do enunciado",
)

INSTRUCTION_VERBS = frozenset(
    {"descarte", "compare", "observe", "lembre", "note", "repita", "anote", "simplifique", "cancele", "separe", "junte", "siga", "confira", "teste", "volte", "passe"}
)

LEVELS = ("alta", "media", "baixa")


@dataclass(frozen=True)
class Axes:
    """Os dois eixos da confiança de um exercício, leitura e estrutura, com os sinais que os motivaram."""
    leitura: str
    estrutura: str
    sinais: tuple[str, ...]
    avisos_de_leitura: int


def marker_style(raw_text: str) -> int | None:
    for style, pattern in enumerate(EXERCISE_PATTERNS):
        if pattern.match(raw_text):
            return style
    return None


def _number(exercise: Exercise) -> int | None:
    return int(exercise.identifier) if exercise.identifier.isdigit() else None


def _fold(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", word.lower()) if not unicodedata.combining(c))


def _body(exercise: Exercise) -> str:
    first, _, rest = exercise.raw_text.partition("\n")
    for pattern in EXERCISE_PATTERNS:
        match = pattern.match(first)
        if match:
            return (first[match.end():] + "\n" + rest).strip()
    return exercise.raw_text.strip()


def _style_runs(statements: list[Exercise]) -> dict[int, tuple[int | None, int]]:
    result: dict[int, tuple[int | None, int]] = {}
    run: list[int] = []
    previous: tuple[int | None, int | None] = (None, None)
    for index, exercise in enumerate(statements):
        style, number = marker_style(exercise.raw_text), _number(exercise)
        continues = style is not None and number is not None and run and previous[0] == style and previous[1] is not None and number == previous[1] + 1
        if not continues:
            run = []
        run.append(index)
        previous = (style, number)
        for member in run:
            result[member] = (marker_style(statements[member].raw_text), len(run))
    return result


def axes_of(exercises: list[Exercise]) -> dict[int, Axes]:
    statements = [e for e in exercises if e.kind != ExerciseKind.SOLUTION]
    runs = _style_runs(statements)
    long_runs = [(style, size) for style, size in runs.values() if style is not None and size >= STYLE_RUN_MIN]
    dominant = max(long_runs, key=lambda item: item[1])[0] if long_runs else None
    with_alternatives = sum(1 for e in statements if e.alternatives)
    alternatives_matter = with_alternatives >= ALTERNATIVES_MIN and with_alternatives / max(len(statements), 1) >= ALTERNATIVES_SHARE
    position = {id(e): i for i, e in enumerate(statements)}

    result: dict[int, Axes] = {}
    for exercise in exercises:
        signals = []
        if any(issue.startswith(STRUCTURAL_PREFIXES) for issue in exercise.issues):
            signals.append("numeracao")
        if id(exercise) in position:
            style, size = runs[position[id(exercise)]]
            if dominant is not None and style is not None and style != dominant and size < STYLE_RUN_MIN:
                signals.append("estilo_minoritario")
            if alternatives_matter and not exercise.alternatives:
                signals.append("sem_alternativas")
            words = _body(exercise).split(maxsplit=1)
            if words and _fold(words[0]).strip(".,:;") in INSTRUCTION_VERBS and "?" not in exercise.raw_text and not exercise.alternatives:
                signals.append("texto_de_instrucao")
        reading = sum(1 for issue in exercise.issues if not issue.startswith(STRUCTURAL_PREFIXES))
        result[exercise.position.start_offset] = Axes(
            leitura="media" if reading else "alta",
            estrutura=LEVELS[min(len(signals), 2)],
            sinais=tuple(signals),
            avisos_de_leitura=reading,
        )
    return result
