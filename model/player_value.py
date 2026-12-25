"""Rate players from box scores. This is the simple baseline every later model must beat."""

import pandas as pd

from model.as_of import Snapshot, season_of

# John Hollinger's published Game Score weights.
GAME_SCORE_WEIGHTS = {
    "pts": 1.0,
    "fgm": 0.4,
    "fga": -0.7,
    "ftm": 0.4,
    "fta": -0.4,
    "oreb": 0.7,
    "dreb": 0.3,
    "stl": 1.0,
    "ast": 0.7,
    "blk": 0.7,
    "pf": -0.4,
    "tov": -1.0,
}
LAST_SEASON_WEIGHT = 0.5
PRIOR_MINUTES = 500
REPLACEMENT_MINUTES_PER_GAME = 12


def game_score(player_games: pd.DataFrame) -> pd.Series:
    """Return each box score's Game Score, a single-number summary of a performance."""
    return sum(player_games[stat] * weight for stat, weight in GAME_SCORE_WEIGHTS.items())


def simple_ratings(snapshot: Snapshot) -> tuple[pd.Series, float]:
    """Return Game Score per 48 minutes for each player, and the replacement-level rating.

    Last season counts half. Every player also starts with 500 minutes at replacement level,
    so a few good games cannot produce a star rating.
    """
    season = season_of(snapshot.as_of_date)
    recent = snapshot.player_games[snapshot.player_games["season"] >= season - 1]
    weight = recent["season"].map({season: 1.0, season - 1: LAST_SEASON_WEIGHT})
    weighted = pd.DataFrame(
        {
            "player_id": recent["player_id"],
            "score": game_score(recent) * weight,
            "minutes": recent["minutes"] * weight,
            "games": weight,
        }
    )
    totals = weighted.groupby("player_id")[["score", "minutes", "games"]].sum()

    bench = totals[totals["minutes"] / totals["games"] < REPLACEMENT_MINUTES_PER_GAME]
    replacement = 48 * bench["score"].sum() / bench["minutes"].sum()

    prior_score = replacement * PRIOR_MINUTES / 48
    ratings = 48 * (totals["score"] + prior_score) / (totals["minutes"] + PRIOR_MINUTES)
    return ratings.rename("rating"), replacement
