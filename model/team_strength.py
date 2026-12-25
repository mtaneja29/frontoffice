"""Add player ratings up into one strength number per team."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from model.as_of import Snapshot
from model.minutes import (
    TEAM_MINUTES,
    group_budgets,
    playing_time,
    position_group,
    project_minutes,
)
from model.player_value import simple_ratings


@dataclass(frozen=True)
class PlayerPool:
    """Everything known about players on one date, indexed by player_id."""

    players: pd.DataFrame
    replacement: float


def player_pool(snapshot: Snapshot) -> PlayerPool:
    """Collect ratings, playing time and position group for every player seen this season."""
    ratings, replacement = simple_ratings(snapshot)
    positions = snapshot.positions.set_index("player_id")["position"]
    players = (
        playing_time(snapshot).join(ratings).join(positions.map(position_group).rename("group"))
    )
    # A few players have no listing yet. Forward is the middle position, so it is the default.
    return PlayerPool(players.fillna({"group": "F"}), replacement)


def team_budgets(pool: PlayerPool, player_ids: list[int]) -> dict[str, float]:
    """Return how a team shares its minutes between positions. Fix this before any trade."""
    members = pool.players.reindex(player_ids).dropna()
    expected = members["recent_minutes"] * members["availability"]
    return group_budgets(members["group"].to_numpy(), expected.to_numpy())


def lineup(pool: PlayerPool, player_ids: list[int], budgets: dict[str, float]) -> pd.DataFrame:
    """Return the rating and projected minutes of each player who has appeared this season."""
    members = pool.players.reindex(player_ids).dropna()
    minutes = project_minutes(
        members["group"].to_numpy(),
        members["recent_minutes"].to_numpy(),
        members["availability"].to_numpy(),
        budgets,
    )
    return members.assign(minutes=minutes)


def team_strength(players: pd.DataFrame, replacement: float) -> float:
    """Return the minutes-weighted sum of ratings, with open minutes at replacement level."""
    open_minutes = TEAM_MINUTES - players["minutes"].sum()
    rated = np.dot(players["minutes"], players["rating"])
    return float((rated + open_minutes * replacement) / 48)
