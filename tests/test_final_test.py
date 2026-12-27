"""Tests that the final test is fair, runs on the right seasons and keeps its first result."""

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from model.player_value import (
    LAST_SEASON_WEIGHT,
    PRIOR_MINUTES,
    REPLACEMENT_MINUTES_PER_GAME,
    STATS,
)
from model.playing_time import RECENT_GAMES
from model.simulate import STRENGTH_DRIFT
from model.team_strength import ADJUSTMENT_PRIOR_GAMES
from pipelines import final_test
from pipelines.backtest import loss_gap_range
from pipelines.final_test import (
    check_complete,
    elo_before_games,
    evaluate,
    fit_curves,
    frozen_commit,
    keep_weeks_apart,
    predict_seasons,
    save_or_compare,
    score_models,
)
from pipelines.range_check import range_score, summarise_ranges, wins_range
from pipelines.report_page import model_rows, weight_rows

TRAIN, CURVE, TEST = [2017, 2018], 2019, [2020]


def made_up_games(games_each: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    seasons = np.repeat([*TRAIN, CURVE, *TEST], games_each)
    games = pd.DataFrame(rng.normal(size=(len(seasons), len(STATS))), columns=STATS)
    games["season"], games["day"] = seasons, 40
    games["home_team_id"], games["away_team_id"] = 1, 2
    games["margin"] = 3 * games["ast"] + rng.normal(scale=3, size=len(seasons))
    return games


def test_win_curves_come_from_the_curve_season_only():
    games = made_up_games()
    signals = {"ridge": games["ast"].to_numpy(copy=True)}
    before = fit_curves(signals, games, CURVE)

    others = (games["season"] != CURVE).to_numpy()
    signals["ridge"][others] = 99.0
    games.loc[others, "margin"] *= -1
    assert fit_curves(signals, games, CURVE) == before

    games.loc[~others, "margin"] *= -1
    assert fit_curves(signals, games, CURVE) != before


def test_no_prediction_uses_its_own_result_or_a_later_one():
    games = made_up_games()
    elo = games["ast"].to_numpy(copy=True)
    before = predict_seasons(games, elo, TRAIN, CURVE, TEST)
    # Game 31 of the test season on: a result may only move the games after it.
    changed = games.index[games["season"] == TEST[0]][30:]
    games.loc[changed, "margin"] = 500.0
    after = predict_seasons(games, elo, TRAIN, CURVE, TEST)
    for name in before:
        assert after[name][:31].tolist() == before[name][:31].tolist()
    assert after["ridge"][31] != before["ridge"][31]


def test_home_team_baseline_is_the_home_win_rate_of_the_curve_season():
    games = made_up_games(games_each=40)
    # 10 home wins in 40 games of the curve season, whatever happened in the others.
    games.loc[games["season"] == CURVE, "margin"] = [5.0] * 10 + [-5.0] * 30
    probs = predict_seasons(games, games["ast"].to_numpy(), TRAIN, CURVE, TEST)
    assert probs["home_team_only"].tolist() == [0.25] * 40


def test_elo_ignores_later_games(league):
    games = league.games[["game_id", "season"]]
    before = elo_before_games(league.games, games)
    league.games.loc[league.games["game_id"] == "g5", "home_points"] = 200
    assert elo_before_games(league.games, games).tolist() == before.tolist()
    league.games.loc[league.games["game_id"] == "g4", "home_points"] = 200
    after = elo_before_games(league.games, games)
    assert after[:4].tolist() == before[:4].tolist() and after[4] != before[4]


def test_the_same_week_of_two_seasons_is_resampled_as_two_weeks():
    games = pd.DataFrame({"season": [2022, 2022, 2023, 2023], "day": [35, 36, 35, 36]})
    losses, baseline = np.array([0.0, 0.0, 1.0, 1.0]), np.zeros(4)
    # Two weeks with gaps 0 and 1. Drawing two of them gives 0, 0.5 or 1 with chances 1/4, 1/2
    # and 1/4, so the middle 90% runs from 0 to 1. Joined into one week it would stay at 0.5.
    assert loss_gap_range(keep_weeks_apart(games), losses, baseline) == {
        "mean": 0.5,
        "low": 0.0,
        "high": 1.0,
    }
    # Within a season the weeks stay as they were.
    days = pd.DataFrame({"season": 2022, "day": range(30, 174)})
    shifted_weeks = keep_weeks_apart(days)["day"] // 7
    assert (shifted_weeks - days["day"] // 7).nunique() == 1


def test_scores_together_and_by_season():
    games = pd.DataFrame(
        {"season": [2022, 2022, 2023], "day": [35, 36, 35], "margin": [4.0, -4.0, 4.0]}
    )
    models = score_models(games, {"ridge": np.array([0.8, 0.6, 0.5])})
    # Losses: -ln 0.8 = 0.2231, -ln 0.4 = 0.9163, -ln 0.5 = 0.6931. Together they average 0.6109.
    # Squared errors: 0.04, 0.36, 0.25. A 50% call counts as wrong.
    ridge = models["ridge"]
    assert (ridge["log_loss"], ridge["brier"], ridge["accuracy"]) == (0.6109, 0.2167, 0.3333)
    assert ridge["by_season"] == {
        "2022": {"games": 2, "log_loss": 0.5697, "brier": 0.2, "accuracy": 0.5},
        "2023": {"games": 1, "log_loss": 0.6931, "brier": 0.25, "accuracy": 0.0},
    }


@pytest.mark.parametrize(
    ("train", "curve", "seasons"),
    [([2017], 2021, [2024]), ([2017], 2025, [2022]), ([2026], 2021, [2022])],
)
def test_a_rehearsal_cannot_reach_a_test_season(monkeypatch, train, curve, seasons):
    def fail(is_final):
        raise AssertionError("Data was opened")

    monkeypatch.setattr(final_test, "load_games", fail)
    with pytest.raises(ValueError, match="must not use a test season"):
        evaluate(train, curve, seasons, is_final=False)


def test_missing_seasons_and_values_stop_the_run():
    games = pd.DataFrame({"game_id": ["a", "b"], "season": [2022, 2023], "ast": [1.0, 2.0]})
    elo = np.zeros(2)
    check_complete(games, elo, [2022, 2023])
    with pytest.raises(ValueError, match="No games for"):
        check_complete(games, elo, [2022, 2024])
    with pytest.raises(ValueError, match="no Elo rating"):
        check_complete(games, np.array([0.0, np.nan]), [2022])
    with pytest.raises(ValueError, match="missing feature"):
        check_complete(games.assign(ast=[1.0, np.nan]), elo, [2022])
    with pytest.raises(ValueError, match="listed twice"):
        check_complete(games.assign(game_id="a"), elo, [2022])


def test_the_first_result_is_never_overwritten(tmp_path):
    path = tmp_path / "final_test.json"
    first = {"frozen_commit": "abc", "games": 10, "seasons": [2024]}
    assert save_or_compare(first, path) == []
    saved = path.read_text(encoding="utf-8")

    assert save_or_compare(first | {"frozen_commit": "def"}, path) == []
    assert save_or_compare(first | {"games": 11}, path) == ["games"]
    assert save_or_compare({"frozen_commit": "abc", "games": 10}, path) == ["seasons"]
    assert path.read_text(encoding="utf-8") == saved
    assert json.loads(saved) == first


def test_the_run_needs_every_file_committed(tmp_path, monkeypatch):
    def git(*command):
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run(["git", *identity, *command], check=True, capture_output=True)

    monkeypatch.chdir(tmp_path)
    (tmp_path / "model").mkdir()
    code = tmp_path / "model" / "elo.py"
    code.write_text("START = 1500\n")
    git("init")
    git("add", ".")
    git("commit", "--no-gpg-sign", "-m", "First")
    assert len(frozen_commit()) == 40

    code.write_text("START = 1400\n")
    with pytest.raises(SystemExit, match="elo.py"):
        frozen_commit()
    code.write_text("START = 1500\n")
    (tmp_path / "model" / "extra.py").write_text("")
    with pytest.raises(SystemExit, match="extra.py"):
        frozen_commit()


def test_both_ends_of_the_range_count_as_inside():
    # The 10th and 90th percentiles of 0 to 10 are 1 and 9, which hold 9 of the 11 values.
    low, high, share = wins_range(np.arange(11))
    assert (low, high, share) == (1, 9, pytest.approx(9 / 11))


def test_each_start_of_the_range_check_is_counted_apart():
    ranges = pd.DataFrame(
        {
            "days_from_deadline": [-30, -30, 1, 1],
            "inside": [True, False, True, True],
            "simulated_share": [0.8, 0.9, 0.7, 0.9],
        }
    )
    month_before, day_after = summarise_ranges(ranges, [2022])
    assert (month_before["days_from_deadline"], day_after["days_from_deadline"]) == (-30, 1)
    assert (month_before["inside"], month_before["share"]) == (1, 0.5)
    assert month_before["expected_share"] == pytest.approx(0.85)
    assert (day_after["inside"], day_after["share"]) == (2, 1.0)


def test_range_score_by_hand():
    # Totals of 40 and 44 miss 41 by 1 and 3, so by 2 on average. They are 4 apart: 2 - 4/2 = 0.
    assert range_score(np.array([40, 44]), 41) == 0
    # Being sure of the wrong total costs the whole miss.
    assert range_score(np.array([40, 40]), 43) == 3


def test_the_settings_are_the_ones_the_final_test_was_run_with():
    assert (PRIOR_MINUTES, LAST_SEASON_WEIGHT, REPLACEMENT_MINUTES_PER_GAME) == (2000, 0.5, 12)
    assert (RECENT_GAMES, ADJUSTMENT_PRIOR_GAMES, STRENGTH_DRIFT) == (10, 30, 3.0)


def test_the_page_lists_the_published_models_only():
    models = {name: {"log_loss": 0.6, "extra": 1} for name in ["other", *final_test.MODELS]}
    rows = model_rows(models, ["log_loss"])
    assert [row["name"] for row in rows] == final_test.MODELS
    assert rows[0] == {"name": "ridge", "log_loss": 0.6}


def test_weight_ranges_hold_the_middle_90_percent():
    refits = [{"ast": step / 100} for step in range(101)]
    assert weight_rows({"ast": 0.5}, refits) == [
        {"stat": "ast", "points": 0.5, "low": 0.05, "high": 0.95}
    ]
