"""Test the published range of wins: how often does a team's real total fall inside it?"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from model.as_of import as_of, season_start
from model.rosters import roster_on
from model.simulate import STRENGTH_DRIFT
from model.team_strength import MarginModel, player_pool, running_adjustments
from model.win_prob import WinCurve
from pipelines.audit import (
    RANGE_PERCENTILES,
    SeasonSetup,
    lineups_by_team,
    make_draws,
    simulate_version,
    team_strengths,
    wins_before,
)
from pipelines.backtest import REPORT_FILE, model_margins
from pipelines.features import (
    CALIBRATION_SEASON,
    TRAIN_SEASONS,
    VALIDATION_SEASON,
    read_season_features,
)
from pipelines.league import load_league, read_table
from pipelines.roster_check import DEADLINES

RESULT_FILE = Path("data/results/range_check.json")
SEED = 1
# The audited trades fall between these two days. The later one has every deadline trade in it.
STARTS = [-30, 1]
TUNING_STARTS = [-30, -15, 1]
# 2019-20 was cut short, so its totals cannot be compared.
TUNING_SEASONS = [season for season in TRAIN_SEASONS if season != 2020]
DRIFTS_TRIED = [0.0, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]


def wins_range(wins: np.ndarray) -> tuple[int, int, float]:
    """Return the audit's range for one team, and the share of simulated seasons inside it.

    The share is above 80% because the ends are whole wins and count as inside.
    """
    low, high = (int(end) for end in np.percentile(wins, RANGE_PERCENTILES))
    return low, high, float(((wins >= low) & (wins <= high)).mean())


def range_score(wins: np.ndarray, real_wins: int) -> float:
    """Score one team's simulated totals against the real one. Lower is better.

    It is the average miss, less half the average gap between two simulated seasons. Being too
    sure and being too vague both raise it. The name in textbooks is the CRPS.
    """
    # The seasons are independent, so the same list reversed gives random pairs.
    return float(np.abs(wins - real_wins).mean() - np.abs(wins - wins[::-1]).mean() / 2)


def prepare_season(season: int, days_from_deadline: int) -> tuple[SeasonSetup, np.ndarray]:
    """Set up a season some days before or after its trade deadline, with its real final wins."""
    league = load_league()
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    model = MarginModel(**report["margin_model"])
    start = pd.Timestamp(DEADLINES[season]) + pd.Timedelta(days=days_from_deadline)
    snapshot = as_of(league, start)
    roster = roster_on(snapshot)
    team_ids = [int(team_id) for team_id in sorted(roster["team_id"].unique())]

    earlier = read_season_features(season)
    earlier = earlier[earlier["game_date"] < start]
    _, adjustments = running_adjustments(earlier, model_margins(model, earlier))
    pool = player_pool(snapshot)
    teams = read_table("teams").set_index("team_id")
    setup = SeasonSetup(
        trade_date=start,
        fixtures=snapshot.fixtures,
        team_ids=team_ids,
        is_east=(teams.loc[team_ids, "conference"] == "East").to_numpy(),
        wins_so_far=wins_before(snapshot, season, team_ids),
        no_trade_strength=team_strengths(pool, lineups_by_team(pool, roster), model, adjustments),
        model=model,
        curve=WinCurve(**report["win_curve"]),
    )
    return setup, wins_before(as_of(league, season_start(season + 1)), season, team_ids)


def season_ranges(
    season: int, days_from_deadline: int, drifts: list[float] | None = None
) -> pd.DataFrame:
    """Simulate a season from one day, with one row per team for each size of drift."""
    setup, real_wins = prepare_season(season, days_from_deadline)
    draws = make_draws(SEED, setup)
    rows = []
    for drift in drifts or [STRENGTH_DRIFT]:
        resized = replace(draws, drift=draws.drift * (drift / STRENGTH_DRIFT))
        wins = simulate_version(setup, setup.no_trade_strength, resized).wins
        for column, real in enumerate(real_wins):
            low, high, simulated_share = wins_range(wins[:, column])
            rows.append(
                {
                    "season": season,
                    "days_from_deadline": days_from_deadline,
                    "drift": drift,
                    "low": low,
                    "high": high,
                    "real_wins": int(real),
                    "inside": low <= real <= high,
                    "simulated_share": simulated_share,
                    "squared_miss": (real - wins[:, column].mean()) ** 2,
                    "variance": wins[:, column].var(),
                    "score": range_score(wins[:, column], real),
                }
            )
    return pd.DataFrame(rows)


def summarise_ranges(ranges: pd.DataFrame, seasons: list[int]) -> list[dict]:
    """Count the real totals inside their range, and the share the simulator expected."""
    return [
        {
            "days_from_deadline": int(days),
            "team_seasons": len(rows),
            "inside": int(rows["inside"].sum()),
            "share": round(float(rows["inside"].mean()), 3),
            "expected_share": round(float(rows["simulated_share"].mean()), 3),
            "seasons": seasons,
        }
        for days, rows in ranges.groupby("days_from_deadline")
    ]


def compare_drifts(processes: ProcessPoolExecutor) -> pd.DataFrame:
    """Try each size of drift on the training seasons only."""
    seasons, starts = zip(*product(TUNING_SEASONS, TUNING_STARTS), strict=True)
    tried = pd.concat(processes.map(season_ranges, seasons, starts, [DRIFTS_TRIED] * len(starts)))
    columns = ["inside", "simulated_share", "squared_miss", "variance", "score"]
    return tried.groupby("drift")[columns].mean()


def main() -> None:
    """Check the development seasons. The win curve was fitted on the second of them."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drift", action="store_true", help="compare sizes of strength drift")
    show_drifts = parser.parse_args().drift
    checked = [VALIDATION_SEASON, CALIBRATION_SEASON]
    with ProcessPoolExecutor(max_workers=4) as processes:
        if show_drifts:
            print(compare_drifts(processes).round(3).to_string())
            return
        seasons, starts = zip(*product(checked, STARTS), strict=True)
        ranges = pd.concat(processes.map(season_ranges, seasons, starts), ignore_index=True)
    summary = summarise_ranges(ranges, checked)
    RESULT_FILE.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
