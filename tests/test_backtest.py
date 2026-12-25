"""Tests that each season is used only for its own job."""

import numpy as np
import pandas as pd
import pytest

from model.player_value import STATS
from pipelines.backtest import fit_signals, with_adjustments
from pipelines.trade_check import adjusted_margins, split_at_trade, weighted_slope


def made_up_games(seasons: list[int], games_each: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    count = len(seasons) * games_each
    games = pd.DataFrame(rng.normal(size=(count, len(STATS))), columns=STATS)
    games["season"] = np.repeat(seasons, games_each)
    games["day"] = 40
    games["home_team_id"], games["away_team_id"] = 1, 2
    games["margin"] = 3 * games["ast"] + rng.normal(size=count)
    return games


def test_later_results_do_not_change_the_fitted_weights():
    games = made_up_games([2017, 2018, 2022])
    elo = np.zeros(len(games))
    _, before = fit_signals(games, elo, [2017, 2018])
    games.loc[games["season"] == 2022, "margin"] = 500.0
    _, after = fit_signals(games, elo, [2017, 2018])
    assert before == after


def test_early_season_games_are_not_learned_from():
    games = made_up_games([2017])
    _, before = fit_signals(games, np.zeros(len(games)), [2017])
    early = games.iloc[:10].assign(day=20, margin=500.0)
    more = pd.concat([games, early], ignore_index=True)
    _, after = fit_signals(more, np.zeros(len(more)), [2017])
    assert before == after


def test_adjustments_start_again_each_season():
    games = pd.DataFrame(
        {"season": [2017, 2017, 2018], "home_team_id": 1, "away_team_id": 2, "margin": 10.0}
    )
    # Expecting 0 and winning by 10 puts the teams at +10/31 and -10/31 for game 2 only.
    adjusted = with_adjustments(games, np.zeros(3))
    assert adjusted == pytest.approx([0, 20 / 31, 0])


def test_margins_allow_for_home_court_and_opponent():
    games = pd.DataFrame(
        {
            "game_date": pd.to_datetime(["2023-01-01", "2023-01-02"]),
            "home_team_id": [1, 2],
            "away_team_id": [2, 1],
            "margin": [12, 2],
        }
    )
    margins = adjusted_margins(games, home_advantage=2.0)
    # Without home court, team 1 wins by 10 and then draws, so it averages +5 and team 2 -5.
    # Team 1 is then marked down by 5 for its weak opponent: 10 - 5 = 5 and 0 - 5 = -5.
    team = margins[margins["team_id"] == 1].sort_values("game_date")
    assert team["margin"].tolist() == [5, -5]


def test_trade_day_games_count_on_neither_side():
    dates = pd.to_datetime(["2023-02-01", "2023-02-05", "2023-02-09"])
    margins = pd.DataFrame({"game_date": dates, "team_id": 1, "margin": [1.0, 2.0, 3.0]})
    earlier, later = split_at_trade(margins, 1, pd.Timestamp("2023-02-05"))
    assert earlier.tolist() == [1.0] and later.tolist() == [3.0]


def test_slope_gives_more_weight_to_longer_samples():
    trades = pd.DataFrame(
        {"predicted": [0.0, 1.0, 1.0], "real": [0.0, 2.0, 0.0], "weight": [1.0, 3.0, 1.0]}
    )
    # The line runs from 0 to the weighted average at 1, which is (3*2 + 1*0) / 4 = 1.5.
    assert weighted_slope(trades) == pytest.approx(1.5)
