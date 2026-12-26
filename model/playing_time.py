"""Work out how much each player has been playing, from the games before a date."""

import numpy as np
import pandas as pd

from model.as_of import Snapshot, season_of

RECENT_GAMES = 10


def playing_time(snapshot: Snapshot) -> pd.DataFrame:
    """Return each player's recent minutes per game and the share of games he plays.

    The share counts every game his teams played since he joined them, so an injury and a
    coach leaving him out both lower it. It stands in for injury news, which we do not have.
    """
    season = season_of(snapshot.as_of_date)
    played = snapshot.player_games[snapshot.player_games["season"] == season]
    latest = played.sort_values("game_date").groupby("player_id").tail(RECENT_GAMES)
    games_played = played.groupby("player_id").size()
    games_possible = _team_games_since_joining(snapshot, season).reindex(games_played.index)
    return pd.DataFrame(
        {
            "recent_minutes": latest.groupby("player_id")["minutes"].mean(),
            "availability": (games_played / games_possible).clip(upper=1),
        }
    )


def _team_games_since_joining(snapshot: Snapshot, season: int) -> pd.Series:
    """Count the games each player's teams played while he was with them."""
    columns = ["player_id", "team_id", "game_date"]
    seen = pd.concat([snapshot.player_games, snapshot.inactive_players])
    seen = seen.loc[seen["season"] == season, columns]
    stints = seen.groupby(["player_id", "team_id"])["game_date"].min().reset_index()
    stints = stints.sort_values(["player_id", "game_date"], ignore_index=True)
    left = stints.groupby("player_id")["game_date"].shift(-1).fillna(snapshot.as_of_date)

    team_dates = seen.drop_duplicates(["team_id", "game_date"]).sort_values("game_date")
    dates_by_team = {
        team: dates.to_numpy() for team, dates in team_dates.groupby("team_id")["game_date"]
    }
    stints["games"] = [
        np.searchsorted(dates_by_team[team], end) - np.searchsorted(dates_by_team[team], start)
        for team, start, end in zip(
            stints["team_id"], stints["game_date"].to_numpy(), left.to_numpy(), strict=True
        )
    ]
    return stints.groupby("player_id")["games"].sum()
