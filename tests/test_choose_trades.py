"""Tests for choosing the audited trades, against the made-up league in conftest.py."""

from dataclasses import replace

import pandas as pd
import pytest

from model.as_of import as_of
from pipelines import choose_trades
from pipelines.choose_trades import (
    deals_before,
    describe,
    first_problem,
    is_two_team_swap,
    later_games_problem,
    main_players,
    rank_by_minutes,
)
from tests.conftest import ANN, BEN, BULLS, CAM, DEE, HAWKS

NAMES = pd.Series({ANN: "Ann", BEN: "Ben", CAM: "Cam", DEE: "Dee"})
PLACES = pd.Series({HAWKS: "Atlanta", BULLS: "Chicago"})


def deal_d1(league) -> pd.DataFrame:
    """Return the 15 January swap of Ann for Ben and a draft row."""
    return league.transactions[league.transactions["deal_id"] == "d1"]


def move_last_game(league, player: int, **changes) -> None:
    """Change the row of a player's game on 20 January, his only one after the trade."""
    games = league.player_games
    is_row = (games["player_id"] == player) & (games["game_id"] == "g3")
    for column, value in changes.items():
        games.loc[is_row, column] = value


@pytest.mark.parametrize(
    ("deadline", "is_in"),
    [("2023-01-14", False), ("2023-01-15", True), ("2023-02-13", True), ("2023-02-14", False)],
)
def test_window_is_30_days_including_the_deadline(league, deadline, is_in):
    # 15 January to 13 February is 30 days, counting both ends.
    assert (len(deals_before(league.transactions, deadline)) == 3) == is_in


def test_players_must_go_both_ways(league):
    deal = deal_d1(league)
    assert is_two_team_swap(deal)
    assert not is_two_team_swap(deal[deal["player_id"] != BEN])


def test_usual_minutes_of_both_players_are_added(league):
    # Ann played 50 and 41.67 minutes and Ben 33.33 and 36.67, each in both of his team's games.
    # The averages are 45.83 and 35, so 80.83 minutes moved. Games after the trade do not count.
    entry = describe(deal_d1(league), 2023, as_of(league, "2023-01-15"))
    assert entry["minutes_moved"] == pytest.approx(80.83, abs=0.01)


def test_player_without_a_game_moves_no_minutes(league):
    games = league.player_games
    league = replace(league, player_games=games[games["player_id"] != ANN])
    entry = describe(deal_d1(league), 2023, as_of(league, "2023-01-15"))
    assert entry["minutes_moved"] == pytest.approx(35)


def test_title_names_the_top_player_from_each_side(league):
    # Cam also leaves the Hawks but plays less than Ann, so he is not named.
    cam_leaves_too = deal_d1(league).iloc[[0]].assign(player_id=CAM)
    deal = pd.concat([cam_leaves_too, deal_d1(league)])
    assert main_players(deal, pd.Series({ANN: 20.0, BEN: 30.0, CAM: 10.0})) == [BEN, ANN]


def test_deals_are_ranked_by_minutes_moved():
    deals = [{"deal_id": name, "minutes_moved": m} for name, m in [("a", 20), ("b", 50), ("c", 35)]]
    assert [deal["deal_id"] for deal in rank_by_minutes(deals)] == ["b", "c", "a"]


def test_trade_is_confirmed_when_both_players_are_seen_later(league):
    assert first_problem(league, deal_d1(league), NAMES, PLACES) is None


def test_player_seen_with_his_old_team_fails(league):
    move_last_game(league, ANN, team_id=HAWKS)
    problem = later_games_problem(league, deal_d1(league), NAMES, PLACES)
    assert problem == "Ann was next listed with Atlanta."


def test_player_who_moved_again_is_excused_but_does_not_confirm(league):
    move_last_game(league, ANN, team_id=HAWKS)
    waiver = league.transactions["kind"] == "Waive"
    league.transactions.loc[waiver, ["player_id", "from_team_id"]] = [ANN, BULLS]
    problem = later_games_problem(league, deal_d1(league), NAMES, PLACES)
    assert problem == "No player going to Chicago was listed there in the next 14 days."


@pytest.mark.parametrize(
    ("game_date", "is_confirmed"),
    [("2023-01-15", False), ("2023-01-16", True), ("2023-01-29", True), ("2023-01-30", False)],
)
def test_only_the_14_days_after_the_trade_count(league, game_date, is_confirmed):
    move_last_game(league, ANN, game_date=pd.Timestamp(game_date))
    problem = later_games_problem(league, deal_d1(league), NAMES, PLACES)
    assert (problem is None) == is_confirmed


def test_second_draft_row_fails(league):
    deal = deal_d1(league)
    deal = pd.concat([deal, deal[deal["player_id"].isna()]])
    assert first_problem(league, deal, NAMES, PLACES) == "The trade file lists 2 draft rows."


@pytest.mark.parametrize(("first_round_picks", "is_left_out"), [(1, False), (2, True)])
def test_more_than_one_first_round_pick_fails(league, monkeypatch, first_round_picks, is_left_out):
    monkeypatch.setitem(choose_trades.REPORTED_PICKS, "d1", (first_round_picks, "Picks."))
    problem = first_problem(league, deal_d1(league), NAMES, PLACES)
    assert (problem == "Picks.") == is_left_out


def test_the_deals_that_moved_the_most_minutes_are_kept(league, monkeypatch):
    # Cam has not played and Dee plays little, so their swap moves fewer minutes than d1.
    small = deal_d1(league).iloc[:2].assign(player_id=[CAM, DEE], deal_id="d0")
    league = replace(league, transactions=pd.concat([small, league.transactions]))
    monkeypatch.setattr(choose_trades, "TRADES_PER_SEASON", 1)
    monkeypatch.setattr(choose_trades, "first_problem", lambda *facts: None)
    chosen, left_out, considered = choose_trades.choose_season(league, 2023, NAMES, PLACES)
    assert [deal["deal_id"] for deal in chosen] == ["d1"]
    assert [deal["deal_id"] for deal in left_out] == ["d0"]
    assert considered == 2
