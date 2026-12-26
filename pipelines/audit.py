"""Compare no trade, the real trade and an alternative for each audited trade, for the site."""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd

from model.as_of import League, Snapshot, as_of, season_of
from model.player_value import STATS, rate_players
from model.playoffs import PlayoffDraws, PlayoffOdds, playoff_draws, simulate_playoffs
from model.rosters import apply_deal, roster_on
from model.simulate import season_draws, simulate_wins, standard_error, strength_drift
from model.team_strength import (
    MarginModel,
    PlayerPool,
    lineup_minutes,
    player_pool,
    running_adjustments,
    team_rates,
)
from model.trade_search import STARTER_MINUTES, Trade, TradeMarket
from model.win_prob import WinCurve, win_prob
from pipelines.alternatives import SearchResult, find_alternatives, trade_market
from pipelines.backtest import REPORT_FILE, RESAMPLED_WEIGHTS_FILE, model_margins
from pipelines.features import TEST_SEASONS, read_season_features
from pipelines.league import load_league, read_table

CHOSEN_TRADES_FILE = Path("data/results/audited_trades.json")
FINAL_TEST_FILE = Path("data/results/final_test.json")
INDEX_FILE = Path("frontend/public/data/audits.json")
AUDITS_DIR = Path("frontend/public/data/audits")
# The audit was built on this trade. It falls in a development season, so it is no test.
DEVELOPMENT_DEAL_ID = "2022093"
DEVELOPMENT_TITLE = "Kyrie Irving to Dallas"
DEVELOPMENT_NOTES = [
    "One of Brooklyn's later trades sent Kevin Durant to Phoenix, three days after this one.",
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
SEARCH_WORKERS = 8
# A traded regular who missed more games than this share allows gets a note on the page.
OFTEN_ABSENT = 0.6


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
    # Points added to each team's strength, by season and team column.
    drift: np.ndarray
    playoffs: PlayoffDraws


@dataclass(frozen=True)
class SimulatedSeasons:
    """Final wins and playoff results, by season and team column."""

    wins: np.ndarray
    odds: PlayoffOdds


@dataclass(frozen=True)
class Version:
    """Every team's projected minutes and strength under one set of rosters."""

    lineups: dict[int, pd.Series]
    strength: dict[int, float]


@dataclass(frozen=True)
class TradeMorning:
    """What was known on the morning of a trade, ready for the searches and the simulation."""

    deal: pd.DataFrame
    season: int
    setup: SeasonSetup
    pool: PlayerPool
    roster: pd.DataFrame
    adjustments: dict[int, float]
    # No trade and the real trade. These two are the same for every team in the deal.
    versions: dict[str, Version]
    market: TradeMarket
    teams: pd.DataFrame
    # Name and position of every player.
    details: pd.DataFrame


def make_draws(seed: int, setup: SeasonSetup) -> Draws:
    """Draw the luck for every remaining game and every playoff game."""
    return Draws(
        games=season_draws(seed, SIMULATED_SEASONS, len(setup.fixtures)),
        drift=strength_drift(seed, SIMULATED_SEASONS, len(setup.team_ids)),
        playoffs=playoff_draws(seed, SIMULATED_SEASONS, len(setup.team_ids)),
    )


def adjustments_before(
    season: int, as_of_date: pd.Timestamp, model: MarginModel
) -> dict[int, float]:
    """Return how far each team has beaten expectations, from games before a date only."""
    games = read_season_features(season)
    earlier = games[games["game_date"] < as_of_date]
    return running_adjustments(earlier, model_margins(model, earlier))[1]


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


def build_version(
    pool: PlayerPool, roster: pd.DataFrame, model: MarginModel, adjustments: dict[int, float]
) -> Version:
    """Project one set of rosters. Every version comes from here, so all follow the same rules."""
    lineups = lineups_by_team(pool, roster)
    return Version(lineups, team_strengths(pool, lineups, model, adjustments))


def wins_before(snapshot: Snapshot, season: int, team_ids: list[int]) -> np.ndarray:
    """Return each team's regular-season wins so far."""
    games = snapshot.results
    games = games[(games["season"] == season) & (games["season_type"] == "regular-season")]
    home_won = games["home_points"] > games["away_points"]
    winners = games["home_team_id"].where(home_won, games["away_team_id"])
    return winners.value_counts().reindex(team_ids, fill_value=0).to_numpy()


def fixture_margins(
    fixtures: pd.DataFrame,
    before: dict[int, float],
    after: dict[int, float],
    trade_date: pd.Timestamp,
    model: MarginModel,
) -> np.ndarray:
    """Return expected home margins. A trade only counts from the day after it was made."""
    on_trade_day = fixtures["game_date"] == trade_date
    home, away = (
        np.where(on_trade_day, fixtures[side].map(before), fixtures[side].map(after)).astype(float)
        for side in ("home_team_id", "away_team_id")
    )
    return model.home_advantage + home - away


def simulate_version(
    setup: SeasonSetup, strength: dict[int, float], draws: Draws
) -> SimulatedSeasons:
    """Play out the remaining games and the playoffs for one version of the rosters."""
    column = {team_id: index for index, team_id in enumerate(setup.team_ids)}
    home = setup.fixtures["home_team_id"].map(column).to_numpy()
    away = setup.fixtures["away_team_id"].map(column).to_numpy()
    margins = fixture_margins(
        setup.fixtures, setup.no_trade_strength, strength, setup.trade_date, setup.model
    )
    # One row per simulated season, because each season has its own drift.
    margins = margins + draws.drift[:, home] - draws.drift[:, away]
    wins = simulate_wins(win_prob(setup.curve, margins), home, away, setup.wins_so_far, draws.games)
    odds = simulate_playoffs(
        wins,
        setup.is_east,
        np.array([strength[team_id] for team_id in setup.team_ids]) + draws.drift,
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


def later_trades(
    transactions: pd.DataFrame,
    team_id: int,
    deal_id: str,
    trade_date: pd.Timestamp,
    last_day: pd.Timestamp,
) -> int:
    """Count a team's other trades from the trade date to the end of the regular season.

    Deals that were voided or reworked are skipped. A reworked one counts under its new id.
    """
    trades = transactions[(transactions["kind"] == "Trade") & ~transactions["is_superseded"]]
    trades = trades[trades["transaction_date"].between(trade_date, last_day)]
    is_involved = (trades["from_team_id"] == team_id) | (trades["to_team_id"] == team_id)
    others = trades[is_involved.fillna(False) & (trades["deal_id"] != deal_id)]
    return int(others["deal_id"].nunique())


def check_season_is_open(season: int) -> None:
    """Stop if a season is still being kept for the final test."""
    if season in TEST_SEASONS and not FINAL_TEST_FILE.exists():
        raise SystemExit(
            f"Season {season} is a test season, and {FINAL_TEST_FILE.as_posix()} does not exist. "
            "Run the final test before auditing its trades."
        )


def prepare_trade(
    league: League, deal_id: str, model: MarginModel, curve: WinCurve
) -> TradeMorning:
    """Collect everything known on the morning of a trade."""
    deal = league.transactions[league.transactions["deal_id"] == deal_id]
    if deal.empty:
        raise SystemExit(f"No trade has the id {deal_id}")
    trade_date = deal["transaction_date"].iloc[0]
    season = season_of(trade_date)
    # Nothing about a test season may be worked out before this line.
    check_season_is_open(season)

    snapshot = as_of(league, trade_date)
    pool = player_pool(snapshot)
    roster = roster_on(snapshot)
    team_ids = [int(team_id) for team_id in sorted(roster["team_id"].unique())]

    # Every saved row was built from what was known on its own morning.
    adjustments = adjustments_before(season, trade_date, model)

    versions = {
        "no_trade": build_version(pool, roster, model, adjustments),
        "actual": build_version(pool, apply_deal(roster, deal), model, adjustments),
    }
    teams = read_table("teams").set_index("team_id")
    setup = SeasonSetup(
        trade_date=trade_date,
        fixtures=snapshot.fixtures,
        team_ids=team_ids,
        is_east=(teams.loc[team_ids, "conference"] == "East").to_numpy(),
        wins_so_far=wins_before(snapshot, season, team_ids),
        no_trade_strength=versions["no_trade"].strength,
        model=model,
        curve=curve,
    )
    positions = snapshot.positions.set_index("player_id")["position"]
    details = read_table("players").set_index("player_id").join(positions)
    return TradeMorning(
        deal=deal,
        season=season,
        setup=setup,
        pool=pool,
        roster=roster,
        adjustments=adjustments,
        versions=versions,
        market=trade_market(snapshot, pool, roster, model),
        teams=teams,
        details=details,
    )


def trading_teams(deal: pd.DataFrame) -> list[int]:
    """Return the teams in a deal, in the order it lists them."""
    return [int(team_id) for team_id in deal["to_team_id"].unique()]


def search_alternatives(
    mornings: list[TradeMorning], workers: int = SEARCH_WORKERS
) -> list[dict[int, SearchResult]]:
    """Search for every team in every trade. Returns one result per team for each trade.

    A search uses no clock and shares nothing with the others, so running several at once
    cannot change what it finds.
    """
    jobs = [
        (morning.market, team_id) for morning in mornings for team_id in trading_teams(morning.deal)
    ]
    markets, team_ids = zip(*jobs, strict=True)
    with ProcessPoolExecutor(max_workers=workers) as processes:
        # map returns results in the order of the jobs, whichever finishes first.
        found = processes.map(find_alternatives, markets, team_ids, repeat(FINALISTS))
        return [
            {team_id: next(found) for team_id in trading_teams(morning.deal)}
            for morning in mornings
        ]


def choose_alternative(
    morning: TradeMorning, team_id: int, finalists: list[Trade], choosing: Draws
) -> tuple[Trade, Version] | None:
    """Return the finalist that wins the team most games, or None if there are no finalists."""
    setup = morning.setup
    index = setup.team_ids.index(team_id)
    chosen, most_wins = None, -1.0
    for trade in finalists:
        roster = roster_after(morning.roster, team_id, trade)
        version = build_version(morning.pool, roster, setup.model, morning.adjustments)
        wins = simulate_version(setup, version.strength, choosing).wins[:, index].mean()
        if wins > most_wins:
            chosen, most_wins = (trade, version), wins
    return chosen


def games_left(fixtures: pd.DataFrame, team_id: int) -> int:
    """Count a team's remaining games."""
    is_playing = (fixtures["home_team_id"] == team_id) | (fixtures["away_team_id"] == team_id)
    return int(is_playing.sum())


def describe_team(
    league: League,
    morning: TradeMorning,
    team_id: int,
    versions: dict[str, Version],
    seasons: dict[str, SimulatedSeasons],
    refits: pd.DataFrame,
) -> dict:
    """Compare one team's season across the versions."""
    setup, pool, model = morning.setup, morning.pool, morning.setup.model
    fixtures = setup.fixtures
    index = setup.team_ids.index(team_id)
    lineups = {kind: version.lineups[team_id] for kind, version in versions.items()}
    usual_minutes = pool.playing_time["recent_minutes"] * pool.playing_time["availability"]
    ratings = rate_players(pool.rates, model.weights, usual_minutes)
    return {
        "abbreviation": morning.teams.at[team_id, "abbreviation"],
        "name": morning.teams.at[team_id, "name"],
        "wins_before": int(setup.wins_so_far[index]),
        "games_left": games_left(fixtures, team_id),
        "real_wins": season_wins(league, morning.season, team_id),
        "later_trades": later_trades(
            league.transactions,
            team_id,
            morning.deal["deal_id"].iloc[0],
            setup.trade_date,
            last_day=fixtures["game_date"].max(),
        ),
        "scenarios": [
            summarise_version(kind, seasons[kind], seasons["no_trade"], index)
            | points_change(pool, lineups["no_trade"], lineups[kind], model, refits)
            for kind in versions
        ],
        "players": player_rows(lineups, ratings, morning.details),
    }


def audit_deal(
    league: League,
    morning: TradeMorning,
    searches: dict[int, SearchResult],
    refits: pd.DataFrame,
) -> dict:
    """Simulate every version of the season for each team in a deal."""
    setup = morning.setup
    choosing, publishing = make_draws(CHOOSING_SEED, setup), make_draws(PUBLISHING_SEED, setup)
    shared_seasons = {
        kind: simulate_version(setup, version.strength, publishing)
        for kind, version in morning.versions.items()
    }
    team_entries = []
    for team_id, found in searches.items():
        # Copies, because each team has an alternative of its own.
        versions, seasons, alternative = dict(morning.versions), dict(shared_seasons), None
        chosen = choose_alternative(morning, team_id, found.finalists, choosing)
        if chosen:
            trade, version = chosen
            versions["alternative"] = version
            seasons["alternative"] = simulate_version(setup, version.strength, publishing)
            alternative = describe_trade(
                trade, team_id, morning.market, morning.teams, morning.details
            )
        team_entries.append(
            describe_team(league, morning, team_id, versions, seasons, refits)
            | {
                "alternative": alternative,
                "search_gains": {name: round(gain, 2) for name, gain in found.best_gain.items()},
            }
        )
    return {
        "deal_id": morning.deal["deal_id"].iloc[0],
        "season": morning.season,
        "trade_date": f"{setup.trade_date:%Y-%m-%d}",
        "simulated_seasons": SIMULATED_SEASONS,
        "includes_draft_picks": bool(morning.deal["player_id"].isna().any()),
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


def fitness_note(name: str, playing: pd.Series) -> str | None:
    """Say when a traded regular counts for little because he has missed many games."""
    if playing["recent_minutes"] < STARTER_MINUTES or playing["availability"] >= OFTEN_ABSENT:
        return None
    return (
        f"{name} had played only {playing['availability']:.0%} of his team's games, so he counts "
        "for fewer minutes than when he plays. The model does not know when a player will return."
    )


def notes_for(morning: TradeMorning) -> list[str]:
    """Explain what a reader of the page could not work out from the numbers."""
    deal_id = morning.deal["deal_id"].iloc[0]
    notes = list(DEVELOPMENT_NOTES) if deal_id == DEVELOPMENT_DEAL_ID else []
    playing_time = morning.pool.playing_time
    for player_id in morning.deal["player_id"].dropna():
        name = morning.details.at[player_id, "name"]
        if player_id in playing_time.index:
            note = fitness_note(name, playing_time.loc[player_id])
            notes += [note] if note else []
        else:
            notes.append(
                f"{name} had not played this season before the trade, so he gets no minutes "
                "in any version."
            )
    return notes


def audit_trades(
    league: League, titles: dict[str, str], workers: int = SEARCH_WORKERS
) -> list[dict]:
    """Audit each deal in titles, which maps a deal id to the title its page shows."""
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    model = MarginModel(**report["margin_model"])
    curve = WinCurve(**report["win_curve"])
    refits = pd.DataFrame(json.loads(RESAMPLED_WEIGHTS_FILE.read_text(encoding="utf-8")))

    mornings = [prepare_trade(league, deal_id, model, curve) for deal_id in titles]
    searches = search_alternatives(mornings, workers)
    return [
        {
            "title": title,
            "notes": notes_for(morning),
            "is_development": deal_id == DEVELOPMENT_DEAL_ID,
        }
        | audit_deal(league, morning, found, refits)
        for (deal_id, title), morning, found in zip(titles.items(), mornings, searches, strict=True)
    ]


def index_entry(audit: dict) -> dict:
    """Shorten an audit to what the list of trades shows."""
    copied = ["deal_id", "title", "season", "trade_date", "is_development"]
    teams = []
    for team in audit["teams"]:
        actual = next(version for version in team["scenarios"] if version["kind"] == "actual")
        teams.append(
            {
                "abbreviation": team["abbreviation"],
                "name": team["name"],
                "wins_change": actual["wins_change"],
            }
        )
    return {key: audit[key] for key in copied} | {"teams": teams}


def in_index_order(entries: list[dict]) -> list[dict]:
    """Sort trades newest first, with the development trade last."""
    newest_first = sorted(
        entries, key=lambda entry: (entry["trade_date"], entry["deal_id"]), reverse=True
    )
    return sorted(newest_first, key=lambda entry: entry["is_development"])


def write_json(path: Path, content: dict) -> None:
    """Save one file for the site. NaN is refused, because browsers cannot read it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, indent=1, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


def print_audit(audit: dict) -> None:
    """Print each version's numbers for one trade."""
    print(f"\n{audit['title']}, {audit['trade_date']}")
    for team in audit["teams"]:
        print(f" {team['name']}, really {team['real_wins']} wins")
        for version in team["scenarios"]:
            print("  ", {key: value for key, value in version.items() if key != "win_totals"})
        print("  ", team["alternative"], team["search_gains"])


def main() -> None:
    """Audit every chosen trade, or just one, and rebuild the list the site opens with."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deal", help="audit only this trade id, such as 2022093")
    only_deal = parser.parse_args().deal
    # The default Windows console encoding cannot print names such as Dončić.
    sys.stdout.reconfigure(encoding="utf-8")

    if not CHOSEN_TRADES_FILE.exists():
        raise SystemExit(f"{CHOSEN_TRADES_FILE.as_posix()} is missing. Choose the trades first.")
    chosen = json.loads(CHOSEN_TRADES_FILE.read_text(encoding="utf-8"))
    titles = {trade["deal_id"]: trade["title"] for trade in chosen["trades"]}
    titles[DEVELOPMENT_DEAL_ID] = DEVELOPMENT_TITLE
    if only_deal and only_deal not in titles:
        raise SystemExit(f"Trade {only_deal} is not one of the audited trades.")

    wanted = {only_deal: titles[only_deal]} if only_deal else titles
    for audit in audit_trades(load_league(), wanted):
        write_json(AUDITS_DIR / f"{audit['deal_id']}.json", audit)
        print_audit(audit)

    # Built from the saved files, so auditing one trade does not drop the others.
    paths = [AUDITS_DIR / f"{deal_id}.json" for deal_id in titles]
    saved = [json.loads(path.read_text(encoding="utf-8")) for path in paths if path.exists()]
    index = {
        "rules": chosen["rules"],
        "considered": chosen["considered"],
        "audits": in_index_order([index_entry(audit) for audit in saved]),
    }
    write_json(INDEX_FILE, index)


if __name__ == "__main__":
    main()
