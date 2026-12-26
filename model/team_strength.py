"""Turn a roster into an expected scoring margin."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from model.as_of import Snapshot
from model.minutes import TEAM_MINUTES, project_minutes
from model.player_value import player_rates
from model.playing_time import playing_time

# Tuned on the training seasons, like PRIOR_MINUTES in player_value.py.
ADJUSTMENT_PRIOR_GAMES = 30


@dataclass(frozen=True)
class PlayerPool:
    """Playing time and rates per 48 minutes on one date, indexed by player_id."""

    playing_time: pd.DataFrame
    rates: pd.DataFrame
    replacement: pd.Series


@dataclass(frozen=True)
class MarginModel:
    """Points for home court, and the points each box-score event is worth."""

    home_advantage: float
    weights: dict[str, float]


def player_pool(snapshot: Snapshot) -> PlayerPool:
    """Collect playing time and rates for every player who has appeared this season."""
    rates, replacement = player_rates(snapshot)
    return PlayerPool(playing_time(snapshot), rates, replacement)


def lineup_minutes(pool: PlayerPool, player_ids: list[int]) -> pd.Series:
    """Return projected minutes for the players on a roster who have appeared this season."""
    members = pool.playing_time.reindex(player_ids).dropna()
    minutes = project_minutes(
        members["recent_minutes"].to_numpy(), members["availability"].to_numpy()
    )
    return pd.Series(minutes, index=members.index, name="minutes")


def team_rates(pool: PlayerPool, minutes: pd.Series) -> pd.Series:
    """Add up a lineup's events per game, with open minutes at replacement level."""
    open_minutes = TEAM_MINUTES - minutes.sum()
    produced = pool.rates.loc[minutes.index].mul(minutes, axis=0).sum()
    return (produced + open_minutes * pool.replacement) / 48


def running_adjustments(
    games: pd.DataFrame, expected_margin: np.ndarray
) -> tuple[np.ndarray, dict[int, float]]:
    """Track how far each team beats its box-score expectation during one season.

    Box scores miss defence and coaching. A team's average miss so far, pulled towards zero
    while it has few games, is added to its strength. It belongs to the team, so it does not
    move with a traded player.

    games must be one season in date order. Returns the home-minus-away adjustment before
    each game, and every team's adjustment after the last one.
    """
    total_miss: dict[int, float] = {}
    games_seen: dict[int, int] = {}

    def adjustment(team_id: int) -> float:
        return total_miss.get(team_id, 0) / (games_seen.get(team_id, 0) + ADJUSTMENT_PRIOR_GAMES)

    gaps = np.zeros(len(games))
    for row, game in enumerate(games.itertuples()):
        gaps[row] = adjustment(game.home_team_id) - adjustment(game.away_team_id)
        miss = game.margin - expected_margin[row]
        for team_id, team_miss in ((game.home_team_id, miss), (game.away_team_id, -miss)):
            total_miss[team_id] = total_miss.get(team_id, 0) + team_miss
            games_seen[team_id] = games_seen.get(team_id, 0) + 1
    return gaps, {team_id: adjustment(team_id) for team_id in total_miss}
