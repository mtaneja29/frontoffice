"""Turn an expected scoring margin into a win probability, and score predictions."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class WinCurve:
    """A fitted logistic curve. Home advantage is already part of the margin."""

    intercept: float
    slope: float


def win_prob(curve: WinCurve, expected_margin: np.ndarray) -> np.ndarray:
    """Return the home team's win probability for an expected home margin in points."""
    return 1 / (1 + np.exp(-(curve.intercept + curve.slope * np.asarray(expected_margin))))


def log_losses(probability: np.ndarray, home_won: np.ndarray) -> np.ndarray:
    """Return each game's log loss. Lower is better, and saying 50% always scores 0.693."""
    return -np.log(np.where(home_won, probability, 1 - probability))


def brier_score(probability: np.ndarray, home_won: np.ndarray) -> float:
    """Return the average squared error of the probabilities. Always saying 50% scores 0.25."""
    return float(((probability - home_won) ** 2).mean())
