from __future__ import annotations

import re
from collections import Counter

from exercise_formatter.domain.models import (
    Alternative,
    Confidence,
    Exercise,
    ExerciseType,
    Statement,
    TextBlock,
    make_position,
)
from exercise_formatter.domain.xml_text import replace_xml_invalid
from exercise_formatter.parsing.exercise_segmenter import RawExerciseBlock
from exercise_formatter.patterns import ALTERNATIVE_OR_LONE_PATTERN, ALTERNATIVE_PATTERN

_EXPECTED_LABELS = "ABCDE"
LONE_LABELS_MIN = 3


def _alternative_matches(body: str) -> list[re.Match[str]]:
    matches = list(ALTERNATIVE_PATTERN.finditer(body))
    wider = list(ALTERNATIVE_OR_LONE_PATTERN.finditer(body))
    labels = "".join(match.group("label").upper() for match in wider)
    if len(wider) > len(matches) and len(wider) >= LONE_LABELS_MIN and labels == _EXPECTED_LABELS[: len(wider)]:
        return wider
    return matches


def _parse_alternatives(full_text: str, body: str, body_start: int) -> list[Alternative]:
    matches = _alternative_matches(body)
    alternatives: list[Alternative] = []

    for i, match in enumerate(matches):
        text_start = match.end()
        text_end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        text = body[text_start:text_end].strip()
        position = make_position(full_text, body_start + match.start(), body_start + text_end)
        alternatives.append(
            Alternative(
                label=match.group("label").upper(),
                blocks=[TextBlock(text=text)],
                position=position,
            )
        )

    return alternatives


def _check_alternative_labels(labels: list[str]) -> tuple[list[str], Confidence]:
    issues: list[str] = []
    confidence = Confidence.HIGH

    if len(labels) != len(set(labels)):
        issues.append("rótulos de alternativa duplicados")
        confidence = Confidence.LOW

    expected = _EXPECTED_LABELS[: len(labels)]
    if "".join(labels) != expected:
        issues.append(
            f"sequência de alternativas incomum: {', '.join(labels)} "
            "(rótulos de alternativa não consecutivos a partir de A)"
        )
        if confidence == Confidence.HIGH:
            confidence = Confidence.MEDIUM

    return issues, confidence


def parse_block(full_text: str, block: RawExerciseBlock) -> Exercise:
    body_start = block.marker_end_offset
    body = full_text[body_start:block.position.end_offset]

    alt_matches = _alternative_matches(body)
    issues: list[str] = []
    confidence = Confidence.HIGH

    if alt_matches:
        exercise_type = ExerciseType.MULTIPLE_CHOICE
        statement_text = body[: alt_matches[0].start()].strip()
        statement_end = body_start + alt_matches[0].start()
        alternatives = _parse_alternatives(full_text, body, body_start)

        if len(alternatives) < 2:
            issues.append("poucas alternativas detectadas")
            confidence = Confidence.LOW
        else:
            label_issues, confidence = _check_alternative_labels(
                [a.label for a in alternatives]
            )
            issues.extend(label_issues)
    else:
        exercise_type = ExerciseType.OPEN
        statement_text = body.strip()
        statement_end = block.position.end_offset
        alternatives = []

    if not statement_text:
        issues.append("enunciado vazio")
        confidence = Confidence.LOW

    statement = Statement(
        blocks=[TextBlock(text=statement_text)],
        position=make_position(full_text, body_start, statement_end),
    )

    return Exercise(
        identifier=block.identifier,
        statement=statement,
        alternatives=alternatives,
        exercise_type=exercise_type,
        position=block.position,
        raw_text=block.text,
        confidence=confidence,
        issues=issues,
    )


def _numeric_identifier(identifier: str) -> int | None:
    if re.fullmatch(r"\d+\.\d+", identifier):
        return None
    match = re.search(r"\d+", identifier)
    return int(match.group()) if match else None


_CONFIDENCE_ORDER = {Confidence.HIGH: 0, Confidence.MEDIUM: 1, Confidence.LOW: 2}


def flag(exercise: Exercise, message: str, confidence: Confidence) -> None:
    exercise.issues.append(message)
    if _CONFIDENCE_ORDER[confidence] > _CONFIDENCE_ORDER[exercise.confidence]:
        exercise.confidence = confidence


def _check_identifier_sequence(exercises: list[Exercise], groups=None, breaks=()) -> None:
    previous: dict = {}
    for index, exercise in enumerate(exercises):
        current = _numeric_identifier(exercise.identifier)
        if current is None:
            continue
        group = groups[index] if groups is not None else None
        start = exercise.position.start_offset
        if group in previous:
            before, before_start = previous[group]
            explained = any(before_start < point <= start for point in breaks)
            if current <= before and not explained:
                flag(
                    exercise,
                    f"numeração regride ou repete (anterior {before}, "
                    f"encontrado {current}): possível marcador falso-positivo",
                    Confidence.LOW,
                )
            elif current > before and current != before + 1:
                flag(
                    exercise,
                    f"numeração fora de sequência (esperado {before + 1}, "
                    f"encontrado {current})",
                    Confidence.MEDIUM,
                )
        previous[group] = (current, start)


def _check_duplicate_identifiers(exercises: list[Exercise], groups=None, breaks=()) -> None:
    keys = [
        (
            groups[i] if groups is not None else None,
            _numeric_identifier(e.identifier),
            sum(point <= e.position.start_offset for point in breaks),
        )
        for i, e in enumerate(exercises)
    ]
    counts = Counter(key for key in keys if key[1] is not None)

    for exercise, key in zip(exercises, keys):
        if key[1] is not None and counts[key] > 1:
            flag(
                exercise,
                f"identificador duplicado no documento: {exercise.identifier}",
                Confidence.LOW,
            )


def check_numbering(exercises: list[Exercise], groups, breaks=()) -> None:
    _check_duplicate_identifiers(exercises, groups, breaks)
    _check_identifier_sequence(exercises, groups, breaks)


def unmapped_characters_issue(count: int) -> str:
    return f"{count} caractere(s) não mapeado(s) pela fonte, substituído(s) por \ufffd"


def invalid_xml_characters(blocks) -> int:
    return sum(len(replace_xml_invalid(block.text)[1]) for block in blocks if isinstance(block, TextBlock))


def _check_invalid_xml_characters(exercises: list[Exercise]) -> None:
    for exercise in exercises:
        count = invalid_xml_characters(exercise.statement.blocks) + sum(
            invalid_xml_characters(alternative.blocks) for alternative in exercise.alternatives
        )
        if count:
            flag(exercise, unmapped_characters_issue(count), Confidence.MEDIUM)


def parse_exercises(full_text: str, blocks: list[RawExerciseBlock], check: bool = True) -> list[Exercise]:
    exercises = [parse_block(full_text, block) for block in blocks]
    if check:
        _check_duplicate_identifiers(exercises)
        _check_identifier_sequence(exercises)
    _check_invalid_xml_characters(exercises)
    return exercises
