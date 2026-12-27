"""Fit every model on the training seasons and compare them on the validation season."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from xgboost import XGBRegressor

from model.elo import elo_gaps
from model.player_value import GAME_SCORE_WEIGHTS, STATS
from model.team_strength import MarginModel, running_adjustments
from model.win_prob import WinCurve, brier_score, log_losses, win_prob
from pipelines.features import (
    CALIBRATION_SEASON,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
    read_features,
)
from pipelines.league import load_league

REPORT_FILE = Path("data/results/model_report.json")
RESAMPLED_WEIGHTS_FILE = Path("data/results/resampled_weights.json")
RATING_RESAMPLES = 100
# Rosters are incomplete until most players have appeared, so early games are not scored.
FIRST_SCORED_DAY = 30
EMPTY_ARENAS_SEASON = 2021
# Both were tuned inside the training seasons, always predicting a later season.
RIDGE_ALPHA = 100
XGBOOST_SETTINGS = {
    "max_depth": 1,
    "learning_rate": 0.05,
    "n_estimators": 50,
    "min_child_weight": 20,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "random_state": 1,
}
# The rule set beforehand was that the validation season decides, and ridge scored best there.
# The lead is small: Game Score did slightly better on the folds inside the training seasons.
CHOSEN = "ridge"
BOOTSTRAP_SAMPLES = 2_000
CALIBRATION_BINS = 8


def ratings_gap(games: pd.DataFrame, weights: dict[str, float]) -> np.ndarray:
    """Return the home lineup's total rating minus the away lineup's."""
    return games[STATS].to_numpy() @ np.array([weights[stat] for stat in STATS])


def fit_simple_margins(train: pd.DataFrame, games: pd.DataFrame) -> np.ndarray:
    """Return expected home margins from Game Score, the published formula."""
    gap = ratings_gap(train, GAME_SCORE_WEIGHTS)
    fitted = LinearRegression().fit(np.column_stack([gap, empty_arenas(train)]), train["margin"])
    return fitted.intercept_ + fitted.coef_[0] * ratings_gap(games, GAME_SCORE_WEIGHTS)


def empty_arenas(games: pd.DataFrame) -> pd.Series:
    """Mark 2020-21, when home advantage shrank because few or no fans were let in."""
    return (games["season"] == EMPTY_ARENAS_SEASON).astype(float).rename("empty_arenas")


def fit_ridge(train: pd.DataFrame) -> MarginModel:
    """Learn how many points each event is worth from the training seasons."""
    # Events happen at very different rates, so the penalty is applied on a common scale.
    spread = train[STATS].std()
    inputs = (train[STATS] / spread).join(empty_arenas(train))
    fitted = Ridge(alpha=RIDGE_ALPHA).fit(inputs, train["margin"])
    learned = fitted.coef_[: len(STATS)] / spread
    weights = dict(zip(STATS, learned.round(4).tolist(), strict=True))
    return MarginModel(home_advantage=round(float(fitted.intercept_), 4), weights=weights)


def model_margins(model: MarginModel, games: pd.DataFrame) -> np.ndarray:
    """Return expected home margins, before any team adjustment."""
    return model.home_advantage + ratings_gap(games, model.weights)


def with_adjustments(games: pd.DataFrame, expected: np.ndarray) -> np.ndarray:
    """Add each team's running adjustment, season by season."""
    adjusted = expected.copy()
    for season in games["season"].unique():
        rows = (games["season"] == season).to_numpy()
        adjusted[rows] += running_adjustments(games[rows], expected[rows])[0]
    return adjusted


def xgboost_margins(train: pd.DataFrame, games: pd.DataFrame) -> np.ndarray:
    """Predict with boosted trees, which also see the Game Score total."""

    def inputs(table: pd.DataFrame) -> np.ndarray:
        return np.column_stack([table[STATS], ratings_gap(table, GAME_SCORE_WEIGHTS)])

    fitted = XGBRegressor(**XGBOOST_SETTINGS).fit(inputs(train), train["margin"])
    return fitted.predict(inputs(games)).astype(float)


def fit_win_curve(signal: np.ndarray, home_won: np.ndarray) -> WinCurve:
    """Fit the logistic curve that turns a margin, or an Elo gap, into a probability."""
    # Zero alpha switches off the penalty, leaving an ordinary logistic regression.
    fitted = LogisticRegression(alpha=0).fit(np.reshape(signal, (-1, 1)), home_won)
    return WinCurve(float(fitted.intercept_[0]), float(fitted.coef_[0, 0]))


def scores(probability: np.ndarray, home_won: np.ndarray) -> dict[str, float]:
    """Return log loss, Brier score and accuracy for one set of predictions."""
    return {
        "log_loss": round(float(log_losses(probability, home_won).mean()), 4),
        "brier": round(brier_score(probability, home_won), 4),
        "accuracy": round(float(((probability > 0.5) == home_won).mean()), 4),
    }


def loss_gap_range(games: pd.DataFrame, losses: np.ndarray, baseline: np.ndarray) -> dict:
    """Return how much worse a model is than the baseline, with a 90% range.

    Whole weeks are resampled, because games close together share injuries and form.
    """
    gap = pd.Series(losses - baseline).groupby(games["day"].to_numpy() // 7)
    totals, counts = gap.sum().to_numpy(), gap.size().to_numpy()
    picks = np.random.default_rng(1).integers(len(totals), size=(BOOTSTRAP_SAMPLES, len(totals)))
    low, high = np.percentile(totals[picks].sum(axis=1) / counts[picks].sum(axis=1), [5, 95])
    gap_mean = totals.sum() / counts.sum()
    return {
        name: round(float(v), 4)
        for name, v in zip(("mean", "low", "high"), (gap_mean, low, high), strict=True)
    }


def calibration_table(probability: np.ndarray, home_won: np.ndarray) -> list[dict]:
    """Group games by predicted chance and compare it with how often the home team won."""
    order = np.argsort(probability)
    return [
        {
            "games": len(group),
            "predicted": round(float(probability[group].mean()), 3),
            "won": round(float(home_won[group].mean()), 3),
        }
        for group in np.array_split(order, CALIBRATION_BINS)
    ]


def is_scored(games: pd.DataFrame, seasons: list[int]) -> np.ndarray:
    """Mark the games of some seasons that come late enough to fit or judge a model on."""
    return (games["season"].isin(seasons) & (games["day"] >= FIRST_SCORED_DAY)).to_numpy()


def fit_signals(
    games: pd.DataFrame, elo: np.ndarray, train_seasons: list[int]
) -> tuple[dict[str, np.ndarray], MarginModel]:
    """Fit every model on the training seasons and return its signal for every game."""
    train = games[is_scored(games, train_seasons)]
    ridge = fit_ridge(train)
    ridge_margins = model_margins(ridge, games)
    signals = {
        "ridge": with_adjustments(games, ridge_margins),
        "ridge_without_adjustment": ridge_margins,
        "game_score": with_adjustments(games, fit_simple_margins(train, games)),
        "xgboost": with_adjustments(games, xgboost_margins(train, games)),
        "elo": elo,
    }
    return signals, ridge


def predict(
    games: pd.DataFrame, elo: np.ndarray, train_seasons: list[int], season: int
) -> dict[str, np.ndarray]:
    """Return every model's win probabilities for one later season."""
    signals, _ = fit_signals(games, elo, train_seasons)
    fit_rows, check_rows = is_scored(games, train_seasons), is_scored(games, [season])
    home_won = (games["margin"] > 0).to_numpy()
    probs = {
        name: win_prob(fit_win_curve(signal[fit_rows], home_won[fit_rows]), signal[check_rows])
        for name, signal in signals.items()
    }
    probs["home_team_only"] = np.full(check_rows.sum(), home_won[fit_rows].mean())
    return probs


def resampled_weights(train: pd.DataFrame) -> list[dict[str, float]]:
    """Refit ridge on resampled weeks of training games, to show how firm the weights are."""
    weeks = [rows for _, rows in train.groupby(["season", train["day"] // 7])]
    rng = np.random.default_rng(1)
    refits = []
    for _ in range(RATING_RESAMPLES):
        picks = rng.integers(len(weeks), size=len(weeks))
        resampled = pd.concat([weeks[pick] for pick in picks], ignore_index=True)
        refits.append(fit_ridge(resampled).weights)
    return refits


def fold_losses(games: pd.DataFrame, elo: np.ndarray) -> dict[str, float]:
    """Average log loss inside the training seasons, always predicting a later season."""
    losses = []
    for season in TRAIN_SEASONS[2:]:
        earlier = [one for one in TRAIN_SEASONS if one < season]
        home_won = (games.loc[is_scored(games, [season]), "margin"] > 0).to_numpy()
        probs = predict(games, elo, earlier, season)
        losses.append({name: log_losses(p, home_won).mean() for name, p in probs.items()})
    return pd.DataFrame(losses).mean().round(4).to_dict()


def elo_before_games(all_games: pd.DataFrame, games: pd.DataFrame) -> np.ndarray:
    """Return the Elo gap before each game. Ratings run through every earlier game in order."""
    in_order = all_games[all_games["season"] <= games["season"].max()]
    in_order = in_order.sort_values(["game_date", "game_id"], ignore_index=True)
    return games["game_id"].map(pd.Series(elo_gaps(in_order), index=in_order["game_id"])).to_numpy()


def main() -> None:
    """Compare the models, calibrate the chosen one and save the report."""
    games = read_features()
    elo = elo_before_games(load_league().games, games)
    home_won = (games["margin"] > 0).to_numpy()

    check_rows = is_scored(games, [VALIDATION_SEASON])
    probs = predict(games, elo, TRAIN_SEASONS, VALIDATION_SEASON)
    outcome = home_won[check_rows]
    chosen_losses = log_losses(probs[CHOSEN], outcome)
    folds = fold_losses(games, elo)
    late = is_scored(games, [CALIBRATION_SEASON])
    next_season = predict(games, elo, TRAIN_SEASONS, CALIBRATION_SEASON)
    models = {
        name: scores(probability, outcome)
        | {
            "log_loss_above_chosen": loss_gap_range(
                games[check_rows], log_losses(probability, outcome), chosen_losses
            ),
            "training_folds_log_loss": folds[name],
            "next_season_log_loss": scores(next_season[name], home_won[late])["log_loss"],
        }
        for name, probability in probs.items()
    }

    # Calibration may only see its own season, never the one the models were compared on.
    signals, ridge = fit_signals(games, elo, TRAIN_SEASONS)
    calibrated = fit_win_curve(signals[CHOSEN][late], home_won[late])
    report = {
        "train_seasons": TRAIN_SEASONS,
        "train_games": int(is_scored(games, TRAIN_SEASONS).sum()),
        "validation_season": VALIDATION_SEASON,
        "validation_games": int(check_rows.sum()),
        "models": models,
        "chosen": CHOSEN,
        "margin_model": vars(ridge),
        "win_curve": vars(calibrated),
        "calibration": {
            "season": CALIBRATION_SEASON,
            "games": int(late.sum()),
            "before": scores(next_season[CHOSEN], home_won[late]),
            "after": scores(win_prob(calibrated, signals[CHOSEN][late]), home_won[late]),
            "validation_table": calibration_table(probs[CHOSEN], outcome),
        },
    }
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    refits = resampled_weights(games[is_scored(games, TRAIN_SEASONS)])
    RESAMPLED_WEIGHTS_FILE.write_text(json.dumps(refits) + "\n", encoding="utf-8")
    columns = ["log_loss", "accuracy", "training_folds_log_loss", "next_season_log_loss"]
    print(pd.DataFrame(models).T[columns].to_string())


if __name__ == "__main__":
    main()
