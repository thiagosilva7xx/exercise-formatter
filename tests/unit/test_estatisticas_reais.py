"""As contas de ``experiments/medicao/llm_reais_estatisticas.py`` (McNemar exato, Brier, ECE, risco-cobertura) e o gold dos casos reais (``gold_casos.py``), sem modelo e sem PDF."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "medicao"))
sys.path.insert(0, str(ROOT / "tools"))

import llm_reais_estatisticas as estatisticas  # noqa: E402


def test_mcnemar_exact_matches_the_binomial_tail():
    only_a, only_b, p = estatisticas.mcnemar_exato([True] * 49 + [False] * 4 + [True] * 10, [False] * 49 + [True] * 4 + [True] * 10)

    assert (only_a, only_b) == (49, 4)
    assert p == pytest.approx(2 * sum(math.comb(53, i) for i in range(5)) / 2**53)
    assert p < 1e-9


def test_mcnemar_with_no_discordant_pairs_is_one_and_a_tie_is_capped_at_one():
    assert estatisticas.mcnemar_exato([True, False], [True, False])[2] == 1.0
    assert estatisticas.mcnemar_exato([True, False], [False, True])[2] == 1.0


def test_brier_and_ece_for_a_perfectly_calibrated_and_an_overconfident_model():
    assert estatisticas.brier([1.0, 0.0], [True, False]) == 0.0
    assert estatisticas.brier([1.0, 1.0], [True, False]) == 0.5
    value, rows = estatisticas.ece([0.95] * 10, [True] * 5 + [False] * 5)
    assert value == pytest.approx(0.45) and rows == [(9, 10, pytest.approx(0.95), 0.5)]
    assert estatisticas.ece([1.0, 1.0], [True, True])[0] == 0.0


def test_risk_coverage_takes_the_most_confident_first():
    confs = [0.9, 0.1, 0.8, 0.2]
    certos = [True, False, True, False]

    assert estatisticas.risco_cobertura(confs, certos) == [(10, 1, 1.0), (25, 1, 1.0), (50, 2, 1.0), (75, 3, pytest.approx(2 / 3)), (100, 4, 0.5)]


def test_wilson_interval_of_the_agreement_reference():
    low, high = estatisticas.wilson(26, 30)

    assert round(low, 2) == 0.70 and round(high, 2) == 0.95
