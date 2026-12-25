"""Tests that the two versions of a season differ only because of the trade."""

import numpy as np
import pandas as pd
import pytest

from model.team_strength import PlayerPool, team_budgets
from model.win_prob import WinModel
from pipelines.audit import fixture_probs, simulate_versions
from pipelines.backtest import TRAIN_SEASONS, VALIDATION_SEASON

TRADE_DATE = pd.Timestamp("2023-02-06")
MODEL = WinModel(intercept=0.0, slope=0.1)
HAWKS, BULLS = 1, 2
BEFORE = {HAWKS: 50.0, BULLS: 50.0}
AFTER = {HAWKS: 60.0, BULLS: 50.0}


def fixtures_on(*dates: str) -> pd.DataFrame:
    return pd.DataFrame(
        {"game_date": pd.to_datetime(list(dates)), "home_team_id": HAWKS, "away_team_id": BULLS}
    )


def test_trade_counts_from_the_day_after():
    fixtures = fixtures_on("2023-02-06", "2023-02-07")
    probs = fixture_probs(fixtures, BEFORE, AFTER, TRADE_DATE, MODEL)
    # Even teams give 0.5. A gap of 10 at 0.1 each gives 1 / (1 + e^-1) = 0.73106.
    assert probs == pytest.approx([0.5, 0.73106], abs=1e-5)


def test_trade_counts_at_once_when_nobody_plays_on_trade_day():
    probs = fixture_probs(fixtures_on("2023-02-08"), BEFORE, AFTER, TRADE_DATE, MODEL)
    assert probs == pytest.approx([0.73106], abs=1e-5)


def test_a_trade_that_changes_nothing_changes_no_season():
    fixtures = fixtures_on("2023-02-06", "2023-02-07", "2023-02-08")
    strengths = {"no_trade": BEFORE, "actual": dict(BEFORE)}
    wins = simulate_versions(fixtures, strengths, np.array([30, 25]), TRADE_DATE, MODEL)
    assert (wins["no_trade"] == wins["actual"]).all()


def test_budgets_allow_for_players_who_miss_games():
    players = pd.DataFrame(
        {
            "recent_minutes": [30.0, 30.0],
            "availability": [1.0, 0.5],
            "rating": [15.0, 15.0],
            "group": ["G", "F"],
        },
        index=[101, 102],
    )
    # Expected minutes are 30 and 15, so the split of 240 is 160 to 80.
    budgets = team_budgets(PlayerPool(players, replacement=10.0), [101, 102])
    assert budgets == pytest.approx({"G": 160, "F": 80})


def test_validation_season_comes_after_every_training_season():
    assert max(TRAIN_SEASONS) < VALIDATION_SEASON
