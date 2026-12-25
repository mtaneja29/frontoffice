"""Elo ratings: the standard baseline, which knows results but not rosters."""

import numpy as np
import pandas as pd

# Tuned on the training seasons.
UPDATE_SIZE = 20
HOME_ADVANTAGE = 70
KEPT_BETWEEN_SEASONS = 0.6
START = 1500


def elo_gaps(games: pd.DataFrame) -> np.ndarray:
    """Return home rating minus away rating, plus home advantage, before each game.

    games must be in date order. Big wins move ratings more, by the rule FiveThirtyEight
    published, which also stops strong teams from inflating their rating with routine wins.
    """
    ratings: dict[int, float] = {}
    last_season: dict[int, int] = {}
    gaps = np.zeros(len(games))
    for row, game in enumerate(games.itertuples()):
        for team_id in (game.home_team_id, game.away_team_id):
            if last_season.get(team_id) != game.season:
                previous = ratings.get(team_id, START)
                ratings[team_id] = START + KEPT_BETWEEN_SEASONS * (previous - START)
                last_season[team_id] = game.season
        gaps[row] = ratings[game.home_team_id] - ratings[game.away_team_id] + HOME_ADVANTAGE

        home_won = game.home_points > game.away_points
        expected = 1 / (1 + 10 ** (-gaps[row] / 400))
        winner_gap = gaps[row] if home_won else -gaps[row]
        size = (abs(game.home_points - game.away_points) + 3) ** 0.8 / (7.5 + 0.006 * winner_gap)
        change = UPDATE_SIZE * size * (home_won - expected)
        ratings[game.home_team_id] += change
        ratings[game.away_team_id] -= change
    return gaps
