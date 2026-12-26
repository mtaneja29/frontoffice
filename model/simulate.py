"""Play out the rest of a regular season many times at once."""

import numpy as np

# How far a team's strength typically moves after the day of the simulation, in points per game.
# Injuries, form and later trades all move it. Chosen by simulating the training seasons, where
# it scored best and made the wins range hold about as often as it should. Values from 2.5 to 3.5
# did almost as well. The comparison is in pipelines/range_check.py.
STRENGTH_DRIFT = 3.0


def season_draws(seed: int, seasons: int, games: int) -> np.ndarray:
    """Draw one random number per game per simulated season.

    Every version of a trade must reuse the same draws, so that a difference between two
    versions comes from the trade and not from luck.
    """
    return np.random.default_rng(seed).random((seasons, games), dtype=np.float32)


def strength_drift(
    seed: int, seasons: int, teams: int, typical: float = STRENGTH_DRIFT
) -> np.ndarray:
    """Draw how much better or worse each team turns out to be in each simulated season."""
    # The extra 2 keeps these apart from the game and playoff draws made with the same seed.
    rng = np.random.default_rng([seed, 2])
    return typical * rng.standard_normal((seasons, teams), dtype=np.float32)


def simulate_wins(
    home_win_prob: np.ndarray,
    home_team: np.ndarray,
    away_team: np.ndarray,
    wins_so_far: np.ndarray,
    draws: np.ndarray,
) -> np.ndarray:
    """Return final wins with one row per simulated season and one column per team.

    home_team and away_team hold each game's column in wins_so_far. The probabilities have one
    column per game, and either one row in all or one row per simulated season.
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
