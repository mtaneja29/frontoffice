"""The single gate for point-in-time data. Every feature starts from a Snapshot."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class League:
    """Every clean table, covering all dates."""

    games: pd.DataFrame
    player_games: pd.DataFrame
    inactive_players: pd.DataFrame
    transactions: pd.DataFrame
    players: pd.DataFrame


@dataclass(frozen=True)
class Snapshot:
    """What was known on the morning of one date."""

    as_of_date: pd.Timestamp
    results: pd.DataFrame
    fixtures: pd.DataFrame
    player_games: pd.DataFrame
    inactive_players: pd.DataFrame
    transactions: pd.DataFrame


def as_of(league: League, as_of_date: str | pd.Timestamp) -> Snapshot:
    """Return only what was known before as_of_date. Events on the date itself are excluded."""
    cutoff = pd.Timestamp(as_of_date).normalize()
    games = league.games
    return Snapshot(
        as_of_date=cutoff,
        results=games[games["game_date"] < cutoff],
        fixtures=_fixtures_from(games, cutoff),
        player_games=_before(league.player_games, "game_date", cutoff),
        inactive_players=_before(league.inactive_players, "game_date", cutoff),
        transactions=_before(league.transactions, "transaction_date", cutoff),
    )


def season_of(date: pd.Timestamp) -> int:
    """Return the season a date falls in, named by the year the season ends."""
    # The 2019-20 season ended in October 2020, so July to October 2020 is
    # labelled 2021 here. Those bubble games are dropped from modelling anyway.
    return date.year + 1 if date.month >= 7 else date.year


def _before(table: pd.DataFrame, date_column: str, cutoff: pd.Timestamp) -> pd.DataFrame:
    return table[table[date_column] < cutoff]


def _fixtures_from(games: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    """List this season's remaining regular-season games, without their scores.

    Later rounds are left out because a playoff pairing gives away who qualified.
    """
    # Postponed games appear on the date they were finally played, which
    # nobody knew in advance. The opponents were known, and only those affect win totals.
    remaining = games[
        (games["game_date"] >= cutoff)
        & (games["season"] == season_of(cutoff))
        & (games["season_type"] == "regular-season")
    ]
    return remaining[["game_id", "season", "game_date", "home_team_id", "away_team_id"]]
