"""Maths tests. Expected values were worked out by hand, as the comments show."""

import numpy as np
import pandas as pd
import pytest

from model.minutes import group_budgets, project_minutes
from model.player_value import GAME_SCORE_WEIGHTS, game_score, simple_ratings
from model.simulate import season_draws, simulate_wins, standard_error
from model.team_strength import team_strength
from model.win_prob import WinModel, brier_score, log_loss, win_prob


def test_game_score_by_hand():
    line = dict(pts=30, fgm=10, fga=20, ftm=8, fta=10, oreb=2, dreb=6, stl=1, ast=5, blk=1)
    line |= dict(pf=3, tov=4)
    # 30 + 4 - 14 - 0.8 + 1.4 + 1.8 + 1 + 3.5 + 0.7 - 1.2 - 4 = 22.4
    assert game_score(pd.DataFrame([line])).iloc[0] == pytest.approx(22.4)


def box_score(player_id, season, minutes, points):
    empty = dict.fromkeys(GAME_SCORE_WEIGHTS, 0)
    return empty | {"player_id": player_id, "season": season, "minutes": minutes, "pts": points}


class FakeSnapshot:
    as_of_date = pd.Timestamp("2023-02-01")

    def __init__(self, rows):
        self.player_games = pd.DataFrame(rows)


def test_ratings_shrink_and_count_last_season_half():
    rows = [box_score(1, 2023, 40, 40), box_score(1, 2022, 40, 20), box_score(2, 2023, 10, 2)]
    rows += [box_score(1, 2021, 40, 500)]  # too old to count
    ratings, replacement = simple_ratings(FakeSnapshot(rows))
    # Player 2 is the only one under 12 minutes a game: 48 * 2 / 10 = 9.6.
    assert replacement == pytest.approx(9.6)
    # Player 1: 40 + 20/2 = 50 points in 40 + 40/2 = 60 minutes, plus 500 minutes worth 100
    # points at replacement level: 48 * 150 / 560 = 12.857.
    assert ratings[1] == pytest.approx(12.857, abs=0.001)


def test_group_budgets_keep_the_teams_own_mix():
    budgets = group_budgets(np.array(["G", "G", "F"]), np.array([30.0, 10.0, 20.0]))
    assert budgets == pytest.approx({"G": 160, "F": 80})


def test_minutes_squeeze_the_bench_first():
    groups = np.array(["G", "G", "G"])
    minutes = project_minutes(groups, np.array([10.0, 36.0, 30.0]), np.ones(3), {"G": 70.0})
    assert minutes == pytest.approx([4, 36, 30])


def test_open_minutes_are_capped_and_the_rest_stays_open():
    groups = np.array(["C", "C"])
    minutes = project_minutes(groups, np.array([36.0, 10.0]), np.array([1.0, 0.5]), {"C": 60.0})
    # The starter stops at 38. The backup may play 14 when fit, and is fit half the time: 7.
    assert minutes == pytest.approx([38, 7])


def test_team_strength_fills_open_minutes_with_replacement_players():
    players = pd.DataFrame({"minutes": [38.0, 34.0], "rating": [24.0, 12.0]})
    # (38*24 + 34*12 + 168*6) / 48 = (912 + 408 + 1008) / 48 = 48.5
    assert team_strength(players, replacement=6.0) == pytest.approx(48.5)


def test_win_prob_by_calculator():
    model = WinModel(intercept=0.4, slope=0.1)
    assert win_prob(model, 50, 50) == pytest.approx(0.59869, abs=1e-5)
    # 0.4 + 0.1 * 10 = 1.4, and 1 / (1 + e^-1.4) = 0.80218
    assert win_prob(model, 55, 45) == pytest.approx(0.80218, abs=1e-5)


def test_scores_by_hand():
    probability, home_won = np.array([0.8, 0.6]), np.array([True, False])
    # -(ln 0.8 + ln 0.4) / 2 = 0.56972 and (0.04 + 0.36) / 2 = 0.2
    assert log_loss(probability, home_won) == pytest.approx(0.56972, abs=1e-5)
    assert brier_score(probability, home_won) == pytest.approx(0.2)


HOME, AWAY = np.array([0, 1, 2]), np.array([1, 2, 0])


def test_simulated_wins_by_hand():
    draws = np.array([[0.1, 0.9, 0.5], [0.7, 0.2, 0.3]])
    wins = simulate_wins(np.array([0.6, 0.6, 0.4]), HOME, AWAY, np.array([10, 20, 30]), draws)
    # Season 1: team 0 beats 1, team 2 wins at 1, team 0 wins at 2.
    # Season 2: team 1 wins at 0, team 1 beats 2, team 2 beats 0.
    assert wins.tolist() == [[12, 20, 31], [10, 22, 31]]


def test_same_seed_and_same_teams_give_identical_seasons():
    probability = np.array([0.6, 0.5, 0.4])
    first = simulate_wins(probability, HOME, AWAY, np.zeros(3, int), season_draws(7, 500, 3))
    second = simulate_wins(probability, HOME, AWAY, np.zeros(3, int), season_draws(7, 500, 3))
    assert (first == second).all()
    assert (first.sum(axis=1) == 3).all()


def test_win_rate_matches_the_probability_within_simulation_error():
    draws = season_draws(1, 40_000, 1)
    wins = simulate_wins(np.array([0.7]), HOME[:1], AWAY[:1], np.zeros(2, int), draws)
    # The standard error is sqrt(0.7 * 0.3 / 40,000) = 0.0023, so 0.01 is over four of them.
    assert wins[:, 0].mean() == pytest.approx(0.7, abs=0.01)


def test_better_odds_never_cost_a_win_under_shared_draws():
    draws = season_draws(3, 2_000, 3)
    base = simulate_wins(np.array([0.5, 0.5, 0.5]), HOME, AWAY, np.zeros(3, int), draws)
    better = simulate_wins(np.array([0.6, 0.5, 0.4]), HOME, AWAY, np.zeros(3, int), draws)
    assert (better[:, 0] >= base[:, 0]).all()


def test_standard_error_by_hand():
    # The sample deviation of 1, 2, 3, 4 is 1.29099, over the square root of 4.
    assert standard_error(np.array([1, 2, 3, 4])) == pytest.approx(0.6455, abs=1e-4)
