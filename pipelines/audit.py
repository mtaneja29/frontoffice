"""Compare the rest of a season with and without one real trade, and save it for the site."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from model.as_of import League, Snapshot, as_of
from model.player_value import STATS, rate_players
from model.rosters import apply_deal, roster_on
from model.simulate import season_draws, simulate_wins, standard_error
from model.team_strength import (
    MarginModel,
    PlayerPool,
    lineup_minutes,
    player_pool,
    running_adjustments,
    team_rates,
)
from model.win_prob import WinCurve, win_prob
from pipelines.backtest import REPORT_FILE, model_margins
from pipelines.features import read_features
from pipelines.league import load_league, read_table
from pipelines.trade_check import RESULT_FILE as TRADE_CHECK_FILE

AUDIT_FILE = Path("frontend/public/data/audit.json")
# The Kyrie Irving trade. It falls in a development season, so no test season is touched.
DEAL_ID = "2022093"
TITLE = "Kyrie Irving to Dallas"
NOTES = [
    "Trades made after this one are left out of both versions. One of them sent Kevin Durant from "
    "Brooklyn to Phoenix three days later, so Brooklyn's real finish is not a fair test here.",
    "The curve that turns a scoring margin into a win chance was fitted on this same season, "
    "so treat this trade as a worked example and not as a test of the model.",
]
SIMULATED_SEASONS = 10_000
SEED = 20230206
# At least four in five simulated seasons fall inside the published range. Its ends are whole
# wins and count as inside, so the real share is a little higher.
RANGE_PERCENTILES = (10, 90)
PUBLISHED_MODELS = ["ridge", "elo", "game_score", "xgboost", "home_team_only"]


def lineups_by_team(pool: PlayerPool, roster: pd.DataFrame) -> dict[int, pd.Series]:
    """Return every team's projected minutes for one version of the rosters."""
    members = roster.groupby("team_id")["player_id"]
    return {int(team_id): lineup_minutes(pool, list(ids)) for team_id, ids in members}


def team_strengths(
    pool: PlayerPool,
    lineups: dict[int, pd.Series],
    model: MarginModel,
    adjustments: dict[int, float],
) -> dict[int, float]:
    """Return each team's strength in points per game. Only gaps between teams matter."""
    weights = pd.Series(model.weights)[STATS]
    return {
        team_id: float(team_rates(pool, minutes) @ weights) + adjustments.get(team_id, 0)
        for team_id, minutes in lineups.items()
    }


def wins_before(snapshot: Snapshot, season: int, team_ids: list[int]) -> np.ndarray:
    """Return each team's regular-season wins so far."""
    games = snapshot.results
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    home_won = games["home_points"] > games["away_points"]
    winners = games["home_team_id"].where(home_won, games["away_team_id"])
    return winners.value_counts().reindex(team_ids, fill_value=0).to_numpy()


def fixture_probs(
    fixtures: pd.DataFrame,
    before: dict[int, float],
    after: dict[int, float],
    trade_date: pd.Timestamp,
    model: MarginModel,
    curve: WinCurve,
) -> np.ndarray:
    """Return home win probabilities. A trade only counts from the day after it was made."""
    on_trade_day = fixtures["game_date"] == trade_date
    home, away = (
        np.where(on_trade_day, fixtures[side].map(before), fixtures[side].map(after)).astype(float)
        for side in ("home_team_id", "away_team_id")
    )
    return win_prob(curve, model.home_advantage + home - away)


def simulate_versions(
    fixtures: pd.DataFrame,
    strengths: dict[str, dict[int, float]],
    wins_so_far: np.ndarray,
    trade_date: pd.Timestamp,
    model: MarginModel,
    curve: WinCurve,
) -> dict[str, np.ndarray]:
    """Simulate every version of the season with one shared set of random draws.

    strengths maps each version to its team strengths, in the column order of wins_so_far.
    """
    column = {team_id: index for index, team_id in enumerate(strengths["no_trade"])}
    home, away = (
        fixtures[side].map(column).to_numpy() for side in ("home_team_id", "away_team_id")
    )
    draws = season_draws(SEED, SIMULATED_SEASONS, len(fixtures))
    wins = {}
    for kind, after in strengths.items():
        probs = fixture_probs(fixtures, strengths["no_trade"], after, trade_date, model, curve)
        wins[kind] = simulate_wins(probs, home, away, wins_so_far, draws)
    return wins


def scenario(kind: str, wins: np.ndarray) -> dict:
    """Summarise one team's simulated win totals in one version of the season."""
    low, high = np.percentile(wins, RANGE_PERCENTILES)
    totals, counts = np.unique(wins, return_counts=True)
    return {
        "kind": kind,
        "mean_wins": round(float(wins.mean()), 1),
        "low_wins": int(low),
        "high_wins": int(high),
        "win_totals": [
            {"wins": int(total), "share": round(int(count) / len(wins), 4)}
            for total, count in zip(totals, counts, strict=True)
        ],
    }


def player_rows(
    before: pd.Series, after: pd.Series, ratings: pd.Series, details: pd.DataFrame
) -> list[dict[str, object]]:
    """List a team's players with projected minutes in each version. None means not there."""
    rows = []
    for player_id in before.index.union(after.index):
        minutes = [
            round(float(version[player_id]), 1) if player_id in version.index else None
            for version in (before, after)
        ]
        rows.append(
            {
                "name": details.at[player_id, "name"],
                "position": details.at[player_id, "position"],
                "rating": round(float(ratings[player_id]), 1),
                "minutes_no_trade": minutes[0],
                "minutes_actual": minutes[1],
            }
        )
    return sorted(
        rows, key=lambda row: -max(row["minutes_no_trade"] or 0, row["minutes_actual"] or 0)
    )


def season_wins(league: League, season: int, team_id: int) -> int:
    """Return the wins a team really finished with, for comparison only."""
    games = league.games[
        (league.games["season"] == season) & (league.games["season_type"] == "regular-season")
    ]
    home_won = games["home_points"] > games["away_points"]
    winners = games["home_team_id"].where(home_won, games["away_team_id"])
    return int((winners == team_id).sum())


def audit_deal(league: League, deal_id: str, model: MarginModel, curve: WinCurve) -> dict:
    """Simulate the season with and without the deal, using the same random draws for both."""
    deal = league.transactions[league.transactions["deal_id"] == deal_id]
    trade_date = deal["transaction_date"].iloc[0]
    snapshot = as_of(league, trade_date)
    pool = player_pool(snapshot)
    roster = roster_on(snapshot)
    team_ids = sorted(roster["team_id"].unique())

    fixtures = snapshot.fixtures
    season = int(fixtures["season"].iloc[0])

    # Every saved row was built from what was known on its own morning.
    earlier = read_features()
    earlier = earlier[(earlier["season"] == season) & (earlier["game_date"] < trade_date)]
    _, adjustments = running_adjustments(earlier, model_margins(model, earlier))

    lineups = {
        "no_trade": lineups_by_team(pool, roster),
        "actual": lineups_by_team(pool, apply_deal(roster, deal)),
    }
    strengths = {
        kind: team_strengths(pool, teams, model, adjustments) for kind, teams in lineups.items()
    }
    usual_minutes = pool.playing_time["recent_minutes"] * pool.playing_time["availability"]
    ratings = rate_players(pool.rates, model.weights, usual_minutes)

    column = {team_id: index for index, team_id in enumerate(team_ids)}
    so_far = wins_before(snapshot, season, team_ids)
    wins = simulate_versions(fixtures, strengths, so_far, trade_date, model, curve)

    positions = snapshot.positions.set_index("player_id")["position"]
    details = read_table("players").set_index("player_id").join(positions)
    teams = read_table("teams").set_index("team_id")
    team_entries = []
    for team_id in deal["to_team_id"].unique():
        index = column[team_id]
        change = wins["actual"][:, index] - wins["no_trade"][:, index]
        is_playing = (fixtures["home_team_id"] == team_id) | (fixtures["away_team_id"] == team_id)
        team_entries.append(
            {
                "abbreviation": teams.at[team_id, "abbreviation"],
                "name": teams.at[team_id, "name"],
                "wins_before": int(so_far[index]),
                "games_left": int(is_playing.sum()),
                "real_wins": season_wins(league, season, team_id),
                "scenarios": [scenario(kind, wins[kind][:, index]) for kind in wins],
                "change": {
                    "mean_wins": round(float(change.mean()), 2),
                    "standard_error": round(standard_error(change), 3),
                },
                "change_in_points_per_game": round(
                    strengths["actual"][team_id] - strengths["no_trade"][team_id], 1
                ),
                "players": player_rows(
                    lineups["no_trade"][team_id], lineups["actual"][team_id], ratings, details
                ),
            }
        )
    return {
        "deal_id": deal_id,
        "season": season,
        "trade_date": f"{trade_date:%Y-%m-%d}",
        "simulated_seasons": SIMULATED_SEASONS,
        "includes_draft_picks": bool(deal["player_id"].isna().any()),
        "teams": team_entries,
    }


def main() -> None:
    """Run the audit and save it with the backtest scores the page quotes."""
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    model = MarginModel(**report["margin_model"])
    curve = WinCurve(**report["win_curve"])
    audit = {"title": TITLE, "notes": NOTES} | audit_deal(load_league(), DEAL_ID, model, curve)
    audit["backtest"] = {
        "validation_season": report["validation_season"],
        "validation_games": report["validation_games"],
        "models": [
            {"name": name, "log_loss": scores["log_loss"], "accuracy": scores["accuracy"]}
            for name, scores in report["models"].items()
            if name in PUBLISHED_MODELS
        ],
        "trade_check": json.loads(TRADE_CHECK_FILE.read_text(encoding="utf-8")),
    }
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_FILE.write_text(json.dumps(audit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for team in audit["teams"]:
        no_trade, actual = (version["mean_wins"] for version in team["scenarios"])
        print(f"{team['name']}: {no_trade} to {actual} wins, really {team['real_wins']}")


if __name__ == "__main__":
    main()
