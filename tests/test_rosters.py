"""Roster tests against the made-up league in conftest.py."""

import pytest

from model.as_of import as_of
from model.rosters import apply_deal, roster_on
from tests.conftest import ANN, BEN, BULLS, CAM, DEE, HAWKS


def teams_on(league, date: str) -> dict[int, int]:
    roster = roster_on(as_of(league, date))
    return dict(zip(roster["player_id"], roster["team_id"], strict=True))


def test_inactive_players_are_on_the_roster(league):
    assert teams_on(league, "2023-01-03") == {ANN: HAWKS, CAM: HAWKS, BEN: BULLS}


def test_trade_does_not_show_on_its_own_date(league):
    assert teams_on(league, "2023-01-15")[ANN] == HAWKS
    assert teams_on(league, "2023-01-16")[ANN] == BULLS


def test_trade_on_a_game_day_beats_that_days_game(league):
    league.transactions.loc[league.transactions["deal_id"] == "d1", "transaction_date"] = (
        league.games.loc[1, "game_date"]
    )
    assert teams_on(league, "2023-01-11")[ANN] == BULLS


def test_waived_player_has_no_team(league):
    assert teams_on(league, "2023-01-18")[CAM] == HAWKS
    assert CAM not in teams_on(league, "2023-01-19")


def test_ten_day_contract_lapses_even_if_he_played(league):
    # Signed 5 January and played on the 10th, so he is covered up to the 15th.
    assert teams_on(league, "2023-01-15")[DEE] == BULLS
    assert DEE not in teams_on(league, "2023-01-16")


def test_ten_day_player_seen_later_is_kept(league):
    league.player_games.loc[len(league.player_games)] = {
        "game_id": "g3",
        "player_id": DEE,
        "team_id": BULLS,
        "pts": 2,
        "game_date": league.games.loc[2, "game_date"],
    }
    assert teams_on(league, "2023-01-21")[DEE] == BULLS


def test_last_season_does_not_count(league):
    assert teams_on(league, "2023-07-02") == {}


def test_apply_deal_swaps_only_the_traded_players(league):
    roster = roster_on(as_of(league, "2023-01-15"))
    deal = league.transactions[league.transactions["deal_id"] == "d1"]
    after = apply_deal(roster, deal)
    teams = dict(zip(after["player_id"], after["team_id"], strict=True))
    assert teams == {ANN: BULLS, BEN: HAWKS, CAM: HAWKS, DEE: BULLS}
    assert len(after) == len(roster)


def test_apply_deal_rejects_a_player_who_is_not_there(league):
    roster = roster_on(as_of(league, "2023-01-16"))
    deal = league.transactions[league.transactions["deal_id"] == "d1"]
    with pytest.raises(ValueError, match="is not on team"):
        apply_deal(roster, deal)
