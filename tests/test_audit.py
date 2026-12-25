"""Tests that the two versions of a season differ only because of the trade."""

import numpy as np
import pandas as pd
import pytest

from model.team_strength import MarginModel
from model.win_prob import WinCurve
from pipelines.audit import fixture_probs, simulate_versions
from pipelines.features import (
    CALIBRATION_SEASON,
    TEST_SEASONS,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
)

TRADE_DATE = pd.Timestamp("2023-02-06")
MODEL = MarginModel(home_advantage=2.0, weights={})
CURVE = WinCurve(intercept=0.0, slope=0.1)
HAWKS, BULLS = 1, 2
BEFORE = {HAWKS: 50.0, BULLS: 50.0}
AFTER = {HAWKS: 60.0, BULLS: 50.0}


def fixtures_on(*dates: str) -> pd.DataFrame:
    return pd.DataFrame(
        {"game_date": pd.to_datetime(list(dates)), "home_team_id": HAWKS, "away_team_id": BULLS}
    )


def test_trade_counts_from_the_day_after():
    fixtures = fixtures_on("2023-02-06", "2023-02-07")
    probs = fixture_probs(fixtures, BEFORE, AFTER, TRADE_DATE, MODEL, CURVE)
    # Even teams leave home advantage: 1 / (1 + e^-0.2) = 0.54983. Ten points more give
    # 1 / (1 + e^-1.2) = 0.76852.
    assert probs == pytest.approx([0.54983, 0.76852], abs=1e-5)


def test_trade_counts_at_once_when_nobody_plays_on_trade_day():
    probs = fixture_probs(fixtures_on("2023-02-08"), BEFORE, AFTER, TRADE_DATE, MODEL, CURVE)
    assert probs == pytest.approx([0.76852], abs=1e-5)


def test_a_trade_that_changes_nothing_changes_no_season():
    fixtures = fixtures_on("2023-02-06", "2023-02-07", "2023-02-08")
    strengths = {"no_trade": BEFORE, "actual": dict(BEFORE)}
    wins = simulate_versions(fixtures, strengths, np.array([30, 25]), TRADE_DATE, MODEL, CURVE)
    assert (wins["no_trade"] == wins["actual"]).all()


def test_seasons_are_used_in_order_and_never_twice():
    assert max(TRAIN_SEASONS) < VALIDATION_SEASON < CALIBRATION_SEASON < min(TEST_SEASONS)
