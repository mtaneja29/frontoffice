"""Turn the gap between two teams into the home team's chance of winning."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class WinModel:
    """The fitted curve. The intercept is home advantage between two equal teams."""

    intercept: float
    slope: float


def win_prob(model: WinModel, home_strength: np.ndarray, away_strength: np.ndarray) -> np.ndarray:
    """Return the home team's win probability from the logistic curve."""
    gap = np.asarray(home_strength) - np.asarray(away_strength)
    return 1 / (1 + np.exp(-(model.intercept + model.slope * gap)))


def log_loss(probability: np.ndarray, home_won: np.ndarray) -> float:
    """Return the average log loss. Lower is better, and always saying 50% scores 0.693."""
    chance_of_what_happened = np.where(home_won, probability, 1 - probability)
    return float(-np.log(chance_of_what_happened).mean())


def brier_score(probability: np.ndarray, home_won: np.ndarray) -> float:
    """Return the average squared error of the probabilities. Always saying 50% scores 0.25."""
    return float(((probability - home_won) ** 2).mean())
