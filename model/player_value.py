"""Rate players from box scores: a published formula as baseline, and learned weights."""

import pandas as pd

from model.as_of import Snapshot, season_of

# What one of each event is worth in John Hollinger's Game Score. His formula counts points
# and attempts separately. Here each shot is either made or missed, which is the same sum:
# a made two is 2 points + 0.4 for the basket - 0.7 for the attempt = 1.7.
GAME_SCORE_WEIGHTS = {
    "two_made": 1.7,
    "three_made": 2.7,
    "free_throw_made": 1.0,
    "field_goal_missed": -0.7,
    "free_throw_missed": -0.4,
    "oreb": 0.7,
    "dreb": 0.3,
    "ast": 0.7,
    "stl": 1.0,
    "blk": 0.7,
    "tov": -1.0,
    "pf": -0.4,
}
STATS = list(GAME_SCORE_WEIGHTS)
LAST_SEASON_WEIGHT = 0.5
PRIOR_MINUTES = 2000
REPLACEMENT_MINUTES_PER_GAME = 12


def count_events(player_games: pd.DataFrame) -> pd.DataFrame:
    """Split shooting into makes and misses, so no column repeats another."""
    return player_games.assign(
        two_made=player_games["fgm"] - player_games["fg3m"],
        three_made=player_games["fg3m"],
        free_throw_made=player_games["ftm"],
        field_goal_missed=player_games["fga"] - player_games["fgm"],
        free_throw_missed=player_games["fta"] - player_games["ftm"],
    )[STATS]


def player_rates(
    snapshot: Snapshot, prior_minutes: float = PRIOR_MINUTES
) -> tuple[pd.DataFrame, pd.Series]:
    """Return each player's events per 48 minutes, and those of a replacement-level player.

    Last season counts half. Every player also starts with some minutes at replacement
    level, so a few good games cannot produce a star.
    """
    season = season_of(snapshot.as_of_date)
    recent = snapshot.player_games[snapshot.player_games["season"] >= season - 1]
    weight = recent["season"].map({season: 1.0, season - 1: LAST_SEASON_WEIGHT})
    weighted = count_events(recent).assign(minutes=recent["minutes"], games=1.0)
    totals = weighted.mul(weight, axis=0).groupby(recent["player_id"]).sum()

    bench = totals[totals["minutes"] / totals["games"] < REPLACEMENT_MINUTES_PER_GAME]
    replacement = 48 * bench[STATS].sum() / bench["minutes"].sum()

    events = totals[STATS] + replacement * prior_minutes / 48
    return 48 * events.div(totals["minutes"] + prior_minutes, axis=0), replacement


def rate_players(rates: pd.DataFrame, weights: dict[str, float], minutes: pd.Series) -> pd.Series:
    """Return each player's points per 48 minutes above an average minute in the league.

    minutes says how much each player plays, and sets where the average lies.
    """
    raw = (rates[STATS] * pd.Series(weights)).sum(axis=1)
    average = (raw.loc[minutes.index] * minutes).sum() / minutes.sum()
    return (raw - average).rename("rating")
