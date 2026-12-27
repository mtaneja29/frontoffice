"""Maths tests. Expected values were worked out by hand, as the comments show."""

import numpy as np
import pandas as pd
import pytest

from model.elo import elo_gaps
from model.minutes import project_minutes
from model.player_value import GAME_SCORE_WEIGHTS, STATS, count_events, player_rates, rate_players
from model.playing_time import playing_time
from model.simulate import season_draws, simulate_wins, standard_error, strength_drift
from model.team_strength import PlayerPool, running_adjustments, team_rates
from model.win_prob import WinCurve, brier_score, log_losses, win_prob

BOX_SCORE = ["fgm", "fga", "fg3m", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]


def test_game_score_weights_match_the_published_formula():
    line = dict(fgm=10, fga=20, fg3m=2, ftm=8, fta=10, oreb=2, dreb=6, stl=1, ast=5, blk=1)
    events = count_events(pd.DataFrame([line | dict(pf=3, tov=4)])).iloc[0]
    assert events["two_made"] == 8 and events["field_goal_missed"] == 10
    # 30 points. 30 + 0.4*10 - 0.7*20 - 0.4*(10-8) + 0.7*2 + 0.3*6 + 1 + 0.7*5 + 0.7*1
    # - 0.4*3 - 4 = 22.4
    assert (events * pd.Series(GAME_SCORE_WEIGHTS)).sum() == pytest.approx(22.4)


def played(player_id, season, minutes, assists=0, date="2023-01-01", team_id=1):
    empty = dict.fromkeys(BOX_SCORE, 0)
    details = dict(player_id=player_id, season=season, minutes=minutes, ast=assists)
    return empty | details | {"game_date": pd.Timestamp(date), "team_id": team_id}


class FakeSnapshot:
    as_of_date = pd.Timestamp("2023-02-01")

    def __init__(self, games, inactive=()):
        self.player_games = pd.DataFrame(games)
        columns = ["player_id", "season", "game_date", "team_id"]
        self.inactive_players = pd.DataFrame(inactive, columns=columns)


def test_rates_shrink_and_count_last_season_half():
    games = [played(1, 2023, 40, 20), played(1, 2022, 40, 10), played(2, 2023, 10, 2)]
    games += [played(1, 2021, 40, 500)]  # too old to count
    rates, replacement = player_rates(FakeSnapshot(games), prior_minutes=100)
    # Player 2 is the only one under 12 minutes a game: 48 * 2 / 10 = 9.6.
    assert replacement["ast"] == pytest.approx(9.6)
    # Player 1: 20 + 10/2 = 25 assists in 40 + 40/2 = 60 minutes, plus 100 minutes worth
    # 9.6 * 100 / 48 = 20 assists: 48 * 45 / 160 = 13.5.
    assert rates.at[1, "ast"] == pytest.approx(13.5)


def test_ratings_are_measured_from_the_average_minute():
    rates = pd.DataFrame(0.0, index=[1, 2], columns=STATS)
    rates["ast"] = [10.0, 4.0]
    ratings = rate_players(rates, dict.fromkeys(STATS, 0.5), pd.Series({1: 30.0, 2: 10.0}))
    # Raw ratings are 5 and 2. The average minute is (5*30 + 2*10) / 40 = 4.25.
    assert ratings.to_dict() == pytest.approx({1: 0.75, 2: -2.25})


def test_availability_counts_injuries_and_nights_on_the_bench():
    dates = ["2023-01-01", "2023-01-03", "2023-01-05", "2023-01-07"]
    games = [played(1, 2023, 30, date=date) for date in dates]
    games += [played(2, 2023, 20, date="2023-01-03")]
    inactive = [(2, 2023, pd.Timestamp("2023-01-05"), 1)]
    time = playing_time(FakeSnapshot(games, inactive))
    # Player 2 joined on the 3rd, so three games were possible: one played, one missed
    # through injury and one where he was not listed at all.
    assert time["availability"].to_dict() == pytest.approx({1: 1, 2: 1 / 3})
    assert time["recent_minutes"].to_dict() == {1: 30, 2: 20}


def test_availability_starts_again_with_a_new_team():
    games = [played(1, 2023, 30, date="2023-01-01", team_id=1)]
    games += [played(9, 2023, 30, date="2023-01-03", team_id=1)]
    games += [played(1, 2023, 30, date="2023-01-05", team_id=2)]
    games += [played(9, 2023, 30, date="2023-01-07", team_id=1)]
    time = playing_time(FakeSnapshot(games))
    # Two games with team 1 before the move and one with team 2. The later team 1 game on
    # the 7th is not his to miss.
    assert time.at[1, "availability"] == pytest.approx(2 / 3)


def test_recent_minutes_are_the_last_ten_games_of_this_season():
    dates = pd.date_range("2023-01-01", periods=12)
    minutes = [40] * 2 + [20] * 10
    games = [played(1, 2023, one, date=date) for one, date in zip(minutes, dates, strict=True)]
    games += [played(2, 2022, 48, date="2022-01-01"), played(2, 2023, 10, date="2023-01-12")]
    # Player 1's two 40-minute games are his oldest. Player 2's 48 minutes were last season.
    recent = playing_time(FakeSnapshot(games))["recent_minutes"]
    assert recent.to_dict() == {1: 20, 2: 10}


def test_minutes_scale_to_240():
    minutes = project_minutes(np.full(10, 30.0), np.ones(10))
    assert minutes == pytest.approx(np.full(10, 24.0))


def test_capped_players_pass_minutes_on():
    # Usual minutes add up to 216. Scaling by 240/216 would put the star on 40, over his
    # cap of 38. The other 202 are shared in proportion: 20 * 202 / 180 = 22.44 each.
    minutes = project_minutes(np.array([36.0] + [20.0] * 9), np.ones(10))
    assert minutes == pytest.approx([38] + [22.444] * 9, abs=1e-3)


def test_short_roster_leaves_minutes_open():
    minutes = project_minutes(np.array([30.0, 40.0, 0.0]), np.ones(3))
    # 30 may rise to 34. A player already at 40 stays there. Nobody else can help.
    assert minutes == pytest.approx([34, 40, 0])


def test_team_rates_fill_open_minutes_with_replacement_players():
    rates = pd.DataFrame(0.0, index=[1, 2], columns=STATS)
    rates["ast"] = [24.0, 12.0]
    pool = PlayerPool(pd.DataFrame(), rates, pd.Series(6.0, index=STATS))
    produced = team_rates(pool, pd.Series({1: 38.0, 2: 34.0}))
    # (38*24 + 34*12 + 168*6) / 48 = (912 + 408 + 1008) / 48 = 48.5
    assert produced["ast"] == pytest.approx(48.5)


def test_adjustments_use_only_earlier_games():
    games = pd.DataFrame({"home_team_id": [1, 2], "away_team_id": [2, 1], "margin": [12, 5]})
    gaps, final = running_adjustments(games, np.array([2.0, 5.0]))
    # Game 1: nothing is known yet. The home side beats expectation by 10, so after one
    # game the teams stand at +10/31 and -10/31. Game 2 is at team 2: -10/31 - 10/31.
    assert gaps == pytest.approx([0, -20 / 31])
    # Game 2 goes exactly as expected before adjustment, so the misses stay at 10.
    assert final == pytest.approx({1: 10 / 32, 2: -10 / 32})


def test_elo_by_hand():
    games = pd.DataFrame(
        {
            "season": [2020, 2020, 2021],
            "home_team_id": [1, 2, 1],
            "away_team_id": [2, 1, 2],
            "home_points": [105, 90, 100],
            "away_points": [100, 100, 99],
        }
    )
    gaps = elo_gaps(games)
    # Game 1: gap 70, expected 1/(1+10^-0.175) = 0.59941. Size (5+3)^0.8 / (7.5+0.42) =
    # 5.27803/7.92 = 0.66642. Change 20 * 0.66642 * 0.40059 = 5.3392, so 1505.34 and 1494.66.
    assert gaps[0] == 70
    assert gaps[1] == pytest.approx(70 - 2 * 5.3392, abs=1e-3)
    # Game 2: gap 59.3216, expected 0.58455. The away side wins by 10: size 13^0.8 /
    # (7.5 - 0.35593) = 7.78314/7.14407 = 1.08945. Change 20 * 1.08945 * 0.58455 = 12.7368.
    # Team 1 ends 18.076 up and team 2 as much down. A new season keeps 60% of that.
    assert gaps[2] == pytest.approx(70 + 2 * 0.6 * (5.3392 + 12.7368), abs=2e-2)


def test_win_prob_by_calculator():
    curve = WinCurve(intercept=0.1, slope=0.13)
    # 0.1 + 0.13 * 10 = 1.4, and 1 / (1 + e^-1.4) = 0.80218
    assert win_prob(curve, 10) == pytest.approx(0.80218, abs=1e-5)


def test_scores_by_hand():
    probability, home_won = np.array([0.8, 0.6]), np.array([True, False])
    # -ln 0.8 = 0.22314, -ln 0.4 = 0.91629, and (0.04 + 0.36) / 2 = 0.2
    assert log_losses(probability, home_won) == pytest.approx([0.22314, 0.91629], abs=1e-5)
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


def test_strength_drift_has_the_stated_size_and_repeats():
    drift = strength_drift(1, 20_000, 4, typical=3.0)
    assert drift.shape == (20_000, 4)
    assert drift.mean(axis=0) == pytest.approx(np.zeros(4), abs=0.1)
    assert drift.std(axis=0) == pytest.approx(np.full(4, 3.0), abs=0.1)
    assert (drift == strength_drift(1, 20_000, 4, typical=3.0)).all()


def test_each_simulated_season_can_have_its_own_probabilities():
    draws = np.array([[0.5], [0.5]])
    probability = np.array([[0.9], [0.1]])
    wins = simulate_wins(probability, HOME[:1], AWAY[:1], np.zeros(2, int), draws)
    # The home team wins the first season only.
    assert wins[:, HOME[0]].tolist() == [1, 0]
