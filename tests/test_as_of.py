"""Leakage tests: nothing dated on or after the as-of date may reach a feature."""

from dataclasses import fields, replace

import pandas as pd
import pytest

from model.as_of import Snapshot, as_of, season_of
from model.player_value import STATS
from model.rosters import roster_on
from pipelines.features import game_features

CUTOFF = pd.Timestamp("2023-01-10")


def snapshot_tables(snapshot: Snapshot) -> dict[str, pd.DataFrame]:
    return {f.name: getattr(snapshot, f.name) for f in fields(snapshot) if f.name != "as_of_date"}


def with_scrambled_future(league, cutoff):
    """Rewrite every result, box score, inactive list and transaction from the cutoff onwards."""
    games, played = league.games.copy(), league.player_games.copy()
    inactive, moves = league.inactive_players.copy(), league.transactions.copy()
    games.loc[games["game_date"] >= cutoff, ["home_points", "away_points"]] = 999
    played.loc[played["game_date"] >= cutoff, ["pts", "ftm", "fta", "team_id"]] = 999
    played["minutes"] = played["minutes"].where(played["game_date"] < cutoff, 1.0)
    inactive.loc[inactive["game_date"] >= cutoff, "team_id"] = 999
    moves.loc[moves["transaction_date"] >= cutoff, ["from_team_id", "to_team_id"]] = 999
    return replace(
        league, games=games, player_games=played, inactive_players=inactive, transactions=moves
    )


def test_changing_the_future_changes_nothing(league):
    before = as_of(league, CUTOFF)
    after = as_of(with_scrambled_future(league, CUTOFF), CUTOFF)
    for name, table in snapshot_tables(before).items():
        pd.testing.assert_frame_equal(table, snapshot_tables(after)[name])
    pd.testing.assert_frame_equal(roster_on(before), roster_on(after))


def test_the_scramble_would_expose_a_leak(league):
    """Guard the test above: one day later, the same scramble must be visible."""
    next_day = CUTOFF + pd.Timedelta(days=1)
    before = as_of(league, next_day).player_games
    after = as_of(with_scrambled_future(league, CUTOFF), next_day).player_games
    assert not before.equals(after)


def test_features_for_a_game_ignore_that_game_and_everything_later(league):
    """Cover the whole chain: rosters, minutes, rates and the table every model learns from."""
    game_date = pd.Timestamp("2023-01-20")
    before = game_features(league, 2023)
    after = game_features(with_scrambled_future(league, game_date), 2023)
    assert before["game_id"].tolist() == ["g3"]
    pd.testing.assert_frame_equal(before[STATS], after[STATS])
    assert before["free_throw_made"].abs().iloc[0] > 0


def test_games_on_the_date_itself_are_not_known(league):
    snapshot = as_of(league, CUTOFF)
    assert snapshot.results["game_id"].tolist() == ["g1"]
    assert set(snapshot.player_games["game_id"]) == {"g1"}


def test_fixtures_hide_scores_and_playoff_pairings(league):
    fixtures = as_of(league, CUTOFF).fixtures
    assert fixtures["game_id"].tolist() == ["g2", "g3"]
    assert not {"home_points", "away_points"} & set(fixtures.columns)


def test_later_knowledge_about_deals_and_positions_is_hidden(league):
    snapshot = as_of(league, "2023-01-20")
    assert "is_superseded" not in snapshot.transactions
    positions = snapshot.positions.set_index("player_id")["position"].to_dict()
    assert positions == {101: "G", 102: "C"}  # Ann is only listed as F a season later


@pytest.mark.parametrize(
    ("date", "season"),
    [
        ("2023-02-09", 2023),
        ("2023-06-30", 2023),
        ("2023-07-01", 2024),
        # The 2020 Finals ended on 11 October 2020 and the 2021 Finals on 20 July 2021.
        ("2020-10-11", 2020),
        ("2020-10-12", 2021),
        ("2021-07-20", 2021),
        ("2021-07-21", 2022),
    ],
)
def test_season_of_follows_the_real_calendar(date, season):
    assert season_of(pd.Timestamp(date)) == season


@pytest.mark.parametrize("time", ["2023-01-10", "2023-01-10 23:59"])
def test_time_of_day_does_not_let_same_day_games_in(league, time):
    assert as_of(league, time).results["game_id"].tolist() == ["g1"]


def test_games_still_to_come_are_not_learned_from(league):
    to_come = league.games[league.games["game_id"] == "g3"].assign(
        game_id="later", game_date=pd.Timestamp("2023-01-25"), home_points=None, away_points=None
    )
    before = game_features(league, 2023)
    games = pd.concat([league.games, to_come], ignore_index=True)
    after = game_features(replace(league, games=games), 2023)
    assert after["game_id"].tolist() == before["game_id"].tolist() == ["g3"]
