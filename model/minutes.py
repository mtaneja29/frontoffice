"""Project how a team's 240 minutes are shared, before and after a trade."""

import numpy as np
import pandas as pd

from model.as_of import Snapshot, season_of

TEAM_MINUTES = 240
RECENT_GAMES = 10
MAX_MINUTES = 38
MAX_INCREASE = 4


def playing_time(snapshot: Snapshot) -> pd.DataFrame:
    """Return each player's recent minutes per game and the share of games he was available for.

    Availability is games played over games played or listed inactive. It stands in for
    injury news, which we do not have, and is treated the same way in every version. A
    healthy player the coach leaves out is not listed anywhere, so he counts as available.
    """
    season = season_of(snapshot.as_of_date)
    played = snapshot.player_games[snapshot.player_games["season"] == season]
    inactive = snapshot.inactive_players[snapshot.inactive_players["season"] == season]
    games_played = played.groupby("player_id").size()
    games_inactive = inactive.groupby("player_id").size().reindex(games_played.index, fill_value=0)
    latest = played.sort_values("game_date").groupby("player_id").tail(RECENT_GAMES)
    return pd.DataFrame(
        {
            "recent_minutes": latest.groupby("player_id")["minutes"].mean(),
            "availability": games_played / (games_played + games_inactive),
        }
    )


def position_group(position: str) -> str:
    """Reduce a listing such as F-C to its first position: G, F or C.

    A G-F therefore competes with the guards for minutes, even if he often plays forward.
    """
    return position[0]


def group_budgets(groups: np.ndarray, expected_minutes: np.ndarray) -> dict[str, float]:
    """Split 240 minutes between positions in proportion to how the team already plays."""
    share = TEAM_MINUTES / expected_minutes.sum()
    return {
        group: float(expected_minutes[groups == group].sum() * share) for group in np.unique(groups)
    }


def project_minutes(
    groups: np.ndarray,
    recent_minutes: np.ndarray,
    availability: np.ndarray,
    budgets: dict[str, float],
) -> np.ndarray:
    """Hand out each position's minutes, starting with the players coaches already use most.

    Everyone first gets his usual minutes. Minutes still open are then offered in the same
    order, up to four more a game and never above 38. What is left goes to replacement
    players, so the result can add up to less than 240.
    """
    usual = recent_minutes * availability
    most = np.minimum(recent_minutes + MAX_INCREASE, MAX_MINUTES) * availability
    most = np.maximum(most, usual)
    minutes = np.zeros(len(groups))
    for group, budget in budgets.items():
        members = np.flatnonzero(groups == group)
        members = members[np.argsort(-usual[members], kind="stable")]
        left = budget
        for limit in (usual, most):
            for player in members:
                extra = min(limit[player] - minutes[player], left)
                if extra > 0:
                    minutes[player] += extra
                    left -= extra
    return minutes
