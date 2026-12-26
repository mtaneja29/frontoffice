"""Score the frozen models on the test seasons, once. Without --final it only rehearses."""

import argparse
import hashlib
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from model.elo import elo_gaps
from model.team_strength import MarginModel
from model.win_prob import WinCurve, log_losses, win_prob
from pipelines.backtest import (
    CHOSEN,
    REPORT_FILE,
    calibration_table,
    fit_signals,
    fit_win_curve,
    is_scored,
    loss_gap_range,
    scores,
)
from pipelines.clean import CLEAN_DIR
from pipelines.features import (
    CALIBRATION_SEASON,
    TEST_FEATURES_FILE,
    TEST_SEASONS,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
    read_features,
    read_test_features,
)
from pipelines.league import load_league
from pipelines.range_check import STARTS, season_ranges, summarise_ranges
from pipelines.trade_check import season_trades, summarise

RESULT_FILE = Path("data/results/final_test.json")
MODELS = ["ridge", "elo", "game_score", "xgboost", "home_team_only"]
# The rehearsal takes the same steps one stage earlier, so it needs no test season.
REHEARSAL_TRAIN_SEASONS = [2017, 2018, 2019, 2020]
REHEARSAL_CURVE_SEASON = 2021
REHEARSAL_SEASONS = [VALIDATION_SEASON, CALIBRATION_SEASON]
# A whole number of weeks, longer than any season.
DAYS_BETWEEN_SEASONS = 60 * 7


def frozen_commit() -> str:
    """Return the current commit. Stop if the code on disk is not exactly what it holds."""
    changed = _git("status", "--porcelain", "--untracked-files=no")
    # A new file is not "modified", but the commit would not hold the code that ran.
    kept = ["model", "pipelines", "docs", "data"]
    unsaved = _git("ls-files", "--others", "--exclude-standard", "--", *kept)
    if changed or unsaved:
        raise SystemExit(f"Commit these files before the final test:\n{changed}\n{unsaved}")
    return _git("rev-parse", "HEAD")


def _git(*command: str) -> str:
    done = subprocess.run(["git", *command], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def data_hashes() -> dict[str, str]:
    """Return a fingerprint of every clean table, since the commit does not hold the data."""
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(CLEAN_DIR.glob("*.csv"))
    }


def load_games(is_final: bool) -> pd.DataFrame:
    """Return the feature rows. The test seasons are only opened for the final test."""
    if not is_final:
        return read_features()
    if not TEST_FEATURES_FILE.exists():
        raise SystemExit("Build the test seasons first: python -m pipelines.features --test")
    return pd.concat([read_features(), read_test_features()], ignore_index=True)


def elo_before_games(all_games: pd.DataFrame, games: pd.DataFrame) -> np.ndarray:
    """Return the Elo gap before each game. Ratings run through every earlier game in order."""
    in_order = all_games[all_games["season"] <= games["season"].max()]
    in_order = in_order.sort_values(["game_date", "game_id"], ignore_index=True)
    return games["game_id"].map(pd.Series(elo_gaps(in_order), index=in_order["game_id"])).to_numpy()


def check_complete(games: pd.DataFrame, elo: np.ndarray, seasons: list[int]) -> None:
    """Stop before anything is scored if a season or a value is missing."""
    absent = set(seasons) - set(games["season"])
    if absent:
        raise ValueError(f"No games for {sorted(absent)}")
    if games["game_id"].duplicated().any():
        raise ValueError("A game is listed twice")
    if games.isna().any(axis=None) or np.isnan(elo).any():
        raise ValueError("A game has a missing feature or no Elo rating")


def check_frozen_model(games: pd.DataFrame, elo: np.ndarray) -> None:
    """Stop unless the training and calibration seasons still give the published model."""
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    signals, ridge = fit_signals(games, elo, TRAIN_SEASONS)
    if ridge != MarginModel(**report["margin_model"]):
        raise ValueError("Ridge no longer gives the weights in the model report")
    curve = fit_curves(signals, games, CALIBRATION_SEASON)[CHOSEN]
    published = WinCurve(**report["win_curve"])
    # The last digits can depend on how many rows are multiplied at once.
    if not np.allclose(
        [curve.intercept, curve.slope], [published.intercept, published.slope], rtol=0, atol=1e-6
    ):
        raise ValueError("The win curve is not the one in the model report")


def fit_curves(
    signals: dict[str, np.ndarray], games: pd.DataFrame, curve_season: int
) -> dict[str, WinCurve]:
    """Fit every model's win curve on one season, so none has an advantage."""
    rows = is_scored(games, [curve_season])
    home_won = (games["margin"] > 0).to_numpy()
    return {name: fit_win_curve(signal[rows], home_won[rows]) for name, signal in signals.items()}


def predict_seasons(
    games: pd.DataFrame,
    elo: np.ndarray,
    train_seasons: list[int],
    curve_season: int,
    seasons: list[int],
) -> dict[str, np.ndarray]:
    """Return each model's win probabilities for the scored games of the seasons."""
    signals, _ = fit_signals(games, elo, train_seasons)
    curves = fit_curves(signals, games, curve_season)
    rows = is_scored(games, seasons)
    probs = {name: win_prob(curves[name], signals[name][rows]) for name in signals}
    curve_games = games[is_scored(games, [curve_season])]
    probs["home_team_only"] = np.full(rows.sum(), (curve_games["margin"] > 0).mean())
    return {name: probs[name] for name in MODELS}


def keep_weeks_apart(games: pd.DataFrame) -> pd.DataFrame:
    """Shift each season's days, so that week 5 of one season never joins week 5 of another."""
    return games.assign(day=games["day"] + games["season"] * DAYS_BETWEEN_SEASONS)


def score_models(games: pd.DataFrame, probs: dict[str, np.ndarray]) -> dict[str, dict]:
    """Score every model on all the games together and on each season."""
    home_won = (games["margin"] > 0).to_numpy()
    season_of_game = games["season"].to_numpy()
    chosen_losses = log_losses(probs[CHOSEN], home_won)
    models = {}
    for name, probability in probs.items():
        by_season = {}
        for season in np.unique(season_of_game):
            rows = season_of_game == season
            by_season[str(season)] = {"games": int(rows.sum())} | scores(
                probability[rows], home_won[rows]
            )
        gap = loss_gap_range(
            keep_weeks_apart(games), log_losses(probability, home_won), chosen_losses
        )
        models[name] = scores(probability, home_won) | {
            "log_loss_above_chosen": gap,
            "by_season": by_season,
        }
    return models


def evaluate(
    train_seasons: list[int], curve_season: int, seasons: list[int], is_final: bool
) -> dict:
    """Run every check on some seasons. Only the final test may name a test season."""
    if not is_final and set(TEST_SEASONS) & {*train_seasons, curve_season, *seasons}:
        raise ValueError("A rehearsal must not use a test season")
    games = load_games(is_final)
    elo = elo_before_games(load_league().games, games)
    check_complete(games, elo, seasons)
    check_frozen_model(games, elo)

    probs = predict_seasons(games, elo, train_seasons, curve_season, seasons)
    scored = games[is_scored(games, seasons)]
    with ProcessPoolExecutor(max_workers=3) as workers:
        trades = pd.concat(workers.map(season_trades, seasons), ignore_index=True)
        range_seasons, starts = zip(*product(seasons, STARTS), strict=True)
        ranges = pd.concat(workers.map(season_ranges, range_seasons, starts), ignore_index=True)
    return {
        "seasons": seasons,
        "games": len(scored),
        "models": score_models(scored, probs),
        "calibration_table": calibration_table(probs[CHOSEN], (scored["margin"] > 0).to_numpy()),
        "range_check": summarise_ranges(ranges, seasons),
        "trade_check": summarise(trades, seasons),
    }


def save_or_compare(result: dict, path: Path) -> list[str]:
    """Save the first result. Later runs change nothing and return the parts that differ."""
    text = json.dumps(result, indent=2) + "\n"
    if not path.exists():
        # Mode "x" fails if the file has appeared in the meantime.
        with path.open("x", encoding="utf-8") as file:
            file.write(text)
        return []
    saved, again = json.loads(path.read_text(encoding="utf-8")), json.loads(text)
    # A later commit may differ, and so may the line endings in files written on another system.
    parts = sorted((set(saved) | set(again)) - {"frozen_commit", "data_sha256"})
    return [part for part in parts if saved.get(part) != again.get(part)]


def main() -> None:
    """Rehearse on development seasons, or run the final test and keep its first result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true", help="use the test seasons")
    if not parser.parse_args().final:
        rehearsal = evaluate(
            REHEARSAL_TRAIN_SEASONS, REHEARSAL_CURVE_SEASON, REHEARSAL_SEASONS, is_final=False
        )
        print(json.dumps(rehearsal, indent=1))
        print("Rehearsal on development seasons. Nothing was saved.")
        return

    commit = frozen_commit()
    already_run = RESULT_FILE.exists()
    result = {"frozen_commit": commit, "data_sha256": data_hashes()} | evaluate(
        TRAIN_SEASONS, CALIBRATION_SEASON, TEST_SEASONS, is_final=True
    )
    # Saved before it is shown, so nobody can see a result that was not kept.
    differences = save_or_compare(result, RESULT_FILE)
    print(json.dumps(result, indent=1))
    if differences:
        raise SystemExit(f"Differs from the saved result, which was kept: {differences}")
    print("Matches the saved result." if already_run else f"Saved to {RESULT_FILE}.")


if __name__ == "__main__":
    main()
