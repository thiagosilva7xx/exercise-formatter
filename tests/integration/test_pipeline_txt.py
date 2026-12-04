import json
from pathlib import Path

import pytest

from exercise_formatter.pipeline.json_export import to_json
from exercise_formatter.pipeline.pipeline import run

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


@pytest.mark.parametrize(
    "filename,expected_count,expected_type",
    [
        ("numbered_dot.txt", 2, "multiple_choice"),
        ("numbered_paren.txt", 2, "multiple_choice"),
        ("numbered_dash.txt", 2, "multiple_choice"),
        ("questao_label.txt", 2, "multiple_choice"),
        ("discursive.txt", 2, "open"),
    ],
)
def test_pipeline_extracts_expected_exercise_count_and_type(filename, expected_count, expected_type):
    document = run(FIXTURES / filename)
    assert len(document.exercises) == expected_count
    assert all(e.exercise_type.value == expected_type for e in document.exercises)


def test_pipeline_handles_multiline_statement():
    document = run(FIXTURES / "multiline_statement.txt")
    assert len(document.exercises) == 1
    assert "aquecimento global" in document.exercises[0].statement.blocks[0].text.lower()


def test_pipeline_handles_multiline_alternative():
    document = run(FIXTURES / "multiline_alternative.txt")
    alternative = document.exercises[0].alternatives[0]
    assert "evaporação ocorre apenas em oceanos" in alternative.blocks[0].text.lower()


def test_pipeline_flags_ambiguous_document():
    document = run(FIXTURES / "malformed_ambiguous.txt")
    confidences = {e.identifier: e.confidence.value for e in document.exercises}
    assert confidences["3"] in {"medium", "low"}

    all_issues = [issue for e in document.exercises for issue in e.issues]
    assert any("fora de sequência" in issue for issue in all_issues)
    assert any("duplicados" in issue for issue in all_issues)


def test_json_export_is_valid_and_contains_expected_structure():
    document = run(FIXTURES / "numbered_dot.txt")
    payload = json.loads(to_json(document))

    assert payload["exercise_count"] == 2
    assert payload["exercises"][0]["exercise_type"] == "multiple_choice"
    assert "position" in payload["exercises"][0]
    assert "start_line" in payload["exercises"][0]["position"]
