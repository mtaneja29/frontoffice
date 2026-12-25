"""The single gate for point-in-time data. Every feature starts from a Snapshot."""

from dataclasses import dataclass

import pandas as pd

# Seasons normally roll over on 1 July. The pandemic moved two of them.
SEASON_STARTS = {2021: pd.Timestamp("2020-10-12"), 2022: pd.Timestamp("2021-07-21")}


@dataclass(frozen=True)
class League:
    """Every clean table, covering all dates."""

    games: pd.DataFrame
    player_games: pd.DataFrame
    inactive_players: pd.DataFrame
    transactions: pd.DataFrame
    positions: pd.DataFrame


@dataclass(frozen=True)
class Snapshot:
    """What was known on the morning of one date."""

    as_of_date: pd.Timestamp
    results: pd.DataFrame
    fixtures: pd.DataFrame
    player_games: pd.DataFrame
    inactive_players: pd.DataFrame
    transactions: pd.DataFrame
    positions: pd.DataFrame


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
        # Whether a deal was later reworked is hindsight, so that column stops here.
        transactions=_before(league.transactions, "transaction_date", cutoff).drop(
            columns="is_superseded"
        ),
        positions=_positions_in(league.positions, season_of(cutoff)),
    )


def season_start(season: int) -> pd.Timestamp:
    """Return the first day after the previous season's Finals, or 1 July in normal years."""
    return SEASON_STARTS.get(season, pd.Timestamp(year=season - 1, month=7, day=1))


def season_of(date: pd.Timestamp) -> int:
    """Return the season a date falls in, named by the year the season ends."""
    return date.year + 1 if date >= season_start(date.year + 1) else date.year


def _positions_in(positions: pd.DataFrame, season: int) -> pd.DataFrame:
    """Give each player his listed position for this season, or his most recent earlier one."""
    # A season has one listing, recorded at its end. A position is a label, not a
    # result, so using it mid-season is accepted.
    known = positions[positions["season"] <= season].sort_values("season")
    return known.drop_duplicates("player_id", keep="last")[["player_id", "position"]]


def _before(table: pd.DataFrame, date_column: str, cutoff: pd.Timestamp) -> pd.DataFrame:
    return table[table[date_column] < cutoff]


def _fixtures_from(games: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    """List this season's remaining regular-season games, without their scores.

    Later rounds are left out because a playoff pairing gives away who qualified.
    """
    # This is the schedule as it was played, so it holds a little hindsight.
    # Postponed games sit on their new dates, 2019-20 has only the games that took place, and
    # before December the NBA Cup knockout pairings show. Deadline audits outside 2019-20 are
    # affected only by the postponed dates, and dates do not change win totals.
    remaining = games[
        (games["game_date"] >= cutoff)
        & (games["season"] == season_of(cutoff))
        & (games["season_type"] == "regular-season")
    ]
    return remaining[["game_id", "season", "game_date", "home_team_id", "away_team_id"]]
