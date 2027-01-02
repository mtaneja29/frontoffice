"""Tests for the cleaning rules that need judgement, on made-up rows."""

import pandas as pd
import pytest

from pipelines.clean import check_scores, clean_games, clean_positions, clean_transactions

NETS, ROCKETS, PACERS = 11, 22, 33


def movement(kind, date, team, player, sender=0, group="", text="signed guard A B to a Contract."):
    return {
        "Transaction_Type": kind,
        "TRANSACTION_DATE": f"{date}T00:00:00",
        "TRANSACTION_DESCRIPTION": text,
        "TEAM_ID": float(team),
        "PLAYER_ID": float(player),
        "Additional_Sort": float(sender),
        "GroupSort": group,
    }


def test_each_kind_gets_the_right_sender_and_receiver():
    rows = [
        movement("Waive", "2021-01-01", NETS, 1),
        movement("Signing", "2021-01-02", NETS, 2),
        movement("Trade", "2021-01-03", NETS, 3, sender=ROCKETS, group="Trade 7"),
        movement("Trade", "2021-01-03", ROCKETS, 0, sender=NETS, group="Trade 7"),
    ]
    cleaned = clean_transactions(pd.DataFrame(rows)).set_index("player_id", drop=False)
    assert cleaned.loc[1, "from_team_id"] == NETS and pd.isna(cleaned.loc[1, "to_team_id"])
    assert cleaned.loc[2, "to_team_id"] == NETS and pd.isna(cleaned.loc[2, "from_team_id"])
    assert cleaned.loc[3, "from_team_id"] == ROCKETS and cleaned.loc[3, "to_team_id"] == NETS
    assert cleaned.loc[3, "deal_id"] == "7"
    assert cleaned.loc[[1, 2], "deal_id"].isna().all()
    assert cleaned["player_id"].isna().sum() == 1  # the draft row


def test_reworked_deal_marks_only_the_first_listing():
    rows = [
        movement("Trade", "2021-01-14", NETS, 5, sender=ROCKETS, group="Trade 52"),
        movement("Trade", "2021-01-16", NETS, 5, sender=ROCKETS, group="Trade 53"),
        # The same player moved on by his new team is a separate, real trade.
        movement("Trade", "2021-01-18", PACERS, 5, sender=NETS, group="Trade 54"),
    ]
    cleaned = clean_transactions(pd.DataFrame(rows)).set_index("deal_id")
    assert cleaned["is_superseded"].to_dict() == {"52": True, "53": False, "54": False}


def test_voided_deal_is_marked_though_nothing_replaced_it():
    rows = [movement("Trade", "2025-02-06", NETS, 5, sender=ROCKETS, group="Trade 2024038")]
    assert clean_transactions(pd.DataFrame(rows))["is_superseded"].all()


def test_position_falls_back_to_the_transaction_text():
    rosters = pd.DataFrame({"season": [2020, 2021], "player_id": [1, 1], "position": ["G", "G-F"]})
    # Both signings fall in the 2020-21 season.
    movements = pd.DataFrame(
        [
            movement("Signing", "2021-01-01", NETS, 1, text="Nets signed center A B."),
            movement("Signing", "2021-01-01", NETS, 2, text="Nets signed center C D."),
        ]
    )
    positions = clean_positions(rosters, movements).set_index(["player_id", "season"])["position"]
    assert positions.to_dict() == {(1, 2020): "G", (1, 2021): "G-F", (2, 2021): "C"}


def test_a_game_still_to_come_is_kept_without_a_score():
    schedule = pd.DataFrame(
        {
            "game_id": ["2", "1", "0"],
            "season": 2027,
            "season_type": ["regular-season", "regular-season", "preseason"],
            "game_date": ["2027-01-02", "2026-12-31", "2026-10-03"],
            "home_team_id": NETS,
            "away_team_id": ROCKETS,
            "home_pts": [None, 101.0, 90.0],
            "away_pts": [None, 99.0, 80.0],
        }
    )
    games = clean_games(schedule).set_index("game_id")
    assert list(games.index) == ["1", "2"]
    assert games.loc["1", ["home_points", "away_points"]].tolist() == [101, 99]
    assert games.loc["2", ["home_points", "away_points"]].isna().all()


def test_score_check_catches_a_missing_player():
    player_games = pd.DataFrame({"game_id": ["1", "1"], "team_id": [NETS, NETS], "pts": [60, 40]})
    team_logs = pd.DataFrame({"game_id": ["1"], "team_id": [NETS], "pts": [100]})
    check_scores(player_games, team_logs)
    with pytest.raises(ValueError, match="do not add up"):
        check_scores(player_games.iloc[:1], team_logs)
