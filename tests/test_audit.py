"""Tests that the two versions of a season differ only because of the trade."""

import numpy as np
import pandas as pd
import pytest

from model.player_value import STATS
from model.team_strength import MarginModel, PlayerPool
from model.trade_search import Trade
from model.win_prob import WinCurve
from pipelines.alternatives import last_season_totals
from pipelines.audit import (
    CHOOSING_SEED,
    PUBLISHING_SEED,
    SeasonSetup,
    fixture_probs,
    make_draws,
    points_change,
    roster_after,
    simulate_version,
)
from pipelines.features import (
    CALIBRATION_SEASON,
    TEST_SEASONS,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
)

BOX_SCORE = ["fgm", "fga", "fg3m", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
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


def league_setup() -> SeasonSetup:
    """Twenty teams with one round of games left, starting on trade day."""
    teams = list(range(1, 21))
    fixtures = pd.DataFrame(
        {
            "game_date": pd.date_range(TRADE_DATE, periods=10),
            "home_team_id": teams[:10],
            "away_team_id": teams[10:],
        }
    )
    return SeasonSetup(
        trade_date=TRADE_DATE,
        fixtures=fixtures,
        team_ids=teams,
        is_east=np.arange(20) % 2 == 0,
        wins_so_far=np.full(20, 30),
        no_trade_strength=dict.fromkeys(teams, 50.0),
        model=MODEL,
        curve=CURVE,
    )


def test_a_trade_that_changes_nothing_changes_no_season():
    setup = league_setup()
    draws = make_draws(1, setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, dict(setup.no_trade_strength), draws)
    assert (before.wins == after.wins).all()
    assert (before.odds.won_title == after.odds.won_title).all()


def test_a_stronger_team_never_loses_wins_under_shared_draws():
    setup = league_setup()
    draws = make_draws(1, setup)
    before = simulate_version(setup, setup.no_trade_strength, draws)
    after = simulate_version(setup, setup.no_trade_strength | {2: 60.0}, draws)
    assert (after.wins[:, 1] >= before.wins[:, 1]).all()
    assert after.odds.won_title[:, 1].mean() > before.odds.won_title[:, 1].mean()


def test_choosing_and_publishing_use_different_luck():
    assert CHOOSING_SEED != PUBLISHING_SEED


def test_points_change_and_its_range():
    rates = pd.DataFrame(0.0, index=[1, 2], columns=STATS)
    rates["ast"] = [10.0, 4.0]
    pool = PlayerPool(pd.DataFrame(), rates, pd.Series(0.0, index=STATS))
    before, after = pd.Series({2: 240.0}), pd.Series({1: 240.0})
    # Six more assists per 48 for 240 minutes is 30 more a game. Refitted weights run evenly
    # from 0.00 to 1.00, so the middle 90% is 0.05 to 0.95.
    refits = pd.DataFrame(0.0, index=range(101), columns=STATS)
    refits["ast"] = np.arange(101) / 100
    model = MarginModel(0.0, dict.fromkeys(STATS, 0.0) | {"ast": 0.5})
    assert points_change(pool, before, after, model, refits) == {
        "points_change": 15.0,
        "points_change_low": 1.5,
        "points_change_high": 28.5,
    }


def test_second_price_list_uses_last_season_only():
    games = pd.DataFrame(0, index=range(3), columns=[*BOX_SCORE, "player_id", "season"])
    games["player_id"], games["season"] = [1, 1, 2], [2022, 2023, 2023]
    games["ftm"] = games["fta"] = [5, 100, 100]

    class FakeSnapshot:
        as_of_date = TRADE_DATE
        player_games = games

    totals = last_season_totals(FakeSnapshot(), pd.Index([1, 2]))
    assert totals.to_dict() == {1: 5, 2: float("-inf")}


def test_alternative_moves_only_the_named_players():
    roster = pd.DataFrame({"player_id": [1, 2, 3, 4], "team_id": [HAWKS, HAWKS, BULLS, 9]})
    after = roster_after(roster, HAWKS, Trade(partner_id=BULLS, sends=(1,), gets=(3,)))
    assert after["team_id"].tolist() == [BULLS, HAWKS, HAWKS, 9]


def test_seasons_are_used_in_order_and_never_twice():
    assert max(TRAIN_SEASONS) < VALIDATION_SEASON < CALIBRATION_SEASON < min(TEST_SEASONS)
