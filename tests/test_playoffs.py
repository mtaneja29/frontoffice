"""Playoff tests on made-up seasons where the right answer is known."""

import numpy as np
import pytest

from model.playoffs import FIRST_ROUND, playoff_draws, seed_conference, simulate_playoffs
from model.win_prob import WinCurve

TEAMS = 20
IS_EAST = np.arange(TEAMS) < 10
CURVE = WinCurve(intercept=0.0, slope=0.15)
# Team 0 has the most wins in the East and team 10 in the West, down to teams 9 and 19.
WINS = np.concatenate([np.arange(60, 50, -1), np.arange(59, 49, -1)])


def play(strength, seasons=2_000, home_advantage=0.0, seed=1):
    draws = playoff_draws(seed, seasons, TEAMS)
    wins = np.tile(WINS, (seasons, 1))
    strength = np.tile(strength, (seasons, 1))
    return simulate_playoffs(wins, IS_EAST, strength, home_advantage, CURVE, draws)


def test_every_season_has_sixteen_teams_and_one_champion():
    odds = play(np.zeros(TEAMS))
    assert (odds.made_playoffs.sum(axis=1) == 16).all()
    assert (odds.won_title.sum(axis=1) == 1).all()
    assert (odds.won_title <= odds.made_playoffs).all()


def test_top_six_always_get_in_and_the_play_in_is_fair():
    odds = play(np.zeros(TEAMS), seasons=40_000)
    assert odds.made_playoffs[:, :6].all()
    # With even teams, seventh and eighth get in with 1/2 + 1/2 * 1/2 = 3/4. Ninth and
    # tenth must win twice: 1/4.
    rates = odds.made_playoffs[:, 6:10].mean(axis=0)
    assert rates == pytest.approx([0.75, 0.75, 0.25, 0.25], abs=0.01)


@pytest.mark.parametrize(
    ("home_advantage", "last_two"),
    [
        # Hosts always win: 7th beats 8th, 9th beats 10th, then 8th hosts and beats 9th.
        (500.0, [6, 7]),
        # Visitors always win: 8th beats 7th, 10th beats 9th, then 10th wins at 7th.
        (-500.0, [7, 9]),
    ],
)
def test_play_in_by_hand(home_advantage, last_two):
    order, members = WINS[None, :10].astype(float), np.arange(10)
    luck = np.full((1, 3), 0.5)
    seeds = seed_conference(order, members, np.zeros((1, 10)), home_advantage, CURVE, luck)
    assert seeds.tolist() == [[0, 1, 2, 3, 4, 5, *last_two]]


def test_bracket_matches_the_nba():
    seeds = [(better + 1, other + 1) for better, other in FIRST_ROUND]
    # Neighbours meet next: the 1-8 winner plays the 4-5 winner, and 3-6 plays 2-7.
    assert seeds == [(1, 8), (4, 5), (3, 6), (2, 7)]


def test_even_teams_win_equally_often():
    odds = play(np.zeros(TEAMS), seasons=40_000)
    # Four even series in a row: 1/16.
    assert odds.won_title[:, :6].mean(axis=0) == pytest.approx(np.full(6, 1 / 16), abs=0.006)


def test_an_unbeatable_team_wins_from_any_playoff_seed():
    for team in (0, 5, 13):
        strength = np.zeros(TEAMS)
        strength[team] = 500.0
        assert play(strength).won_title[:, team].all()


def test_a_team_only_wins_the_seasons_in_which_it_is_strong():
    strength = np.zeros((4, TEAMS))
    strength[[0, 2], 5] = 500.0
    strength[[1, 3], 14] = 500.0
    wins = np.tile(WINS, (4, 1))
    odds = simulate_playoffs(wins, IS_EAST, strength, 0.0, CURVE, playoff_draws(1, 4, TEAMS))
    assert odds.won_title[:, 5].tolist() == [True, False, True, False]
    assert odds.won_title[:, 14].tolist() == [False, True, False, True]


def test_home_advantage_favours_the_better_seed():
    # With home court worth a certain win, the better seed wins every series 4-3.
    odds = play(np.zeros(TEAMS), home_advantage=500.0)
    assert odds.won_title[:, 0].all()
    assert odds.made_playoffs[:, [6, 7, 16, 17]].all()


def test_the_curve_always_speaks_for_the_home_team():
    # This curve makes every host win, so the better seed takes each series 4-3.
    hosts_win = WinCurve(intercept=50.0, slope=0.15)
    wins = np.tile(WINS, (100, 1))
    even = np.zeros((100, TEAMS))
    odds = simulate_playoffs(wins, IS_EAST, even, 0.0, hosts_win, playoff_draws(1, 100, TEAMS))
    assert odds.won_title[:, 0].all()


def test_same_strength_gives_the_same_playoffs():
    strength = np.linspace(5, -5, TEAMS)
    first, second = play(strength), play(strength)
    assert (first.won_title == second.won_title).all()
