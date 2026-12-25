"""Compare no trade, the real trade and an alternative for both teams, and save it for the site."""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from model.as_of import League, Snapshot, as_of
from model.player_value import STATS, rate_players
from model.playoffs import PlayoffDraws, PlayoffOdds, playoff_draws, simulate_playoffs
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
from model.trade_search import Trade, TradeMarket
from model.win_prob import WinCurve, win_prob
from pipelines.alternatives import find_alternatives, trade_market
from pipelines.backtest import REPORT_FILE, RESAMPLED_WEIGHTS_FILE, model_margins
from pipelines.features import read_features
from pipelines.league import load_league, read_table
from pipelines.trade_check import RESULT_FILE as TRADE_CHECK_FILE

AUDIT_FILE = Path("frontend/public/data/audit.json")
# The Kyrie Irving trade. It falls in a development season, so no test season is touched.
DEAL_ID = "2022093"
TITLE = "Kyrie Irving to Dallas"
NOTES = [
    "Trades made after this one are left out of every version. One of them sent Kevin Durant from "
    "Brooklyn to Phoenix three days later, so Brooklyn's real finish is not a fair test here.",
    "The curve that turns a scoring margin into a win chance was fitted on this same season, "
    "so treat this trade as a worked example and not as a test of the model.",
]
SIMULATED_SEASONS = 10_000
FINALISTS = 3
# Finalists are chosen on one set of draws and published on another. Otherwise the winner
# would partly be the trade that got lucky.
CHOOSING_SEED = 20230206
PUBLISHING_SEED = 20230207
# At least four in five simulated seasons fall inside the published range. Its ends are whole
# wins and count as inside, so the real share is a little higher.
RANGE_PERCENTILES = (10, 90)
RATING_PERCENTILES = (5, 95)
PUBLISHED_MODELS = ["ridge", "elo", "game_score", "xgboost", "home_team_only"]


@dataclass(frozen=True)
class SeasonSetup:
    """Everything that is the same in every version of the season."""

    trade_date: pd.Timestamp
    fixtures: pd.DataFrame
    team_ids: list[int]
    is_east: np.ndarray
    wins_so_far: np.ndarray
    no_trade_strength: dict[int, float]
    model: MarginModel
    curve: WinCurve


@dataclass(frozen=True)
class Draws:
    """One set of luck, shared by every version it is used for."""

    games: np.ndarray
    playoffs: PlayoffDraws


@dataclass(frozen=True)
class SimulatedSeasons:
    """Final wins and playoff results, by season and team column."""

    wins: np.ndarray
    odds: PlayoffOdds


def make_draws(seed: int, setup: SeasonSetup) -> Draws:
    """Draw the luck for every remaining game and every playoff game."""
    return Draws(
        games=season_draws(seed, SIMULATED_SEASONS, len(setup.fixtures)),
        playoffs=playoff_draws(seed, SIMULATED_SEASONS, len(setup.team_ids)),
    )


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


def simulate_version(
    setup: SeasonSetup, strength: dict[int, float], draws: Draws
) -> SimulatedSeasons:
    """Play out the remaining games and the playoffs for one version of the rosters."""
    column = {team_id: index for index, team_id in enumerate(setup.team_ids)}
    probs = fixture_probs(
        setup.fixtures,
        setup.no_trade_strength,
        strength,
        setup.trade_date,
        setup.model,
        setup.curve,
    )
    wins = simulate_wins(
        probs,
        setup.fixtures["home_team_id"].map(column).to_numpy(),
        setup.fixtures["away_team_id"].map(column).to_numpy(),
        setup.wins_so_far,
        draws.games,
    )
    odds = simulate_playoffs(
        wins,
        setup.is_east,
        np.array([strength[team_id] for team_id in setup.team_ids]),
        setup.model.home_advantage,
        setup.curve,
        draws.playoffs,
    )
    return SimulatedSeasons(wins, odds)


def roster_after(roster: pd.DataFrame, team_id: int, trade: Trade) -> pd.DataFrame:
    """Return the rosters if a team had made the alternative trade instead."""
    new_team = dict.fromkeys(trade.sends, trade.partner_id) | dict.fromkeys(trade.gets, team_id)
    moved = roster["player_id"].map(new_team)
    return roster.assign(team_id=moved.fillna(roster["team_id"]).astype(int))


def summarise_version(
    kind: str, seasons: SimulatedSeasons, baseline: SimulatedSeasons, index: int
) -> dict:
    """Summarise one team's seasons in one version, and the change from no trade."""
    wins = seasons.wins[:, index]
    low, high = np.percentile(wins, RANGE_PERCENTILES)
    totals, counts = np.unique(wins, return_counts=True)
    change = wins - baseline.wins[:, index]
    return {
        "kind": kind,
        "mean_wins": round(float(wins.mean()), 1),
        "low_wins": int(low),
        "high_wins": int(high),
        "win_totals": [
            {"wins": int(total), "share": round(int(count) / len(wins), 4)}
            for total, count in zip(totals, counts, strict=True)
        ],
        "playoff_chance": round(float(seasons.odds.made_playoffs[:, index].mean()), 3),
        "title_chance": round(float(seasons.odds.won_title[:, index].mean()), 3),
        "wins_change": round(float(change.mean()), 2),
        "wins_change_error": round(standard_error(change), 3),
    }


def points_change(
    pool: PlayerPool,
    before: pd.Series,
    after: pd.Series,
    model: MarginModel,
    refits: pd.DataFrame,
) -> dict[str, float]:
    """Return the change in points per game, and its 90% range when the weights are refitted.

    Only what each event is worth is learned again. Each player's own rates stay fixed.
    """
    events = team_rates(pool, after) - team_rates(pool, before)
    low, high = np.percentile(refits[STATS].to_numpy() @ events[STATS], RATING_PERCENTILES)
    return {
        "points_change": round(float(events @ pd.Series(model.weights)[STATS]), 2),
        "points_change_low": round(float(low), 2),
        "points_change_high": round(float(high), 2),
    }


def player_rows(
    lineups: dict[str, pd.Series], ratings: pd.Series, details: pd.DataFrame
) -> list[dict]:
    """List a team's players with projected minutes in each version. None means not there."""
    everyone = sorted(set().union(*(minutes.index for minutes in lineups.values())))
    rows = [
        {
            "name": details.at[player_id, "name"],
            "position": details.at[player_id, "position"],
            "rating": round(float(ratings[player_id]), 1),
            "minutes": {
                kind: round(float(minutes[player_id]), 1) if player_id in minutes.index else None
                for kind, minutes in lineups.items()
            },
        }
        for player_id in everyone
    ]
    return sorted(rows, key=lambda row: -max(value or 0 for value in row["minutes"].values()))


def season_wins(league: League, season: int, team_id: int) -> int:
    """Return the wins a team really finished with, for comparison only."""
    games = league.games[
        (league.games["season"] == season) & (league.games["season_type"] == "regular-season")
    ]
    home_won = games["home_points"] > games["away_points"]
    winners = games["home_team_id"].where(home_won, games["away_team_id"])
    return int((winners == team_id).sum())


def audit_deal(league: League, deal_id: str, model: MarginModel, curve: WinCurve) -> dict:
    """Simulate every version of the season for both teams in a deal."""
    deal = league.transactions[league.transactions["deal_id"] == deal_id]
    trade_date = deal["transaction_date"].iloc[0]
    snapshot = as_of(league, trade_date)
    pool = player_pool(snapshot)
    roster = roster_on(snapshot)
    team_ids = [int(team_id) for team_id in sorted(roster["team_id"].unique())]
    fixtures = snapshot.fixtures
    season = int(fixtures["season"].iloc[0])

    # Every saved row was built from what was known on its own morning.
    earlier = read_features()
    earlier = earlier[(earlier["season"] == season) & (earlier["game_date"] < trade_date)]
    _, adjustments = running_adjustments(earlier, model_margins(model, earlier))

    def lineups_and_strengths(
        version_roster: pd.DataFrame,
    ) -> tuple[dict[int, pd.Series], dict[int, float]]:
        # Every version goes through here, so none can be scored by different rules.
        minutes = lineups_by_team(pool, version_roster)
        return minutes, team_strengths(pool, minutes, model, adjustments)

    no_trade_lineups, no_trade_strength = lineups_and_strengths(roster)
    actual_lineups, actual_strength = lineups_and_strengths(apply_deal(roster, deal))
    teams = read_table("teams").set_index("team_id")
    setup = SeasonSetup(
        trade_date=trade_date,
        fixtures=fixtures,
        team_ids=team_ids,
        is_east=(teams.loc[team_ids, "conference"] == "East").to_numpy(),
        wins_so_far=wins_before(snapshot, season, team_ids),
        no_trade_strength=no_trade_strength,
        model=model,
        curve=curve,
    )
    choosing, publishing = make_draws(CHOOSING_SEED, setup), make_draws(PUBLISHING_SEED, setup)
    baseline = simulate_version(setup, no_trade_strength, publishing)
    actual = simulate_version(setup, actual_strength, publishing)

    market = trade_market(snapshot, pool, roster, model)
    refits = pd.DataFrame(json.loads(RESAMPLED_WEIGHTS_FILE.read_text(encoding="utf-8")))
    usual_minutes = pool.playing_time["recent_minutes"] * pool.playing_time["availability"]
    ratings = rate_players(pool.rates, model.weights, usual_minutes)
    positions = snapshot.positions.set_index("player_id")["position"]
    details = read_table("players").set_index("player_id").join(positions)

    # Each search takes a while and they do not depend on each other.
    traders = [int(team_id) for team_id in deal["to_team_id"].unique()]
    with ProcessPoolExecutor(max_workers=len(traders)) as workers:
        searches = list(
            workers.map(partial(find_alternatives, market, finalists=FINALISTS), traders)
        )

    team_entries = []
    for team_id, found in zip(traders, searches, strict=True):
        index = team_ids.index(team_id)
        team_lineups = {"no_trade": no_trade_lineups[team_id], "actual": actual_lineups[team_id]}
        versions = {"no_trade": baseline, "actual": actual}

        finalists = {}
        for trade in found.finalists:
            minutes, strength = lineups_and_strengths(roster_after(roster, team_id, trade))
            wins = simulate_version(setup, strength, choosing).wins[:, index].mean()
            finalists[trade] = (wins, minutes[team_id], strength)
        alternative = None
        if finalists:
            chosen = max(finalists, key=lambda trade: finalists[trade][0])
            _, team_lineups["alternative"], strength = finalists[chosen]
            versions["alternative"] = simulate_version(setup, strength, publishing)
            alternative = describe_trade(chosen, team_id, market, teams, details)

        is_playing = (fixtures["home_team_id"] == team_id) | (fixtures["away_team_id"] == team_id)
        team_entries.append(
            {
                "abbreviation": teams.at[team_id, "abbreviation"],
                "name": teams.at[team_id, "name"],
                "wins_before": int(setup.wins_so_far[index]),
                "games_left": int(is_playing.sum()),
                "real_wins": season_wins(league, season, team_id),
                "scenarios": [
                    summarise_version(kind, seasons, baseline, index)
                    | points_change(
                        pool, team_lineups["no_trade"], team_lineups[kind], model, refits
                    )
                    for kind, seasons in versions.items()
                ],
                "alternative": alternative,
                "search_gains": {name: round(gain, 2) for name, gain in found.best_gain.items()},
                "players": player_rows(team_lineups, ratings, details),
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


def describe_trade(
    trade: Trade,
    team_id: int,
    market: TradeMarket,
    teams: pd.DataFrame,
    details: pd.DataFrame,
) -> dict:
    """Describe an alternative trade in names."""
    return {
        "partner": teams.at[trade.partner_id, "name"],
        "sends": [details.at[player_id, "name"] for player_id in trade.sends],
        "gets": [details.at[player_id, "name"] for player_id in trade.gets],
        "partner_points_change": round(market.gains(team_id, trade)[1], 2),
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
        print(f"\n{team['name']}, really {team['real_wins']} wins")
        for version in team["scenarios"]:
            print("  ", {key: value for key, value in version.items() if key != "win_totals"})
        print("  ", team["alternative"], team["search_gains"])


if __name__ == "__main__":
    main()
