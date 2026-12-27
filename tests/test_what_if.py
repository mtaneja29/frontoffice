"""Tests of the Trade lab simulator on a made-up league. Expected values are worked out by hand."""

import subprocess
import sys

import pytest

from model.what_if import (
    ProposedTrade,
    TradeSimulator,
    check_trade,
    league_day_from,
    project_rosters,
    team_strengths,
)

STAR, HAWK, CELTIC, OTHER_CELTIC, BULL, KNICK = 1, 2, 9, 10, 17, 19
SWAP = ProposedTrade("ATL", (STAR,), "BOS", (CELTIC,))


def player(player_id: int, team: int, recent_minutes: float = 30, value: float = 4.8) -> dict:
    return {
        "id": player_id,
        "name": f"Player {player_id}",
        "position": "G",
        "team": team,
        "rating": 1.5,
        "recent_minutes": recent_minutes,
        "availability": 1.0,
        "value": value,
        "value_refits": [4.8] * 100,
    }


def made_up_league(star_value: float) -> dict:
    """Two full teams, two thin ones and sixteen without players, enough to fill the playoffs.

    Atlanta and Boston each have eight players at 30 minutes, which is 240 exactly. They play
    each other once on the trade day and twice after it.
    """
    star = player(STAR, team=0, value=star_value)
    # In refit k he is worth 1.6 * k more than the others, which is k points in 30 minutes.
    star["value_refits"] = [4.8 + 1.6 * refit for refit in range(100)]
    players = [star]
    players += [player(player_id, team=0) for player_id in range(2, 9)]
    players += [player(player_id, team=1) for player_id in range(9, 17)]
    players += [player(BULL, team=2), player(18, team=2, recent_minutes=0)]
    players += [player(KNICK, team=3, recent_minutes=0)]

    names = ["ATL", "BOS", "CHI", "NYK"] + [f"T{column}" for column in range(4, 20)]
    wins = [10, 20] + [0] * 18
    return {
        "as_of_date": "2026-02-05",
        "home_advantage": 2.0,
        "win_curve": {"intercept": 0.0, "slope": 0.1},
        "replacement": 2.4,
        # In refit k the change when 34 minutes at 4.8 are lost is 34 * (0.48 * k - 4.8) / 48.
        "replacement_refits": [0.48 * refit for refit in range(100)],
        "teams": [
            {
                "abbreviation": name,
                "name": f"Team {name}",
                "is_east": column % 2 == 0,
                "wins": wins[column],
                "adjustment": 1.0 if name == "ATL" else 0.0,
            }
            for column, name in enumerate(names)
        ],
        "players": players,
        "fixtures": {"home": [0, 1, 0], "away": [1, 0, 1], "on_trade_day": [True, False, False]},
    }


@pytest.fixture(scope="module")
def simulator() -> TradeSimulator:
    """A star worth 1,600 more than anyone else, so that his team cannot lose."""
    return TradeSimulator(league_day_from(made_up_league(star_value=1604.8)), seasons=200)


@pytest.fixture(scope="module")
def close_league() -> TradeSimulator:
    """A star good enough to matter, but games that can go either way."""
    return TradeSimulator(league_day_from(made_up_league(star_value=14.4)), seasons=500)


def both_versions(team: dict) -> tuple[dict, dict]:
    no_trade, your_trade = team["scenarios"]
    assert (no_trade.pop("kind"), your_trade.pop("kind")) == ("no_trade", "your_trade")
    return no_trade, your_trade


def minutes_of(team: dict, player_id: int) -> dict:
    return next(row["minutes"] for row in team["players"] if row["name"] == f"Player {player_id}")


def test_team_strength_adds_minutes_open_minutes_and_adjustment():
    day = league_day_from(made_up_league(star_value=14.4))
    strength = team_strengths(day, project_rosters(day, day.player_team))
    # Atlanta: 30 * (14.4 + 7 * 4.8) / 48 = 30, and 1 for its adjustment. Boston: 24.
    # Chicago has one player, capped at 34 minutes: 34 * 4.8 / 48 + 206 * 2.4 / 48 = 13.7.
    # New York has nobody who plays: 240 * 2.4 / 48 = 12. So do the teams without players.
    assert strength.tolist() == pytest.approx([31, 24, 13.7, 12] + [12] * 16)


def test_trade_day_games_use_the_old_rosters(simulator):
    answer = simulator.simulate(SWAP)
    assert (answer["trade_date"], answer["simulated_seasons"]) == ("2026-02-05", 200)
    atlanta, boston = answer["teams"]
    assert (atlanta["abbreviation"], atlanta["name"]) == ("ATL", "Team ATL")
    assert (atlanta["wins_before"], atlanta["games_left"]) == (10, 3)

    before, after = both_versions(atlanta)
    # The star's team wins every game. Atlanta has him for all three, or for the first only.
    assert before["win_totals"] == [{"wins": 13, "share": 1.0}]
    assert after["win_totals"] == [{"wins": 11, "share": 1.0}]
    assert (after["mean_wins"], after["low_wins"], after["high_wins"]) == (11, 11, 11)
    assert (after["wins_change"], after["wins_change_error"]) == (-2, 0)
    # Both have the most wins in their conference, and the star decides the title.
    assert (before["playoff_chance"], after["playoff_chance"]) == (1, 1)
    assert (before["title_chance"], after["title_chance"]) == (1, 0)

    before, after = both_versions(boston)
    assert (before["mean_wins"], after["mean_wins"], after["wins_change"]) == (20, 22, 2)
    assert (before["title_chance"], after["title_chance"]) == (0, 1)


def test_points_change_and_its_range(simulator):
    atlanta, boston = simulator.simulate(SWAP)["teams"]
    _, after = both_versions(boston)
    # 30 minutes at 1,600 more per 48 is 1,000 points. The refits run evenly from 0 to 99, so
    # the middle 90% is 0.05 * 99 = 4.95 to 0.95 * 99 = 94.05.
    assert after["points_change"] == 1000
    assert (after["points_change_low"], after["points_change_high"]) == (4.95, 94.05)
    before, after = both_versions(atlanta)
    assert after["points_change"] == -1000
    assert (after["points_change_low"], after["points_change_high"]) == (-94.05, -4.95)
    assert before["points_change"] == before["points_change_low"] == before["wins_change"] == 0


def test_two_for_one_projects_the_minutes_again(simulator):
    trade = ProposedTrade("ATL", (STAR,), "BOS", (CELTIC, OTHER_CELTIC))
    atlanta, boston = simulator.simulate(trade)["teams"]
    # Atlanta has nine players at 30 minutes, so each gets 240 / 9 = 26.7.
    assert minutes_of(atlanta, HAWK) == {"no_trade": 30.0, "your_trade": 26.7}
    assert minutes_of(atlanta, STAR) == {"no_trade": 30.0, "your_trade": None}
    assert minutes_of(atlanta, CELTIC) == {"no_trade": None, "your_trade": 26.7}
    # Boston has seven. 240 / 7 is over the cap of 30 + 4, so they play 238 and leave 2 open.
    assert minutes_of(boston, STAR) == {"no_trade": None, "your_trade": 34.0}
    # Before, 30 * 8 * 4.8 / 48 = 24. After, 34 * (1604.8 + 6 * 4.8) / 48 + 2 * 2.4 / 48 = 1157.23.
    assert both_versions(boston)[1]["points_change"] == 1133.23

    # The most minutes in either version come first, and equal ones in the order of their ids.
    names = [row["name"] for row in boston["players"]]
    assert names == ["Player 1"] + [f"Player {player_id}" for player_id in range(11, 17)] + [
        "Player 9",
        "Player 10",
    ]
    assert boston["players"][0]["position"] == "G" and boston["players"][0]["rating"] == 1.5


def test_a_team_can_be_left_with_nobody_who_plays(simulator):
    trade = ProposedTrade("CHI", (BULL,), "NYK", (KNICK,))
    chicago, new_york = simulator.simulate(trade)["teams"]
    assert minutes_of(chicago, KNICK) == {"no_trade": None, "your_trade": 0.0}
    # Player 17 is capped at 34 minutes, so Chicago has 34 * 4.8 / 48 + 206 * 2.4 / 48 = 13.7.
    # Without him all 240 minutes are at replacement level: 240 * 2.4 / 48 = 12.
    after = both_versions(chicago)[1]
    assert after["points_change"] == -1.7
    # Over the refits it is 0.34 * k - 3.4, at k = 4.95 and k = 94.05.
    assert (after["points_change_low"], after["points_change_high"]) == (-1.72, 28.58)
    assert both_versions(new_york)[1]["points_change"] == 1.7


def test_swapping_identical_players_changes_nothing(close_league):
    for team in close_league.simulate(ProposedTrade("ATL", (HAWK,), "BOS", (CELTIC,)))["teams"]:
        before, after = both_versions(team)
        assert after == before
        # The games were not decided in advance, so the shared draws are what keeps them equal.
        assert len(before["win_totals"]) > 1


def test_the_order_of_the_sides_does_not_matter(close_league):
    reverse = ProposedTrade("BOS", (CELTIC,), "ATL", (STAR,))
    atlanta, boston = close_league.simulate(SWAP)["teams"]
    assert close_league.simulate(reverse)["teams"] == [boston, atlanta]
    assert atlanta["scenarios"][1]["wins_change"] < 0 < boston["scenarios"][1]["wins_change"]


def test_one_trade_leaves_no_trace_on_the_next(close_league):
    other = ProposedTrade("ATL", (STAR, HAWK), "CHI", (BULL,))
    first = close_league.simulate(SWAP)
    close_league.simulate(other)
    assert close_league.simulate(SWAP) == first
    fresh = TradeSimulator(league_day_from(made_up_league(star_value=14.4)), seasons=500)
    assert fresh.simulate(other) == close_league.simulate(other)


@pytest.mark.parametrize(
    ("trade", "message"),
    [
        (("XXX", (1,), "BOS", (9,)), 'There is no team with the abbreviation "XXX".'),
        (("ATL", (1,), "ATL", (2,)), "Pick two different teams."),
        (("ATL", (), "BOS", (9,)), "The Team ATL must send 1 to 5 players."),
        (("ATL", (1,), "BOS", ()), "The Team BOS must send 1 to 5 players."),
        (("ATL", (1, 2, 3, 4, 5, 6), "BOS", (9,)), "The Team ATL must send 1 to 5 players."),
        (("ATL", (1, 1), "BOS", (9,)), "Player 1 is listed twice."),
        (("ATL", (1,), "BOS", (1,)), "Player 1 is not on the Team BOS."),
        (("ATL", (9,), "BOS", (1,)), "Player 9 is not on the Team ATL."),
        (("ATL", (999,), "BOS", (9,)), "No player on this date has the id 999."),
    ],
)
def test_impossible_trades_are_explained(simulator, trade, message):
    with pytest.raises(ValueError) as refusal:
        simulator.simulate(ProposedTrade(*trade))
    assert str(refusal.value) == message


def test_five_regulars_for_one_is_allowed():
    day = league_day_from(made_up_league(star_value=14.4))
    check_trade(day, ProposedTrade("ATL", (1, 2, 3, 4, 5), "BOS", (CELTIC,)))


def test_the_server_never_loads_the_offline_libraries():
    script = (
        "import sys, model.what_if\n"
        "print(sorted({'pandas', 'sklearn', 'ortools', 'xgboost'} & set(sys.modules)))"
    )
    # A new process, because the other tests have already loaded pandas in this one.
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert done.stdout.strip() == "[]", done.stderr
