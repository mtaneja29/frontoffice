"""Tests for the published snapshot of the league on one morning.

The committed files are read here too, so none of these tests needs the NBA files.
"""

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from model.as_of import as_of
from model.player_value import STATS
from model.what_if import ProposedTrade, TradeSimulator, league_day_from
from pipelines.audit import AUDITS_DIR
from pipelines.league_day import (
    AUDITED_DEAL_ID,
    AUDITED_TRADE,
    EXAMPLE_FILE,
    LEAGUE_DAY_FILE,
    LEAGUE_FILE,
    average_percentiles,
    best_first,
    check_against_audit,
    check_season_is_complete,
    choose_example,
    game_records,
    latest_morning,
    percentile_ranks,
    radar_metrics,
    radar_percentiles,
    rating_ranges,
)
from tests.conftest import BULLS, HAWKS

# The league as it stood when the audited trade was made. Updates never change it.
DEADLINE_DAY_FILE = Path("tests/data/deadline_day_2026.json")


def rates_table(rows: dict[int, dict[str, float]]) -> pd.DataFrame:
    """Fill the events a test does not mention with zero."""
    return pd.DataFrame.from_dict(rows, orient="index").reindex(columns=STATS).fillna(0.0)


def test_percentile_counts_a_tie_as_half():
    values = pd.Series({1: 10.0, 2: 20.0, 3: 20.0, 4: 30.0})
    # Player 1: none below, half of himself, 0.5 of 4 = 12.5. Players 2 and 3: one below and
    # half of two, 2 of 4 = 50. Player 4: three below and half of himself, 3.5 of 4 = 87.5.
    assert percentile_ranks(values).to_dict() == {1: 12.5, 2: 50.0, 3: 50.0, 4: 87.5}


def test_a_player_alone_in_the_group_is_in_the_middle():
    assert percentile_ranks(pd.Series({1: 99.0})).to_dict() == {1: 50.0}


def test_radar_metrics_from_rates():
    rates = rates_table(
        {
            1: {
                "two_made": 6,
                "three_made": 2,
                "free_throw_made": 4,
                "field_goal_missed": 7,
                "free_throw_missed": 1,
                "ast": 5,
                "oreb": 1,
                "dreb": 3,
                "stl": 2,
                "blk": 0.5,
            }
        }
    )
    metrics = radar_metrics(rates).loc[1]
    # 12 + 6 + 4 = 22 points on 15 shots and 5 free throws: 22 / (2 * 17.2).
    assert metrics.pop("true_shooting") == pytest.approx(0.639535, abs=1e-6)
    assert metrics.to_dict() == {
        "points": 22,
        "threes": 2,
        "assists": 5,
        "offensive_rebounds": 1,
        "defensive_rebounds": 3,
        "steals": 2,
        "blocks": 0.5,
    }


def test_a_player_who_never_shoots_has_zero_true_shooting():
    assert radar_metrics(rates_table({1: {"ast": 5}})).at[1, "true_shooting"] == 0


def test_radar_leaves_out_players_under_the_cut():
    rates = rates_table({1: {"ast": 2}, 2: {"ast": 4}, 3: {"ast": 9}})
    percentiles = radar_percentiles(rates, pd.Series({1: 500, 2: 800, 3: 499}))
    # Player 3 has too few minutes, so he gets no percentiles and does not push the others down.
    assert percentiles["assists"].to_dict() == {1: 25, 2: 75}
    # Nobody blocked a shot, so everyone is level.
    assert percentiles["blocks"].to_dict() == {1: 50, 2: 50}


def test_the_average_minute_is_weighted_and_ranked_among_the_regulars():
    rates = rates_table({1: {"ast": 2}, 2: {"ast": 4}, 3: {"ast": 6}, 4: {"ast": 16}})
    minutes_played = pd.Series({1: 900, 2: 900, 3: 900, 4: 100})
    usual_minutes = pd.Series({1: 30.0, 2: 10.0, 3: 10.0, 4: 10.0})
    percentiles = average_percentiles(rates, minutes_played, usual_minutes)
    # (30 * 2 + 10 * 4 + 10 * 6 + 10 * 16) / 60 = 5.33 assists. That is above two of the three
    # regulars. Player 4 counts towards the average but is not ranked.
    assert percentiles["assists"] == 67
    # Nobody blocked a shot, so the average is level with everyone.
    assert percentiles["blocks"] == 50


def test_rating_range_moves_the_average_with_the_weights():
    rates = rates_table({1: {"ast": 10}, 2: {"ast": 4}})
    # An assist is worth 0.00, 0.01 ... 1.00, so the 5th and 95th percentiles are 0.05 and 0.95.
    refits = pd.DataFrame(0.0, index=range(101), columns=STATS)
    refits["ast"] = [step / 100 for step in range(101)]
    # Player 2 plays twice as much, so the average minute has 6 assists per 48. Player 1 is 4
    # above it and player 2 is 2 below it.
    ranges = rating_ranges(rates, refits, pd.Series({1: 10.0, 2: 20.0}))
    assert ranges.loc[1].tolist() == pytest.approx([0.2, 3.8])
    assert ranges.loc[2].tolist() == pytest.approx([-1.9, -0.1])


def test_records_count_regular_season_games_before_the_date(league):
    cup_final = league.games.iloc[[0]].assign(game_id="cup", season_type="nba-cup")
    games = pd.concat([league.games, cup_final], ignore_index=True)
    snapshot = as_of(replace(league, games=games), "2023-01-20")
    # The Hawks won on 2 and 10 January. The game on the 20th has not been played yet.
    records = game_records(snapshot, 2023, [HAWKS, BULLS])
    assert records.loc[HAWKS].to_dict() == {"wins": 2, "losses": 0}
    assert records.loc[BULLS].to_dict() == {"wins": 0, "losses": 2}


def test_equal_ratings_are_listed_by_id():
    players = pd.DataFrame({"rating": [1.5, 2.0, 1.5]}, index=[30, 20, 10])
    assert list(best_first(players).index) == [20, 10, 30]


def test_latest_morning_follows_the_last_result(league):
    games = league.games.copy()
    assert latest_morning(league) == pd.Timestamp("2023-11-02")
    # Without a score, the game on 1 November 2023 is still to come.
    points = ["home_points", "away_points"]
    games[points] = games[points].where(games["game_id"] != "g5")
    assert latest_morning(replace(league, games=games)) == pd.Timestamp("2023-04-21")


def season_part(wins: int, losses: int, games_left: int) -> tuple[SimpleNamespace, pd.DataFrame]:
    """Describe two teams that only ever play each other, with the same record."""
    fixtures = pd.DataFrame({"home_team_id": [HAWKS] * games_left, "away_team_id": BULLS})
    records = pd.DataFrame({"wins": wins, "losses": losses}, index=[HAWKS, BULLS])
    return SimpleNamespace(as_of_date=pd.Timestamp("2023-01-20"), fixtures=fixtures), records


def test_a_full_season_passes():
    check_season_is_complete(*season_part(wins=20, losses=20, games_left=42))


@pytest.mark.parametrize("games_left", [41, 43])
def test_a_missing_or_extra_game_stops_the_update(games_left):
    with pytest.raises(SystemExit, match="do not have 82 games"):
        check_season_is_complete(*season_part(wins=20, losses=20, games_left=games_left))


def test_a_finished_season_cannot_be_simulated():
    with pytest.raises(SystemExit, match="No games are left"):
        check_season_is_complete(*season_part(wins=41, losses=41, games_left=0))


def market_morning(forbidden: set[frozenset[int]]) -> SimpleNamespace:
    """Five players on two teams, with a market that refuses the given pairs."""
    players = pd.DataFrame(
        {
            "team_id": [HAWKS, HAWKS, BULLS, BULLS, BULLS],
            "rating": [9.0, 4.0, 8.0, 5.0, 3.0],
            "played_lately": [True, True, False, True, True],
        },
        index=[1, 2, 3, 4, 5],
    )
    teams = pd.DataFrame({"abbreviation": {HAWKS: "ATL", BULLS: "CHI"}})
    market = SimpleNamespace(
        is_allowed=lambda trade: frozenset(trade.sends + trade.gets) not in forbidden
    )
    return SimpleNamespace(players=players, teams=teams, market=market)


def test_example_swaps_the_best_pair_who_are_playing():
    # Player 3 is rated higher than player 4 but has not played lately.
    trade = choose_example(market_morning(forbidden=set()))
    assert (trade.first_team, trade.first_sends) == ("ATL", (1,))
    assert (trade.second_team, trade.second_sends) == ("CHI", (4,))


def test_example_keeps_to_the_trade_rules():
    # Without 1 for 4, the pairs left are 4 for 2, 1 for 5 and 2 for 5. The lower ratings are
    # 4, 3 and 3, so the first one wins.
    trade = choose_example(market_morning(forbidden={frozenset({1, 4})}))
    assert (trade.first_team, trade.first_sends) == ("CHI", (4,))
    assert (trade.second_team, trade.second_sends) == ("ATL", (2,))


def read_json(path) -> dict:
    """Read a committed file, and fail on NaN, which browsers cannot read."""

    def refuse(constant: str):
        raise ValueError(f"{path} contains {constant}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=refuse)


@pytest.fixture(scope="module")
def page() -> dict:
    return read_json(LEAGUE_FILE)


@pytest.fixture(scope="module")
def day() -> dict:
    return read_json(LEAGUE_DAY_FILE)


@pytest.fixture(scope="module")
def audit() -> dict:
    return read_json(AUDITS_DIR / f"{AUDITED_DEAL_ID}.json")


@pytest.fixture(scope="module")
def answer() -> dict:
    """Simulate the audited trade from the league on its own morning."""
    day = read_json(DEADLINE_DAY_FILE)
    return TradeSimulator(league_day_from(day)).simulate(AUDITED_TRADE)


def test_simulator_repeats_the_published_audit(answer, audit):
    audited = {team["abbreviation"]: team for team in audit["teams"]}
    assert [team["abbreviation"] for team in answer["teams"]] == ["CHI", "MIN"]
    for team in answer["teams"]:
        published = audited[team["abbreviation"]]
        assert team["wins_before"] == published["wins_before"]
        assert team["games_left"] == published["games_left"]

        no_trade, your_trade = team["scenarios"]
        expected = {version["kind"]: version for version in published["scenarios"]}
        assert no_trade == expected["no_trade"]
        assert your_trade == expected["actual"] | {"kind": "your_trade"}

        rows = {row["name"]: row for row in published["players"]}
        for row in team["players"]:
            same = rows[row["name"]]
            assert (row["position"], row["rating"]) == (same["position"], same["rating"])
            assert row["minutes"]["no_trade"] == same["minutes"]["no_trade"]
            assert row["minutes"]["your_trade"] == same["minutes"]["actual"]


def test_saved_example_is_what_the_simulator_answers(day):
    example = read_json(EXAMPLE_FILE)
    first, second = example["request"]["sides"]
    trade = ProposedTrade(
        first["team"], tuple(first["sends"]), second["team"], tuple(second["sends"])
    )
    assert TradeSimulator(league_day_from(day)).simulate(trade) == example["result"]


def test_pipeline_accepts_the_audit_and_stops_when_one_number_differs(answer, audit):
    check_against_audit(answer, audit)
    changed = deepcopy(answer)
    changed["teams"][1]["scenarios"][1]["title_chance"] += 0.001
    with pytest.raises(SystemExit, match="scenarios differs for the Minnesota Timberwolves"):
        check_against_audit(changed, audit)
    changed = deepcopy(answer)
    changed["teams"][0]["players"].pop()
    with pytest.raises(SystemExit, match="players differs for the Chicago Bulls"):
        check_against_audit(changed, audit)


def test_league_day_holds_only_what_the_simulator_needs(day):
    assert set(day) == {
        "as_of_date",
        "home_advantage",
        "win_curve",
        "replacement",
        "replacement_refits",
        "teams",
        "players",
        "fixtures",
    }
    assert set(day["win_curve"]) == {"intercept", "slope"}
    assert set(day["fixtures"]) == {"home", "away", "on_trade_day"}
    for team in day["teams"]:
        assert set(team) == {"abbreviation", "name", "is_east", "wins", "adjustment"}
    for player in day["players"]:
        assert set(player) == {
            "id",
            "name",
            "position",
            "team",
            "rating",
            "recent_minutes",
            "availability",
            "value",
            "value_refits",
        }
        assert len(player["value_refits"]) == len(day["replacement_refits"]) == 100


def test_both_files_describe_the_same_league(page, day):
    assert page["as_of_date"] == day["as_of_date"]
    assert len(page["teams"]) == 30
    assert [(team["abbreviation"], team["name"], team["wins"]) for team in page["teams"]] == [
        (team["abbreviation"], team["name"], team["wins"]) for team in day["teams"]
    ]
    assert [team["conference"] == "East" for team in page["teams"]] == [
        team["is_east"] for team in day["teams"]
    ]
    assert sum(team["is_east"] for team in day["teams"]) == 15

    abbreviations = [team["abbreviation"] for team in day["teams"]]
    simulated = {
        player["id"]: (player["name"], abbreviations[player["team"]], player["rating"])
        for player in day["players"]
    }
    shown = {
        player["id"]: (player["name"], player["team"], player["rating"])
        for player in page["players"]
    }
    assert simulated == shown
    assert len(shown) == len(page["players"]) == len(day["players"])


def test_every_team_plays_82_games(page, day):
    fixtures = day["fixtures"]
    assert len(fixtures["home"]) == len(fixtures["away"]) == len(fixtures["on_trade_day"])
    assert all(home != away for home, away in zip(fixtures["home"], fixtures["away"], strict=True))
    left = fixtures["home"] + fixtures["away"]
    for index, team in enumerate(page["teams"]):
        assert team["wins"] + team["losses"] + left.count(index) == 82


def test_expected_minutes_and_prices_are_the_right_columns(page, day):
    in_day = {player["id"]: player for player in day["players"]}
    for player in page["players"]:
        saved = in_day[player["id"]]
        expected = saved["recent_minutes"] * saved["availability"]
        assert player["expected_minutes"] == pytest.approx(expected, abs=0.0051)
    # The first price ranks recent minutes. The second ranks last season, so it must disagree.
    by_minutes = sorted(
        page["players"], key=lambda one: (-in_day[one["id"]]["recent_minutes"], -one["price"])
    )
    prices = [player["price"] for player in by_minutes]
    assert prices == sorted(prices, reverse=True)
    assert [player["second_price"] for player in by_minutes] != prices


def test_players_page_values_make_sense(page):
    players = page["players"]
    order = [(-player["rating"], player["id"]) for player in players]
    assert order == sorted(order)
    ranked = [player["percentiles"] for player in players if player["percentiles"]]
    # A regular who was released that week still counts in the group, but is not listed.
    assert 0.95 * page["percentile_group"]["players"] <= len(ranked)
    assert len(ranked) <= page["percentile_group"]["players"]
    for percentiles in ranked:
        assert set(percentiles) == {
            "points",
            "true_shooting",
            "threes",
            "assists",
            "offensive_rebounds",
            "defensive_rebounds",
            "steals",
            "blocks",
        }
        assert all(type(value) is int and 0 <= value <= 100 for value in percentiles.values())
    average = page["average_percentiles"]
    assert set(average) == set(ranked[0])
    assert all(type(value) is int and 0 < value < 100 for value in average.values())
    for player in players:
        assert player["rating_low"] <= player["rating"] <= player["rating_high"]
        assert 0 < player["availability"] <= 1
        assert 0 <= player["expected_minutes"] <= 48
        assert player["price"] in {40, 30, 20, 10, 4, 1}
        assert player["second_price"] in {40, 30, 20, 10, 4, 1}
