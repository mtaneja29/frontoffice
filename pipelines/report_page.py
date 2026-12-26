"""Collect the saved test results into the one file the Model report page reads."""

import json
from pathlib import Path

import numpy as np

from pipelines.backtest import REPORT_FILE, RESAMPLED_WEIGHTS_FILE
from pipelines.final_test import MODELS
from pipelines.final_test import RESULT_FILE as FINAL_TEST_FILE
from pipelines.range_check import RESULT_FILE as RANGE_CHECK_FILE
from pipelines.trade_check import RESULT_FILE as TRADE_CHECK_FILE

PAGE_FILE = Path("frontend/public/data/model_report.json")
WEIGHT_PERCENTILES = (5, 95)
VALIDATION_SCORES = ["log_loss", "brier", "accuracy", "next_season_log_loss"]
FINAL_SCORES = ["log_loss", "brier", "accuracy", "log_loss_above_chosen", "by_season"]
FINAL_PARTS = ["seasons", "games", "calibration_table", "range_check", "trade_check"]


def model_rows(models: dict[str, dict], columns: list[str]) -> list[dict]:
    """List the published models in a fixed order, with only the scores the page shows."""
    return [{"name": name} | {key: models[name][key] for key in columns} for name in MODELS]


def weight_rows(weights: dict[str, float], refits: list[dict[str, float]]) -> list[dict]:
    """List what each event is worth, with a 90% range from the refitted weights."""
    rows = []
    for stat, points in weights.items():
        low, high = np.percentile([refit[stat] for refit in refits], WEIGHT_PERCENTILES)
        rows.append(
            {
                "stat": stat,
                "points": round(points, 2),
                "low": round(float(low), 2),
                "high": round(float(high), 2),
            }
        )
    return rows


def final_test_section(path: Path) -> dict | None:
    """Return the final test for the page, or None while it has not been run."""
    if not path.exists():
        return None
    final = _read(path)
    return {part: final[part] for part in FINAL_PARTS} | {
        "models": model_rows(final["models"], FINAL_SCORES)
    }


def build_page() -> dict:
    """Assemble the page from the saved results, without computing any new score."""
    report = _read(REPORT_FILE)
    calibration = report["calibration"]
    return {
        "train": {"seasons": report["train_seasons"], "games": report["train_games"]},
        "validation": {
            "season": report["validation_season"],
            "games": report["validation_games"],
            "models": model_rows(report["models"], VALIDATION_SCORES),
            "calibration_table": calibration["validation_table"],
        },
        "calibration_season": calibration["season"],
        "calibration_games": calibration["games"],
        "home_advantage": round(report["margin_model"]["home_advantage"], 2),
        "weights": weight_rows(report["margin_model"]["weights"], _read(RESAMPLED_WEIGHTS_FILE)),
        "trade_check": _read(TRADE_CHECK_FILE),
        "development_range_check": _read(RANGE_CHECK_FILE),
        "final_test": final_test_section(FINAL_TEST_FILE),
    }


def _read(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    """Save the page's file."""
    page = build_page()
    PAGE_FILE.write_text(json.dumps(page, indent=1) + "\n", encoding="utf-8")
    print(f"Saved {PAGE_FILE}, final test included: {page['final_test'] is not None}")


if __name__ == "__main__":
    main()
