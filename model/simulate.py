"""Play out the rest of a regular season many times at once."""

import numpy as np


def season_draws(seed: int, seasons: int, games: int) -> np.ndarray:
    """Draw one random number per game per simulated season.

    Every version of a trade must reuse the same draws, so that a difference between two
    versions comes from the trade and not from luck.
    """
    return np.random.default_rng(seed).random((seasons, games), dtype=np.float32)


def simulate_wins(
    home_win_prob: np.ndarray,
    home_team: np.ndarray,
    away_team: np.ndarray,
    wins_so_far: np.ndarray,
    draws: np.ndarray,
) -> np.ndarray:
    """Return final wins with one row per simulated season and one column per team.

    home_team and away_team hold each game's column in wins_so_far.
    """
    games = np.arange(len(home_team))
    is_home = np.zeros((len(games), len(wins_so_far)), dtype=np.float32)
    is_away = np.zeros_like(is_home)
    is_home[games, home_team] = 1
    is_away[games, away_team] = 1
    # One matrix product adds up every season at once. A loop would take 10,000 passes.
    home_won = (draws < home_win_prob).astype(np.float32)
    simulated = home_won @ is_home + (1 - home_won) @ is_away
    return wins_so_far + simulated.round().astype(int)


def standard_error(values: np.ndarray) -> float:
    """Return how far a simulated average may be off because only so many seasons were run."""
    return float(values.std(ddof=1) / np.sqrt(len(values)))
